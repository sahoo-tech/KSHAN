"""Tests for supplier procurement, invoice OCR, shipments, delivery assignment, GPS, OTP handover, and reverse logistics."""
from __future__ import annotations

import json
from decimal import Decimal

import pytest
from httpx import AsyncClient

from app.tests.conftest import auth_headers, register_and_auth


@pytest.mark.asyncio
async def test_procurement_invoice_shipment_and_goods_receipt(client: AsyncClient) -> None:
    owner = await register_and_auth(client, phone="+919800000301", full_name="Proc Owner", role="SHOP_OWNER")
    shop = (
        await client.post(
            "/api/v1/shops",
            json={"name": "Proc Store", "category": "GROCERY_KIRANA", "phone": "+919800000301"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    shop_id = shop["id"]
    prod = (
        await client.post(
            f"/api/v1/shops/{shop_id}/products",
            json={"name": "Fortune Sunflower Oil 1L", "unit": "l", "selling_price": "155.00", "initial_stock": "2.000"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()

    sup = (
        await client.post(
            "/api/v1/suppliers",
            json={"shop_id": shop_id, "name": "Metro Wholesale", "phone": "+919811112222"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()

    po = (
        await client.post(
            "/api/v1/purchase-orders",
            json={
                "shop_id": shop_id,
                "supplier_id": sup["id"],
                "items": [{"product_id": prod["id"], "ordered_qty": "20.000", "unit_cost": "130.00"}],
            },
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    assert po["status"] == "DRAFT"

    po = (
        await client.post(f"/api/v1/purchase-orders/{po['id']}/approve", headers=auth_headers(owner["access_token"]))
    ).json()
    assert po["status"] == "APPROVED"

    po = (
        await client.post(f"/api/v1/purchase-orders/{po['id']}/dispatch", headers=auth_headers(owner["access_token"]))
    ).json()
    assert po["status"] == "DISPATCHED"

    # Upload supplier invoice JSON -> verify stock is STILL 2.000 (invoice != goods receipt!)
    inv_bytes = json.dumps(
        {
            "supplier_name": "Metro Wholesale",
            "invoice_number": "INV-2026-001",
            "invoice_date": "2026-12-16",
            "total_amount": 2600.0,
            "lines": [{"description": "Fortune Sunflower Oil 1L", "quantity": 20, "unit": "l", "unit_cost": 130.0}],
        }
    ).encode("utf-8")
    inv_resp = await client.post(
        "/api/v1/invoices/ingest",
        data={"shop_id": shop_id, "supplier_id": sup["id"], "purchase_order_id": po["id"]},
        files={"file": ("invoice.json", inv_bytes, "application/json")},
        headers=auth_headers(owner["access_token"]),
    )
    assert inv_resp.status_code == 201
    assert inv_resp.json()["duplicate_detected"] is False

    # Re-uploading identical invoice flags duplicate_detected=True
    dup_inv = await client.post(
        "/api/v1/invoices/ingest",
        data={"shop_id": shop_id, "supplier_id": sup["id"], "purchase_order_id": po["id"]},
        files={"file": ("invoice.json", inv_bytes, "application/json")},
        headers=auth_headers(owner["access_token"]),
    )
    assert dup_inv.json()["duplicate_detected"] is True

    # Confirm invoice still leaves inventory at 2.000!
    await client.post(
        f"/api/v1/invoices/{inv_resp.json()['id']}/confirm",
        headers=auth_headers(owner["access_token"]),
    )
    inv_bal_before = (
        await client.get(f"/api/v1/shops/{shop_id}/inventory", headers=auth_headers(owner["access_token"]))
    ).json()
    assert Decimal(inv_bal_before[0]["on_hand_qty"]) == Decimal("2.000")

    # Shipment lifecycle transitions
    sh = (
        await client.post(
            "/api/v1/shipments",
            json={
                "shop_id": shop_id,
                "supplier_id": sup["id"],
                "purchase_order_id": po["id"],
                "origin": "APMC Yard",
                "destination": "Proc Store",
            },
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    for next_st in ("CONFIRMED", "PACKED", "DISPATCHED", "IN_TRANSIT", "ARRIVED", "RECEIVING"):
        tr = await client.post(
            f"/api/v1/shipments/{sh['id']}/transition",
            json={"target_status": next_st},
            headers=auth_headers(owner["access_token"]),
        )
        assert tr.status_code == 200

    # Partial Goods Receipt with discrepancy (ordered 20, received 18, damaged 2, approved 16)
    gr = await client.post(
        "/api/v1/goods-receipts",
        json={
            "shop_id": shop_id,
            "purchase_order_id": po["id"],
            "shipment_id": sh["id"],
            "supplier_invoice_id": inv_resp.json()["id"],
            "items": [
                {
                    "product_id": prod["id"],
                    "invoice_qty": "20.000",
                    "physically_received_qty": "18.000",
                    "approved_received_qty": "16.000",
                    "missing_qty": "2.000",
                    "damaged_qty": "2.000",
                }
            ],
        },
        headers=auth_headers(owner["access_token"]),
    )
    assert gr.status_code == 201
    assert gr.json()["has_discrepancy"] is True

    # Only approved_received_qty (16) added to opening 2 = 18.000!
    inv_bal_after = (
        await client.get(f"/api/v1/shops/{shop_id}/inventory", headers=auth_headers(owner["access_token"]))
    ).json()
    assert Decimal(inv_bal_after[0]["on_hand_qty"]) == Decimal("18.000")


@pytest.mark.asyncio
async def test_delivery_and_reverse_logistics_lifecycle(client: AsyncClient) -> None:
    owner = await register_and_auth(client, phone="+919800000311", full_name="Deliv Owner", role="SHOP_OWNER")
    customer = await register_and_auth(client, phone="+919800000312", full_name="Deliv Cust", role="CUSTOMER")
    agent_user = await register_and_auth(client, phone="+919800000313", full_name="Deliv Rider", role="DELIVERY_AGENT")
    outsider = await register_and_auth(client, phone="+919800000314", full_name="Outsider", role="CUSTOMER")

    shop = (
        await client.post(
            "/api/v1/shops",
            json={
                "name": "QuickMart",
                "category": "GROCERY_KIRANA",
                "phone": "+919800000311",
                "latitude": 12.9716,
                "longitude": 77.5946,
            },
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    shop_id = shop["id"]

    await client.post(
        f"/api/v1/shops/{shop_id}/members",
        json={"user_phone": "+919800000313", "role": "DELIVERY_AGENT"},
        headers=auth_headers(owner["access_token"]),
    )
    await client.post(
        f"/api/v1/shops/{shop_id}/customers",
        json={"name": "Deliv Cust", "phone": "+919800000312", "address": "12 MG Road"},
        headers=auth_headers(owner["access_token"]),
    )
    await client.post(
        "/api/v1/delivery-agents",
        json={"shop_id": shop_id, "user_phone": "+919800000313", "current_lat": 12.9720, "current_lng": 77.5950},
        headers=auth_headers(owner["access_token"]),
    )

    prod = (
        await client.post(
            f"/api/v1/shops/{shop_id}/products",
            json={"name": "Parle-G Pack", "unit": "packet", "selling_price": "20.00", "initial_stock": "20.000"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()

    # Commit a 3-packet delivery transaction
    tx = (
        await client.post(
            "/api/v1/transactions",
            json={
                "shop_id": shop_id,
                "fulfillment_type": "DELIVERY",
                "delivery_address": "12 MG Road",
                "items": [{"product_id": prod["id"], "quantity": "3.000"}],
            },
            headers=auth_headers(customer["access_token"]),
        )
    ).json()
    await client.post(
        f"/api/v1/transactions/{tx['id']}/approve",
        json={"expected_version": 1},
        headers=auth_headers(owner["access_token"]),
    )
    await client.post(
        f"/api/v1/transactions/{tx['id']}/attest",
        json={"basket_version": 1, "party": "CUSTOMER", "device_id": "c1"},
        headers=auth_headers(customer["access_token"]),
    )
    await client.post(
        f"/api/v1/transactions/{tx['id']}/attest",
        json={"basket_version": 1, "party": "SHOPKEEPER", "device_id": "s1"},
        headers=auth_headers(owner["access_token"]),
    )
    pay = (
        await client.post(
            "/api/v1/payments/initiate",
            json={"transaction_id": tx["id"], "components": [{"method": "CASH", "amount": "60.00"}]},
            headers=auth_headers(customer["access_token"]),
        )
    ).json()
    await client.post(
        "/api/v1/payments/confirm",
        json={"payment_id": pay["id"], "component_id": pay["components"][0]["id"], "cash_received_by_shopkeeper": True},
        headers=auth_headers(owner["access_token"]),
    )
    await client.post(
        f"/api/v1/transactions/{tx['id']}/commit",
        json={"expected_version": 1},
        headers=auth_headers(owner["access_token"]),
    )
    tx_item_id = tx["items"][0]["id"]

    # Create delivery -> pick -> pack -> assign -> reject -> reassign -> accept -> GPS -> OTP fail -> OTP pass!
    deliv = (
        await client.post(
            "/api/v1/deliveries",
            json={
                "transaction_id": tx["id"],
                "delivery_address": "12 MG Road",
                "destination_lat": 12.9800,
                "destination_lng": 77.6000,
            },
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    did = deliv["id"]
    otp_code = deliv["dev_otp_preview"]

    # GPS rejected before assignment
    gps_early = await client.post(
        f"/api/v1/deliveries/{did}/location",
        json={"device_id": "rider-phone", "latitude": 12.975, "longitude": 77.597},
        headers=auth_headers(agent_user["access_token"]),
    )
    assert gps_early.status_code == 409

    await client.post(f"/api/v1/deliveries/{did}/picking", headers=auth_headers(owner["access_token"]))
    await client.post(f"/api/v1/deliveries/{did}/pack", headers=auth_headers(owner["access_token"]))
    await client.post(f"/api/v1/deliveries/{did}/assign", json={}, headers=auth_headers(owner["access_token"]))

    # Agent rejects, then shop reassigns, then agent accepts
    rej = await client.post(f"/api/v1/deliveries/{did}/reject?reason=flat_tire", headers=auth_headers(agent_user["access_token"]))
    assert rej.status_code == 200 and rej.json()["status"] == "READY_FOR_DISPATCH"
    await client.post(f"/api/v1/deliveries/{did}/assign", json={}, headers=auth_headers(owner["access_token"]))
    acc = await client.post(f"/api/v1/deliveries/{did}/accept", headers=auth_headers(agent_user["access_token"]))
    assert acc.status_code == 200 and acc.json()["status"] == "ACCEPTED"

    # GPS active update + unauthorized outsider blocked!
    gps_ok = await client.post(
        f"/api/v1/deliveries/{did}/location",
        json={"device_id": "rider-phone", "latitude": 12.976, "longitude": 77.598},
        headers=auth_headers(agent_user["access_token"]),
    )
    assert gps_ok.status_code == 200 and gps_ok.json()["eta_minutes"] > 0

    assert (await client.get(f"/api/v1/deliveries/{did}/track", headers=auth_headers(outsider["access_token"]))).status_code == 403
    cust_track = await client.get(f"/api/v1/deliveries/{did}/track", headers=auth_headers(customer["access_token"]))
    assert cust_track.status_code == 200 and cust_track.json()["latest_location"]["latitude"] == 12.976

    # Route optimization check
    opt = await client.post(
        "/api/v1/deliveries/optimize-route",
        json={"shop_id": shop_id, "delivery_ids": [did]},
        headers=auth_headers(owner["access_token"]),
    )
    assert opt.status_code == 200 and len(opt.json()["ordered_stops"]) == 1

    # Wrong OTP rejected; valid OTP completes delivery!
    bad_otp = await client.post(
        f"/api/v1/deliveries/{did}/complete",
        json={"otp_code": "999999"},
        headers=auth_headers(agent_user["access_token"]),
    )
    assert bad_otp.status_code == 422
    ok_otp = await client.post(
        f"/api/v1/deliveries/{did}/complete",
        json={"otp_code": otp_code},
        headers=auth_headers(agent_user["access_token"]),
    )
    assert ok_otp.status_code == 200 and ok_otp.json()["status"] == "DELIVERED"

    # Reverse logistics: over-quantity return rejected!
    over_ret = await client.post(
        "/api/v1/returns",
        json={
            "original_transaction_id": tx["id"],
            "return_type": "PARTIAL_RETURN",
            "reason": "Too many",
            "items": [{"original_item_id": tx_item_id, "quantity": "5.000"}],
        },
        headers=auth_headers(customer["access_token"]),
    )
    assert over_ret.status_code == 409

    # Return 2 packets: inspect 2 as DAMAGED -> stock MUST NOT increase from 17.000!
    ret = (
        await client.post(
            "/api/v1/returns",
            json={
                "original_transaction_id": tx["id"],
                "return_type": "PARTIAL_RETURN",
                "reason": "Crushed packets",
                "items": [{"original_item_id": tx_item_id, "quantity": "2.000"}],
            },
            headers=auth_headers(customer["access_token"]),
        )
    ).json()
    await client.post(f"/api/v1/returns/{ret['id']}/approve", headers=auth_headers(owner["access_token"]))
    await client.post(
        f"/api/v1/returns/{ret['id']}/inspect",
        json={"items": [{"return_item_id": ret["items"][0]["id"], "condition": "DAMAGED", "inspection_notes": "Crushed"}]},
        headers=auth_headers(owner["access_token"]),
    )
    comp_ret = await client.post(
        f"/api/v1/returns/{ret['id']}/complete",
        json={"settlement_mode": "REFUND"},
        headers=auth_headers(owner["access_token"]),
    )
    assert comp_ret.status_code == 200 and comp_ret.json()["status"] == "COMPLETED"

    # Stock remains 17.000 (not restored for DAMAGED goods) and damaged_qty becomes 2.000!
    inv_final = (
        await client.get(f"/api/v1/shops/{shop_id}/inventory", headers=auth_headers(owner["access_token"]))
    ).json()[0]
    assert Decimal(inv_final["on_hand_qty"]) == Decimal("17.000")
    assert Decimal(inv_final["damaged_qty"]) == Decimal("2.000")

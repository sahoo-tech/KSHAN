"""Critical End-to-End scenario + packing verification + analytics + predictive intelligence tests."""
from __future__ import annotations

import hashlib
import hmac
import io
import json
from decimal import Decimal

import pytest
from httpx import AsyncClient
from PIL import Image

from app.core.config import get_settings
from app.tests.conftest import auth_headers, register_and_auth
from app.workers.outbox_worker import process_outbox_batch


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (48, 48), color=(40, 180, 90)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_critical_end_to_end_retail_to_delivery_and_analytics(client: AsyncClient) -> None:
    # Setup actors: Shopkeeper, Customer, Delivery Agent
    owner = await register_and_auth(client, phone="+919800000401", full_name="E2E Owner", role="SHOP_OWNER", device_id="owner-phone")
    customer = await register_and_auth(client, phone="+919800000402", full_name="E2E Customer", role="CUSTOMER", device_id="cust-phone")
    rider = await register_and_auth(client, phone="+919800000403", full_name="E2E Rider", role="DELIVERY_AGENT", device_id="rider-phone")

    shop = (
        await client.post(
            "/api/v1/shops",
            json={
                "name": "E2E Kirana",
                "category": "GROCERY_KIRANA",
                "phone": "+919800000401",
                "latitude": 12.9716,
                "longitude": 77.5946,
            },
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    shop_id = shop["id"]

    await client.post(
        f"/api/v1/shops/{shop_id}/members",
        json={"user_phone": "+919800000403", "role": "DELIVERY_AGENT"},
        headers=auth_headers(owner["access_token"]),
    )
    await client.post(
        f"/api/v1/shops/{shop_id}/customers",
        json={"name": "E2E Customer", "phone": "+919800000402", "address": "42 Indiranagar"},
        headers=auth_headers(owner["access_token"]),
    )
    await client.post(
        "/api/v1/delivery-agents",
        json={"shop_id": shop_id, "user_phone": "+919800000403", "current_lat": 12.972, "current_lng": 77.595},
        headers=auth_headers(owner["access_token"]),
    )

    prod = (
        await client.post(
            f"/api/v1/shops/{shop_id}/products",
            json={
                "name": "Tata Salt 1kg",
                "brand": "Tata",
                "category": "staples",
                "barcode": "8904043901015",
                "unit": "packet",
                "selling_price": "28.00",
                "purchase_cost": "20.00",
                "initial_stock": "8.000",
                "reorder_threshold": "6.000",
            },
            headers=auth_headers(owner["access_token"]),
        )
    ).json()

    # 1. Product resolved via barcode
    resolved = (
        await client.post(
            "/api/v1/products/resolve",
            json={"shop_id": shop_id, "barcode": "8904043901015"},
            headers=auth_headers(customer["access_token"]),
        )
    ).json()
    assert resolved["auto_selected_product_id"] == prod["id"]

    # 2. Customer creates order (3 packets = ₹84.00) -> stock reserved (8 - 3 = 5 available)
    tx = (
        await client.post(
            "/api/v1/transactions",
            json={
                "shop_id": shop_id,
                "fulfillment_type": "DELIVERY",
                "delivery_address": "42 Indiranagar",
                "items": [{"product_id": prod["id"], "quantity": "3.000"}],
            },
            headers=auth_headers(customer["access_token"], {"Idempotency-Key": "e2e-tx"}),
        )
    ).json()
    assert Decimal(tx["total_amount"]) == Decimal("84.00")

    inv_reserved = (
        await client.get(f"/api/v1/shops/{shop_id}/inventory", headers=auth_headers(owner["access_token"]))
    ).json()[0]
    assert Decimal(inv_reserved["available_qty"]) == Decimal("5.000")

    # 3. Shopkeeper approves & both parties attest
    await client.post(
        f"/api/v1/transactions/{tx['id']}/approve",
        json={"expected_version": 1},
        headers=auth_headers(owner["access_token"]),
    )
    await client.post(
        f"/api/v1/transactions/{tx['id']}/attest",
        json={"basket_version": 1, "party": "CUSTOMER", "device_id": "cust-phone"},
        headers=auth_headers(customer["access_token"]),
    )
    await client.post(
        f"/api/v1/transactions/{tx['id']}/attest",
        json={"basket_version": 1, "party": "SHOPKEEPER", "device_id": "owner-phone"},
        headers=auth_headers(owner["access_token"]),
    )

    # 4. Payment settled via Sandbox UPI signed webhook
    pay = (
        await client.post(
            "/api/v1/payments/initiate",
            json={"transaction_id": tx["id"], "components": [{"method": "UPI", "amount": "84.00"}]},
            headers=auth_headers(customer["access_token"]),
        )
    ).json()
    ref = pay["components"][0]["provider_ref"]
    wh_bytes = json.dumps({"event_id": "e2e-wh-1", "provider_ref": ref, "status": "CAPTURED"}).encode("utf-8")
    sig = hmac.new(get_settings().upi_webhook_secret.encode("utf-8"), wh_bytes, hashlib.sha256).hexdigest()
    wh = await client.post(
        "/api/v1/payments/webhooks/sandbox_upi",
        content=wh_bytes,
        headers={"X-Kshan-Signature": sig, "Content-Type": "application/json"},
    )
    assert wh.json()["payment_status"] == "SETTLED"

    # 5. Atomic commit -> stock deducted once (8 - 3 = 5 on_hand, 0 reserved)
    committed = await client.post(
        f"/api/v1/transactions/{tx['id']}/commit",
        json={"expected_version": 1},
        headers=auth_headers(owner["access_token"], {"Idempotency-Key": "e2e-commit"}),
    )
    assert committed.json()["state"] == "COMMITTED"
    assert (await process_outbox_batch())["succeeded"] >= 2

    # 6. Packing verification with camera evidence + manual confirmation fallback
    pack_ver = await client.post(
        f"/api/v1/transactions/{tx['id']}/verify-packing",
        data={
            "observed_product_ids_csv": prod["id"],
            "manual_confirmed": "true",
            "device_id": "owner-phone",
        },
        files={"file": ("packed_bag.png", _png_bytes(), "image/png")},
        headers=auth_headers(owner["access_token"]),
    )
    assert pack_ver.status_code == 200
    assert pack_ver.json()["processing_status"] == "MANUALLY_CONFIRMED"

    # 7. Delivery created, picked, packed, assigned, tracked, OTP-completed
    deliv = (
        await client.post(
            "/api/v1/deliveries",
            json={
                "transaction_id": tx["id"],
                "delivery_address": "42 Indiranagar",
                "destination_lat": 12.978,
                "destination_lng": 77.640,
            },
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    did = deliv["id"]
    otp = deliv["dev_otp_preview"]
    await client.post(f"/api/v1/deliveries/{did}/picking", headers=auth_headers(owner["access_token"]))
    await client.post(f"/api/v1/deliveries/{did}/pack", headers=auth_headers(owner["access_token"]))
    await client.post(f"/api/v1/deliveries/{did}/assign", json={}, headers=auth_headers(owner["access_token"]))
    await client.post(f"/api/v1/deliveries/{did}/accept", headers=auth_headers(rider["access_token"]))
    await client.post(
        f"/api/v1/deliveries/{did}/location",
        json={"device_id": "rider-phone", "latitude": 12.975, "longitude": 77.615},
        headers=auth_headers(rider["access_token"]),
    )
    track = await client.get(f"/api/v1/deliveries/{did}/track", headers=auth_headers(customer["access_token"]))
    assert track.json()["latest_location"]["latitude"] == 12.975
    done = await client.post(
        f"/api/v1/deliveries/{did}/complete",
        json={"otp_code": otp},
        headers=auth_headers(rider["access_token"]),
    )
    assert done.json()["status"] == "DELIVERED"

    # 8. Ledgers reconciled + Analytics + Predictions
    rec = await client.post(
        "/api/v1/payments/reconcile",
        json={"shop_id": shop_id, "transaction_id": tx["id"]},
        headers=auth_headers(owner["access_token"]),
    )
    assert rec.json()["discrepancies"] == []

    summary = (
        await client.get(f"/api/v1/analytics/shops/{shop_id}/summary", headers=auth_headers(owner["access_token"]))
    ).json()
    assert Decimal(summary["sales"]["daily_revenue"]) == Decimal("84.00")
    assert Decimal(summary["gross_margin"]["amount"]) == Decimal("24.00")
    assert summary["delivery_performance"]["delivered"] == 1

    preds = (
        await client.get(f"/api/v1/analytics/shops/{shop_id}/predictions", headers=auth_headers(owner["access_token"]))
    ).json()
    assert preds["advisory_only"] is True
    assert len(preds["predictions"]) >= 1
    assert "model_version" in preds["predictions"][0]

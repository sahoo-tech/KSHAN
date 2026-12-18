"""Tests for versioned transactions, two-party attestation, split payments, webhooks, refunds, offline sync, WebSockets, and outbox worker."""
from __future__ import annotations

import hashlib
import hmac
import json
from decimal import Decimal

import pytest
from httpx import AsyncClient
from starlette.testclient import TestClient

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.main import app
from app.tests.conftest import auth_headers, register_and_auth
from app.workers.models import OutboxEvent, OutboxStatus
from app.workers.outbox_worker import process_outbox_batch


def _sign_webhook(raw: bytes) -> str:
    secret = get_settings().upi_webhook_secret
    return hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()


@pytest.mark.asyncio
async def test_shared_transaction_attestation_split_payment_commit_and_refund(client: AsyncClient) -> None:
    owner = await register_and_auth(client, phone="+919800000201", full_name="Owner Tx", role="SHOP_OWNER", device_id="shop-phone")
    customer = await register_and_auth(client, phone="+919800000202", full_name="Cust Tx", role="CUSTOMER", device_id="cust-phone")

    shop = (
        await client.post(
            "/api/v1/shops",
            json={"name": "Tx Mart", "category": "GROCERY_KIRANA", "phone": "+919800000201"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    shop_id = shop["id"]

    # Register customer profile with approved store credit
    cust_prof = (
        await client.post(
            f"/api/v1/shops/{shop_id}/customers",
            json={
                "name": "Cust Tx",
                "phone": "+919800000202",
                "credit_limit": "500.00",
                "store_credit_approved": True,
                "geniffy_consent": True,
            },
            headers=auth_headers(owner["access_token"]),
        )
    ).json()

    prod = (
        await client.post(
            f"/api/v1/shops/{shop_id}/products",
            json={"name": "Aashirvaad Atta 5kg", "unit": "packet", "selling_price": "250.00", "initial_stock": "10.000"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()

    # 1. Customer creates transaction (1 packet = 250)
    tx_resp = await client.post(
        "/api/v1/transactions",
        json={
            "shop_id": shop_id,
            "customer_id": cust_prof["id"],
            "device_id": "cust-phone",
            "party_role": "CUSTOMER",
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
        },
        headers=auth_headers(customer["access_token"], {"Idempotency-Key": "create-tx-1"}),
    )
    assert tx_resp.status_code == 201
    tx = tx_resp.json()
    tx_id = tx["id"]
    assert tx["current_version"] == 1

    # Duplicate idempotency call returns exact same transaction
    tx_dup = await client.post(
        "/api/v1/transactions",
        json={
            "shop_id": shop_id,
            "customer_id": cust_prof["id"],
            "device_id": "cust-phone",
            "party_role": "CUSTOMER",
            "items": [{"product_id": prod["id"], "quantity": "1.000"}],
        },
        headers=auth_headers(customer["access_token"], {"Idempotency-Key": "create-tx-1"}),
    )
    assert tx_dup.json()["id"] == tx_id

    # 2. Shopkeeper joins and adds 1 more packet (total = 500, version -> 2)
    await client.post(
        f"/api/v1/transactions/{tx_id}/join",
        json={"device_id": "shop-phone", "party_role": "SHOPKEEPER"},
        headers=auth_headers(owner["access_token"]),
    )
    add_v2 = await client.post(
        f"/api/v1/transactions/{tx_id}/items",
        json={"expected_version": 1, "product_id": prod["id"], "quantity": "1.000", "device_id": "shop-phone"},
        headers=auth_headers(owner["access_token"], {"Idempotency-Key": "add-item-v2"}),
    )
    assert add_v2.status_code == 200
    assert add_v2.json()["current_version"] == 2
    assert Decimal(add_v2.json()["total_amount"]) == Decimal("500.00")

    # 3. Stale version conflict rejected!
    stale_add = await client.post(
        f"/api/v1/transactions/{tx_id}/items",
        json={"expected_version": 1, "product_id": prod["id"], "quantity": "1.000", "device_id": "cust-phone"},
        headers=auth_headers(customer["access_token"]),
    )
    assert stale_add.status_code == 409
    assert stale_add.json()["error"]["code"] == "version_conflict"

    # 4. Shopkeeper approves version 2
    app_resp = await client.post(
        f"/api/v1/transactions/{tx_id}/approve",
        json={"expected_version": 2, "device_id": "shop-phone"},
        headers=auth_headers(owner["access_token"]),
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["state"] == "APPROVED"

    # 5. Customer cannot attest stale version 1
    bad_att = await client.post(
        f"/api/v1/transactions/{tx_id}/attest",
        json={"basket_version": 1, "party": "CUSTOMER", "device_id": "cust-phone"},
        headers=auth_headers(customer["access_token"]),
    )
    assert bad_att.status_code == 409

    # Both parties attest version 2
    att_cust = await client.post(
        f"/api/v1/transactions/{tx_id}/attest",
        json={"basket_version": 2, "party": "CUSTOMER", "device_id": "cust-phone"},
        headers=auth_headers(customer["access_token"]),
    )
    assert att_cust.status_code == 200
    att_shop = await client.post(
        f"/api/v1/transactions/{tx_id}/attest",
        json={"basket_version": 2, "party": "SHOPKEEPER", "device_id": "shop-phone"},
        headers=auth_headers(owner["access_token"]),
    )
    assert att_shop.status_code == 200
    assert att_cust.json()["canonical_digest"] == att_shop.json()["canonical_digest"]

    # 6. Split payment: UPI 300 + Cash 100 + Store Credit 100 = 500
    pay_resp = await client.post(
        "/api/v1/payments/initiate",
        json={
            "transaction_id": tx_id,
            "components": [
                {"method": "UPI", "amount": "300.00"},
                {"method": "CASH", "amount": "100.00"},
                {"method": "STORE_CREDIT", "amount": "100.00"},
            ],
        },
        headers=auth_headers(customer["access_token"], {"Idempotency-Key": "pay-init-1"}),
    )
    assert pay_resp.status_code == 201
    pay_data = pay_resp.json()
    upi_comp = next(c for c in pay_data["components"] if c["method"] == "UPI")
    cash_comp = next(c for c in pay_data["components"] if c["method"] == "CASH")

    # Cannot confirm UPI blindly without provider callback verification!
    fake_upi = await client.post(
        "/api/v1/payments/confirm",
        json={"payment_id": pay_data["id"], "component_id": upi_comp["id"]},
        headers=auth_headers(owner["access_token"]),
    )
    assert fake_upi.status_code == 409

    # Invalid webhook signature rejected!
    wh_payload = json.dumps(
        {"event_id": "evt_upi_1", "provider_ref": upi_comp["provider_ref"], "status": "CAPTURED"}
    ).encode("utf-8")
    bad_wh = await client.post(
        "/api/v1/payments/webhooks/sandbox_upi",
        content=wh_payload,
        headers={"X-Kshan-Signature": "bad-sig", "Content-Type": "application/json"},
    )
    assert bad_wh.status_code == 403

    # Valid signed webhook settles UPI component; duplicate ignored idempotently!
    good_sig = _sign_webhook(wh_payload)
    ok_wh = await client.post(
        "/api/v1/payments/webhooks/sandbox_upi",
        content=wh_payload,
        headers={"X-Kshan-Signature": good_sig, "Content-Type": "application/json"},
    )
    assert ok_wh.status_code == 200
    assert ok_wh.json()["payment_status"] == "PARTIALLY_PAID"

    dup_wh = await client.post(
        "/api/v1/payments/webhooks/sandbox_upi",
        content=wh_payload,
        headers={"X-Kshan-Signature": good_sig, "Content-Type": "application/json"},
    )
    assert dup_wh.json()["status"] == "duplicate_ignored"

    # Commit fails while Cash component (100) is still pending!
    premature_commit = await client.post(
        f"/api/v1/transactions/{tx_id}/commit",
        json={"expected_version": 2, "device_id": "shop-phone"},
        headers=auth_headers(owner["access_token"]),
    )
    assert premature_commit.status_code == 409

    # Shopkeeper confirms Cash component -> Payment becomes SETTLED
    cash_ok = await client.post(
        "/api/v1/payments/confirm",
        json={
            "payment_id": pay_data["id"],
            "component_id": cash_comp["id"],
            "cash_received_by_shopkeeper": True,
        },
        headers=auth_headers(owner["access_token"]),
    )
    assert cash_ok.status_code == 200
    assert cash_ok.json()["status"] == "SETTLED"

    # 7. Atomic commit!
    commit_resp = await client.post(
        f"/api/v1/transactions/{tx_id}/commit",
        json={"expected_version": 2, "device_id": "shop-phone"},
        headers=auth_headers(owner["access_token"], {"Idempotency-Key": "commit-1"}),
    )
    assert commit_resp.status_code == 200
    assert commit_resp.json()["state"] == "COMMITTED"

    # Duplicate commit without idempotency key rejected; stock deducted ONLY ONCE (10 - 2 = 8)!
    second_commit = await client.post(
        f"/api/v1/transactions/{tx_id}/commit",
        json={"expected_version": 2, "device_id": "shop-phone"},
        headers=auth_headers(owner["access_token"]),
    )
    assert second_commit.status_code == 409
    inv = (
        await client.get(f"/api/v1/shops/{shop_id}/inventory", headers=auth_headers(owner["access_token"]))
    ).json()
    assert Decimal(inv[0]["on_hand_qty"]) == Decimal("8.000")
    assert Decimal(inv[0]["reserved_qty"]) == Decimal("0.000")

    # 8. Outbox worker processes receipt event cleanly
    worker_counts = await process_outbox_batch()
    assert worker_counts["succeeded"] >= 1

    # 9. Partial refund of ₹150 succeeds; over-refund of ₹400 fails!
    rf_ok = await client.post(
        "/api/v1/refunds",
        json={"payment_id": pay_data["id"], "payment_component_id": upi_comp["id"], "amount": "150.00", "reason": "Price diff"},
        headers=auth_headers(owner["access_token"], {"Idempotency-Key": "rfnd-1"}),
    )
    assert rf_ok.status_code == 201
    rf_over = await client.post(
        "/api/v1/refunds",
        json={"payment_id": pay_data["id"], "amount": "400.00", "reason": "Too much"},
        headers=auth_headers(owner["access_token"]),
    )
    assert rf_over.status_code == 409


@pytest.mark.asyncio
async def test_offline_sync_websocket_replay_and_outbox_dead_letter(client: AsyncClient) -> None:
    owner = await register_and_auth(client, phone="+919800000211", full_name="WS Owner", role="SHOP_OWNER")
    shop = (
        await client.post(
            "/api/v1/shops",
            json={"name": "WS Shop", "category": "GENERAL", "phone": "+919800000211"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    prod = (
        await client.post(
            f"/api/v1/shops/{shop['id']}/products",
            json={"name": "Dettol Soap", "unit": "piece", "selling_price": "40.00", "initial_stock": "20.000"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    tx = (
        await client.post(
            "/api/v1/transactions",
            json={"shop_id": shop["id"], "device_id": "offline-tab"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()

    # Offline sync with 2 operations + duplicate replay + stale conflict
    sync1 = await client.post(
        f"/api/v1/transactions/{tx['id']}/sync-offline",
        json={
            "device_id": "offline-tab",
            "operations": [
                {
                    "operation_id": "op-1",
                    "sequence_num": 1,
                    "op_type": "ADD_ITEM",
                    "expected_version": 1,
                    "payload": {"product_id": prod["id"], "quantity": "2.000"},
                },
                {
                    "operation_id": "op-2-stale",
                    "sequence_num": 2,
                    "op_type": "ADD_ITEM",
                    "expected_version": 1,
                    "payload": {"product_id": prod["id"], "quantity": "1.000"},
                },
            ],
        },
        headers=auth_headers(owner["access_token"]),
    )
    assert sync1.status_code == 200
    res_map = {r["operation_id"]: r["status"] for r in sync1.json()["results"]}
    assert res_map["op-1"] == "APPLIED"
    assert res_map["op-2-stale"] == "CONFLICT"

    # Re-submitting op-1 marks it DUPLICATE
    sync2 = await client.post(
        f"/api/v1/transactions/{tx['id']}/sync-offline",
        json={
            "device_id": "offline-tab",
            "operations": [
                {
                    "operation_id": "op-1",
                    "sequence_num": 1,
                    "op_type": "ADD_ITEM",
                    "expected_version": 1,
                    "payload": {"product_id": prod["id"], "quantity": "2.000"},
                }
            ],
        },
        headers=auth_headers(owner["access_token"]),
    )
    assert sync2.json()["results"][0]["status"] == "DUPLICATE"

    # WebSocket replay test from last_seq=0
    with TestClient(app) as sync_client:
        with sync_client.websocket_connect(
            f"/api/v1/ws/transactions/{tx['id']}?token={owner['access_token']}&last_seq=0"
        ) as ws:
            msg1 = ws.receive_json()
            assert msg1["replayed"] is True
            assert msg1["seq_num"] == 1
            msg2 = ws.receive_json()
            assert msg2["replayed"] is True
            assert msg2["seq_num"] == 2
            ws.send_text("ping")
            pong = ws.receive_json()
            assert pong["type"] == "pong"

    # Dead-letter outbox test
    factory = get_session_factory()
    async with factory() as session:
        bad_ev = OutboxEvent(
            event_type="test.always_fail",
            aggregate_type="test",
            aggregate_id="1",
            max_attempts=1,
        )
        session.add(bad_ev)
        await session.commit()
        bad_id = bad_ev.id

    worker_res = await process_outbox_batch()
    assert worker_res["dead_lettered"] == 1
    async with factory() as session:
        refreshed = await session.get(OutboxEvent, bad_id)
        assert refreshed is not None and refreshed.status == OutboxStatus.DEAD_LETTER

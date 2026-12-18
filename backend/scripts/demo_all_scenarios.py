"""Reproducible demonstration script for all 5 Buildathon scenarios (including real Geniffy cross-session persistence).

Usage:
    python scripts/demo_all_scenarios.py

Note: For Demo 5 (Geniffy persistent memory) against live Geniffy cloud, set GENIFFY_API_KEY in environment or .env.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import io
import json
import os
import sys
import tempfile
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from httpx import ASGITransport, AsyncClient
from PIL import Image

import app.core.models_registry  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base, get_engine, reset_engine
from app.main import app


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(20, 140, 200)).save(buf, format="PNG")
    return buf.getvalue()


async def run_demos() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "kshan_demo.db"
        os.environ["LOCAL_STORAGE_PATH"] = str(Path(tmpdir) / "storage")
        reset_engine(f"sqlite+aiosqlite:///{db_path}")
        engine = get_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://kshan-demo") as client:
            # Register actors
            owner = (
                await client.post(
                    "/api/v1/auth/register",
                    json={"phone": "+919911000001", "full_name": "Ramesh", "role": "SHOP_OWNER", "device_id": "owner-phone"},
                )
            ).json()
            customer = (
                await client.post(
                    "/api/v1/auth/register",
                    json={"phone": "+919911000002", "full_name": "Asha", "role": "CUSTOMER", "device_id": "cust-phone"},
                )
            ).json()
            rider = (
                await client.post(
                    "/api/v1/auth/register",
                    json={"phone": "+919911000003", "full_name": "Vikram", "role": "DELIVERY_AGENT", "device_id": "rider-phone"},
                )
            ).json()
            oh = {"Authorization": f"Bearer {owner['access_token']}"}
            ch = {"Authorization": f"Bearer {customer['access_token']}"}
            rh = {"Authorization": f"Bearer {rider['access_token']}"}

            shop = (
                await client.post(
                    "/api/v1/shops",
                    json={"name": "Annapurna Kirana", "category": "GROCERY_KIRANA", "phone": "+919911000001", "latitude": 12.9716, "longitude": 77.5946},
                    headers=oh,
                )
            ).json()
            sid = shop["id"]
            await client.post(f"/api/v1/shops/{sid}/members", json={"user_phone": "+919911000003", "role": "DELIVERY_AGENT"}, headers=oh)
            await client.post(f"/api/v1/shops/{sid}/customers", json={"name": "Asha", "phone": "+919911000002", "address": "42 Indiranagar", "geniffy_consent": True}, headers=oh)
            await client.post("/api/v1/delivery-agents", json={"shop_id": sid, "user_phone": "+919911000003", "current_lat": 12.972, "current_lng": 77.595}, headers=oh)

            p1 = (
                await client.post(
                    f"/api/v1/shops/{sid}/products",
                    json={"name": "India Gate Basmati Rice", "unit": "kg", "is_loose": True, "selling_price": "120.00", "aliases": ["chawal"], "initial_stock": "20.000"},
                    headers=oh,
                )
            ).json()
            p2 = (
                await client.post(
                    f"/api/v1/shops/{sid}/products",
                    json={"name": "Daawat Basmati Rice", "unit": "kg", "is_loose": True, "selling_price": "115.00", "initial_stock": "10.000"},
                    headers=oh,
                )
            ).json()

            # DEMO 1: Multi-device retail transaction with two-party attestation & split payment
            tx = (
                await client.post(
                    "/api/v1/transactions",
                    json={"shop_id": sid, "fulfillment_type": "DELIVERY", "delivery_address": "42 Indiranagar", "items": [{"product_id": p1["id"], "quantity": "2.000"}]},
                    headers={**ch, "Idempotency-Key": "demo-tx-1"},
                )
            ).json()
            await client.post(f"/api/v1/transactions/{tx['id']}/approve", json={"expected_version": 1}, headers=oh)
            await client.post(f"/api/v1/transactions/{tx['id']}/attest", json={"basket_version": 1, "party": "CUSTOMER", "device_id": "cust-phone"}, headers=ch)
            await client.post(f"/api/v1/transactions/{tx['id']}/attest", json={"basket_version": 1, "party": "SHOPKEEPER", "device_id": "owner-phone"}, headers=oh)
            pay = (
                await client.post(
                    "/api/v1/payments/initiate",
                    json={"transaction_id": tx["id"], "components": [{"method": "UPI", "amount": "140.00"}, {"method": "CASH", "amount": "100.00"}]},
                    headers=ch,
                )
            ).json()
            upi_c = next(c for c in pay["components"] if c["method"] == "UPI")
            cash_c = next(c for c in pay["components"] if c["method"] == "CASH")
            wh_raw = json.dumps({"event_id": "demo-wh-1", "provider_ref": upi_c["provider_ref"], "status": "CAPTURED"}).encode()
            sig = hmac.new(get_settings().upi_webhook_secret.encode(), wh_raw, hashlib.sha256).hexdigest()
            await client.post("/api/v1/payments/webhooks/sandbox_upi", content=wh_raw, headers={"X-Kshan-Signature": sig, "Content-Type": "application/json"})
            await client.post("/api/v1/payments/confirm", json={"payment_id": pay["id"], "component_id": cash_c["id"], "cash_received_by_shopkeeper": True}, headers=oh)
            committed = (await client.post(f"/api/v1/transactions/{tx['id']}/commit", json={"expected_version": 1}, headers={**oh, "Idempotency-Key": "demo-commit-1"})).json()
            print("[DEMO 1] Transaction committed:", committed["id"], "state=", committed["state"], "total=", committed["total_amount"])

            # DEMO 2: Intelligent product resolution (spoken + ambiguous + image)
            spoken = (await client.post("/api/v1/products/resolve", json={"shop_id": sid, "spoken_text": "do kilo chawal dena"}, headers=oh)).json()
            ambig = (await client.post("/api/v1/products/resolve", json={"shop_id": sid, "query_text": "basmati rice"}, headers=oh)).json()
            img_res = (await client.post("/api/v1/products/recognise-image", data={"shop_id": sid, "hint_text": "Daawat"}, files={"file": ("bag.png", _png_bytes(), "image/png")}, headers=oh)).json()
            print("[DEMO 2] Spoken qty=", spoken["parsed_quantity"], spoken["parsed_unit"], "| Ambiguous requires_confirmation=", ambig["requires_confirmation"], "| Image top=", img_res["candidates"][0]["name"])

            # DEMO 3: Complete logistics (supplier PO -> goods receipt, then delivery -> OTP handover)
            sup = (await client.post("/api/v1/suppliers", json={"shop_id": sid, "name": "Metro Wholesale", "phone": "+919911000099"}, headers=oh)).json()
            po = (await client.post("/api/v1/purchase-orders", json={"shop_id": sid, "supplier_id": sup["id"], "items": [{"product_id": p2["id"], "ordered_qty": "10.000", "unit_cost": "90.00"}]}, headers=oh)).json()
            await client.post(f"/api/v1/purchase-orders/{po['id']}/approve", headers=oh)
            await client.post(f"/api/v1/purchase-orders/{po['id']}/dispatch", headers=oh)
            await client.post("/api/v1/goods-receipts", json={"shop_id": sid, "purchase_order_id": po["id"], "items": [{"product_id": p2["id"], "physically_received_qty": "10.000", "approved_received_qty": "10.000"}]}, headers=oh)
            deliv = (await client.post("/api/v1/deliveries", json={"transaction_id": tx["id"], "delivery_address": "42 Indiranagar", "destination_lat": 12.978, "destination_lng": 77.64}, headers=oh)).json()
            await client.post(f"/api/v1/deliveries/{deliv['id']}/picking", headers=oh)
            await client.post(f"/api/v1/deliveries/{deliv['id']}/pack", headers=oh)
            await client.post(f"/api/v1/deliveries/{deliv['id']}/assign", json={}, headers=oh)
            await client.post(f"/api/v1/deliveries/{deliv['id']}/accept", headers=rh)
            await client.post(f"/api/v1/deliveries/{deliv['id']}/location", json={"device_id": "rider-phone", "latitude": 12.975, "longitude": 77.61}, headers=rh)
            done = (await client.post(f"/api/v1/deliveries/{deliv['id']}/complete", json={"otp_code": deliv["dev_otp_preview"]}, headers=rh)).json()
            print("[DEMO 3] Inbound PO received & Outbound delivery completed:", done["status"])

            # DEMO 4: Failure recovery & offline operation replay
            tx2 = (await client.post("/api/v1/transactions", json={"shop_id": sid, "device_id": "offline-phone"}, headers=oh)).json()
            sync = (
                await client.post(
                    f"/api/v1/transactions/{tx2['id']}/sync-offline",
                    json={
                        "device_id": "offline-phone",
                        "operations": [
                            {"operation_id": "op-rec-1", "sequence_num": 1, "op_type": "ADD_ITEM", "expected_version": 1, "payload": {"product_id": p1["id"], "quantity": "1.000"}},
                            {"operation_id": "op-rec-1", "sequence_num": 1, "op_type": "ADD_ITEM", "expected_version": 1, "payload": {"product_id": p1["id"], "quantity": "1.000"}},
                        ],
                    },
                    headers=oh,
                )
            ).json()
            print("[DEMO 4] Offline recovery statuses:", [r["status"] for r in sync["results"]])

            # DEMO 5: Geniffy independent-session persistence
            if get_settings().geniffy_api_key:
                wf_id = f"demo-wf-{uuid.uuid4().hex[:8]}"
                save_r = (
                    await client.post(
                        "/api/v1/geniffy/memory",
                        json={
                            "shop_id": sid,
                            "scope_type": "WORKFLOW",
                            "scope_id": wf_id,
                            "title": "Demo Workflow Continuity",
                            "text": "Kirana shop prefers morning deliveries from Metro Wholesale before 10 AM.",
                        },
                        headers=oh,
                    )
                ).json()
                print("[DEMO 5 - Session 1] Saved to live Geniffy:", save_r.get("source_id"), save_r.get("geniffy_status"))
                # Independent Session 2 retrieval via new HTTP client
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://kshan-demo") as client2:
                    cont = (
                        await client2.post(
                            "/api/v1/geniffy/workflows/continue",
                            json={"shop_id": sid, "workflow_id": wf_id, "query": "morning deliveries Metro Wholesale"},
                            headers=oh,
                        )
                    ).json()
                    print("[DEMO 5 - Session 2] Continued workflow:", cont.get("continued"), "prior_context_found=", cont.get("prior_context_found"))
            else:
                st = (await client.get("/api/v1/geniffy/status", headers=oh)).json()
                print("[DEMO 5] Geniffy live key not set in Settings; status=", st)

        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run_demos())

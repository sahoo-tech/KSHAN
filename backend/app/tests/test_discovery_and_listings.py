"""Tests for public shop/product discovery, accessible workspaces, and role-scoped list APIs."""
from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.tests.conftest import auth_headers, register_and_auth


@pytest.mark.asyncio
async def test_discovery_lists_and_tenant_isolation(client: AsyncClient) -> None:
    owner = await register_and_auth(client, phone="+919811110001", full_name="Owner One", role="SHOP_OWNER")
    outsider_owner = await register_and_auth(client, phone="+919811110002", full_name="Owner Two", role="SHOP_OWNER")
    customer = await register_and_auth(client, phone="+919811110003", full_name="Customer One", role="CUSTOMER")
    supplier_user = await register_and_auth(client, phone="+919811110004", full_name="Metro Supplier", role="SUPPLIER")
    rider = await register_and_auth(client, phone="+919811110005", full_name="Rider One", role="DELIVERY_AGENT")

    oh = auth_headers(owner["access_token"])
    ch = auth_headers(customer["access_token"])
    sh = auth_headers(supplier_user["access_token"])
    rh = auth_headers(rider["access_token"])

    # Create shop with private GSTIN & credit limit
    shop = (
        await client.post(
            "/api/v1/shops",
            json={
                "name": "Indiranagar Fresh Kirana",
                "category": "GROCERY_KIRANA",
                "phone": "+919811110001",
                "city": "Bengaluru",
                "address": "12th Main",
                "gstin": "29ABCDE1234F1Z5",
            },
            headers=oh,
        )
    ).json()
    sid = shop["id"]

    # Create product with private purchase_cost
    prod = (
        await client.post(
            f"/api/v1/shops/{sid}/products",
            json={
                "name": "Organic Toor Dal",
                "category": "pulses",
                "unit": "kg",
                "is_loose": True,
                "selling_price": "160.00",
                "purchase_cost": "110.00",
                "initial_stock": "15.000",
            },
            headers=oh,
        )
    ).json()

    # 1. Public discovery works without private fields
    disc = await client.get("/api/v1/shops/discover?q=Fresh")
    assert disc.status_code == 200
    assert disc.json()["total"] == 1
    pub_shop = disc.json()["items"][0]
    assert pub_shop["id"] == sid
    assert "gstin" not in pub_shop
    assert "phone" not in pub_shop

    pub_prods = await client.get(f"/api/v1/shops/discover/{sid}/products")
    assert pub_prods.status_code == 200
    assert pub_prods.json()["total"] == 1
    pub_prod = pub_prods.json()["items"][0]
    assert pub_prod["in_stock"] is True
    assert "purchase_cost" not in pub_prod

    # 2. Customer can start a cart directly on discovered shop without shopkeeper pre-enrolling them
    tx_resp = await client.post(
        "/api/v1/transactions",
        json={
            "shop_id": sid,
            "party_role": "CUSTOMER",
            "fulfillment_type": "DELIVERY",
            "delivery_address": "88 HAL 2nd Stage",
            "device_id": "cust-web",
            "items": [{"product_id": prod["id"], "quantity": "2.000"}],
        },
        headers=ch,
    )
    assert tx_resp.status_code == 201, tx_resp.text
    tx = tx_resp.json()

    # Customer cannot view shopkeeper-only endpoints
    assert (await client.get(f"/api/v1/shops/{sid}/transactions", headers=ch)).status_code == 403
    assert (await client.get(f"/api/v1/shops/{sid}/payments", headers=ch)).status_code == 403
    assert (await client.get(f"/api/v1/shops/{sid}/transactions", headers=auth_headers(outsider_owner["access_token"]))).status_code == 403

    # Shopkeeper sees the transaction in list
    shop_txs = await client.get(f"/api/v1/shops/{sid}/transactions", headers=oh)
    assert shop_txs.status_code == 200
    assert shop_txs.json()["total"] == 1

    # Customer sees their order history
    cust_orders = await client.get("/api/v1/customer/orders", headers=ch)
    assert cust_orders.status_code == 200
    assert cust_orders.json()["total"] == 1
    assert cust_orders.json()["items"][0]["shop_name"] == "Indiranagar Fresh Kirana"

    # 3. Link supplier & rider -> verify /accessible, /supplier/purchase-orders, /delivery/assignments
    sup = (
        await client.post(
            "/api/v1/suppliers",
            json={"shop_id": sid, "name": "Metro Supplier", "phone": "+919811110004"},
            headers=oh,
        )
    ).json()
    po = (
        await client.post(
            "/api/v1/purchase-orders",
            json={
                "shop_id": sid,
                "supplier_id": sup["id"],
                "items": [{"product_id": prod["id"], "ordered_qty": "10.000", "unit_cost": "105.00"}],
            },
            headers=oh,
        )
    ).json()

    sup_pos = await client.get("/api/v1/supplier/purchase-orders", headers=sh)
    assert sup_pos.status_code == 200
    assert sup_pos.json()["total"] == 1
    assert sup_pos.json()["items"][0]["id"] == po["id"]

    # Register rider & verify accessible shops
    await client.post(
        f"/api/v1/shops/{sid}/members",
        json={"user_phone": "+919811110005", "role": "DELIVERY_AGENT"},
        headers=oh,
    )
    await client.post(
        "/api/v1/delivery-agents",
        json={"shop_id": sid, "user_phone": "+919811110005"},
        headers=oh,
    )

    owner_acc = await client.get("/api/v1/shops/accessible", headers=oh)
    assert owner_acc.status_code == 200
    assert owner_acc.json()["items"][0]["role"] == "SHOP_OWNER"

    sup_acc = await client.get("/api/v1/shops/accessible", headers=sh)
    assert sup_acc.status_code == 200
    assert sup_acc.json()["items"][0]["role"] == "SUPPLIER"

    rider_acc = await client.get("/api/v1/shops/accessible", headers=rh)
    assert rider_acc.status_code == 200
    assert rider_acc.json()["items"][0]["role"] == "DELIVERY_AGENT"

    rider_tasks = await client.get("/api/v1/delivery/assignments", headers=rh)
    assert rider_tasks.status_code == 200
    assert rider_tasks.json()["total"] == 0

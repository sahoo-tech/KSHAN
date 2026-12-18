"""Authentication, OTP, refresh-rotation, revocation, and multi-tenant isolation tests."""
from __future__ import annotations

from datetime import timedelta

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.tests.conftest import auth_headers, register_and_auth


@pytest.mark.asyncio
async def test_otp_flow_and_token_lifecycle(client: AsyncClient) -> None:
    # 1. Send OTP in dev mode
    otp_resp = await client.post("/api/v1/auth/send-otp", json={"phone": "+919800000001", "purpose": "login"})
    assert otp_resp.status_code == 200
    data = otp_resp.json()
    assert data["dev_mode"] is True
    otp_code = data["dev_otp_preview"]

    # 2. Wrong OTP fails
    bad_verify = await client.post(
        "/api/v1/auth/verify-otp",
        json={"phone": "+919800000001", "otp_code": "000000", "purpose": "login"},
    )
    assert bad_verify.status_code == 401

    # 3. Valid OTP logs in & issues access + refresh tokens
    ok_verify = await client.post(
        "/api/v1/auth/verify-otp",
        json={"phone": "+919800000001", "otp_code": otp_code, "purpose": "login", "device_id": "android-a"},
    )
    assert ok_verify.status_code == 200
    tokens = ok_verify.json()
    access_1 = tokens["access_token"]
    refresh_1 = tokens["refresh_token"]
    user_id = tokens["user"]["id"]
    session_id = tokens["session_id"]

    # 4. Expired access token rejected
    expired_tok, _, _ = create_access_token(
        user_id=user_id,
        session_id=session_id,
        global_role="CUSTOMER",
        expires_delta=timedelta(seconds=-10),
    )
    exp_resp = await client.get("/api/v1/auth/me", headers=auth_headers(expired_tok))
    assert exp_resp.status_code == 401
    assert exp_resp.json()["error"]["code"] == "token_expired"

    # 5. Refresh rotation issues new pair
    rot_resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rot_resp.status_code == 200
    refresh_2 = rot_resp.json()["refresh_token"]
    access_2 = rot_resp.json()["access_token"]
    assert refresh_2 != refresh_1

    # 6. Refresh token reuse detection revokes entire family!
    reuse_resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reuse_resp.status_code == 401
    assert reuse_resp.json()["error"]["code"] == "token_reuse_detected"

    # Subsequent use of rotated token or access token on revoked session must fail
    after_revoke = await client.get("/api/v1/auth/me", headers=auth_headers(access_2))
    assert after_revoke.status_code == 401

    # 7. Re-login and test explicit logout
    login2 = await client.post(
        "/api/v1/auth/send-otp", json={"phone": "+919800000001", "purpose": "login"}
    )
    v2 = await client.post(
        "/api/v1/auth/verify-otp",
        json={"phone": "+919800000001", "otp_code": login2.json()["dev_otp_preview"], "purpose": "login"},
    )
    access_3 = v2.json()["access_token"]
    out = await client.post("/api/v1/auth/logout", json={"all_sessions": False}, headers=auth_headers(access_3))
    assert out.status_code == 200
    me_after_logout = await client.get("/api/v1/auth/me", headers=auth_headers(access_3))
    assert me_after_logout.status_code == 401


@pytest.mark.asyncio
async def test_cross_tenant_isolation_and_roles(client: AsyncClient) -> None:
    owner_a = await register_and_auth(client, phone="+919800000011", full_name="Owner A", role="SHOP_OWNER")
    owner_b = await register_and_auth(client, phone="+919800000012", full_name="Owner B", role="SHOP_OWNER")
    staff_a = await register_and_auth(client, phone="+919800000013", full_name="Staff A", role="SHOP_STAFF")

    # Owner A creates Shop A
    shop_a_resp = await client.post(
        "/api/v1/shops",
        json={"name": "Kirana A", "category": "GROCERY_KIRANA", "phone": "+919800000011"},
        headers=auth_headers(owner_a["access_token"]),
    )
    assert shop_a_resp.status_code == 201
    shop_a_id = shop_a_resp.json()["id"]

    # Owner A creates a product in Shop A
    prod_resp = await client.post(
        f"/api/v1/shops/{shop_a_id}/products",
        json={"name": "Toor Dal", "unit": "kg", "selling_price": "145.00", "initial_stock": "20.000"},
        headers=auth_headers(owner_a["access_token"]),
    )
    assert prod_resp.status_code == 201

    # Owner B CANNOT access Shop A details, products, or inventory
    assert (
        await client.get(f"/api/v1/shops/{shop_a_id}", headers=auth_headers(owner_b["access_token"]))
    ).status_code == 403
    assert (
        await client.get(f"/api/v1/shops/{shop_a_id}/products", headers=auth_headers(owner_b["access_token"]))
    ).status_code == 403
    assert (
        await client.get(f"/api/v1/shops/{shop_a_id}/inventory", headers=auth_headers(owner_b["access_token"]))
    ).status_code == 403

    # Owner A adds Staff A; Staff A can view inventory but CANNOT patch shop owner settings
    mem_resp = await client.post(
        f"/api/v1/shops/{shop_a_id}/members",
        json={"user_phone": "+919800000013", "role": "SHOP_STAFF"},
        headers=auth_headers(owner_a["access_token"]),
    )
    assert mem_resp.status_code == 201
    assert (
        await client.get(f"/api/v1/shops/{shop_a_id}/inventory", headers=auth_headers(staff_a["access_token"]))
    ).status_code == 200
    assert (
        await client.patch(
            f"/api/v1/shops/{shop_a_id}",
            json={"name": "Hijacked Name"},
            headers=auth_headers(staff_a["access_token"]),
        )
    ).status_code == 403

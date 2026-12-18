"""Health endpoints, security headers, logging redaction, pharmacy compliance, and state machine guard tests."""
from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.core.exceptions import ConflictError
from app.core.logging import _redact_value
from app.modules.transactions.state_machine import TransactionState, ensure_valid_transition
from app.tests.conftest import auth_headers, register_and_auth


def test_logging_redaction_and_state_machine_guards() -> None:
    sanitized = _redact_value("payload", {"otp_code": "123456", "auth": "Bearer secret.jwt.token", "ok": "safe"})
    assert sanitized["otp_code"] == "[REDACTED]"
    assert sanitized["auth"] == "Bearer [REDACTED]"
    assert sanitized["ok"] == "safe"

    with pytest.raises(ConflictError):
        ensure_valid_transition(TransactionState.CREATED, TransactionState.COMMITTED)
    with pytest.raises(ConflictError):
        ensure_valid_transition(TransactionState.CANCELLED, TransactionState.ACTIVE)


@pytest.mark.asyncio
async def test_health_security_headers_and_pharmacy_rule(client: AsyncClient) -> None:
    h = await client.get("/health")
    assert h.status_code == 200
    assert h.headers.get("X-Content-Type-Options") == "nosniff"
    assert h.headers.get("X-Frame-Options") == "DENY"
    assert h.headers.get("X-Request-ID")

    hr = await client.get("/health/ready")
    assert hr.status_code == 200
    assert hr.json()["database"] == "connected"

    hi = await client.get("/health/integrations")
    assert hi.status_code == 200
    body_text = hi.text.lower()
    assert "gnf_live" not in body_text
    assert "jwt_secret" not in body_text

    owner = await register_and_auth(client, phone="+919800000601", full_name="Pharm Owner", role="SHOP_OWNER")
    bad_pharm = await client.post(
        "/api/v1/shops",
        json={"name": "MedPlus Local", "category": "PHARMACY", "phone": "+919800000601"},
        headers=auth_headers(owner["access_token"]),
    )
    assert bad_pharm.status_code == 422

    ok_pharm = await client.post(
        "/api/v1/shops",
        json={
            "name": "MedPlus Local",
            "category": "PHARMACY",
            "phone": "+919800000601",
            "pharmacy_license_no": "KA-BLR-2026-991",
        },
        headers=auth_headers(owner["access_token"]),
    )
    assert ok_pharm.status_code == 201

"""Audit logging service with automatic sensitive-field redaction."""
from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog

_REDACTED_KEYS = {"otp", "password", "token", "secret", "api_key", "authorization", "pin"}


def _sanitize(data: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in data.items():
        if k.lower() in _REDACTED_KEYS:
            out[k] = "[REDACTED]"
        elif isinstance(v, dict):
            out[k] = _sanitize(v)
        else:
            out[k] = v
    return out


async def record_audit(
    db: AsyncSession,
    *,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    actor_id: Optional[uuid.UUID] = None,
    shop_id: Optional[uuid.UUID] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    request_id: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        actor_id=actor_id,
        shop_id=shop_id,
        details=_sanitize(details or {}),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.add(entry)
    await db.flush()
    return entry

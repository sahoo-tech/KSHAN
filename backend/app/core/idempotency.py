"""Database-backed idempotency key store and helper."""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from sqlalchemy import JSON, DateTime, Integer, String, UniqueConstraint, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, new_uuid, utcnow
from app.core.exceptions import ConflictError
from app.core.security import canonical_json


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (
        UniqueConstraint("scope", "idempotency_key", name="uq_idempotency_scope_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    scope: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    response_body: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


def compute_request_hash(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


async def get_idempotent_response(
    db: AsyncSession,
    *,
    scope: str,
    idempotency_key: Optional[str],
    payload: Any,
) -> Optional[Dict[str, Any]]:
    if not idempotency_key:
        return None
    req_hash = compute_request_hash(payload)
    stmt = select(IdempotencyRecord).where(
        IdempotencyRecord.scope == scope,
        IdempotencyRecord.idempotency_key == idempotency_key,
    )
    record = (await db.execute(stmt)).scalar_one_or_none()
    if record is None:
        return None
    if record.request_hash != req_hash:
        raise ConflictError(
            "Idempotency key was already used with a different request payload.",
            code="idempotency_payload_mismatch",
        )
    return record.response_body


async def save_idempotent_response(
    db: AsyncSession,
    *,
    scope: str,
    idempotency_key: Optional[str],
    payload: Any,
    response_body: Dict[str, Any],
    status_code: int = 200,
    ttl_hours: int = 24,
) -> None:
    if not idempotency_key:
        return
    record = IdempotencyRecord(
        scope=scope,
        idempotency_key=idempotency_key,
        request_hash=compute_request_hash(payload),
        status_code=status_code,
        response_body=response_body,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=ttl_hours),
    )
    db.add(record)
    await db.flush()

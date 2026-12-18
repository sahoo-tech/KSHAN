"""PostgreSQL reference table linking KSHAN tenants/workflows to Geniffy sources."""
from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from sqlalchemy import JSON, Boolean, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, new_uuid


class GeniffyMemoryRef(Base, TimestampMixin):
    """Stores pointer metadata only; Geniffy holds the semantic persistent memory."""

    __tablename__ = "geniffy_memory_refs"
    __table_args__ = (
        Index("ix_geniffy_refs_shop_scope", "shop_id", "scope_type", "scope_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    shop_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    scope_type: Mapped[str] = mapped_column(String(40), nullable=False)  # SHOP, CUSTOMER, SUPPLIER, WORKFLOW
    scope_id: Mapped[str] = mapped_column(String(120), nullable=False)
    space_name: Mapped[str] = mapped_column(String(128), nullable=False)
    external_id: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    source_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    geniffy_status: Mapped[str] = mapped_column(String(40), nullable=False, default="saved")
    consent_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    labels_json: Mapped[Dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)

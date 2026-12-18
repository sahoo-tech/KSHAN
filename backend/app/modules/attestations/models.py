"""Physical-to-digital camera evidence and packing verification models."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, new_uuid, utcnow


class CameraEvidence(Base):
    __tablename__ = "camera_evidences"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    shop_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_type: Mapped[str] = mapped_column(String(40), nullable=False)  # PRODUCT_ID, PACKING, DELIVERY
    image_storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    product_candidate_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    model_version: Mapped[str] = mapped_column(String(80), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    device_id: Mapped[str] = mapped_column(String(128), nullable=False, default="smartphone")
    processing_status: Mapped[str] = mapped_column(String(40), nullable=False, default="PROCESSED")
    verification_result: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    requires_manual_confirmation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    manual_confirmed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

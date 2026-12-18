"""Reverse logistics, return request, and condition inspection models."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, new_uuid


class ReturnType(str, enum.Enum):
    FULL_RETURN = "FULL_RETURN"
    PARTIAL_RETURN = "PARTIAL_RETURN"
    EXCHANGE = "EXCHANGE"
    SUPPLIER_RETURN = "SUPPLIER_RETURN"


class ReturnStatus(str, enum.Enum):
    REQUESTED = "REQUESTED"
    APPROVED = "APPROVED"
    PICKUP_SCHEDULED = "PICKUP_SCHEDULED"
    PICKED_UP = "PICKED_UP"
    INSPECTED = "INSPECTED"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"


class ItemCondition(str, enum.Enum):
    RESELLABLE = "RESELLABLE"
    DAMAGED = "DAMAGED"
    EXPIRED = "EXPIRED"
    DEFECTIVE = "DEFECTIVE"


class ReturnRequest(Base, TimestampMixin):
    __tablename__ = "return_requests"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    shop_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    original_transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transactions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    requested_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    return_type: Mapped[ReturnType] = mapped_column(Enum(ReturnType, native_enum=False), nullable=False)
    status: Mapped[ReturnStatus] = mapped_column(
        Enum(ReturnStatus, native_enum=False), default=ReturnStatus.REQUESTED, nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    refund_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    store_credit_issued: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    refund_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("refunds.id", ondelete="SET NULL"), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    items: Mapped[List["ReturnItem"]] = relationship(
        back_populates="return_request", cascade="all, delete-orphan", lazy="selectin"
    )


class ReturnItem(Base):
    __tablename__ = "return_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="return_item_qty_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    return_request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("return_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transaction_items.id", ondelete="RESTRICT"), nullable=False
    )
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    condition: Mapped[Optional[ItemCondition]] = mapped_column(
        Enum(ItemCondition, native_enum=False), nullable=True
    )
    restock_approved: Mapped[bool] = mapped_column(default=False, nullable=False)
    inspection_notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    return_request: Mapped["ReturnRequest"] = relationship(back_populates="items")

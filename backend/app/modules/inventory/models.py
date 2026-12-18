"""Event-based inventory balance and immutable stock movement ledger models."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, new_uuid, utcnow


class MovementType(str, enum.Enum):
    INTAKE = "INTAKE"
    SUPPLIER_RECEIPT = "SUPPLIER_RECEIPT"
    SALE_DEDUCTION = "SALE_DEDUCTION"
    RESERVATION = "RESERVATION"
    RELEASE = "RELEASE"
    TRANSFER = "TRANSFER"
    DAMAGED = "DAMAGED"
    EXPIRED = "EXPIRED"
    WASTAGE = "WASTAGE"
    RETURN_RESTOCK = "RETURN_RESTOCK"
    ADJUSTMENT = "ADJUSTMENT"
    STOCK_COUNT = "STOCK_COUNT"
    REVERSAL = "REVERSAL"


class InventoryBalance(Base, TimestampMixin):
    __tablename__ = "inventory_balances"
    __table_args__ = (
        UniqueConstraint("shop_id", "product_id", name="uq_inventory_shop_product"),
        CheckConstraint("reserved_qty >= 0", name="reserved_qty_non_negative"),
        CheckConstraint("damaged_qty >= 0", name="damaged_qty_non_negative"),
        CheckConstraint("incoming_qty >= 0", name="incoming_qty_non_negative"),
        Index("ix_inventory_shop_product", "shop_id", "product_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    shop_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    on_hand_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False, default=Decimal("0.000"))
    reserved_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False, default=Decimal("0.000"))
    damaged_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False, default=Decimal("0.000"))
    incoming_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False, default=Decimal("0.000"))
    reorder_threshold: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False, default=Decimal("5.000"))
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    unverified_movements_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    @property
    def available_qty(self) -> Decimal:
        """Invariant: AVAILABLE STOCK = VERIFIED ON-HAND STOCK - ACTIVE RESERVATIONS."""
        return (Decimal(self.on_hand_qty) - Decimal(self.reserved_qty)).quantize(Decimal("0.001"))


class StockMovement(Base):
    __tablename__ = "stock_movements"
    __table_args__ = (
        Index("ix_stock_movements_shop_prod_created", "shop_id", "product_id", "created_at"),
        Index("ix_stock_movements_ref", "reference_type", "reference_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    shop_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    base_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    movement_type: Mapped[MovementType] = mapped_column(Enum(MovementType, native_enum=False), nullable=False)
    source_event: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reference_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    reference_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    reversal_of_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("stock_movements.id", ondelete="SET NULL"), nullable=True
    )
    confidence_flag: Mapped[str] = mapped_column(String(32), nullable=False, default="VERIFIED")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

"""Shop, shop membership (multi-tenant roles), and customer profile models."""
from __future__ import annotations

import enum
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, new_uuid
from app.modules.auth.models import UserRole


class ShopCategory(str, enum.Enum):
    GROCERY_KIRANA = "GROCERY_KIRANA"
    CLOTHING = "CLOTHING"
    ELECTRONICS = "ELECTRONICS"
    HARDWARE = "HARDWARE"
    STATIONERY = "STATIONERY"
    PHARMACY = "PHARMACY"
    GENERAL = "GENERAL"


class Shop(Base, TimestampMixin):
    __tablename__ = "shops"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[ShopCategory] = mapped_column(
        Enum(ShopCategory, native_enum=False), default=ShopCategory.GROCERY_KIRANA, nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(24), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False, default="")
    city: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    latitude: Mapped[Optional[float]] = mapped_column(nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(nullable=True)
    gstin: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    allow_negative_stock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    default_credit_limit: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("2000.00"))
    pharmacy_license_no: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    settings_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class ShopMembership(Base, TimestampMixin):
    __tablename__ = "shop_memberships"
    __table_args__ = (
        UniqueConstraint("shop_id", "user_id", name="uq_shop_membership_shop_user"),
        Index("ix_shop_membership_user_role", "user_id", "role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    shop_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, native_enum=False), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    permissions_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class CustomerProfile(Base, TimestampMixin):
    __tablename__ = "customer_profiles"
    __table_args__ = (
        UniqueConstraint("shop_id", "phone", name="uq_customer_shop_phone"),
        CheckConstraint("credit_limit >= 0", name="credit_limit_non_negative"),
        CheckConstraint("credit_balance >= 0", name="credit_balance_non_negative"),
        Index("ix_customer_shop_user", "shop_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    shop_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(24), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False, default="")
    credit_limit: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    credit_balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    store_credit_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    geniffy_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

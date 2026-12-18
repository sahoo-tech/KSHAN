"""Flexible product catalog and alias models supporting barcodes, loose goods, and custom units."""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, new_uuid


class Product(Base, TimestampMixin):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("selling_price >= 0", name="selling_price_non_negative"),
        CheckConstraint("purchase_cost >= 0", name="purchase_cost_non_negative"),
        CheckConstraint("tax_rate >= 0", name="tax_rate_non_negative"),
        CheckConstraint("unit_conversion_factor > 0", name="conversion_factor_positive"),
        Index("ix_products_shop_name", "shop_id", "name"),
        Index("ix_products_shop_barcode", "shop_id", "barcode"),
        Index("ix_products_shop_qr", "shop_id", "qr_code"),
        Index("ix_products_shop_category", "shop_id", "category"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    shop_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    brand: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    category: Mapped[str] = mapped_column(String(120), nullable=False, default="general")
    sku: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    barcode: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    qr_code: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    variant_info: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="piece")
    base_unit: Mapped[str] = mapped_column(String(32), nullable=False, default="piece")
    unit_conversion_factor: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), nullable=False, default=Decimal("1.0000")
    )
    is_loose: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    purchase_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    tax_classification: Mapped[str] = mapped_column(String(64), nullable=False, default="GST_EXEMPT")
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    image_urls: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    aliases: Mapped[List["ProductAlias"]] = relationship(
        back_populates="product", cascade="all, delete-orphan", lazy="selectin"
    )


class ProductAlias(Base, TimestampMixin):
    __tablename__ = "product_aliases"
    __table_args__ = (
        UniqueConstraint("shop_id", "product_id", "alias_text", name="uq_product_alias_text"),
        Index("ix_product_aliases_shop_text", "shop_id", "alias_text"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    shop_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alias_text: Mapped[str] = mapped_column(String(240), nullable=False)
    language: Mapped[str] = mapped_column(String(24), nullable=False, default="en")
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="manual")

    product: Mapped["Product"] = relationship(back_populates="aliases")

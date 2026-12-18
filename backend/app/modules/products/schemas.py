"""Pydantic schemas for products and shop-specific aliases."""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=240)
    description: str = Field(default="", max_length=2000)
    brand: Optional[str] = Field(default=None, max_length=120)
    category: str = Field(default="general", max_length=120)
    sku: Optional[str] = Field(default=None, max_length=80)
    barcode: Optional[str] = Field(default=None, max_length=80)
    qr_code: Optional[str] = Field(default=None, max_length=160)
    variant_info: Dict[str, Any] = Field(default_factory=dict)
    unit: str = Field(default="piece", max_length=32)
    base_unit: Optional[str] = Field(default=None, max_length=32)
    unit_conversion_factor: Decimal = Field(default=Decimal("1.0000"), gt=0)
    is_loose: bool = False
    selling_price: Decimal = Field(..., ge=0)
    purchase_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    tax_rate: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
    tax_classification: str = Field(default="GST_EXEMPT", max_length=64)
    expiry_date: Optional[date] = None
    image_urls: List[str] = Field(default_factory=list)
    aliases: List[str] = Field(default_factory=list)
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    initial_stock: Decimal = Field(default=Decimal("0.000"), ge=0)
    reorder_threshold: Decimal = Field(default=Decimal("5.000"), ge=0)


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=240)
    description: Optional[str] = Field(default=None, max_length=2000)
    brand: Optional[str] = Field(default=None, max_length=120)
    category: Optional[str] = Field(default=None, max_length=120)
    sku: Optional[str] = Field(default=None, max_length=80)
    barcode: Optional[str] = Field(default=None, max_length=80)
    qr_code: Optional[str] = Field(default=None, max_length=160)
    variant_info: Optional[Dict[str, Any]] = None
    unit: Optional[str] = Field(default=None, max_length=32)
    is_loose: Optional[bool] = None
    selling_price: Optional[Decimal] = Field(default=None, ge=0)
    purchase_cost: Optional[Decimal] = Field(default=None, ge=0)
    tax_rate: Optional[Decimal] = Field(default=None, ge=0, le=100)
    tax_classification: Optional[str] = Field(default=None, max_length=64)
    expiry_date: Optional[date] = None
    is_active: Optional[bool] = None
    image_urls: Optional[List[str]] = None
    metadata_json: Optional[Dict[str, Any]] = None


class ProductAliasCreate(BaseModel):
    alias_text: str = Field(..., min_length=1, max_length=240)
    language: str = Field(default="en", max_length=24)
    source: str = Field(default="manual", max_length=40)


class ProductAliasRead(BaseModel):
    id: uuid.UUID
    alias_text: str
    language: str
    source: str

    model_config = {"from_attributes": True}


class ProductRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    name: str
    description: str
    brand: Optional[str]
    category: str
    sku: Optional[str]
    barcode: Optional[str]
    qr_code: Optional[str]
    variant_info: Dict[str, Any]
    unit: str
    base_unit: str
    unit_conversion_factor: Decimal
    is_loose: bool
    selling_price: Decimal
    purchase_cost: Decimal
    tax_rate: Decimal
    tax_classification: str
    expiry_date: Optional[date]
    is_active: bool
    image_urls: List[str]
    metadata_json: Dict[str, Any]
    aliases: List[ProductAliasRead] = []

    model_config = {"from_attributes": True}


class ProductListResponse(BaseModel):
    items: List[ProductRead]
    total: int
    limit: int
    offset: int


class PublicProductRead(BaseModel):
    """Sanitized storefront product representation (omits purchase cost and internal metadata)."""

    id: uuid.UUID
    shop_id: uuid.UUID
    name: str
    description: str
    brand: Optional[str]
    category: str
    unit: str
    base_unit: str
    is_loose: bool
    selling_price: Decimal
    tax_rate: Decimal
    image_urls: List[str]
    aliases: List[ProductAliasRead] = []
    in_stock: bool = True

    model_config = {"from_attributes": True}


class PublicProductListResponse(BaseModel):
    items: List[PublicProductRead]
    total: int
    limit: int
    offset: int

"""Pydantic schemas for shops, memberships, and shop-scoped customer profiles."""
from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.modules.auth.models import UserRole
from app.modules.shops.models import ShopCategory


class ShopCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    category: ShopCategory = ShopCategory.GROCERY_KIRANA
    phone: str = Field(..., min_length=8, max_length=24)
    address: str = Field(default="", max_length=1000)
    city: str = Field(default="", max_length=100)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    gstin: Optional[str] = Field(default=None, max_length=32)
    currency: str = Field(default="INR", max_length=8)
    allow_negative_stock: bool = False
    default_credit_limit: Decimal = Field(default=Decimal("2000.00"), ge=0)
    pharmacy_license_no: Optional[str] = Field(default=None, max_length=80)
    settings_json: Dict[str, Any] = Field(default_factory=dict)


class ShopUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    category: Optional[ShopCategory] = None
    phone: Optional[str] = Field(default=None, min_length=8, max_length=24)
    address: Optional[str] = Field(default=None, max_length=1000)
    city: Optional[str] = Field(default=None, max_length=100)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    gstin: Optional[str] = Field(default=None, max_length=32)
    allow_negative_stock: Optional[bool] = None
    default_credit_limit: Optional[Decimal] = Field(default=None, ge=0)
    pharmacy_license_no: Optional[str] = Field(default=None, max_length=80)
    is_active: Optional[bool] = None
    settings_json: Optional[Dict[str, Any]] = None


class ShopRead(BaseModel):
    id: uuid.UUID
    name: str
    category: ShopCategory
    owner_id: uuid.UUID
    phone: str
    address: str
    city: str
    latitude: Optional[float]
    longitude: Optional[float]
    gstin: Optional[str]
    currency: str
    allow_negative_stock: bool
    default_credit_limit: Decimal
    pharmacy_license_no: Optional[str]
    is_active: bool
    settings_json: Dict[str, Any]

    model_config = {"from_attributes": True}


class ShopMemberAdd(BaseModel):
    user_phone: str = Field(..., min_length=8, max_length=24)
    role: UserRole
    permissions_json: Dict[str, Any] = Field(default_factory=dict)


class ShopMemberRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    user_id: uuid.UUID
    role: UserRole
    is_active: bool
    permissions_json: Dict[str, Any]

    model_config = {"from_attributes": True}


class CustomerProfileCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    phone: str = Field(..., min_length=8, max_length=24)
    address: str = Field(default="", max_length=1000)
    credit_limit: Decimal = Field(default=Decimal("0.00"), ge=0)
    store_credit_approved: bool = False
    geniffy_consent: bool = False
    notes: Optional[str] = None


class CustomerProfileRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    user_id: Optional[uuid.UUID]
    name: str
    phone: str
    address: str
    credit_limit: Decimal
    credit_balance: Decimal
    store_credit_approved: bool
    geniffy_consent: bool
    notes: Optional[str]

    model_config = {"from_attributes": True}


class PublicShopRead(BaseModel):
    """Sanitized storefront fields safe for public and customer discovery (no private GSTIN, phone, or settings)."""

    id: uuid.UUID
    name: str
    category: ShopCategory
    address: str
    city: str
    latitude: Optional[float]
    longitude: Optional[float]
    currency: str
    is_active: bool

    model_config = {"from_attributes": True}


class PublicShopListResponse(BaseModel):
    items: List[PublicShopRead]
    total: int
    limit: int
    offset: int


class AccessibleShopItem(BaseModel):
    shop_id: uuid.UUID
    name: str
    category: ShopCategory
    city: str
    address: str
    currency: str
    is_active: bool
    role: UserRole


class AccessibleShopsResponse(BaseModel):
    items: List[AccessibleShopItem]
    total: int

"""Pydantic schemas for multi-input product resolution and image recognition."""
from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ProductResolveRequest(BaseModel):
    shop_id: uuid.UUID
    barcode: Optional[str] = None
    qr_code: Optional[str] = None
    sku: Optional[str] = None
    query_text: Optional[str] = None
    spoken_text: Optional[str] = None
    invoice_description: Optional[str] = None
    brand: Optional[str] = None
    category: Optional[str] = None
    variant_hint: Optional[str] = None
    unit_hint: Optional[str] = None
    limit: int = Field(default=5, ge=1, le=20)


class ProductCandidate(BaseModel):
    product_id: uuid.UUID
    name: str
    brand: Optional[str]
    category: str
    unit: str
    selling_price: Decimal
    confidence: float
    evidence: List[str]
    matched_alias: Optional[str] = None


class ProductResolveResponse(BaseModel):
    shop_id: uuid.UUID
    normalized_query: str
    parsed_quantity: Optional[float] = None
    parsed_unit: Optional[str] = None
    resolution_status: str  # MATCHED, AMBIGUOUS, CONFIRMATION_REQUIRED, NO_MATCH
    requires_confirmation: bool
    auto_selected_product_id: Optional[uuid.UUID] = None
    confidence_threshold: float
    model_version: str
    candidates: List[ProductCandidate]
    metadata: Dict[str, Any] = Field(default_factory=dict)

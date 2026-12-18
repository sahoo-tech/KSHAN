"""Pydantic schemas for inventory balances, stock movements, discrepancies, and confidence."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from app.modules.inventory.models import MovementType


class InventoryBalanceRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    product_id: uuid.UUID
    on_hand_qty: Decimal
    reserved_qty: Decimal
    available_qty: Decimal
    damaged_qty: Decimal
    incoming_qty: Decimal
    reorder_threshold: Decimal
    last_verified_at: Optional[datetime]
    unverified_movements_count: int

    model_config = {"from_attributes": True}


class StockReceiveRequest(BaseModel):
    shop_id: uuid.UUID
    product_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    unit: Optional[str] = None
    source_event: str = Field(default="manual_intake", max_length=80)
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    notes: Optional[str] = None
    physically_verified: bool = True


class StockAdjustRequest(BaseModel):
    shop_id: uuid.UUID
    product_id: uuid.UUID
    quantity_delta: Decimal
    unit: Optional[str] = None
    movement_type: MovementType = MovementType.ADJUSTMENT
    reason: str = Field(..., min_length=2, max_length=500)

    @field_validator("quantity_delta")
    @classmethod
    def non_zero_delta(cls, v: Decimal) -> Decimal:
        if v == 0:
            raise ValueError("quantity_delta must be non-zero.")
        return v


class StockReserveRequest(BaseModel):
    shop_id: uuid.UUID
    product_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    unit: Optional[str] = None
    reference_type: str = Field(default="transaction", max_length=64)
    reference_id: str = Field(..., min_length=1, max_length=120)


class StockCountRequest(BaseModel):
    shop_id: uuid.UUID
    product_id: uuid.UUID
    counted_quantity: Decimal = Field(..., ge=0)
    unit: Optional[str] = None
    notes: Optional[str] = None
    camera_uncertainty: bool = False


class StockMovementRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    product_id: uuid.UUID
    quantity: Decimal
    unit: str
    base_quantity: Decimal
    movement_type: MovementType
    source_event: str
    actor_id: Optional[uuid.UUID]
    reference_type: Optional[str]
    reference_id: Optional[str]
    reversal_of_id: Optional[uuid.UUID]
    confidence_flag: str
    notes: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class StockConfidenceRead(BaseModel):
    product_id: uuid.UUID
    shop_id: uuid.UUID
    on_hand_qty: Decimal
    available_qty: Decimal
    confidence_score: float
    confidence_category: str
    evidence: List[str]
    uncertainty_reasons: List[str]
    recommended_action: str

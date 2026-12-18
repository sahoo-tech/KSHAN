"""Pydantic schemas for returns and reverse logistics."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field

from app.modules.returns.models import ItemCondition, ReturnStatus, ReturnType


class ReturnItemInput(BaseModel):
    original_item_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)


class ReturnCreateRequest(BaseModel):
    original_transaction_id: uuid.UUID
    return_type: ReturnType = ReturnType.PARTIAL_RETURN
    reason: str = Field(..., min_length=3, max_length=1000)
    items: List[ReturnItemInput] = Field(..., min_length=1)


class ReturnInspectItemInput(BaseModel):
    return_item_id: uuid.UUID
    condition: ItemCondition
    inspection_notes: Optional[str] = None


class ReturnInspectRequest(BaseModel):
    items: List[ReturnInspectItemInput] = Field(..., min_length=1)


class ReturnCompleteRequest(BaseModel):
    settlement_mode: str = Field(default="REFUND", pattern="^(REFUND|STORE_CREDIT|EXCHANGE)$")


class ReturnItemRead(BaseModel):
    id: uuid.UUID
    original_item_id: uuid.UUID
    product_id: uuid.UUID
    quantity: Decimal
    condition: Optional[ItemCondition]
    restock_approved: bool
    inspection_notes: Optional[str]

    model_config = {"from_attributes": True}


class ReturnRequestRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    original_transaction_id: uuid.UUID
    return_type: ReturnType
    status: ReturnStatus
    reason: str
    refund_amount: Decimal
    store_credit_issued: Decimal
    refund_id: Optional[uuid.UUID]
    completed_at: Optional[datetime]
    items: List[ReturnItemRead] = []

    model_config = {"from_attributes": True}


class ReturnListResponse(BaseModel):
    items: List[ReturnRequestRead]
    total: int
    limit: int
    offset: int

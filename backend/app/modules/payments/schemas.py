"""Pydantic schemas for multi-source payments, split payments, webhooks, and refunds."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.modules.payments.models import ComponentStatus, PaymentMethod, PaymentStatus


class SplitComponentInput(BaseModel):
    method: PaymentMethod
    amount: Decimal = Field(..., gt=0)
    provider: Optional[str] = None


class PaymentInitiateRequest(BaseModel):
    transaction_id: uuid.UUID
    components: List[SplitComponentInput] = Field(..., min_length=1)


class PaymentConfirmRequest(BaseModel):
    payment_id: uuid.UUID
    component_id: uuid.UUID
    provider_ref: Optional[str] = None
    cash_received_by_shopkeeper: bool = False
    store_credit_approved_override: bool = False
    evidence_json: Dict[str, Any] = Field(default_factory=dict)


class PaymentComponentRead(BaseModel):
    id: uuid.UUID
    method: PaymentMethod
    amount: Decimal
    status: ComponentStatus
    provider: str
    provider_ref: Optional[str]
    upi_intent_uri: Optional[str]
    evidence_json: Dict[str, Any]
    settled_at: Optional[datetime]

    model_config = {"from_attributes": True}


class PaymentRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    transaction_id: uuid.UUID
    total_due: Decimal
    settled_amount: Decimal
    currency: str
    status: PaymentStatus
    reconciled_at: Optional[datetime]
    components: List[PaymentComponentRead] = []

    model_config = {"from_attributes": True}


class RefundCreateRequest(BaseModel):
    payment_id: uuid.UUID
    payment_component_id: Optional[uuid.UUID] = None
    amount: Decimal = Field(..., gt=0)
    reason: str = Field(..., min_length=3, max_length=500)


class RefundRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    payment_id: uuid.UUID
    payment_component_id: Optional[uuid.UUID]
    transaction_id: uuid.UUID
    amount: Decimal
    reason: str
    status: str
    provider_refund_ref: Optional[str]

    model_config = {"from_attributes": True}


class PaymentReconcileRequest(BaseModel):
    shop_id: uuid.UUID
    transaction_id: Optional[uuid.UUID] = None


class PaymentListResponse(BaseModel):
    items: List[PaymentRead]
    total: int
    limit: int
    offset: int

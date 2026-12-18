"""Pydantic schemas for versioned multi-device transactions, attestations, events, and offline sync."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.modules.transactions.state_machine import TransactionState


class TransactionItemInput(BaseModel):
    product_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)


class TransactionCreateRequest(BaseModel):
    shop_id: uuid.UUID
    customer_id: Optional[uuid.UUID] = None
    customer_phone: Optional[str] = None
    fulfillment_type: str = Field(default="PICKUP", pattern="^(PICKUP|DELIVERY|IN_STORE)$")
    delivery_address: Optional[str] = None
    device_id: str = Field(default="smartphone", max_length=128)
    party_role: str = Field(default="SHOPKEEPER", pattern="^(CUSTOMER|SHOPKEEPER)$")
    items: List[TransactionItemInput] = Field(default_factory=list)
    metadata_json: Dict[str, Any] = Field(default_factory=dict)


class TransactionAddItemRequest(BaseModel):
    expected_version: int = Field(..., ge=1)
    product_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    device_id: str = Field(default="smartphone", max_length=128)
    reason: str = Field(default="item_added", max_length=240)


class TransactionUpdateItemRequest(BaseModel):
    expected_version: int = Field(..., ge=1)
    quantity: Decimal = Field(..., gt=0)
    discount_amount: Optional[Decimal] = Field(default=None, ge=0)
    device_id: str = Field(default="smartphone", max_length=128)
    reason: str = Field(default="item_updated", max_length=240)


class TransactionJoinRequest(BaseModel):
    device_id: str = Field(..., min_length=1, max_length=128)
    party_role: str = Field(..., pattern="^(CUSTOMER|SHOPKEEPER)$")


class TransactionApproveRequest(BaseModel):
    expected_version: int = Field(..., ge=1)
    device_id: str = Field(default="shopkeeper-phone", max_length=128)
    discount_amount: Optional[Decimal] = Field(default=None, ge=0)


class TransactionAttestRequest(BaseModel):
    basket_version: int = Field(..., ge=1)
    party: str = Field(..., pattern="^(CUSTOMER|SHOPKEEPER)$")
    device_id: str = Field(default="smartphone", max_length=128)
    confirmation_method: str = Field(default="DEVICE_TAP_SIGNED", max_length=40)
    client_signature: Optional[str] = Field(default=None, max_length=256)


class TransactionCommitRequest(BaseModel):
    expected_version: int = Field(..., ge=1)
    device_id: str = Field(default="shopkeeper-phone", max_length=128)


class TransactionCancelRequest(BaseModel):
    expected_version: Optional[int] = None
    reason: str = Field(default="cancelled_by_party", max_length=500)


class OfflineOpItem(BaseModel):
    operation_id: str = Field(..., min_length=1, max_length=120)
    sequence_num: int = Field(..., ge=1)
    op_type: str = Field(..., pattern="^(ADD_ITEM|UPDATE_ITEM|APPROVE|ATTEST)$")
    expected_version: int = Field(..., ge=1)
    payload: Dict[str, Any] = Field(default_factory=dict)


class OfflineSyncRequest(BaseModel):
    device_id: str = Field(..., min_length=1, max_length=128)
    operations: List[OfflineOpItem] = Field(..., min_length=1)


class TransactionItemRead(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name_snapshot: str
    unit_snapshot: str
    quantity: Decimal
    unit_price: Decimal
    tax_rate: Decimal
    discount_amount: Decimal
    line_total: Decimal
    reserved_qty: Decimal

    model_config = {"from_attributes": True}


class TransactionAttestationRead(BaseModel):
    id: uuid.UUID
    basket_version: int
    party: str
    actor_id: uuid.UUID
    session_id: Optional[uuid.UUID] = None
    device_id: str
    confirmation_method: str
    canonical_digest: str
    client_signature: Optional[str] = None
    key_verified: bool = False
    server_signature: str
    attested_at: datetime

    model_config = {"from_attributes": True}


class AttestationChallengeRead(BaseModel):
    transaction_id: uuid.UUID
    basket_version: int
    canonical_digest: str
    total_amount: Decimal
    currency: str


class TransactionRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    customer_id: Optional[uuid.UUID]
    customer_user_id: Optional[uuid.UUID]
    state: TransactionState
    current_version: int
    fulfillment_type: str
    delivery_address: Optional[str]
    subtotal_amount: Decimal
    tax_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    currency: str
    last_event_seq: int
    expires_at: datetime
    approved_at: Optional[datetime]
    approved_version: Optional[int]
    committed_at: Optional[datetime]
    cancelled_at: Optional[datetime]
    items: List[TransactionItemRead] = []
    attestations: List[TransactionAttestationRead] = []

    model_config = {"from_attributes": True}


class TransactionEventRead(BaseModel):
    id: uuid.UUID
    transaction_id: uuid.UUID
    seq_num: int
    event_type: str
    actor_id: Optional[uuid.UUID]
    payload_json: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class OfflineOpResult(BaseModel):
    operation_id: str
    sequence_num: int
    status: str  # APPLIED, DUPLICATE, CONFLICT
    detail: str


class OfflineSyncResponse(BaseModel):
    transaction: TransactionRead
    results: List[OfflineOpResult]


class TransactionListResponse(BaseModel):
    items: List[TransactionRead]
    total: int
    limit: int
    offset: int


class CustomerOrderSummaryRead(BaseModel):
    """Customer-friendly order summary hiding internal attestation signatures and diagnostic seq fields."""

    id: uuid.UUID
    shop_id: uuid.UUID
    shop_name: str
    state: TransactionState
    fulfillment_type: str
    delivery_address: Optional[str]
    subtotal_amount: Decimal
    tax_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    currency: str
    created_at: datetime
    committed_at: Optional[datetime]
    cancelled_at: Optional[datetime]
    payment_status: Optional[str] = None
    delivery_id: Optional[uuid.UUID] = None
    delivery_status: Optional[str] = None
    estimated_arrival_at: Optional[datetime] = None
    delivery_otp_preview: Optional[str] = None
    items: List[TransactionItemRead] = []


class CustomerOrderListResponse(BaseModel):
    items: List[CustomerOrderSummaryRead]
    total: int
    limit: int
    offset: int

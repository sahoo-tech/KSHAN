"""Pydantic schemas for suppliers, purchase orders, shipments, supplier invoices, and goods receipts."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.modules.procurement.models import PurchaseOrderStatus, ShipmentStatus


class SupplierCreate(BaseModel):
    shop_id: uuid.UUID
    name: str = Field(..., min_length=2, max_length=200)
    phone: str = Field(..., min_length=8, max_length=24)
    email: Optional[str] = None
    address: str = ""
    payment_terms: str = "NET_15"
    products_supplied_json: List[Dict[str, Any]] = Field(default_factory=list)


class SupplierRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    name: str
    phone: str
    email: Optional[str]
    address: str
    payment_terms: str
    reliability_score: float
    on_time_deliveries: int
    total_deliveries: int
    is_active: bool

    model_config = {"from_attributes": True}


class POItemInput(BaseModel):
    product_id: uuid.UUID
    ordered_qty: Decimal = Field(..., gt=0)
    unit: Optional[str] = None
    unit_cost: Decimal = Field(..., ge=0)


class PurchaseOrderCreate(BaseModel):
    shop_id: uuid.UUID
    supplier_id: uuid.UUID
    expected_arrival_at: Optional[datetime] = None
    notes: Optional[str] = None
    items: List[POItemInput] = Field(..., min_length=1)


class POItemRead(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    ordered_qty: Decimal
    received_qty: Decimal
    unit: str
    unit_cost: Decimal

    model_config = {"from_attributes": True}


class PurchaseOrderRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    supplier_id: uuid.UUID
    version: int
    status: PurchaseOrderStatus
    expected_arrival_at: Optional[datetime]
    total_amount: Decimal
    notes: Optional[str]
    items: List[POItemRead] = []

    model_config = {"from_attributes": True}


class ShipmentCreate(BaseModel):
    shop_id: uuid.UUID
    supplier_id: uuid.UUID
    purchase_order_id: uuid.UUID
    origin: str = Field(..., min_length=2, max_length=240)
    destination: str = Field(..., min_length=2, max_length=240)
    expected_arrival_at: Optional[datetime] = None
    items_json: List[Dict[str, Any]] = Field(default_factory=list)


class ShipmentTransitionRequest(BaseModel):
    target_status: ShipmentStatus
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    note: Optional[str] = None


class ShipmentRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    supplier_id: uuid.UUID
    purchase_order_id: uuid.UUID
    origin: str
    destination: str
    items_json: List[Dict[str, Any]]
    expected_arrival_at: Optional[datetime]
    status: ShipmentStatus
    delivery_person_id: Optional[uuid.UUID]
    location_events_json: List[Dict[str, Any]]

    model_config = {"from_attributes": True}


class GoodsReceiptItemInput(BaseModel):
    product_id: uuid.UUID
    invoice_qty: Decimal = Field(default=Decimal("0.000"), ge=0)
    physically_received_qty: Decimal = Field(..., ge=0)
    approved_received_qty: Decimal = Field(..., ge=0)
    missing_qty: Decimal = Field(default=Decimal("0.000"), ge=0)
    extra_qty: Decimal = Field(default=Decimal("0.000"), ge=0)
    damaged_qty: Decimal = Field(default=Decimal("0.000"), ge=0)
    incorrect_qty: Decimal = Field(default=Decimal("0.000"), ge=0)
    expired_qty: Decimal = Field(default=Decimal("0.000"), ge=0)


class GoodsReceiptCreate(BaseModel):
    shop_id: uuid.UUID
    purchase_order_id: uuid.UUID
    shipment_id: Optional[uuid.UUID] = None
    supplier_invoice_id: Optional[uuid.UUID] = None
    notes: Optional[str] = None
    items: List[GoodsReceiptItemInput] = Field(..., min_length=1)


class GoodsReceiptItemRead(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    po_qty: Decimal
    invoice_qty: Decimal
    physically_received_qty: Decimal
    approved_received_qty: Decimal
    missing_qty: Decimal
    extra_qty: Decimal
    damaged_qty: Decimal
    incorrect_qty: Decimal
    expired_qty: Decimal

    model_config = {"from_attributes": True}


class GoodsReceiptRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    purchase_order_id: uuid.UUID
    shipment_id: Optional[uuid.UUID]
    supplier_invoice_id: Optional[uuid.UUID]
    has_discrepancy: bool
    notes: Optional[str]
    received_at: datetime
    items: List[GoodsReceiptItemRead] = []
    geniffy_memory_status: Optional[str] = None
    geniffy_source_id: Optional[str] = None
    geniffy_space_name: Optional[str] = None

    model_config = {"from_attributes": True}


class SupplierMemoryBriefingResponse(BaseModel):
    shop_id: uuid.UUID
    supplier_id: uuid.UUID
    supplier_name: str
    space_name: str
    geniffy_available: bool
    status: str
    has_prior_discrepancies: bool = False
    briefing: Optional[str] = None
    recommended_action: str
    suggested_po_note: Optional[str] = None
    memories: List[Dict[str, Any]] = []


class SupplierInvoiceRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    supplier_id: Optional[uuid.UUID]
    purchase_order_id: Optional[uuid.UUID]
    invoice_number: Optional[str]
    invoice_date: Optional[str]
    supplier_name_extracted: Optional[str]
    total_amount: Optional[Decimal]
    tax_amount: Optional[Decimal]
    discount_amount: Optional[Decimal]
    extracted_lines_json: List[Dict[str, Any]]
    ocr_engine: str
    confidence: float
    duplicate_detected: bool
    status: str

    model_config = {"from_attributes": True}


class PurchaseOrderListResponse(BaseModel):
    items: List[PurchaseOrderRead]
    total: int
    limit: int
    offset: int


class ShipmentListResponse(BaseModel):
    items: List[ShipmentRead]
    total: int
    limit: int
    offset: int


class SupplierInvoiceListResponse(BaseModel):
    items: List[SupplierInvoiceRead]
    total: int
    limit: int
    offset: int

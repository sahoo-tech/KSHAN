"""Procurement, supplier invoice, shipment, and goods receipt API routes."""
from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ValidationError
from app.core.permissions import get_current_user
from app.modules.auth.models import User
from app.modules.procurement import service
from app.modules.procurement.models import PurchaseOrderStatus, ShipmentStatus
from app.modules.procurement.schemas import (
    GoodsReceiptCreate,
    GoodsReceiptRead,
    PurchaseOrderCreate,
    PurchaseOrderListResponse,
    PurchaseOrderRead,
    ShipmentCreate,
    ShipmentListResponse,
    ShipmentRead,
    ShipmentTransitionRequest,
    SupplierCreate,
    SupplierInvoiceListResponse,
    SupplierInvoiceRead,
    SupplierMemoryBriefingResponse,
    SupplierRead,
)

router = APIRouter(tags=["Suppliers, Procurement & Shipments"])


@router.post("/suppliers", response_model=SupplierRead, status_code=status.HTTP_201_CREATED)
async def create_supplier(
    payload: SupplierCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SupplierRead:
    sup = await service.create_supplier(db, actor=user, payload=payload)
    return SupplierRead.model_validate(sup)


@router.get("/shops/{shop_id}/suppliers", response_model=List[SupplierRead])
async def list_suppliers(
    shop_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[SupplierRead]:
    sups = await service.list_suppliers(db, shop_id=shop_id, actor=user)
    return [SupplierRead.model_validate(s) for s in sups]


@router.get(
    "/shops/{shop_id}/suppliers/{supplier_id}/memory-briefing",
    response_model=SupplierMemoryBriefingResponse,
)
async def get_supplier_memory_briefing(
    shop_id: uuid.UUID,
    supplier_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SupplierMemoryBriefingResponse:
    data = await service.get_supplier_memory_briefing(
        db, shop_id=shop_id, supplier_id=supplier_id, actor=user
    )
    return SupplierMemoryBriefingResponse.model_validate(data)


@router.post("/purchase-orders", response_model=PurchaseOrderRead, status_code=status.HTTP_201_CREATED)
async def create_po(
    payload: PurchaseOrderCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PurchaseOrderRead:
    po = await service.create_purchase_order(
        db, actor=user, payload=payload, request_id=getattr(request.state, "request_id", None)
    )
    return PurchaseOrderRead.model_validate(po)


@router.get("/purchase-orders/{po_id}", response_model=PurchaseOrderRead)
async def get_po(
    po_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PurchaseOrderRead:
    po = await service.get_purchase_order(db, po_id=po_id, actor=user)
    return PurchaseOrderRead.model_validate(po)


@router.post("/purchase-orders/{po_id}/approve", response_model=PurchaseOrderRead)
async def approve_po(
    po_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PurchaseOrderRead:
    po = await service.approve_purchase_order(db, po_id=po_id, actor=user)
    return PurchaseOrderRead.model_validate(po)


@router.post("/purchase-orders/{po_id}/dispatch", response_model=PurchaseOrderRead)
async def dispatch_po(
    po_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PurchaseOrderRead:
    po = await service.dispatch_purchase_order(db, po_id=po_id, actor=user)
    return PurchaseOrderRead.model_validate(po)


@router.post("/shipments", response_model=ShipmentRead, status_code=status.HTTP_201_CREATED)
async def create_shipment(
    payload: ShipmentCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ShipmentRead:
    sh = await service.create_shipment(db, actor=user, payload=payload)
    return ShipmentRead.model_validate(sh)


@router.get("/shipments/{shipment_id}", response_model=ShipmentRead)
async def get_shipment(
    shipment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ShipmentRead:
    sh = await service.get_shipment(db, shipment_id=shipment_id, actor=user)
    return ShipmentRead.model_validate(sh)


@router.post("/shipments/{shipment_id}/transition", response_model=ShipmentRead)
async def transition_shipment(
    shipment_id: uuid.UUID,
    payload: ShipmentTransitionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ShipmentRead:
    sh = await service.transition_shipment(db, shipment_id=shipment_id, actor=user, payload=payload)
    return ShipmentRead.model_validate(sh)


@router.post("/invoices/ingest", response_model=SupplierInvoiceRead, status_code=status.HTTP_201_CREATED)
async def ingest_invoice(
    shop_id: uuid.UUID = Form(...),
    supplier_id: Optional[uuid.UUID] = Form(default=None),
    purchase_order_id: Optional[uuid.UUID] = Form(default=None),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SupplierInvoiceRead:
    settings = get_settings()
    data = await file.read()
    if not data or len(data) > settings.max_upload_bytes:
        raise ValidationError("Invoice file is empty or exceeds max upload size.")
    inv = await service.ingest_supplier_invoice(
        db,
        shop_id=shop_id,
        actor=user,
        file_bytes=data,
        filename=file.filename or "invoice.txt",
        supplier_id=supplier_id,
        purchase_order_id=purchase_order_id,
    )
    return SupplierInvoiceRead.model_validate(inv)


@router.post("/invoices/{invoice_id}/confirm", response_model=SupplierInvoiceRead)
async def confirm_invoice(
    invoice_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SupplierInvoiceRead:
    inv = await service.confirm_supplier_invoice(db, invoice_id=invoice_id, actor=user)
    return SupplierInvoiceRead.model_validate(inv)


@router.post("/goods-receipts", response_model=GoodsReceiptRead, status_code=status.HTTP_201_CREATED)
async def create_goods_receipt(
    payload: GoodsReceiptCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoodsReceiptRead:
    gr = await service.create_goods_receipt(
        db, actor=user, payload=payload, request_id=getattr(request.state, "request_id", None)
    )
    return GoodsReceiptRead.model_validate(gr)


@router.get("/shops/{shop_id}/purchase-orders", response_model=PurchaseOrderListResponse)
async def list_shop_pos(
    shop_id: uuid.UUID,
    status_filter: Optional[PurchaseOrderStatus] = Query(default=None, alias="status"),
    supplier_id: Optional[uuid.UUID] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PurchaseOrderListResponse:
    items, total = await service.list_shop_purchase_orders(
        db, shop_id=shop_id, actor=user, status=status_filter, supplier_id=supplier_id, limit=limit, offset=offset
    )
    return PurchaseOrderListResponse(
        items=[PurchaseOrderRead.model_validate(po) for po in items], total=total, limit=limit, offset=offset
    )


@router.get("/supplier/purchase-orders", response_model=PurchaseOrderListResponse)
async def list_my_supplier_pos(
    status_filter: Optional[PurchaseOrderStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PurchaseOrderListResponse:
    items, total = await service.list_supplier_purchase_orders(
        db, actor=user, status=status_filter, limit=limit, offset=offset
    )
    return PurchaseOrderListResponse(
        items=[PurchaseOrderRead.model_validate(po) for po in items], total=total, limit=limit, offset=offset
    )


@router.get("/shops/{shop_id}/shipments", response_model=ShipmentListResponse)
async def list_shop_shipments(
    shop_id: uuid.UUID,
    status_filter: Optional[ShipmentStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ShipmentListResponse:
    items, total = await service.list_shop_shipments(
        db, shop_id=shop_id, actor=user, status=status_filter, limit=limit, offset=offset
    )
    return ShipmentListResponse(
        items=[ShipmentRead.model_validate(s) for s in items], total=total, limit=limit, offset=offset
    )


@router.get("/supplier/shipments", response_model=ShipmentListResponse)
async def list_my_supplier_shipments(
    status_filter: Optional[ShipmentStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ShipmentListResponse:
    items, total = await service.list_supplier_shipments(
        db, actor=user, status=status_filter, limit=limit, offset=offset
    )
    return ShipmentListResponse(
        items=[ShipmentRead.model_validate(s) for s in items], total=total, limit=limit, offset=offset
    )


@router.get("/shops/{shop_id}/invoices", response_model=SupplierInvoiceListResponse)
async def list_shop_invoices(
    shop_id: uuid.UUID,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SupplierInvoiceListResponse:
    items, total = await service.list_shop_invoices(
        db, shop_id=shop_id, actor=user, status=status_filter, limit=limit, offset=offset
    )
    return SupplierInvoiceListResponse(
        items=[SupplierInvoiceRead.model_validate(inv) for inv in items], total=total, limit=limit, offset=offset
    )


@router.get("/supplier/invoices", response_model=SupplierInvoiceListResponse)
async def list_my_supplier_invoices(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SupplierInvoiceListResponse:
    items, total = await service.list_supplier_invoices(db, actor=user, limit=limit, offset=offset)
    return SupplierInvoiceListResponse(
        items=[SupplierInvoiceRead.model_validate(inv) for inv in items], total=total, limit=limit, offset=offset
    )

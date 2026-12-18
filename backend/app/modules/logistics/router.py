"""Outbound logistics and delivery management API routes."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ValidationError
from app.core.permissions import get_current_user
from app.modules.auth.models import User
from app.modules.logistics import service
from app.modules.logistics.models import DeliveryStatus
from app.modules.logistics.schemas import (
    DeliveryAgentRead,
    DeliveryAgentRegister,
    DeliveryAssignRequest,
    DeliveryCompleteRequest,
    DeliveryCreateRequest,
    DeliveryExceptionRequest,
    DeliveryLocationUpdate,
    DeliveryOrderListResponse,
    DeliveryOrderRead,
    RouteOptimizeRequest,
)

router = APIRouter(tags=["Logistics & Delivery"])


@router.post("/delivery-agents", response_model=DeliveryAgentRead, status_code=status.HTTP_201_CREATED)
async def register_agent(
    payload: DeliveryAgentRegister,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryAgentRead:
    ag = await service.register_delivery_agent(db, actor=user, payload=payload)
    return DeliveryAgentRead.model_validate(ag)


@router.post("/deliveries", response_model=DeliveryOrderRead, status_code=status.HTTP_201_CREATED)
async def create_delivery(
    payload: DeliveryCreateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderRead:
    return await service.create_delivery_order(
        db, actor=user, payload=payload, request_id=getattr(request.state, "request_id", None)
    )


@router.post("/deliveries/{delivery_id}/picking", response_model=DeliveryOrderRead)
async def mark_picking(
    delivery_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderRead:
    order = await service.advance_fulfillment(
        db, delivery_id=delivery_id, actor=user, target_status=DeliveryStatus.PICKING
    )
    return DeliveryOrderRead.model_validate(order)


@router.post("/deliveries/{delivery_id}/pack", response_model=DeliveryOrderRead)
async def mark_packed(
    delivery_id: uuid.UUID,
    packing_verified: bool = Query(default=True),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderRead:
    order = await service.advance_fulfillment(
        db,
        delivery_id=delivery_id,
        actor=user,
        target_status=DeliveryStatus.PACKED,
        packing_verified=packing_verified,
    )
    return DeliveryOrderRead.model_validate(order)


@router.post("/deliveries/{delivery_id}/assign", response_model=DeliveryOrderRead)
async def assign_delivery(
    delivery_id: uuid.UUID,
    payload: DeliveryAssignRequest = DeliveryAssignRequest(),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderRead:
    order = await service.assign_delivery(db, delivery_id=delivery_id, actor=user, payload=payload)
    return DeliveryOrderRead.model_validate(order)


@router.post("/deliveries/{delivery_id}/accept", response_model=DeliveryOrderRead)
async def accept_delivery(
    delivery_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderRead:
    order = await service.accept_or_reject_delivery(db, delivery_id=delivery_id, actor=user, accept=True)
    return DeliveryOrderRead.model_validate(order)


@router.post("/deliveries/{delivery_id}/reject", response_model=DeliveryOrderRead)
async def reject_delivery(
    delivery_id: uuid.UUID,
    reason: Optional[str] = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderRead:
    order = await service.accept_or_reject_delivery(
        db, delivery_id=delivery_id, actor=user, accept=False, reason=reason
    )
    return DeliveryOrderRead.model_validate(order)


@router.post("/deliveries/{delivery_id}/location")
async def update_location(
    delivery_id: uuid.UUID,
    payload: DeliveryLocationUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.update_delivery_location(db, delivery_id=delivery_id, actor=user, payload=payload)


@router.get("/deliveries/{delivery_id}/track")
async def track_delivery(
    delivery_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.get_delivery_tracking(db, delivery_id=delivery_id, actor=user)


@router.post("/deliveries/{delivery_id}/proof", response_model=DeliveryOrderRead)
async def upload_proof(
    delivery_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderRead:
    settings = get_settings()
    data = await file.read()
    if not data or len(data) > settings.max_upload_bytes:
        raise ValidationError("Delivery proof file is empty or exceeds max upload size.")
    order = await service.upload_delivery_proof(
        db, delivery_id=delivery_id, actor=user, file_bytes=data, filename=file.filename or "proof.jpg"
    )
    return DeliveryOrderRead.model_validate(order)


@router.post("/deliveries/{delivery_id}/complete", response_model=DeliveryOrderRead)
async def complete_delivery(
    delivery_id: uuid.UUID,
    payload: DeliveryCompleteRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderRead:
    order = await service.complete_delivery_with_otp(db, delivery_id=delivery_id, actor=user, payload=payload)
    return DeliveryOrderRead.model_validate(order)


@router.post("/deliveries/{delivery_id}/exception", response_model=DeliveryOrderRead)
async def report_exception(
    delivery_id: uuid.UUID,
    payload: DeliveryExceptionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderRead:
    order = await service.report_delivery_exception(db, delivery_id=delivery_id, actor=user, payload=payload)
    return DeliveryOrderRead.model_validate(order)


@router.post("/deliveries/optimize-route")
async def optimize_route(
    payload: RouteOptimizeRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.optimize_shop_routes(db, actor=user, payload=payload)


@router.get("/shops/{shop_id}/deliveries", response_model=DeliveryOrderListResponse)
async def list_shop_deliveries(
    shop_id: uuid.UUID,
    status_filter: Optional[DeliveryStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderListResponse:
    items, total = await service.list_shop_deliveries(
        db, shop_id=shop_id, actor=user, status=status_filter, limit=limit, offset=offset
    )
    return DeliveryOrderListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/shops/{shop_id}/delivery-agents", response_model=List[DeliveryAgentRead])
async def list_shop_delivery_agents(
    shop_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[DeliveryAgentRead]:
    rows = await service.list_shop_delivery_agents(db, shop_id=shop_id, actor=user)
    return [DeliveryAgentRead.model_validate(a) for a in rows]


@router.get("/delivery/assignments", response_model=DeliveryOrderListResponse)
async def list_my_delivery_assignments(
    scope: str = Query(default="all", pattern="^(all|active|history)$"),
    status_filter: Optional[DeliveryStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeliveryOrderListResponse:
    items, total = await service.list_agent_assignments(
        db, actor=user, scope=scope, status=status_filter, limit=limit, offset=offset
    )
    return DeliveryOrderListResponse(items=items, total=total, limit=limit, offset=offset)

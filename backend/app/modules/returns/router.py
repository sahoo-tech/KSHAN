"""Returns and reverse logistics API routes."""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import get_current_user
from app.modules.auth.models import User
from app.modules.returns import service
from app.modules.returns.models import ReturnStatus
from app.modules.returns.schemas import (
    ReturnCompleteRequest,
    ReturnCreateRequest,
    ReturnInspectRequest,
    ReturnListResponse,
    ReturnRequestRead,
)

router = APIRouter(tags=["Returns & Reverse Logistics"])


@router.get("/shops/{shop_id}/returns", response_model=ReturnListResponse)
async def list_shop_returns(
    shop_id: uuid.UUID,
    status_filter: Optional[ReturnStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReturnListResponse:
    items, total = await service.list_shop_returns(
        db, shop_id=shop_id, actor=user, status=status_filter, limit=limit, offset=offset
    )
    return ReturnListResponse(
        items=[ReturnRequestRead.model_validate(r) for r in items], total=total, limit=limit, offset=offset
    )


@router.get("/customer/returns", response_model=ReturnListResponse)
async def list_my_customer_returns(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReturnListResponse:
    items, total = await service.list_customer_returns(db, actor=user, limit=limit, offset=offset)
    return ReturnListResponse(
        items=[ReturnRequestRead.model_validate(r) for r in items], total=total, limit=limit, offset=offset
    )


@router.post("/returns", response_model=ReturnRequestRead, status_code=status.HTTP_201_CREATED)
async def create_return(
    payload: ReturnCreateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReturnRequestRead:
    ret = await service.create_return_request(
        db, actor=user, payload=payload, request_id=getattr(request.state, "request_id", None)
    )
    return ReturnRequestRead.model_validate(ret)


@router.post("/returns/{return_id}/approve", response_model=ReturnRequestRead)
async def approve_return(
    return_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReturnRequestRead:
    ret = await service.approve_return(db, return_id=return_id, actor=user)
    return ReturnRequestRead.model_validate(ret)


@router.post("/returns/{return_id}/inspect", response_model=ReturnRequestRead)
async def inspect_return(
    return_id: uuid.UUID,
    payload: ReturnInspectRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReturnRequestRead:
    ret = await service.inspect_return(db, return_id=return_id, actor=user, payload=payload)
    return ReturnRequestRead.model_validate(ret)


@router.post("/returns/{return_id}/complete", response_model=ReturnRequestRead)
async def complete_return(
    return_id: uuid.UUID,
    payload: ReturnCompleteRequest = ReturnCompleteRequest(),
    request: Request = None,  # type: ignore[assignment]
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReturnRequestRead:
    ret = await service.complete_return(
        db,
        return_id=return_id,
        actor=user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None) if request else None,
    )
    return ReturnRequestRead.model_validate(ret)

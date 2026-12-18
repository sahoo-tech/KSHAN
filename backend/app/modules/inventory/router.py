"""Inventory management API routes."""
from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import get_current_user, verify_shop_roles
from app.modules.auth.models import User, UserRole
from app.modules.inventory import confidence, service
from app.modules.inventory.models import StockMovement
from app.modules.inventory.schemas import (
    InventoryBalanceRead,
    StockAdjustRequest,
    StockConfidenceRead,
    StockCountRequest,
    StockMovementRead,
    StockReceiveRequest,
    StockReserveRequest,
)

router = APIRouter(tags=["Inventory Engine"])


@router.get("/shops/{shop_id}/inventory", response_model=List[InventoryBalanceRead])
async def get_shop_inventory(
    shop_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[InventoryBalanceRead]:
    balances = await service.list_shop_inventory(db, shop_id=shop_id, actor=user)
    return [InventoryBalanceRead.model_validate(b) for b in balances]


@router.post("/inventory/receive", response_model=InventoryBalanceRead)
async def receive_stock(
    payload: StockReceiveRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InventoryBalanceRead:
    bal = await service.receive_stock(
        db, actor=user, payload=payload, request_id=getattr(request.state, "request_id", None)
    )
    return InventoryBalanceRead.model_validate(bal)


@router.post("/inventory/adjust", response_model=InventoryBalanceRead)
async def adjust_stock(
    payload: StockAdjustRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InventoryBalanceRead:
    bal = await service.adjust_stock(
        db, actor=user, payload=payload, request_id=getattr(request.state, "request_id", None)
    )
    return InventoryBalanceRead.model_validate(bal)


@router.post("/inventory/reserve", response_model=InventoryBalanceRead)
async def reserve_stock(
    payload: StockReserveRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InventoryBalanceRead:
    bal = await service.reserve_stock(db, actor=user, payload=payload)
    return InventoryBalanceRead.model_validate(bal)


@router.post("/inventory/release", response_model=InventoryBalanceRead)
async def release_stock(
    payload: StockReserveRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InventoryBalanceRead:
    bal = await service.release_stock(db, actor=user, payload=payload)
    return InventoryBalanceRead.model_validate(bal)


@router.post("/inventory/count", response_model=InventoryBalanceRead)
async def count_stock(
    payload: StockCountRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InventoryBalanceRead:
    bal = await service.record_stock_count(
        db, actor=user, payload=payload, request_id=getattr(request.state, "request_id", None)
    )
    return InventoryBalanceRead.model_validate(bal)


@router.get("/inventory/discrepancies", response_model=List[InventoryBalanceRead])
async def get_discrepancies(
    shop_id: uuid.UUID = Query(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[InventoryBalanceRead]:
    return await service.list_discrepancies(db, shop_id=shop_id, actor=user)


@router.get("/inventory/{product_id}/confidence", response_model=StockConfidenceRead)
async def get_stock_confidence(
    product_id: uuid.UUID,
    shop_id: uuid.UUID = Query(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StockConfidenceRead:
    await verify_shop_roles(db, shop_id=shop_id, user=user, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    return await confidence.evaluate_stock_confidence(db, shop_id=shop_id, product_id=product_id)


@router.get("/inventory/{product_id}/movements", response_model=List[StockMovementRead])
async def get_stock_movements(
    product_id: uuid.UUID,
    shop_id: uuid.UUID = Query(...),
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[StockMovementRead]:
    await verify_shop_roles(db, shop_id=shop_id, user=user, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    stmt = (
        select(StockMovement)
        .where(StockMovement.shop_id == shop_id, StockMovement.product_id == product_id)
        .order_by(StockMovement.created_at.desc())
        .limit(limit)
    )
    rows = list((await db.execute(stmt)).scalars().all())
    return [StockMovementRead.model_validate(r) for r in rows]

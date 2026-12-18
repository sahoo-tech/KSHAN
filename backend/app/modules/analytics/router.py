"""Analytics and predictive intelligence API routes."""
from __future__ import annotations

import uuid
from typing import Any, Dict

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import get_current_user
from app.modules.analytics import service as analytics_service
from app.modules.auth.models import User
from app.modules.forecasting import service as forecasting_service

router = APIRouter(prefix="/analytics", tags=["Analytics & Forecasting"])


@router.get("/shops/{shop_id}/summary")
async def get_shop_summary(
    shop_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await analytics_service.compute_shop_analytics(db, shop_id=shop_id, actor=user)


@router.get("/shops/{shop_id}/predictions")
async def get_shop_predictions(
    shop_id: uuid.UUID,
    window_days: int = Query(default=14, ge=1, le=90),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await forecasting_service.generate_shop_predictions(
        db, shop_id=shop_id, actor=user, window_days=window_days
    )

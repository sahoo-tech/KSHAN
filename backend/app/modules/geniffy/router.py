"""Geniffy persistent memory API routes."""
from __future__ import annotations

import uuid
from typing import Any, Dict

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import get_current_user
from app.modules.auth.models import User
from app.modules.geniffy import service
from app.modules.geniffy.provider import GeniffyMemoryAdapter
from app.modules.geniffy.schemas import (
    GeniffyMemoryCorrectRequest,
    GeniffyMemoryRetrieveRequest,
    GeniffyMemorySaveRequest,
    GeniffyMemorySaveResponse,
    GeniffyWorkflowContinueRequest,
)

router = APIRouter(prefix="/geniffy", tags=["Geniffy Persistent Memory"])


@router.get("/status")
async def geniffy_status(
    _: User = Depends(get_current_user),
) -> Dict[str, Any]:
    return await GeniffyMemoryAdapter().status()


@router.post("/memory", response_model=GeniffyMemorySaveResponse, status_code=status.HTTP_201_CREATED)
async def save_memory(
    payload: GeniffyMemorySaveRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GeniffyMemorySaveResponse:
    return await service.save_memory_context(
        db,
        actor=user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/memory/retrieve")
async def retrieve_memory(
    payload: GeniffyMemoryRetrieveRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.retrieve_memory_context(db, actor=user, payload=payload)


@router.post("/workflows/continue")
async def continue_workflow(
    payload: GeniffyWorkflowContinueRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.continue_workflow_from_memory(
        db,
        actor=user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/memory/correct")
async def correct_memory(
    payload: GeniffyMemoryCorrectRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.correct_memory_entry(db, actor=user, payload=payload)


@router.delete("/memory/{source_id}")
async def delete_memory(
    source_id: str,
    shop_id: uuid.UUID = Query(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.delete_memory_source(db, actor=user, shop_id=shop_id, source_id=source_id)

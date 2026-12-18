"""Payment, webhook, reconciliation, and refund API routes."""
from __future__ import annotations

import json
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError, ValidationError
from app.core.permissions import get_current_user, get_idempotency_key, verify_shop_roles
from app.modules.auth.models import User, UserRole
from app.modules.payments import service
from app.modules.payments.models import Payment, PaymentStatus
from app.modules.payments.schemas import (
    PaymentConfirmRequest,
    PaymentInitiateRequest,
    PaymentListResponse,
    PaymentRead,
    PaymentReconcileRequest,
    RefundCreateRequest,
    RefundRead,
)
from app.modules.transactions.service import _verify_tx_actor
from app.modules.transactions.models import Transaction

router = APIRouter(tags=["Payments & Refunds"])


@router.post("/payments/initiate", response_model=PaymentRead, status_code=status.HTTP_201_CREATED)
async def initiate_payment(
    payload: PaymentInitiateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    idempotency_key: Optional[str] = Depends(get_idempotency_key),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.initiate_payment(
        db,
        actor=user,
        payload=payload,
        idempotency_key=idempotency_key,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/payments/confirm", response_model=PaymentRead)
async def confirm_payment(
    payload: PaymentConfirmRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaymentRead:
    payment = await service.confirm_payment_component(
        db, actor=user, payload=payload, request_id=getattr(request.state, "request_id", None)
    )
    return PaymentRead.model_validate(payment)


@router.post("/payments/webhooks/{provider}")
async def payment_webhook(
    provider: str,
    request: Request,
    x_kshan_signature: str = Header(default="", alias="X-Kshan-Signature"),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except ValueError as exc:
        raise ValidationError("Invalid JSON webhook body.") from exc
    return await service.process_payment_webhook(
        db,
        provider_name=provider,
        raw_body=raw_body,
        signature=x_kshan_signature,
        payload=payload,
    )


@router.post("/payments/reconcile")
async def reconcile_payments(
    payload: PaymentReconcileRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.reconcile_payments(
        db, shop_id=payload.shop_id, actor=user, transaction_id=payload.transaction_id
    )


@router.get("/shops/{shop_id}/payments", response_model=PaymentListResponse)
async def list_shop_payments(
    shop_id: uuid.UUID,
    status_filter: Optional[PaymentStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaymentListResponse:
    await verify_shop_roles(db, shop_id=shop_id, user=user, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    filters = [Payment.shop_id == shop_id]
    if status_filter is not None:
        filters.append(Payment.status == status_filter)
    total = int((await db.execute(select(func.count(Payment.id)).where(*filters))).scalar_one())
    rows = list(
        (await db.execute(select(Payment).where(*filters).order_by(Payment.created_at.desc()).limit(limit).offset(offset)))
        .scalars()
        .all()
    )
    return PaymentListResponse(
        items=[PaymentRead.model_validate(p) for p in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/transactions/{transaction_id}/payment", response_model=PaymentRead)
async def get_transaction_payment(
    transaction_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaymentRead:
    tx = (await db.execute(select(Transaction).where(Transaction.id == transaction_id))).scalar_one_or_none()
    if tx is None:
        raise NotFoundError("Transaction not found.")
    await _verify_tx_actor(db, tx=tx, actor=user)
    payment = (
        await db.execute(
            select(Payment).where(Payment.transaction_id == transaction_id).order_by(Payment.created_at.desc()).limit(1)
        )
    ).scalar_one_or_none()
    if payment is None:
        raise NotFoundError("No payment initiated for this transaction yet.", code="payment_not_found")
    return PaymentRead.model_validate(payment)


@router.get("/payments/{payment_id}", response_model=PaymentRead)
async def get_payment(
    payment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaymentRead:
    payment = (await db.execute(select(Payment).where(Payment.id == payment_id))).scalar_one_or_none()
    if payment is None:
        raise NotFoundError("Payment not found.")
    await verify_shop_roles(db, shop_id=payment.shop_id, user=user, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    return PaymentRead.model_validate(payment)


@router.post("/refunds", response_model=RefundRead, status_code=status.HTTP_201_CREATED)
async def create_refund(
    payload: RefundCreateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    idempotency_key: Optional[str] = Depends(get_idempotency_key),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.create_refund(
        db,
        actor=user,
        payload=payload,
        idempotency_key=idempotency_key,
        request_id=getattr(request.state, "request_id", None),
    )

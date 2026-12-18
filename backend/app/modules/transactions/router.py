"""Transaction API routes and authenticated WebSocket endpoint with missed-event replay."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, get_session_factory
from app.core.event_bus import event_bus
from app.core.permissions import AuthContext, get_auth_context, get_current_user, get_idempotency_key
from app.core.security import decode_token
from app.modules.auth.models import DeviceSession, User
from app.modules.transactions import service
from app.modules.transactions.models import TransactionEvent
from app.modules.transactions.state_machine import TransactionState
from app.modules.transactions.schemas import (
    AttestationChallengeRead,
    CustomerOrderListResponse,
    CustomerOrderSummaryRead,
    OfflineSyncRequest,
    OfflineSyncResponse,
    TransactionAddItemRequest,
    TransactionApproveRequest,
    TransactionAttestRequest,
    TransactionAttestationRead,
    TransactionCancelRequest,
    TransactionCommitRequest,
    TransactionCreateRequest,
    TransactionEventRead,
    TransactionJoinRequest,
    TransactionListResponse,
    TransactionRead,
    TransactionUpdateItemRequest,
)

router = APIRouter(tags=["Core Transaction Integrity Engine"])


@router.get("/shops/{shop_id}/transactions", response_model=TransactionListResponse)
async def list_shop_transactions(
    shop_id: uuid.UUID,
    state: Optional[TransactionState] = Query(default=None),
    fulfillment_type: Optional[str] = Query(default=None),
    sort: str = Query(default="newest", pattern="^(newest|oldest|total_desc)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TransactionListResponse:
    items, total = await service.list_shop_transactions(
        db,
        shop_id=shop_id,
        actor=user,
        state=state,
        fulfillment_type=fulfillment_type,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return TransactionListResponse(
        items=[TransactionRead.model_validate(t) for t in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/customer/orders", response_model=CustomerOrderListResponse)
async def list_customer_orders(
    shop_id: Optional[uuid.UUID] = Query(default=None),
    state: Optional[TransactionState] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CustomerOrderListResponse:
    rows, total = await service.list_customer_orders(
        db, actor=user, shop_id=shop_id, state=state, limit=limit, offset=offset
    )
    return CustomerOrderListResponse(
        items=[CustomerOrderSummaryRead.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/transactions", status_code=status.HTTP_201_CREATED, response_model=TransactionRead)
async def create_transaction(
    payload: TransactionCreateRequest,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    idempotency_key: Optional[str] = Depends(get_idempotency_key),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.create_transaction(
        db,
        actor=auth.user,
        session=auth.session,
        payload=payload,
        idempotency_key=idempotency_key,
        request_id=getattr(request.state, "request_id", None),
    )


@router.get("/transactions/{transaction_id}", response_model=TransactionRead)
async def get_transaction(
    transaction_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TransactionRead:
    tx = await service.get_transaction(db, tx_id=transaction_id, actor=user)
    return TransactionRead.model_validate(tx)


@router.post("/transactions/{transaction_id}/join", response_model=TransactionRead)
async def join_transaction(
    transaction_id: uuid.UUID,
    payload: TransactionJoinRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> TransactionRead:
    tx = await service.join_transaction(
        db, tx_id=transaction_id, actor=auth.user, session=auth.session, payload=payload
    )
    return TransactionRead.model_validate(tx)


@router.post("/transactions/{transaction_id}/items", response_model=TransactionRead)
async def add_transaction_item(
    transaction_id: uuid.UUID,
    payload: TransactionAddItemRequest,
    user: User = Depends(get_current_user),
    idempotency_key: Optional[str] = Depends(get_idempotency_key),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.add_item(
        db,
        tx_id=transaction_id,
        actor=user,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.patch("/transactions/{transaction_id}/items/{item_id}", response_model=TransactionRead)
async def update_transaction_item(
    transaction_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: TransactionUpdateItemRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TransactionRead:
    tx = await service.update_item(
        db, tx_id=transaction_id, item_id=item_id, actor=user, payload=payload
    )
    return TransactionRead.model_validate(tx)


@router.post("/transactions/{transaction_id}/approve", response_model=TransactionRead)
async def approve_transaction(
    transaction_id: uuid.UUID,
    payload: TransactionApproveRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TransactionRead:
    tx = await service.approve_transaction(db, tx_id=transaction_id, actor=user, payload=payload)
    return TransactionRead.model_validate(tx)


@router.get("/transactions/{transaction_id}/attestation-challenge", response_model=AttestationChallengeRead)
async def get_attestation_challenge(
    transaction_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.get_attestation_challenge(db, tx_id=transaction_id, actor=user)


@router.post("/transactions/{transaction_id}/attest", response_model=TransactionAttestationRead)
async def attest_transaction(
    transaction_id: uuid.UUID,
    payload: TransactionAttestRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> TransactionAttestationRead:
    att = await service.attest_transaction(
        db, tx_id=transaction_id, actor=auth.user, session=auth.session, payload=payload
    )
    return TransactionAttestationRead.model_validate(att)


@router.post("/transactions/{transaction_id}/commit", response_model=TransactionRead)
async def commit_transaction(
    transaction_id: uuid.UUID,
    payload: TransactionCommitRequest,
    request: Request,
    user: User = Depends(get_current_user),
    idempotency_key: Optional[str] = Depends(get_idempotency_key),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await service.commit_transaction(
        db,
        tx_id=transaction_id,
        actor=user,
        payload=payload,
        idempotency_key=idempotency_key,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/transactions/{transaction_id}/cancel", response_model=TransactionRead)
async def cancel_transaction(
    transaction_id: uuid.UUID,
    payload: TransactionCancelRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TransactionRead:
    tx = await service.cancel_transaction(
        db,
        tx_id=transaction_id,
        actor=user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return TransactionRead.model_validate(tx)


@router.post("/transactions/{transaction_id}/sync-offline", response_model=OfflineSyncResponse)
async def sync_offline(
    transaction_id: uuid.UUID,
    payload: OfflineSyncRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> OfflineSyncResponse:
    return await service.sync_offline_operations(
        db, tx_id=transaction_id, actor=auth.user, session=auth.session, payload=payload
    )


@router.get("/transactions/{transaction_id}/events", response_model=List[TransactionEventRead])
async def get_transaction_events(
    transaction_id: uuid.UUID,
    since_seq: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[TransactionEventRead]:
    events = await service.list_transaction_events(db, tx_id=transaction_id, actor=user, since_seq=since_seq)
    return [TransactionEventRead.model_validate(e) for e in events]


@router.websocket("/ws/transactions/{transaction_id}")
async def transaction_ws(
    websocket: WebSocket,
    transaction_id: uuid.UUID,
    token: str = Query(...),
    last_seq: int = Query(default=0, ge=0),
) -> None:
    factory = get_session_factory()
    async with factory() as db:
        try:
            payload = decode_token(token, expected_type="access")
            user = (await db.execute(select(User).where(User.id == uuid.UUID(payload["sub"])))).scalar_one_or_none()
            session = (
                await db.execute(select(DeviceSession).where(DeviceSession.id == uuid.UUID(payload["sid"])))
            ).scalar_one_or_none()
            if user is None or session is None or session.revoked_at is not None:
                await websocket.close(code=4401)
                return
            await service.get_transaction(db, tx_id=transaction_id, actor=user)
            missed = list(
                (
                    await db.execute(
                        select(TransactionEvent)
                        .where(TransactionEvent.transaction_id == transaction_id, TransactionEvent.seq_num > last_seq)
                        .order_by(TransactionEvent.seq_num.asc())
                    )
                )
                .scalars()
                .all()
            )
        except Exception:
            await websocket.close(code=4403)
            return

    await event_bus.connect(str(transaction_id), websocket)
    try:
        for ev in missed:
            await websocket.send_json(
                {
                    "event_id": str(ev.id),
                    "transaction_id": str(ev.transaction_id),
                    "seq_num": ev.seq_num,
                    "event_type": ev.event_type,
                    "payload": ev.payload_json,
                    "replayed": True,
                    "created_at": ev.created_at.isoformat(),
                }
            )
            event_bus.metrics.total_replays_served += 1

        while True:
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await event_bus.disconnect(str(transaction_id), websocket)

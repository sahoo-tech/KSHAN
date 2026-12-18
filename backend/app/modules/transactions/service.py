"""Core versioned, multi-device transaction integrity service with optimistic concurrency and atomic commit."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.event_bus import event_bus
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.core.idempotency import get_idempotent_response, save_idempotent_response
from app.core.logging import bind_log_context
from app.core.permissions import get_shop_role_for_user, verify_shop_roles
from app.core.security import (
    compute_canonical_digest,
    sign_attestation_digest,
    verify_ed25519_signature,
)
from app.modules.audit.service import record_audit
from app.modules.auth.models import DeviceSession, User, UserRole
from app.modules.inventory.service import (
    deduct_stock_for_sale_in_tx,
    release_stock_in_tx,
    reserve_stock_in_tx,
)
from app.modules.payments.models import ComponentStatus, Payment, PaymentMethod, PaymentStatus
from app.modules.products.models import Product
from app.modules.shops.models import CustomerProfile, Shop
from app.modules.transactions.models import (
    OfflineOperationLog,
    Transaction,
    TransactionAttestation,
    TransactionEvent,
    TransactionItem,
    TransactionParticipant,
    TransactionVersion,
)
from app.modules.transactions.schemas import (
    OfflineOpResult,
    OfflineSyncRequest,
    OfflineSyncResponse,
    TransactionAddItemRequest,
    TransactionApproveRequest,
    TransactionAttestRequest,
    TransactionCancelRequest,
    TransactionCommitRequest,
    TransactionCreateRequest,
    TransactionJoinRequest,
    TransactionRead,
    TransactionUpdateItemRequest,
)
from app.modules.transactions.state_machine import TransactionState, ensure_valid_transition
from app.workers.models import OutboxEvent


def _recompute_totals(tx: Transaction, items: List[TransactionItem]) -> None:
    subtotal = Decimal("0.00")
    tax_total = Decimal("0.00")
    item_discounts = Decimal("0.00")
    for item in items:
        gross = (Decimal(item.quantity) * Decimal(item.unit_price)).quantize(Decimal("0.01"))
        net_line = max(Decimal("0.00"), gross - Decimal(item.discount_amount)).quantize(Decimal("0.01"))
        line_tax = (net_line * Decimal(item.tax_rate) / Decimal("100")).quantize(Decimal("0.01"))
        item.line_total = (net_line + line_tax).quantize(Decimal("0.01"))
        subtotal += gross
        tax_total += line_tax
        item_discounts += Decimal(item.discount_amount)

    tx.subtotal_amount = subtotal.quantize(Decimal("0.01"))
    tx.tax_amount = tax_total.quantize(Decimal("0.01"))
    total_discount = max(Decimal(tx.discount_amount), item_discounts).quantize(Decimal("0.01"))
    tx.discount_amount = total_discount
    tx.total_amount = max(Decimal("0.00"), tx.subtotal_amount - total_discount + tx.tax_amount).quantize(
        Decimal("0.01")
    )


def _basket_snapshot(tx: Transaction, items: List[TransactionItem]) -> Dict[str, Any]:
    return {
        "transaction_id": str(tx.id),
        "shop_id": str(tx.shop_id),
        "basket_version": tx.current_version,
        "subtotal_amount": str(tx.subtotal_amount),
        "tax_amount": str(tx.tax_amount),
        "discount_amount": str(tx.discount_amount),
        "total_amount": str(tx.total_amount),
        "currency": tx.currency,
        "items": sorted(
            [
                {
                    "product_id": str(it.product_id),
                    "name": it.product_name_snapshot,
                    "unit": it.unit_snapshot,
                    "quantity": str(it.quantity),
                    "unit_price": str(it.unit_price),
                    "tax_rate": str(it.tax_rate),
                    "discount_amount": str(it.discount_amount),
                    "line_total": str(it.line_total),
                }
                for it in items
            ],
            key=lambda x: x["product_id"],
        ),
    }


async def _emit_event(
    db: AsyncSession,
    *,
    tx: Transaction,
    event_type: str,
    actor_id: Optional[uuid.UUID],
    payload: Dict[str, Any],
) -> TransactionEvent:
    tx.last_event_seq += 1
    ev = TransactionEvent(
        transaction_id=tx.id,
        seq_num=tx.last_event_seq,
        event_type=event_type,
        actor_id=actor_id,
        payload_json=payload,
    )
    db.add(ev)
    await db.flush()
    return ev


async def _broadcast_event(ev: TransactionEvent) -> None:
    await event_bus.broadcast(
        str(ev.transaction_id),
        {
            "event_id": str(ev.id),
            "transaction_id": str(ev.transaction_id),
            "seq_num": ev.seq_num,
            "event_type": ev.event_type,
            "payload": ev.payload_json,
            "created_at": ev.created_at.isoformat(),
        },
    )


async def _load_locked_tx(db: AsyncSession, tx_id: uuid.UUID) -> Transaction:
    tx = (
        await db.execute(select(Transaction).where(Transaction.id == tx_id).with_for_update())
    ).scalar_one_or_none()
    if tx is None:
        raise NotFoundError("Transaction not found.", code="transaction_not_found")
    bind_log_context(transaction_id=str(tx.id), shop_id=str(tx.shop_id))
    return tx


async def _verify_tx_actor(db: AsyncSession, *, tx: Transaction, actor: User, require_staff: bool = False) -> UserRole:
    role = await get_shop_role_for_user(db, shop_id=tx.shop_id, user=actor)
    if role in (UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.PLATFORM_ADMIN):
        return role
    if require_staff:
        raise AuthorizationError("Only shop staff or owner can perform this action.")
    if tx.customer_user_id == actor.id or tx.created_by_user_id == actor.id:
        return UserRole.CUSTOMER
    is_participant = any(p.user_id == actor.id and p.is_active for p in tx.participants)
    if is_participant:
        return UserRole.CUSTOMER
    raise AuthorizationError("You do not have access to this transaction.", code="tx_access_denied")


def _assert_not_expired(tx: Transaction) -> None:
    now = datetime.now(timezone.utc)
    exp = tx.expires_at if tx.expires_at.tzinfo else tx.expires_at.replace(tzinfo=timezone.utc)
    if exp < now and tx.state not in (TransactionState.COMMITTED, TransactionState.CANCELLED):
        raise ConflictError("Transaction session has expired.", code="transaction_expired")


def _assert_version(tx: Transaction, expected_version: int) -> None:
    if tx.current_version != expected_version:
        raise ConflictError(
            f"Transaction version conflict: expected {expected_version}, server is at {tx.current_version}.",
            code="version_conflict",
            details={"expected_version": expected_version, "server_version": tx.current_version},
        )


async def create_transaction(
    db: AsyncSession,
    *,
    actor: User,
    session: DeviceSession,
    payload: TransactionCreateRequest,
    idempotency_key: Optional[str] = None,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    scope = f"tx_create:{actor.id}:{payload.shop_id}"
    cached = await get_idempotent_response(db, scope=scope, idempotency_key=idempotency_key, payload=payload.model_dump())
    if cached is not None:
        return cached

    role = await get_shop_role_for_user(db, shop_id=payload.shop_id, user=actor)
    shop = (await db.execute(select(Shop).where(Shop.id == payload.shop_id))).scalar_one_or_none()
    if shop is None:
        raise NotFoundError("Shop not found.", code="shop_not_found")
    if role is None:
        if actor.global_role == UserRole.CUSTOMER and payload.party_role == "CUSTOMER" and shop.is_active:
            auto_profile = CustomerProfile(
                shop_id=shop.id,
                user_id=actor.id,
                name=actor.full_name,
                phone=actor.phone,
                address=payload.delivery_address or "",
                store_credit_approved=False,
                geniffy_consent=False,
            )
            db.add(auto_profile)
            await db.flush()
            role = UserRole.CUSTOMER
        else:
            raise AuthorizationError(
                "You do not have permission to access this shop resource.",
                details={"shop_id": str(payload.shop_id)},
            )
    elif role not in (UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.CUSTOMER, UserRole.PLATFORM_ADMIN):
        raise AuthorizationError("Role cannot initiate a transaction in this shop.")

    customer_profile: Optional[CustomerProfile] = None
    customer_user_id: Optional[uuid.UUID] = actor.id if role == UserRole.CUSTOMER else None

    if payload.customer_id:
        customer_profile = (
            await db.execute(
                select(CustomerProfile).where(
                    CustomerProfile.id == payload.customer_id,
                    CustomerProfile.shop_id == payload.shop_id,
                )
            )
        ).scalar_one_or_none()
        if customer_profile is None:
            raise NotFoundError("Customer profile not found in this shop.")
        if customer_profile.user_id:
            customer_user_id = customer_profile.user_id
    elif payload.customer_phone:
        customer_profile = (
            await db.execute(
                select(CustomerProfile).where(
                    CustomerProfile.phone == payload.customer_phone,
                    CustomerProfile.shop_id == payload.shop_id,
                )
            )
        ).scalar_one_or_none()
        if customer_profile and customer_profile.user_id:
            customer_user_id = customer_profile.user_id
        else:
            linked_u = (await db.execute(select(User).where(User.phone == payload.customer_phone))).scalar_one_or_none()
            if linked_u:
                customer_user_id = linked_u.id

    settings = get_settings()
    tx = Transaction(
        shop_id=payload.shop_id,
        customer_id=customer_profile.id if customer_profile else None,
        customer_user_id=customer_user_id,
        created_by_user_id=actor.id,
        state=TransactionState.ACTIVE if payload.items else TransactionState.CREATED,
        current_version=1,
        fulfillment_type=payload.fulfillment_type,
        delivery_address=payload.delivery_address,
        currency=shop.currency,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.transaction_expiry_minutes),
        metadata_json=payload.metadata_json,
    )
    db.add(tx)
    await db.flush()

    db.add(
        TransactionParticipant(
            transaction_id=tx.id,
            user_id=actor.id,
            session_id=session.id,
            device_id=payload.device_id,
            party_role="CUSTOMER" if role == UserRole.CUSTOMER else payload.party_role,
        )
    )

    items: List[TransactionItem] = []
    for item_in in payload.items:
        prod = (
            await db.execute(
                select(Product).where(
                    Product.id == item_in.product_id,
                    Product.shop_id == payload.shop_id,
                    Product.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if prod is None:
            raise NotFoundError(f"Active product {item_in.product_id} not found in shop.")

        await reserve_stock_in_tx(
            db,
            shop_id=payload.shop_id,
            product_id=prod.id,
            quantity=item_in.quantity,
            unit=prod.unit,
            actor_id=actor.id,
            reference_type="transaction",
            reference_id=str(tx.id),
        )
        tx_item = TransactionItem(
            transaction_id=tx.id,
            product_id=prod.id,
            product_name_snapshot=prod.name,
            unit_snapshot=prod.unit,
            quantity=item_in.quantity,
            unit_price=prod.selling_price,
            tax_rate=prod.tax_rate,
            discount_amount=item_in.discount_amount,
            line_total=Decimal("0.00"),
            reserved_qty=item_in.quantity,
        )
        db.add(tx_item)
        items.append(tx_item)

    _recompute_totals(tx, items)
    await db.flush()

    db.add(
        TransactionVersion(
            transaction_id=tx.id,
            previous_version=0,
            new_version=1,
            changed_fields={"action": "created", "item_count": len(items)},
            snapshot_json=_basket_snapshot(tx, items),
            actor_id=actor.id,
            device_id=payload.device_id,
            reason="transaction_created",
        )
    )
    ev = await _emit_event(
        db,
        tx=tx,
        event_type="TRANSACTION_CREATED",
        actor_id=actor.id,
        payload={"version": 1, "state": tx.state.value, "total_amount": str(tx.total_amount)},
    )
    await record_audit(
        db,
        action="transaction.create",
        resource_type="transaction",
        resource_id=str(tx.id),
        actor_id=actor.id,
        shop_id=tx.shop_id,
        details={"total_amount": str(tx.total_amount)},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(tx)
    result = TransactionRead.model_validate(tx).model_dump(mode="json")
    await save_idempotent_response(db, scope=scope, idempotency_key=idempotency_key, payload=payload.model_dump(), response_body=result, status_code=201)
    await db.commit()
    await _broadcast_event(ev)
    return result


async def join_transaction(
    db: AsyncSession,
    *,
    tx_id: uuid.UUID,
    actor: User,
    session: DeviceSession,
    payload: TransactionJoinRequest,
) -> Transaction:
    tx = await _load_locked_tx(db, tx_id)
    _assert_not_expired(tx)
    role = await get_shop_role_for_user(db, shop_id=tx.shop_id, user=actor)
    if role is None:
        raise AuthorizationError("Cannot join a transaction outside your shop/customer association.")
    if payload.party_role == "SHOPKEEPER" and role not in (UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.PLATFORM_ADMIN):
        raise AuthorizationError("Only shop owner or staff can join as SHOPKEEPER.")

    existing = (
        await db.execute(
            select(TransactionParticipant).where(
                TransactionParticipant.transaction_id == tx.id,
                TransactionParticipant.session_id == session.id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            TransactionParticipant(
                transaction_id=tx.id,
                user_id=actor.id,
                session_id=session.id,
                device_id=payload.device_id,
                party_role=payload.party_role,
            )
        )
        if payload.party_role == "CUSTOMER" and tx.customer_user_id is None:
            tx.customer_user_id = actor.id
    ev = await _emit_event(
        db,
        tx=tx,
        event_type="PARTICIPANT_JOINED",
        actor_id=actor.id,
        payload={"party_role": payload.party_role, "device_id": payload.device_id},
    )
    await db.commit()
    await db.refresh(tx)
    await _broadcast_event(ev)
    return tx


async def get_transaction(db: AsyncSession, *, tx_id: uuid.UUID, actor: User) -> Transaction:
    tx = (await db.execute(select(Transaction).where(Transaction.id == tx_id))).scalar_one_or_none()
    if tx is None:
        raise NotFoundError("Transaction not found.", code="transaction_not_found")
    await _verify_tx_actor(db, tx=tx, actor=actor)
    return tx


async def add_item(
    db: AsyncSession,
    *,
    tx_id: uuid.UUID,
    actor: User,
    payload: TransactionAddItemRequest,
    idempotency_key: Optional[str] = None,
) -> Dict[str, Any]:
    scope = f"tx_add_item:{tx_id}:{actor.id}"
    cached = await get_idempotent_response(db, scope=scope, idempotency_key=idempotency_key, payload=payload.model_dump())
    if cached is not None:
        return cached

    tx = await _load_locked_tx(db, tx_id)
    await _verify_tx_actor(db, tx=tx, actor=actor)
    _assert_not_expired(tx)
    if tx.state not in (TransactionState.CREATED, TransactionState.ACTIVE, TransactionState.VALIDATING, TransactionState.APPROVED):
        raise ConflictError(f"Cannot modify items in state {tx.state.value}.", code="invalid_state_for_item_edit")
    _assert_version(tx, payload.expected_version)

    prod = (
        await db.execute(
            select(Product).where(Product.id == payload.product_id, Product.shop_id == tx.shop_id, Product.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if prod is None:
        raise NotFoundError("Active product not found in shop.", code="product_not_found")

    await reserve_stock_in_tx(
        db,
        shop_id=tx.shop_id,
        product_id=prod.id,
        quantity=payload.quantity,
        unit=prod.unit,
        actor_id=actor.id,
        reference_type="transaction",
        reference_id=str(tx.id),
    )

    items = list((await db.execute(select(TransactionItem).where(TransactionItem.transaction_id == tx.id))).scalars().all())
    existing_item = next((i for i in items if i.product_id == prod.id), None)
    if existing_item is not None:
        existing_item.quantity = (Decimal(existing_item.quantity) + payload.quantity).quantize(Decimal("0.001"))
        existing_item.reserved_qty = (Decimal(existing_item.reserved_qty) + payload.quantity).quantize(Decimal("0.001"))
        existing_item.discount_amount = (Decimal(existing_item.discount_amount) + payload.discount_amount).quantize(Decimal("0.01"))
    else:
        new_item = TransactionItem(
            transaction_id=tx.id,
            product_id=prod.id,
            product_name_snapshot=prod.name,
            unit_snapshot=prod.unit,
            quantity=payload.quantity,
            unit_price=prod.selling_price,
            tax_rate=prod.tax_rate,
            discount_amount=payload.discount_amount,
            line_total=Decimal("0.00"),
            reserved_qty=payload.quantity,
        )
        db.add(new_item)
        items.append(new_item)

    ensure_valid_transition(tx.state, TransactionState.ACTIVE)
    tx.state = TransactionState.ACTIVE
    tx.approved_version = None
    tx.approved_at = None
    prev_v = tx.current_version
    tx.current_version += 1
    _recompute_totals(tx, items)
    await db.flush()

    db.add(
        TransactionVersion(
            transaction_id=tx.id,
            previous_version=prev_v,
            new_version=tx.current_version,
            changed_fields={"added_product_id": str(prod.id), "quantity": str(payload.quantity)},
            snapshot_json=_basket_snapshot(tx, items),
            actor_id=actor.id,
            device_id=payload.device_id,
            reason=payload.reason,
        )
    )
    ev = await _emit_event(
        db,
        tx=tx,
        event_type="BASKET_VERSION_UPDATED",
        actor_id=actor.id,
        payload={
            "previous_version": prev_v,
            "new_version": tx.current_version,
            "total_amount": str(tx.total_amount),
        },
    )
    await db.commit()
    await db.refresh(tx)
    result = TransactionRead.model_validate(tx).model_dump(mode="json")
    await save_idempotent_response(db, scope=scope, idempotency_key=idempotency_key, payload=payload.model_dump(), response_body=result)
    await db.commit()
    await _broadcast_event(ev)
    return result


async def update_item(
    db: AsyncSession,
    *,
    tx_id: uuid.UUID,
    item_id: uuid.UUID,
    actor: User,
    payload: TransactionUpdateItemRequest,
) -> Transaction:
    tx = await _load_locked_tx(db, tx_id)
    await _verify_tx_actor(db, tx=tx, actor=actor)
    _assert_not_expired(tx)
    if tx.state not in (TransactionState.ACTIVE, TransactionState.VALIDATING, TransactionState.APPROVED):
        raise ConflictError(f"Cannot edit item in state {tx.state.value}.")
    _assert_version(tx, payload.expected_version)

    items = list((await db.execute(select(TransactionItem).where(TransactionItem.transaction_id == tx.id))).scalars().all())
    item = next((i for i in items if i.id == item_id), None)
    if item is None:
        raise NotFoundError("Transaction item not found.")

    delta = (payload.quantity - Decimal(item.quantity)).quantize(Decimal("0.001"))
    if delta > 0:
        await reserve_stock_in_tx(
            db,
            shop_id=tx.shop_id,
            product_id=item.product_id,
            quantity=delta,
            unit=item.unit_snapshot,
            actor_id=actor.id,
            reference_type="transaction",
            reference_id=str(tx.id),
        )
        item.reserved_qty = (Decimal(item.reserved_qty) + delta).quantize(Decimal("0.001"))
    elif delta < 0:
        await release_stock_in_tx(
            db,
            shop_id=tx.shop_id,
            product_id=item.product_id,
            quantity=abs(delta),
            unit=item.unit_snapshot,
            actor_id=actor.id,
            reference_type="transaction",
            reference_id=str(tx.id),
        )
        item.reserved_qty = max(Decimal("0.000"), Decimal(item.reserved_qty) + delta).quantize(Decimal("0.001"))

    item.quantity = payload.quantity
    if payload.discount_amount is not None:
        item.discount_amount = payload.discount_amount

    ensure_valid_transition(tx.state, TransactionState.ACTIVE)
    tx.state = TransactionState.ACTIVE
    tx.approved_version = None
    tx.approved_at = None
    prev_v = tx.current_version
    tx.current_version += 1
    _recompute_totals(tx, items)
    await db.flush()

    db.add(
        TransactionVersion(
            transaction_id=tx.id,
            previous_version=prev_v,
            new_version=tx.current_version,
            changed_fields={"updated_item_id": str(item_id), "quantity": str(payload.quantity)},
            snapshot_json=_basket_snapshot(tx, items),
            actor_id=actor.id,
            device_id=payload.device_id,
            reason=payload.reason,
        )
    )
    ev = await _emit_event(
        db,
        tx=tx,
        event_type="BASKET_VERSION_UPDATED",
        actor_id=actor.id,
        payload={"previous_version": prev_v, "new_version": tx.current_version, "total_amount": str(tx.total_amount)},
    )
    await db.commit()
    await db.refresh(tx)
    await _broadcast_event(ev)
    return tx


async def approve_transaction(
    db: AsyncSession,
    *,
    tx_id: uuid.UUID,
    actor: User,
    payload: TransactionApproveRequest,
) -> Transaction:
    tx = await _load_locked_tx(db, tx_id)
    await _verify_tx_actor(db, tx=tx, actor=actor, require_staff=True)
    _assert_not_expired(tx)
    _assert_version(tx, payload.expected_version)

    items = list((await db.execute(select(TransactionItem).where(TransactionItem.transaction_id == tx.id))).scalars().all())
    if not items:
        raise ValidationError("Cannot approve an empty basket.", code="empty_basket")

    if payload.discount_amount is not None and payload.discount_amount != tx.discount_amount:
        prev_v = tx.current_version
        tx.discount_amount = payload.discount_amount
        tx.current_version += 1
        _recompute_totals(tx, items)
        db.add(
            TransactionVersion(
                transaction_id=tx.id,
                previous_version=prev_v,
                new_version=tx.current_version,
                changed_fields={"discount_amount": str(payload.discount_amount)},
                snapshot_json=_basket_snapshot(tx, items),
                actor_id=actor.id,
                device_id=payload.device_id,
                reason="approval_discount_applied",
            )
        )

    ensure_valid_transition(tx.state, TransactionState.APPROVED)
    tx.state = TransactionState.APPROVED
    tx.approved_at = datetime.now(timezone.utc)
    tx.approved_version = tx.current_version
    ev = await _emit_event(
        db,
        tx=tx,
        event_type="TRANSACTION_APPROVED",
        actor_id=actor.id,
        payload={"approved_version": tx.approved_version, "total_amount": str(tx.total_amount)},
    )
    await db.commit()
    await db.refresh(tx)
    await _broadcast_event(ev)
    return tx


async def get_attestation_challenge(
    db: AsyncSession,
    *,
    tx_id: uuid.UUID,
    actor: User,
) -> Dict[str, Any]:
    tx = await get_transaction(db, tx_id=tx_id, actor=actor)
    items = list((await db.execute(select(TransactionItem).where(TransactionItem.transaction_id == tx.id))).scalars().all())
    digest = compute_canonical_digest(_basket_snapshot(tx, items))
    return {
        "transaction_id": tx.id,
        "basket_version": tx.current_version,
        "canonical_digest": digest,
        "total_amount": tx.total_amount,
        "currency": tx.currency,
    }


async def attest_transaction(
    db: AsyncSession,
    *,
    tx_id: uuid.UUID,
    actor: User,
    session: DeviceSession,
    payload: TransactionAttestRequest,
) -> TransactionAttestation:
    tx = await _load_locked_tx(db, tx_id)
    role = await _verify_tx_actor(db, tx=tx, actor=actor)
    _assert_not_expired(tx)

    if payload.party == "SHOPKEEPER" and role not in (UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.PLATFORM_ADMIN):
        raise AuthorizationError("Only shop owner or staff may attest as SHOPKEEPER.")
    if payload.basket_version != tx.current_version:
        raise ConflictError(
            f"Cannot attest basket version {payload.basket_version}; current version is {tx.current_version}.",
            code="attestation_version_mismatch",
        )
    if tx.approved_version is not None and payload.basket_version != tx.approved_version:
        raise ConflictError("Basket version does not match shopkeeper-approved version.", code="unapproved_version")

    existing_for_version = list(
        (
            await db.execute(
                select(TransactionAttestation).where(
                    TransactionAttestation.transaction_id == tx.id,
                    TransactionAttestation.basket_version == payload.basket_version,
                )
            )
        )
        .scalars()
        .all()
    )
    existing = next((a for a in existing_for_version if a.party == payload.party), None)
    if existing is not None:
        return existing

    # Enforce independent device & actor separation between CUSTOMER and SHOPKEEPER
    other_party_att = next((a for a in existing_for_version if a.party != payload.party), None)
    if other_party_att is not None:
        if other_party_att.session_id is not None and other_party_att.session_id == session.id:
            raise ConflictError(
                "Same device session cannot attest as both CUSTOMER and SHOPKEEPER.",
                code="independent_attestation_required",
            )
        if other_party_att.actor_id == actor.id and tx.customer_user_id and tx.customer_user_id != actor.id:
            raise ConflictError(
                "Same user cannot attest as both CUSTOMER and SHOPKEEPER.",
                code="independent_attestation_required",
            )
        if other_party_att.device_id == payload.device_id:
            raise ConflictError(
                "Independent devices are required for CUSTOMER and SHOPKEEPER attestation.",
                code="independent_device_required",
            )

    items = list((await db.execute(select(TransactionItem).where(TransactionItem.transaction_id == tx.id))).scalars().all())
    canonical_payload = _basket_snapshot(tx, items)
    digest = compute_canonical_digest(canonical_payload)
    signature = sign_attestation_digest(digest)

    # Verify client Ed25519 signature when device public key is registered on session
    key_verified = False
    if session.device_public_key:
        if not payload.client_signature:
            raise AuthorizationError(
                "Device has a registered Ed25519 public key; client_signature is required.",
                code="client_signature_required",
            )
        if not verify_ed25519_signature(session.device_public_key, digest, payload.client_signature):
            raise AuthorizationError(
                "Client Ed25519 attestation signature verification failed.",
                code="invalid_client_signature",
            )
        key_verified = True

    attestation = TransactionAttestation(
        transaction_id=tx.id,
        basket_version=payload.basket_version,
        party=payload.party,
        actor_id=actor.id,
        session_id=session.id,
        device_id=payload.device_id,
        confirmation_method="ED25519_DEVICE_SIGNED" if key_verified else payload.confirmation_method,
        canonical_digest=digest,
        client_signature=payload.client_signature,
        key_verified=key_verified,
        server_signature=signature,
    )
    db.add(attestation)
    ev = await _emit_event(
        db,
        tx=tx,
        event_type="PARTY_ATTESTED",
        actor_id=actor.id,
        payload={
            "party": payload.party,
            "basket_version": payload.basket_version,
            "digest": digest,
            "key_verified": key_verified,
        },
    )
    await db.commit()
    await db.refresh(attestation)
    await _broadcast_event(ev)
    return attestation


async def commit_transaction(
    db: AsyncSession,
    *,
    tx_id: uuid.UUID,
    actor: User,
    payload: TransactionCommitRequest,
    idempotency_key: Optional[str] = None,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    scope = f"tx_commit:{tx_id}"
    cached = await get_idempotent_response(db, scope=scope, idempotency_key=idempotency_key, payload=payload.model_dump())
    if cached is not None:
        return cached

    tx = await _load_locked_tx(db, tx_id)
    await _verify_tx_actor(db, tx=tx, actor=actor, require_staff=True)
    if tx.state == TransactionState.COMMITTED or tx.committed_at is not None:
        raise ConflictError("Transaction is already committed.", code="already_committed")
    _assert_not_expired(tx)
    _assert_version(tx, payload.expected_version)

    # Enforce two-party attestation on the exact current basket version
    attestations = list(
        (
            await db.execute(
                select(TransactionAttestation).where(
                    TransactionAttestation.transaction_id == tx.id,
                    TransactionAttestation.basket_version == tx.current_version,
                )
            )
        )
        .scalars()
        .all()
    )
    parties = {a.party for a in attestations}
    if "CUSTOMER" not in parties or "SHOPKEEPER" not in parties:
        raise ConflictError(
            "Both CUSTOMER and SHOPKEEPER attestations are required for the current basket version before commit.",
            code="missing_two_party_attestation",
            details={"attested_parties": sorted(parties), "basket_version": tx.current_version},
        )

    # Verify payment settlement (or approved store credit coverage)
    if Decimal(tx.total_amount) > Decimal("0.00"):
        payment = (
            await db.execute(
                select(Payment)
                .where(Payment.transaction_id == tx.id)
                .order_by(Payment.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if payment is None:
            raise ConflictError("No payment initiated for this transaction.", code="payment_required")

        valid_settled = sum(
            (Decimal(c.amount) for c in payment.components if c.status in (ComponentStatus.CAPTURED, ComponentStatus.AUTHORIZED)),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))
        if valid_settled < Decimal(tx.total_amount):
            raise ConflictError(
                f"Payment settlement incomplete: settled={valid_settled}, required={tx.total_amount}.",
                code="payment_incomplete",
            )

        # Update customer store credit balance if store credit was used
        credit_used = sum(
            (
                Decimal(c.amount)
                for c in payment.components
                if c.method == PaymentMethod.STORE_CREDIT and c.status in (ComponentStatus.CAPTURED, ComponentStatus.AUTHORIZED)
            ),
            Decimal("0.00"),
        )
        if credit_used > Decimal("0.00") and tx.customer_id is not None:
            cust = (
                await db.execute(select(CustomerProfile).where(CustomerProfile.id == tx.customer_id).with_for_update())
            ).scalar_one_or_none()
            if cust is not None:
                if not cust.store_credit_approved or (Decimal(cust.credit_balance) + credit_used) > Decimal(cust.credit_limit):
                    raise ConflictError("Customer store credit limit exceeded or unapproved.", code="credit_limit_exceeded")
                cust.credit_balance = (Decimal(cust.credit_balance) + credit_used).quantize(Decimal("0.01"))

    ensure_valid_transition(tx.state, TransactionState.COMMITTED)

    # Atomic stock deduction from reservations (occurs exactly once)
    items = list((await db.execute(select(TransactionItem).where(TransactionItem.transaction_id == tx.id))).scalars().all())
    for item in items:
        await deduct_stock_for_sale_in_tx(
            db,
            shop_id=tx.shop_id,
            product_id=item.product_id,
            quantity=item.quantity,
            unit=item.unit_snapshot,
            actor_id=actor.id,
            transaction_id=str(tx.id),
            from_reservation=Decimal(item.reserved_qty) >= Decimal(item.quantity),
        )
        item.reserved_qty = Decimal("0.000")

    tx.state = TransactionState.COMMITTED
    tx.committed_at = datetime.now(timezone.utc)

    # Outbox events for asynchronous receipt generation and logistics order creation
    db.add(
        OutboxEvent(
            shop_id=tx.shop_id,
            event_type="receipt.generate",
            aggregate_type="transaction",
            aggregate_id=str(tx.id),
            payload_json={"transaction_id": str(tx.id), "total_amount": str(tx.total_amount), "version": tx.current_version},
        )
    )
    if tx.fulfillment_type == "DELIVERY":
        db.add(
            OutboxEvent(
                shop_id=tx.shop_id,
                event_type="logistics.order_create",
                aggregate_type="transaction",
                aggregate_id=str(tx.id),
                payload_json={"transaction_id": str(tx.id), "shop_id": str(tx.shop_id)},
            )
        )

    ev = await _emit_event(
        db,
        tx=tx,
        event_type="TRANSACTION_COMMITTED",
        actor_id=actor.id,
        payload={"version": tx.current_version, "total_amount": str(tx.total_amount)},
    )
    await record_audit(
        db,
        action="transaction.commit",
        resource_type="transaction",
        resource_id=str(tx.id),
        actor_id=actor.id,
        shop_id=tx.shop_id,
        details={"version": tx.current_version, "total_amount": str(tx.total_amount)},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(tx)
    result = TransactionRead.model_validate(tx).model_dump(mode="json")
    await save_idempotent_response(db, scope=scope, idempotency_key=idempotency_key, payload=payload.model_dump(), response_body=result)
    await db.commit()
    await _broadcast_event(ev)
    return result


async def cancel_transaction(
    db: AsyncSession,
    *,
    tx_id: uuid.UUID,
    actor: User,
    payload: TransactionCancelRequest,
    request_id: Optional[str] = None,
) -> Transaction:
    tx = await _load_locked_tx(db, tx_id)
    await _verify_tx_actor(db, tx=tx, actor=actor)
    if payload.expected_version is not None:
        _assert_version(tx, payload.expected_version)
    ensure_valid_transition(tx.state, TransactionState.CANCELLED)

    items = list((await db.execute(select(TransactionItem).where(TransactionItem.transaction_id == tx.id))).scalars().all())
    for item in items:
        if Decimal(item.reserved_qty) > Decimal("0"):
            await release_stock_in_tx(
                db,
                shop_id=tx.shop_id,
                product_id=item.product_id,
                quantity=item.reserved_qty,
                unit=item.unit_snapshot,
                actor_id=actor.id,
                reference_type="transaction",
                reference_id=str(tx.id),
            )
            item.reserved_qty = Decimal("0.000")

    tx.state = TransactionState.CANCELLED
    tx.cancelled_at = datetime.now(timezone.utc)
    tx.cancellation_reason = payload.reason
    ev = await _emit_event(
        db,
        tx=tx,
        event_type="TRANSACTION_CANCELLED",
        actor_id=actor.id,
        payload={"reason": payload.reason},
    )
    await record_audit(
        db,
        action="transaction.cancel",
        resource_type="transaction",
        resource_id=str(tx.id),
        actor_id=actor.id,
        shop_id=tx.shop_id,
        details={"reason": payload.reason},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(tx)
    await _broadcast_event(ev)
    return tx


async def sync_offline_operations(
    db: AsyncSession,
    *,
    tx_id: uuid.UUID,
    actor: User,
    session: DeviceSession,
    payload: OfflineSyncRequest,
) -> OfflineSyncResponse:
    tx = await _load_locked_tx(db, tx_id)
    await _verify_tx_actor(db, tx=tx, actor=actor)
    results: List[OfflineOpResult] = []

    ordered_ops = sorted(payload.operations, key=lambda o: o.sequence_num)
    for op in ordered_ops:
        existing = (
            await db.execute(
                select(OfflineOperationLog).where(
                    OfflineOperationLog.transaction_id == tx.id,
                    OfflineOperationLog.operation_id == op.operation_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            results.append(
                OfflineOpResult(
                    operation_id=op.operation_id,
                    sequence_num=op.sequence_num,
                    status="DUPLICATE",
                    detail="Operation already processed earlier; skipped.",
                )
            )
            continue

        if op.expected_version != tx.current_version:
            db.add(
                OfflineOperationLog(
                    transaction_id=tx.id,
                    device_id=payload.device_id,
                    operation_id=op.operation_id,
                    sequence_num=op.sequence_num,
                    op_type=op.op_type,
                    status="CONFLICT",
                    result_json={"server_version": tx.current_version, "expected_version": op.expected_version},
                )
            )
            results.append(
                OfflineOpResult(
                    operation_id=op.operation_id,
                    sequence_num=op.sequence_num,
                    status="CONFLICT",
                    detail=f"Version conflict: expected {op.expected_version}, server is {tx.current_version}.",
                )
            )
            await db.commit()
            continue

        # Release row lock briefly or execute inline via sub-helpers
        await db.commit()
        try:
            if op.op_type == "ADD_ITEM":
                await add_item(
                    db,
                    tx_id=tx.id,
                    actor=actor,
                    payload=TransactionAddItemRequest(
                        expected_version=op.expected_version,
                        product_id=uuid.UUID(op.payload["product_id"]),
                        quantity=Decimal(str(op.payload["quantity"])),
                        discount_amount=Decimal(str(op.payload.get("discount_amount", "0.00"))),
                        device_id=payload.device_id,
                        reason="offline_sync_add",
                    ),
                    idempotency_key=f"offline:{op.operation_id}",
                )
            elif op.op_type == "APPROVE":
                await approve_transaction(
                    db,
                    tx_id=tx.id,
                    actor=actor,
                    payload=TransactionApproveRequest(
                        expected_version=op.expected_version,
                        device_id=payload.device_id,
                    ),
                )
            elif op.op_type == "ATTEST":
                await attest_transaction(
                    db,
                    tx_id=tx.id,
                    actor=actor,
                    session=session,
                    payload=TransactionAttestRequest(
                        basket_version=op.expected_version,
                        party=op.payload["party"],
                        device_id=payload.device_id,
                        client_signature=op.payload.get("client_signature"),
                    ),
                )
            tx = await _load_locked_tx(db, tx.id)
            db.add(
                OfflineOperationLog(
                    transaction_id=tx.id,
                    device_id=payload.device_id,
                    operation_id=op.operation_id,
                    sequence_num=op.sequence_num,
                    op_type=op.op_type,
                    status="APPLIED",
                    result_json={"new_version": tx.current_version},
                )
            )
            await db.commit()
            results.append(
                OfflineOpResult(
                    operation_id=op.operation_id,
                    sequence_num=op.sequence_num,
                    status="APPLIED",
                    detail=f"Applied cleanly; server version now {tx.current_version}.",
                )
            )
        except Exception as exc:
            await db.rollback()
            tx = await _load_locked_tx(db, tx_id)
            db.add(
                OfflineOperationLog(
                    transaction_id=tx.id,
                    device_id=payload.device_id,
                    operation_id=op.operation_id,
                    sequence_num=op.sequence_num,
                    op_type=op.op_type,
                    status="CONFLICT",
                    result_json={"error": str(exc)},
                )
            )
            await db.commit()
            results.append(
                OfflineOpResult(
                    operation_id=op.operation_id,
                    sequence_num=op.sequence_num,
                    status="CONFLICT",
                    detail=str(exc),
                )
            )

    final_tx = await get_transaction(db, tx_id=tx_id, actor=actor)
    return OfflineSyncResponse(transaction=TransactionRead.model_validate(final_tx), results=results)


async def list_transaction_events(
    db: AsyncSession,
    *,
    tx_id: uuid.UUID,
    actor: User,
    since_seq: int = 0,
) -> List[TransactionEvent]:
    await get_transaction(db, tx_id=tx_id, actor=actor)
    stmt = (
        select(TransactionEvent)
        .where(TransactionEvent.transaction_id == tx_id, TransactionEvent.seq_num > since_seq)
        .order_by(TransactionEvent.seq_num.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def list_shop_transactions(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    state: Optional[TransactionState] = None,
    fulfillment_type: Optional[str] = None,
    sort: str = "newest",
    limit: int = 50,
    offset: int = 0,
) -> tuple[List[Transaction], int]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    filters = [Transaction.shop_id == shop_id]
    if state is not None:
        filters.append(Transaction.state == state)
    if fulfillment_type:
        filters.append(Transaction.fulfillment_type == fulfillment_type)

    total = int((await db.execute(select(func.count(Transaction.id)).where(*filters))).scalar_one())
    if sort == "oldest":
        order_col = Transaction.created_at.asc()
    elif sort == "total_desc":
        order_col = Transaction.total_amount.desc()
    else:
        order_col = Transaction.created_at.desc()

    items = list((await db.execute(select(Transaction).where(*filters).order_by(order_col).limit(limit).offset(offset))).scalars().all())
    return items, total


async def list_customer_orders(
    db: AsyncSession,
    *,
    actor: User,
    shop_id: Optional[uuid.UUID] = None,
    state: Optional[TransactionState] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[List[Dict[str, Any]], int]:
    from app.modules.logistics.models import DeliveryOrder

    participant_tx_ids = select(TransactionParticipant.transaction_id).where(
        TransactionParticipant.user_id == actor.id,
        TransactionParticipant.party_role == "CUSTOMER",
        TransactionParticipant.is_active.is_(True),
    )
    filters = [
        or_(
            Transaction.customer_user_id == actor.id,
            Transaction.created_by_user_id == actor.id,
            Transaction.id.in_(participant_tx_ids),
        )
    ]
    if shop_id is not None:
        filters.append(Transaction.shop_id == shop_id)
    if state is not None:
        filters.append(Transaction.state == state)

    total = int((await db.execute(select(func.count(Transaction.id)).where(*filters))).scalar_one())
    txs = list(
        (
            await db.execute(
                select(Transaction).where(*filters).order_by(Transaction.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    if not txs:
        return [], total

    shop_ids = list({t.shop_id for t in txs})
    tx_ids = [t.id for t in txs]

    shops_map = {
        s.id: s.name
        for s in (await db.execute(select(Shop).where(Shop.id.in_(shop_ids)))).scalars().all()
    }
    payments = list(
        (await db.execute(select(Payment).where(Payment.transaction_id.in_(tx_ids)).order_by(Payment.created_at.desc())))
        .scalars()
        .all()
    )
    pay_map: Dict[uuid.UUID, Payment] = {}
    for p in payments:
        pay_map.setdefault(p.transaction_id, p)

    deliveries = list(
        (await db.execute(select(DeliveryOrder).where(DeliveryOrder.transaction_id.in_(tx_ids)).order_by(DeliveryOrder.created_at.desc())))
        .scalars()
        .all()
    )
    deliv_map: Dict[uuid.UUID, DeliveryOrder] = {}
    for d in deliveries:
        deliv_map.setdefault(d.transaction_id, d)

    settings = get_settings()
    out: List[Dict[str, Any]] = []
    for t in txs:
        pay = pay_map.get(t.id)
        deliv = deliv_map.get(t.id)
        out.append(
            {
                "id": t.id,
                "shop_id": t.shop_id,
                "shop_name": shops_map.get(t.shop_id, "Neighbourhood Shop"),
                "state": t.state,
                "fulfillment_type": t.fulfillment_type,
                "delivery_address": t.delivery_address,
                "subtotal_amount": t.subtotal_amount,
                "tax_amount": t.tax_amount,
                "discount_amount": t.discount_amount,
                "total_amount": t.total_amount,
                "currency": t.currency,
                "created_at": t.created_at,
                "committed_at": t.committed_at,
                "cancelled_at": t.cancelled_at,
                "payment_status": pay.status.value if pay else None,
                "delivery_id": deliv.id if deliv else None,
                "delivery_status": deliv.status.value if deliv else None,
                "estimated_arrival_at": deliv.estimated_arrival_at if deliv else None,
                "delivery_otp_preview": settings.otp_dev_fixed_code
                if (deliv and settings.otp_dev_mode and settings.otp_dev_fixed_code and deliv.otp_verified_at is None)
                else None,
                "items": t.items,
            }
        )
    return out, total

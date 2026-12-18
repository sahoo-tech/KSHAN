"""Multi-source payment orchestration, webhook verification, reconciliation, and refund services."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.event_bus import event_bus
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.core.idempotency import get_idempotent_response, save_idempotent_response
from app.core.permissions import get_shop_role_for_user, verify_shop_roles
from app.modules.audit.service import record_audit
from app.modules.auth.models import User, UserRole
from app.modules.payments.models import (
    ComponentStatus,
    Payment,
    PaymentComponent,
    PaymentMethod,
    PaymentStatus,
    PaymentWebhookEvent,
    Refund,
)
from app.modules.payments.providers import get_payment_provider
from app.modules.payments.schemas import (
    PaymentConfirmRequest,
    PaymentInitiateRequest,
    PaymentRead,
    RefundCreateRequest,
    RefundRead,
)
from app.modules.shops.models import CustomerProfile, Shop
from app.modules.transactions.models import Transaction, TransactionEvent
from app.modules.transactions.state_machine import TransactionState, ensure_valid_transition


def _sync_payment_status(payment: Payment, tx: Transaction) -> None:
    settled = sum(
        (
            Decimal(c.amount)
            for c in payment.components
            if c.status in (ComponentStatus.CAPTURED, ComponentStatus.AUTHORIZED)
        ),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))
    payment.settled_amount = settled
    any_failed = any(c.status == ComponentStatus.FAILED for c in payment.components)

    if settled >= Decimal(payment.total_due) and Decimal(payment.total_due) > 0:
        payment.status = PaymentStatus.SETTLED
        if tx.state not in (TransactionState.COMMITTED, TransactionState.PAID):
            ensure_valid_transition(tx.state, TransactionState.PAID)
            tx.state = TransactionState.PAID
    elif settled > Decimal("0.00"):
        payment.status = PaymentStatus.PARTIALLY_PAID
        if tx.state not in (TransactionState.COMMITTED, TransactionState.PARTIALLY_PAID):
            ensure_valid_transition(tx.state, TransactionState.PARTIALLY_PAID)
            tx.state = TransactionState.PARTIALLY_PAID
    elif any_failed and all(c.status in (ComponentStatus.FAILED, ComponentStatus.CANCELLED) for c in payment.components):
        payment.status = PaymentStatus.FAILED
        if tx.state not in (TransactionState.COMMITTED, TransactionState.PAYMENT_FAILED):
            ensure_valid_transition(tx.state, TransactionState.PAYMENT_FAILED)
            tx.state = TransactionState.PAYMENT_FAILED
    else:
        payment.status = PaymentStatus.PENDING
        if tx.state not in (TransactionState.COMMITTED, TransactionState.PAYMENT_PENDING):
            ensure_valid_transition(tx.state, TransactionState.PAYMENT_PENDING)
            tx.state = TransactionState.PAYMENT_PENDING


async def initiate_payment(
    db: AsyncSession,
    *,
    actor: User,
    payload: PaymentInitiateRequest,
    idempotency_key: Optional[str] = None,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    scope = f"payment_init:{payload.transaction_id}:{actor.id}"
    cached = await get_idempotent_response(db, scope=scope, idempotency_key=idempotency_key, payload=payload.model_dump())
    if cached is not None:
        return cached

    tx = (
        await db.execute(select(Transaction).where(Transaction.id == payload.transaction_id).with_for_update())
    ).scalar_one_or_none()
    if tx is None:
        raise NotFoundError("Transaction not found.")

    role = await get_shop_role_for_user(db, shop_id=tx.shop_id, user=actor)
    if role is None or (role == UserRole.CUSTOMER and tx.customer_user_id != actor.id and tx.created_by_user_id != actor.id):
        raise AuthorizationError("Not authorized to initiate payment for this transaction.")

    if tx.state not in (
        TransactionState.APPROVED,
        TransactionState.PAYMENT_PENDING,
        TransactionState.PARTIALLY_PAID,
        TransactionState.PAYMENT_FAILED,
    ):
        raise ConflictError(
            f"Transaction must be APPROVED before initiating payment (current state: {tx.state.value}).",
            code="tx_not_approved_for_payment",
        )

    component_sum = sum((c.amount for c in payload.components), Decimal("0.00")).quantize(Decimal("0.01"))
    if component_sum != Decimal(tx.total_amount):
        raise ValidationError(
            f"Split payment components sum ({component_sum}) must equal transaction total ({tx.total_amount}).",
            code="payment_amount_mismatch",
        )

    shop = (await db.execute(select(Shop).where(Shop.id == tx.shop_id))).scalar_one()

    payment = Payment(
        shop_id=tx.shop_id,
        transaction_id=tx.id,
        idempotency_key=idempotency_key,
        total_due=tx.total_amount,
        settled_amount=Decimal("0.00"),
        currency=tx.currency,
        status=PaymentStatus.INITIATED,
    )
    db.add(payment)
    await db.flush()

    for comp_in in payload.components:
        if comp_in.method == PaymentMethod.UPI:
            provider = get_payment_provider(comp_in.provider)
            init_res = await provider.initiate_upi(
                amount=comp_in.amount,
                currency=tx.currency,
                transaction_id=str(tx.id),
                shop_name=shop.name,
            )
            comp = PaymentComponent(
                payment_id=payment.id,
                method=PaymentMethod.UPI,
                amount=comp_in.amount,
                status=ComponentStatus.PENDING,
                provider=init_res.provider,
                provider_ref=init_res.provider_ref,
                upi_intent_uri=init_res.upi_intent_uri,
                evidence_json=init_res.metadata or {},
            )
        elif comp_in.method == PaymentMethod.CASH:
            comp = PaymentComponent(
                payment_id=payment.id,
                method=PaymentMethod.CASH,
                amount=comp_in.amount,
                status=ComponentStatus.PENDING,
                provider="cash_counter",
                provider_ref=f"cash_{uuid.uuid4().hex[:12]}",
                evidence_json={"requires_shopkeeper_confirmation": True},
            )
        else:  # STORE_CREDIT
            if tx.customer_id is None:
                raise ValidationError("Store credit requires an identified shop customer profile.")
            cust = (
                await db.execute(select(CustomerProfile).where(CustomerProfile.id == tx.customer_id))
            ).scalar_one_or_none()
            if cust is None or not cust.store_credit_approved:
                raise AuthorizationError("Customer is not approved for store credit.", code="store_credit_unapproved")
            if (Decimal(cust.credit_balance) + comp_in.amount) > Decimal(cust.credit_limit):
                raise ConflictError("Store credit limit exceeded.", code="store_credit_limit_exceeded")
            comp = PaymentComponent(
                payment_id=payment.id,
                method=PaymentMethod.STORE_CREDIT,
                amount=comp_in.amount,
                status=ComponentStatus.AUTHORIZED,
                provider="shop_store_credit",
                provider_ref=f"cred_{uuid.uuid4().hex[:12]}",
                settled_at=datetime.now(timezone.utc),
                evidence_json={"customer_id": str(cust.id), "approved": True},
            )
        db.add(comp)

    await db.flush()
    await db.refresh(payment)
    _sync_payment_status(payment, tx)
    tx.last_event_seq += 1
    ev = TransactionEvent(
        transaction_id=tx.id,
        seq_num=tx.last_event_seq,
        event_type="PAYMENT_INITIATED",
        actor_id=actor.id,
        payload_json={"payment_id": str(payment.id), "status": payment.status.value},
    )
    db.add(ev)
    await record_audit(
        db,
        action="payment.initiate",
        resource_type="payment",
        resource_id=str(payment.id),
        actor_id=actor.id,
        shop_id=tx.shop_id,
        details={"total_due": str(payment.total_due), "components": len(payload.components)},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(payment)
    result = PaymentRead.model_validate(payment).model_dump(mode="json")
    await save_idempotent_response(db, scope=scope, idempotency_key=idempotency_key, payload=payload.model_dump(), response_body=result, status_code=201)
    await db.commit()
    await event_bus.broadcast(str(tx.id), {"event_type": "PAYMENT_INITIATED", "seq_num": ev.seq_num, "payment": result})
    return result


async def confirm_payment_component(
    db: AsyncSession,
    *,
    actor: User,
    payload: PaymentConfirmRequest,
    request_id: Optional[str] = None,
) -> Payment:
    payment = (
        await db.execute(select(Payment).where(Payment.id == payload.payment_id).with_for_update())
    ).scalar_one_or_none()
    if payment is None:
        raise NotFoundError("Payment not found.")

    role = await verify_shop_roles(
        db,
        shop_id=payment.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF],
    )
    comp = next((c for c in payment.components if c.id == payload.component_id), None)
    if comp is None:
        raise NotFoundError("Payment component not found.")

    if comp.status == ComponentStatus.CAPTURED:
        return payment

    if comp.method == PaymentMethod.UPI:
        # UPI cannot be confirmed purely on client screenshot/claim without provider verification or signed webhook
        if not payload.evidence_json.get("verified_provider_callback"):
            provider = get_payment_provider(comp.provider)
            status_str = await provider.verify_payment_status(comp.provider_ref or "")
            if status_str not in ("CAPTURED", "PAID", "SETTLED"):
                raise ConflictError(
                    "UPI payment requires signed webhook callback or provider settlement verification; client claims are rejected.",
                    code="upi_unverified",
                    details={"provider_status": status_str},
                )
    elif comp.method == PaymentMethod.CASH:
        if not payload.cash_received_by_shopkeeper or role not in (UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.PLATFORM_ADMIN):
            raise ValidationError("Cash settlement requires explicit shopkeeper receipt confirmation.")

    comp.status = ComponentStatus.CAPTURED
    comp.settled_at = datetime.now(timezone.utc)
    comp.evidence_json = {**comp.evidence_json, **payload.evidence_json, "confirmed_by": str(actor.id)}

    tx = (await db.execute(select(Transaction).where(Transaction.id == payment.transaction_id).with_for_update())).scalar_one()
    _sync_payment_status(payment, tx)
    tx.last_event_seq += 1
    db.add(
        TransactionEvent(
            transaction_id=tx.id,
            seq_num=tx.last_event_seq,
            event_type="PAYMENT_UPDATED",
            actor_id=actor.id,
            payload_json={"payment_id": str(payment.id), "payment_status": payment.status.value},
        )
    )
    await record_audit(
        db,
        action="payment.confirm_component",
        resource_type="payment_component",
        resource_id=str(comp.id),
        actor_id=actor.id,
        shop_id=payment.shop_id,
        details={"method": comp.method.value, "amount": str(comp.amount)},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(payment)
    return payment


async def process_payment_webhook(
    db: AsyncSession,
    *,
    provider_name: str,
    raw_body: bytes,
    signature: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    provider = get_payment_provider(provider_name)
    if not provider.verify_webhook_signature(raw_body, signature):
        raise AuthorizationError("Invalid webhook signature.", code="invalid_webhook_signature")

    event_id = str(payload.get("event_id") or "")
    provider_ref = str(payload.get("provider_ref") or "")
    event_status = str(payload.get("status") or "").upper()
    if not event_id or not provider_ref:
        raise ValidationError("Webhook payload must include event_id and provider_ref.")

    existing = (
        await db.execute(
            select(PaymentWebhookEvent).where(
                PaymentWebhookEvent.provider == provider.name,
                PaymentWebhookEvent.provider_event_id == event_id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return {"status": "duplicate_ignored", "event_id": event_id}

    comp = (
        await db.execute(select(PaymentComponent).where(PaymentComponent.provider_ref == provider_ref).with_for_update())
    ).scalar_one_or_none()
    if comp is None:
        raise NotFoundError("Payment component for provider_ref not found.", code="provider_ref_not_found")

    db.add(
        PaymentWebhookEvent(
            provider=provider.name,
            provider_event_id=event_id,
            provider_ref=provider_ref,
            event_status=event_status,
            payload_json=payload,
        )
    )

    payment = (
        await db.execute(select(Payment).where(Payment.id == comp.payment_id).with_for_update())
    ).scalar_one()
    tx = (await db.execute(select(Transaction).where(Transaction.id == payment.transaction_id).with_for_update())).scalar_one()

    if event_status in ("CAPTURED", "PAID", "SUCCESS"):
        comp.status = ComponentStatus.CAPTURED
        comp.settled_at = datetime.now(timezone.utc)
        comp.evidence_json = {**comp.evidence_json, "webhook_event_id": event_id, "verified_webhook": True}
    elif event_status in ("FAILED", "CANCELLED"):
        comp.status = ComponentStatus.FAILED
        comp.evidence_json = {**comp.evidence_json, "webhook_event_id": event_id, "failure_reason": payload.get("reason")}

    await db.flush()
    await db.refresh(payment)
    _sync_payment_status(payment, tx)
    tx.last_event_seq += 1
    ev = TransactionEvent(
        transaction_id=tx.id,
        seq_num=tx.last_event_seq,
        event_type="PAYMENT_WEBHOOK_PROCESSED",
        payload_json={"payment_id": str(payment.id), "status": payment.status.value, "event_id": event_id},
    )
    db.add(ev)
    await db.commit()
    await event_bus.broadcast(str(tx.id), {"event_type": "PAYMENT_WEBHOOK_PROCESSED", "seq_num": ev.seq_num, "status": payment.status.value})
    return {"status": "processed", "payment_id": str(payment.id), "payment_status": payment.status.value}


async def create_refund(
    db: AsyncSession,
    *,
    actor: User,
    payload: RefundCreateRequest,
    idempotency_key: Optional[str] = None,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    scope = f"refund:{payload.payment_id}"
    cached = await get_idempotent_response(db, scope=scope, idempotency_key=idempotency_key, payload=payload.model_dump())
    if cached is not None:
        return cached

    payment = (
        await db.execute(select(Payment).where(Payment.id == payload.payment_id).with_for_update())
    ).scalar_one_or_none()
    if payment is None:
        raise NotFoundError("Payment not found.")
    await verify_shop_roles(db, shop_id=payment.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])

    already_refunded = (
        await db.execute(select(func.coalesce(func.sum(Refund.amount), Decimal("0.00"))).where(Refund.payment_id == payment.id))
    ).scalar_one()
    remaining_refundable = (Decimal(payment.settled_amount) - Decimal(already_refunded)).quantize(Decimal("0.01"))
    if payload.amount > remaining_refundable:
        raise ConflictError(
            f"Refund amount ({payload.amount}) exceeds remaining refundable settled amount ({remaining_refundable}).",
            code="refund_exceeds_settled",
        )

    target_comp: Optional[PaymentComponent] = None
    if payload.payment_component_id:
        target_comp = next((c for c in payment.components if c.id == payload.payment_component_id), None)
        if target_comp is None:
            raise NotFoundError("Target payment component not found.")
        if target_comp.status != ComponentStatus.CAPTURED:
            raise ConflictError("Can only refund a captured payment component.")

    provider_refund_ref: Optional[str] = f"rfnd_{uuid.uuid4().hex[:12]}"
    if target_comp and target_comp.method == PaymentMethod.UPI and target_comp.provider_ref:
        provider = get_payment_provider(target_comp.provider)
        res = await provider.execute_refund(target_comp.provider_ref, payload.amount, payload.reason)
        provider_refund_ref = res.provider_refund_ref

    refund = Refund(
        shop_id=payment.shop_id,
        payment_id=payment.id,
        payment_component_id=payload.payment_component_id,
        transaction_id=payment.transaction_id,
        amount=payload.amount,
        reason=payload.reason,
        status="COMPLETED",
        provider_refund_ref=provider_refund_ref,
        idempotency_key=idempotency_key,
        created_by=actor.id,
    )
    db.add(refund)

    new_total_refunded = (Decimal(already_refunded) + payload.amount).quantize(Decimal("0.01"))
    tx = (await db.execute(select(Transaction).where(Transaction.id == payment.transaction_id).with_for_update())).scalar_one()
    if new_total_refunded >= Decimal(payment.settled_amount):
        payment.status = PaymentStatus.REFUNDED
        if target_comp:
            target_comp.status = ComponentStatus.REFUNDED
        if tx.state == TransactionState.COMMITTED:
            ensure_valid_transition(tx.state, TransactionState.REFUND_PENDING)
            tx.state = TransactionState.REFUND_PENDING
            ensure_valid_transition(tx.state, TransactionState.REFUNDED)
            tx.state = TransactionState.REFUNDED

    await record_audit(
        db,
        action="payment.refund",
        resource_type="refund",
        resource_id=str(refund.id),
        actor_id=actor.id,
        shop_id=payment.shop_id,
        details={"payment_id": str(payment.id), "amount": str(payload.amount)},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(refund)
    result = RefundRead.model_validate(refund).model_dump(mode="json")
    await save_idempotent_response(db, scope=scope, idempotency_key=idempotency_key, payload=payload.model_dump(), response_body=result, status_code=201)
    await db.commit()
    return result


async def reconcile_payments(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    transaction_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    stmt = select(Payment).where(Payment.shop_id == shop_id)
    if transaction_id:
        stmt = stmt.where(Payment.transaction_id == transaction_id)
    payments = list((await db.execute(stmt)).scalars().all())
    now = datetime.now(timezone.utc)
    discrepancies: List[Dict[str, Any]] = []
    for p in payments:
        captured_sum = sum(
            (Decimal(c.amount) for c in p.components if c.status in (ComponentStatus.CAPTURED, ComponentStatus.AUTHORIZED)),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))
        if captured_sum != Decimal(p.settled_amount):
            discrepancies.append(
                {
                    "payment_id": str(p.id),
                    "recorded_settled": str(p.settled_amount),
                    "computed_settled": str(captured_sum),
                }
            )
            p.settled_amount = captured_sum
        p.reconciled_at = now
    await db.commit()
    return {"checked_payments": len(payments), "discrepancies": discrepancies, "reconciled_at": now.isoformat()}

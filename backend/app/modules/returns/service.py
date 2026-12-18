"""Reverse logistics, return eligibility, condition inspection, and compensating ledger service."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import get_shop_role_for_user, verify_shop_roles
from app.modules.audit.service import record_audit
from app.modules.auth.models import User, UserRole
from app.modules.inventory.models import InventoryBalance, MovementType, StockMovement
from app.modules.inventory.service import receive_stock_in_tx
from app.modules.payments.models import Payment, Refund
from app.modules.products.models import Product
from app.modules.returns.models import (
    ItemCondition,
    ReturnItem,
    ReturnRequest,
    ReturnStatus,
    ReturnType,
)
from app.modules.returns.schemas import (
    ReturnCompleteRequest,
    ReturnCreateRequest,
    ReturnInspectRequest,
)
from app.modules.shops.models import CustomerProfile
from app.modules.transactions.models import Transaction, TransactionItem
from app.modules.transactions.state_machine import TransactionState


async def create_return_request(
    db: AsyncSession,
    *,
    actor: User,
    payload: ReturnCreateRequest,
    request_id: Optional[str] = None,
) -> ReturnRequest:
    tx = (
        await db.execute(select(Transaction).where(Transaction.id == payload.original_transaction_id))
    ).scalar_one_or_none()
    if tx is None:
        raise NotFoundError("Original transaction not found.")
    role = await get_shop_role_for_user(db, shop_id=tx.shop_id, user=actor)
    if role is None or (role == UserRole.CUSTOMER and tx.customer_user_id != actor.id and tx.created_by_user_id != actor.id):
        raise ValidationError("You cannot create a return for this transaction.")

    if tx.state not in (TransactionState.COMMITTED, TransactionState.RETURNED):
        raise ConflictError("Returns can only be requested against a COMMITTED transaction.")

    tx_items_map = {it.id: it for it in tx.items}
    ret = ReturnRequest(
        shop_id=tx.shop_id,
        original_transaction_id=tx.id,
        requested_by=actor.id,
        return_type=payload.return_type,
        status=ReturnStatus.REQUESTED,
        reason=payload.reason,
    )
    db.add(ret)
    await db.flush()

    computed_refund = Decimal("0.00")
    for req_item in payload.items:
        orig = tx_items_map.get(req_item.original_item_id)
        if orig is None:
            raise ValidationError(f"Item {req_item.original_item_id} does not belong to original transaction.")

        # Prevent returning more than originally purchased across non-rejected returns
        already_returned = (
            await db.execute(
                select(func.coalesce(func.sum(ReturnItem.quantity), Decimal("0.000")))
                .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
                .where(
                    ReturnItem.original_item_id == orig.id,
                    ReturnRequest.status != ReturnStatus.REJECTED,
                )
            )
        ).scalar_one()

        remaining_qty = (Decimal(orig.quantity) - Decimal(already_returned)).quantize(Decimal("0.001"))
        if req_item.quantity > remaining_qty:
            raise ConflictError(
                f"Return quantity ({req_item.quantity}) exceeds returnable quantity ({remaining_qty}) for '{orig.product_name_snapshot}'.",
                code="return_quantity_exceeded",
            )

        unit_effective = (Decimal(orig.line_total) / Decimal(orig.quantity)).quantize(Decimal("0.01"))
        computed_refund += (unit_effective * req_item.quantity).quantize(Decimal("0.01"))

        db.add(
            ReturnItem(
                return_request_id=ret.id,
                original_item_id=orig.id,
                product_id=orig.product_id,
                quantity=req_item.quantity,
            )
        )

    ret.refund_amount = computed_refund
    await record_audit(
        db,
        action="return.create",
        resource_type="return_request",
        resource_id=str(ret.id),
        actor_id=actor.id,
        shop_id=tx.shop_id,
        details={"original_tx_id": str(tx.id), "refund_amount": str(computed_refund)},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(ret)
    return ret


async def approve_return(db: AsyncSession, *, return_id: uuid.UUID, actor: User) -> ReturnRequest:
    ret = (
        await db.execute(select(ReturnRequest).where(ReturnRequest.id == return_id).with_for_update())
    ).scalar_one_or_none()
    if ret is None:
        raise NotFoundError("Return request not found.")
    await verify_shop_roles(db, shop_id=ret.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    if ret.status != ReturnStatus.REQUESTED:
        raise ConflictError(f"Return must be REQUESTED to approve (current: {ret.status.value}).")
    ret.status = ReturnStatus.APPROVED
    await db.commit()
    await db.refresh(ret)
    return ret


async def inspect_return(
    db: AsyncSession,
    *,
    return_id: uuid.UUID,
    actor: User,
    payload: ReturnInspectRequest,
) -> ReturnRequest:
    ret = (
        await db.execute(select(ReturnRequest).where(ReturnRequest.id == return_id).with_for_update())
    ).scalar_one_or_none()
    if ret is None:
        raise NotFoundError("Return request not found.")
    await verify_shop_roles(db, shop_id=ret.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    if ret.status not in (ReturnStatus.APPROVED, ReturnStatus.PICKUP_SCHEDULED, ReturnStatus.PICKED_UP):
        raise ConflictError(f"Return cannot be inspected in status {ret.status.value}.")

    items_map = {it.id: it for it in ret.items}
    for insp in payload.items:
        rit = items_map.get(insp.return_item_id)
        if rit is None:
            raise NotFoundError(f"Return item {insp.return_item_id} not found.")
        rit.condition = insp.condition
        # Non-resellable goods (DAMAGED, EXPIRED, DEFECTIVE) must NEVER restore sellable stock!
        rit.restock_approved = insp.condition == ItemCondition.RESELLABLE
        rit.inspection_notes = insp.inspection_notes

    ret.status = ReturnStatus.INSPECTED
    await db.commit()
    await db.refresh(ret)
    return ret


async def complete_return(
    db: AsyncSession,
    *,
    return_id: uuid.UUID,
    actor: User,
    payload: ReturnCompleteRequest,
    request_id: Optional[str] = None,
) -> ReturnRequest:
    ret = (
        await db.execute(select(ReturnRequest).where(ReturnRequest.id == return_id).with_for_update())
    ).scalar_one_or_none()
    if ret is None:
        raise NotFoundError("Return request not found.")
    await verify_shop_roles(db, shop_id=ret.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    if ret.status == ReturnStatus.COMPLETED:
        raise ConflictError("Return request is already completed.", code="duplicate_return_completion")
    if ret.status != ReturnStatus.INSPECTED:
        raise ConflictError("Return items must be inspected before completion.")

    # Restock ONLY RESELLABLE items; log damaged/expired separately without adding to available stock!
    for rit in ret.items:
        prod = (await db.execute(select(Product).where(Product.id == rit.product_id))).scalar_one()
        if rit.restock_approved and rit.condition == ItemCondition.RESELLABLE:
            await receive_stock_in_tx(
                db,
                shop_id=ret.shop_id,
                product_id=rit.product_id,
                quantity=rit.quantity,
                unit=prod.unit,
                actor_id=actor.id,
                source_event="return_resellable_restock",
                movement_type=MovementType.RETURN_RESTOCK,
                reference_type="return_request",
                reference_id=str(ret.id),
                physically_verified=True,
            )
        else:
            bal = (
                await db.execute(
                    select(InventoryBalance)
                    .where(InventoryBalance.shop_id == ret.shop_id, InventoryBalance.product_id == rit.product_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if bal is not None:
                bal.damaged_qty = (Decimal(bal.damaged_qty) + Decimal(rit.quantity)).quantize(Decimal("0.001"))
            db.add(
                StockMovement(
                    shop_id=ret.shop_id,
                    product_id=rit.product_id,
                    quantity=rit.quantity,
                    unit=prod.unit,
                    base_quantity=rit.quantity,
                    movement_type=MovementType.DAMAGED if rit.condition != ItemCondition.EXPIRED else MovementType.EXPIRED,
                    source_event="return_non_resellable",
                    actor_id=actor.id,
                    reference_type="return_request",
                    reference_id=str(ret.id),
                    confidence_flag="VERIFIED",
                    notes=f"Non-resellable return condition: {rit.condition.value if rit.condition else 'UNKNOWN'}",
                )
            )

    tx = (
        await db.execute(select(Transaction).where(Transaction.id == ret.original_transaction_id).with_for_update())
    ).scalar_one()

    if payload.settlement_mode == "REFUND" and Decimal(ret.refund_amount) > Decimal("0.00"):
        payment = (
            await db.execute(
                select(Payment).where(Payment.transaction_id == tx.id).order_by(Payment.created_at.desc()).limit(1)
            )
        ).scalar_one_or_none()
        if payment is not None:
            refund = Refund(
                shop_id=ret.shop_id,
                payment_id=payment.id,
                transaction_id=tx.id,
                amount=min(Decimal(ret.refund_amount), Decimal(payment.settled_amount)),
                reason=f"Return {ret.id}: {ret.reason}",
                status="COMPLETED",
                provider_refund_ref=f"ret_rfnd_{uuid.uuid4().hex[:10]}",
                created_by=actor.id,
            )
            db.add(refund)
            await db.flush()
            ret.refund_id = refund.id
    elif payload.settlement_mode == "STORE_CREDIT" and tx.customer_id is not None:
        cust = (
            await db.execute(select(CustomerProfile).where(CustomerProfile.id == tx.customer_id).with_for_update())
        ).scalar_one_or_none()
        if cust is not None:
            cust.credit_balance = max(
                Decimal("0.00"), (Decimal(cust.credit_balance) - Decimal(ret.refund_amount)).quantize(Decimal("0.01"))
            )
            ret.store_credit_issued = ret.refund_amount

    if ret.return_type == ReturnType.EXCHANGE:
        tx.state = TransactionState.EXCHANGED
    else:
        tx.state = TransactionState.RETURNED

    ret.status = ReturnStatus.COMPLETED
    ret.completed_at = datetime.now(timezone.utc)
    await record_audit(
        db,
        action="return.complete",
        resource_type="return_request",
        resource_id=str(ret.id),
        actor_id=actor.id,
        shop_id=ret.shop_id,
        details={"settlement_mode": payload.settlement_mode, "refund_amount": str(ret.refund_amount)},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(ret)
    return ret


async def list_shop_returns(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    status: Optional[ReturnStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[ReturnRequest], int]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    filters = [ReturnRequest.shop_id == shop_id]
    if status is not None:
        filters.append(ReturnRequest.status == status)
    total = int((await db.execute(select(func.count(ReturnRequest.id)).where(*filters))).scalar_one())
    rows = list(
        (
            await db.execute(
                select(ReturnRequest).where(*filters).order_by(ReturnRequest.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return rows, total


async def list_customer_returns(
    db: AsyncSession,
    *,
    actor: User,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[ReturnRequest], int]:
    filters = [ReturnRequest.requested_by == actor.id]
    total = int((await db.execute(select(func.count(ReturnRequest.id)).where(*filters))).scalar_one())
    rows = list(
        (
            await db.execute(
                select(ReturnRequest).where(*filters).order_by(ReturnRequest.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return rows, total

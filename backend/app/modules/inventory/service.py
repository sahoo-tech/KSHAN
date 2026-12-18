"""Inventory management service with row-level concurrency protection and immutable movement ledger."""
from __future__ import annotations

import asyncio
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import verify_shop_roles
from app.modules.audit.service import record_audit
from app.modules.auth.models import User, UserRole
from app.modules.inventory.models import InventoryBalance, MovementType, StockMovement
from app.modules.inventory.schemas import (
    InventoryBalanceRead,
    StockAdjustRequest,
    StockCountRequest,
    StockReceiveRequest,
    StockReserveRequest,
)
from app.modules.products.models import Product
from app.modules.products.units import convert_quantity, normalize_unit
from app.modules.shops.models import Shop


async def _get_locked_balance_and_product(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
) -> tuple[InventoryBalance, Product, Shop]:
    shop = (await db.execute(select(Shop).where(Shop.id == shop_id))).scalar_one_or_none()
    if shop is None:
        raise NotFoundError("Shop not found.", code="shop_not_found")
    product = (
        await db.execute(select(Product).where(Product.id == product_id, Product.shop_id == shop_id))
    ).scalar_one_or_none()
    if product is None:
        raise NotFoundError("Product not found in this shop.", code="product_not_found")

    stmt = (
        select(InventoryBalance)
        .where(InventoryBalance.shop_id == shop_id, InventoryBalance.product_id == product_id)
        .with_for_update()
    )
    balance = (await db.execute(stmt)).scalar_one_or_none()
    if balance is None:
        balance = InventoryBalance(shop_id=shop_id, product_id=product_id)
        db.add(balance)
        await db.flush()
    return balance, product, shop


def _to_product_qty(quantity: Decimal, unit: Optional[str], product: Product) -> tuple[Decimal, str]:
    used_unit = normalize_unit(unit or product.unit)
    if used_unit == normalize_unit(product.unit):
        return quantity.quantize(Decimal("0.001")), used_unit
    converted = convert_quantity(quantity, used_unit, product.unit)
    return converted, used_unit


async def receive_stock_in_tx(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    quantity: Decimal,
    unit: Optional[str],
    actor_id: Optional[uuid.UUID],
    source_event: str,
    movement_type: MovementType = MovementType.INTAKE,
    reference_type: Optional[str] = None,
    reference_id: Optional[str] = None,
    notes: Optional[str] = None,
    physically_verified: bool = True,
) -> tuple[InventoryBalance, StockMovement]:
    balance, product, _shop = await _get_locked_balance_and_product(db, shop_id=shop_id, product_id=product_id)
    base_qty, used_unit = _to_product_qty(quantity, unit, product)

    balance.on_hand_qty = (Decimal(balance.on_hand_qty) + base_qty).quantize(Decimal("0.001"))
    if physically_verified:
        balance.last_verified_at = datetime.now(timezone.utc)
    else:
        balance.unverified_movements_count += 1

    movement = StockMovement(
        shop_id=shop_id,
        product_id=product_id,
        quantity=quantity,
        unit=used_unit,
        base_quantity=base_qty,
        movement_type=movement_type,
        source_event=source_event,
        actor_id=actor_id,
        reference_type=reference_type,
        reference_id=reference_id,
        confidence_flag="VERIFIED" if physically_verified else "UNVERIFIED",
        notes=notes,
    )
    db.add(movement)
    await db.flush()
    return balance, movement


_PRODUCT_LOCKS: Dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


def _product_lock(shop_id: uuid.UUID, product_id: uuid.UUID) -> asyncio.Lock:
    return _PRODUCT_LOCKS[f"{shop_id}:{product_id}"]


async def reserve_stock_in_tx(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    quantity: Decimal,
    unit: Optional[str],
    actor_id: Optional[uuid.UUID],
    reference_type: str,
    reference_id: str,
) -> tuple[InventoryBalance, StockMovement]:
    balance, product, shop = await _get_locked_balance_and_product(db, shop_id=shop_id, product_id=product_id)
    base_qty, used_unit = _to_product_qty(quantity, unit, product)
    available = balance.available_qty

    if not shop.allow_negative_stock and available < base_qty:
        raise ConflictError(
            f"Insufficient available stock for '{product.name}': available={available}, requested={base_qty}.",
            code="insufficient_stock",
            details={"product_id": str(product_id), "available": str(available), "requested": str(base_qty)},
        )

    if not shop.allow_negative_stock:
        upd = await db.execute(
            update(InventoryBalance)
            .where(
                InventoryBalance.id == balance.id,
                (InventoryBalance.on_hand_qty - InventoryBalance.reserved_qty) >= base_qty,
            )
            .values(reserved_qty=InventoryBalance.reserved_qty + base_qty)
        )
        if upd.rowcount == 0:
            raise ConflictError(
                f"Concurrent stock conflict for '{product.name}'; insufficient available stock.",
                code="insufficient_stock",
            )
        await db.refresh(balance)
    else:
        balance.reserved_qty = (Decimal(balance.reserved_qty) + base_qty).quantize(Decimal("0.001"))

    movement = StockMovement(
        shop_id=shop_id,
        product_id=product_id,
        quantity=quantity,
        unit=used_unit,
        base_quantity=base_qty,
        movement_type=MovementType.RESERVATION,
        source_event="stock_reservation",
        actor_id=actor_id,
        reference_type=reference_type,
        reference_id=reference_id,
        confidence_flag="VERIFIED",
    )
    db.add(movement)
    await db.flush()
    return balance, movement


async def release_stock_in_tx(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    quantity: Decimal,
    unit: Optional[str],
    actor_id: Optional[uuid.UUID],
    reference_type: str,
    reference_id: str,
) -> tuple[InventoryBalance, StockMovement]:
    balance, product, _shop = await _get_locked_balance_and_product(db, shop_id=shop_id, product_id=product_id)
    base_qty, used_unit = _to_product_qty(quantity, unit, product)
    release_qty = min(Decimal(balance.reserved_qty), base_qty).quantize(Decimal("0.001"))
    balance.reserved_qty = (Decimal(balance.reserved_qty) - release_qty).quantize(Decimal("0.001"))

    movement = StockMovement(
        shop_id=shop_id,
        product_id=product_id,
        quantity=-quantity,
        unit=used_unit,
        base_quantity=-release_qty,
        movement_type=MovementType.RELEASE,
        source_event="stock_release",
        actor_id=actor_id,
        reference_type=reference_type,
        reference_id=reference_id,
        confidence_flag="VERIFIED",
    )
    db.add(movement)
    await db.flush()
    return balance, movement


async def deduct_stock_for_sale_in_tx(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    quantity: Decimal,
    unit: Optional[str],
    actor_id: Optional[uuid.UUID],
    transaction_id: str,
    from_reservation: bool = True,
) -> tuple[InventoryBalance, StockMovement]:
    """Convert reserved stock (or available stock) into final sale deduction inside a locked DB transaction."""
    balance, product, shop = await _get_locked_balance_and_product(db, shop_id=shop_id, product_id=product_id)
    base_qty, used_unit = _to_product_qty(quantity, unit, product)

    if from_reservation and Decimal(balance.reserved_qty) >= base_qty:
        balance.reserved_qty = (Decimal(balance.reserved_qty) - base_qty).quantize(Decimal("0.001"))
    elif not shop.allow_negative_stock and balance.available_qty < base_qty:
        raise ConflictError(
            f"Insufficient stock to finalize sale for '{product.name}'.",
            code="insufficient_stock_commit",
            details={"product_id": str(product_id), "available": str(balance.available_qty), "requested": str(base_qty)},
        )

    new_on_hand = (Decimal(balance.on_hand_qty) - base_qty).quantize(Decimal("0.001"))
    if not shop.allow_negative_stock and new_on_hand < Decimal("0"):
        raise ConflictError(
            f"Negative inventory blocked for '{product.name}'.",
            code="negative_stock_blocked",
        )
    balance.on_hand_qty = new_on_hand

    movement = StockMovement(
        shop_id=shop_id,
        product_id=product_id,
        quantity=-quantity,
        unit=used_unit,
        base_quantity=-base_qty,
        movement_type=MovementType.SALE_DEDUCTION,
        source_event="transaction_commit",
        actor_id=actor_id,
        reference_type="transaction",
        reference_id=transaction_id,
        confidence_flag="VERIFIED",
    )
    db.add(movement)
    await db.flush()
    return balance, movement


async def receive_stock(
    db: AsyncSession,
    *,
    actor: User,
    payload: StockReceiveRequest,
    request_id: Optional[str] = None,
) -> InventoryBalance:
    await verify_shop_roles(db, shop_id=payload.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    balance, movement = await receive_stock_in_tx(
        db,
        shop_id=payload.shop_id,
        product_id=payload.product_id,
        quantity=payload.quantity,
        unit=payload.unit,
        actor_id=actor.id,
        source_event=payload.source_event,
        reference_type=payload.reference_type,
        reference_id=payload.reference_id,
        notes=payload.notes,
        physically_verified=payload.physically_verified,
    )
    await record_audit(
        db,
        action="inventory.receive",
        resource_type="inventory_balance",
        resource_id=str(balance.id),
        actor_id=actor.id,
        shop_id=payload.shop_id,
        details={"movement_id": str(movement.id), "base_quantity": str(movement.base_quantity)},
        request_id=request_id,
    )
    await db.commit()
    return balance


async def adjust_stock(
    db: AsyncSession,
    *,
    actor: User,
    payload: StockAdjustRequest,
    request_id: Optional[str] = None,
) -> InventoryBalance:
    await verify_shop_roles(db, shop_id=payload.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    balance, product, shop = await _get_locked_balance_and_product(
        db, shop_id=payload.shop_id, product_id=payload.product_id
    )
    delta_abs, used_unit = _to_product_qty(abs(payload.quantity_delta), payload.unit, product)
    signed_delta = delta_abs if payload.quantity_delta > 0 else -delta_abs

    new_on_hand = (Decimal(balance.on_hand_qty) + signed_delta).quantize(Decimal("0.001"))
    if not shop.allow_negative_stock and new_on_hand < Decimal(balance.reserved_qty):
        raise ConflictError(
            "Adjustment would drop on-hand stock below active reservations or zero.",
            code="negative_stock_blocked",
        )
    balance.on_hand_qty = new_on_hand
    if payload.movement_type == MovementType.DAMAGED and signed_delta < 0:
        balance.damaged_qty = (Decimal(balance.damaged_qty) + abs(signed_delta)).quantize(Decimal("0.001"))
    balance.unverified_movements_count += 1

    movement = StockMovement(
        shop_id=payload.shop_id,
        product_id=payload.product_id,
        quantity=payload.quantity_delta,
        unit=used_unit,
        base_quantity=signed_delta,
        movement_type=payload.movement_type,
        source_event="manual_adjustment",
        actor_id=actor.id,
        confidence_flag="UNVERIFIED",
        notes=payload.reason,
    )
    db.add(movement)
    await record_audit(
        db,
        action="inventory.adjust",
        resource_type="inventory_balance",
        resource_id=str(balance.id),
        actor_id=actor.id,
        shop_id=payload.shop_id,
        details={"delta": str(signed_delta), "type": payload.movement_type.value, "reason": payload.reason},
        request_id=request_id,
    )
    await db.commit()
    return balance


async def reserve_stock(
    db: AsyncSession,
    *,
    actor: User,
    payload: StockReserveRequest,
) -> InventoryBalance:
    await verify_shop_roles(
        db,
        shop_id=payload.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.CUSTOMER],
    )
    async with _product_lock(payload.shop_id, payload.product_id):
        balance, _ = await reserve_stock_in_tx(
            db,
            shop_id=payload.shop_id,
            product_id=payload.product_id,
            quantity=payload.quantity,
            unit=payload.unit,
            actor_id=actor.id,
            reference_type=payload.reference_type,
            reference_id=payload.reference_id,
        )
        await db.commit()
    return balance


async def release_stock(
    db: AsyncSession,
    *,
    actor: User,
    payload: StockReserveRequest,
) -> InventoryBalance:
    await verify_shop_roles(
        db,
        shop_id=payload.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.CUSTOMER],
    )
    balance, _ = await release_stock_in_tx(
        db,
        shop_id=payload.shop_id,
        product_id=payload.product_id,
        quantity=payload.quantity,
        unit=payload.unit,
        actor_id=actor.id,
        reference_type=payload.reference_type,
        reference_id=payload.reference_id,
    )
    await db.commit()
    return balance


async def record_stock_count(
    db: AsyncSession,
    *,
    actor: User,
    payload: StockCountRequest,
    request_id: Optional[str] = None,
) -> InventoryBalance:
    await verify_shop_roles(db, shop_id=payload.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    balance, product, _shop = await _get_locked_balance_and_product(
        db, shop_id=payload.shop_id, product_id=payload.product_id
    )
    counted_base, used_unit = _to_product_qty(payload.counted_quantity, payload.unit, product)
    if counted_base < Decimal(balance.reserved_qty):
        raise ConflictError(
            "Counted stock is lower than active reservations; release reservations first.",
            code="count_below_reserved",
        )
    diff = (counted_base - Decimal(balance.on_hand_qty)).quantize(Decimal("0.001"))
    balance.on_hand_qty = counted_base

    if payload.camera_uncertainty:
        confidence_flag = "ESTIMATED_CAMERA"
        balance.unverified_movements_count += 1
    else:
        confidence_flag = "VERIFIED"
        balance.last_verified_at = datetime.now(timezone.utc)
        balance.unverified_movements_count = 0

    movement = StockMovement(
        shop_id=payload.shop_id,
        product_id=payload.product_id,
        quantity=diff,
        unit=used_unit,
        base_quantity=diff,
        movement_type=MovementType.STOCK_COUNT,
        source_event="physical_stock_count" if not payload.camera_uncertainty else "camera_estimated_count",
        actor_id=actor.id,
        confidence_flag=confidence_flag,
        notes=payload.notes,
    )
    db.add(movement)
    await record_audit(
        db,
        action="inventory.stock_count",
        resource_type="inventory_balance",
        resource_id=str(balance.id),
        actor_id=actor.id,
        shop_id=payload.shop_id,
        details={"counted": str(counted_base), "variance": str(diff), "confidence": confidence_flag},
        request_id=request_id,
    )
    await db.commit()
    return balance


async def list_shop_inventory(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
) -> List[InventoryBalance]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    stmt = select(InventoryBalance).where(InventoryBalance.shop_id == shop_id)
    return list((await db.execute(stmt)).scalars().all())


async def list_discrepancies(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
) -> List[InventoryBalanceRead]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    stmt = select(InventoryBalance).where(InventoryBalance.shop_id == shop_id)
    balances = list((await db.execute(stmt)).scalars().all())
    flagged = [
        b
        for b in balances
        if b.unverified_movements_count > 0
        or b.last_verified_at is None
        or Decimal(b.on_hand_qty) <= Decimal(b.reorder_threshold)
        or Decimal(b.damaged_qty) > Decimal("0")
    ]
    return [InventoryBalanceRead.model_validate(b) for b in flagged]

"""Outbound logistics, fulfillment, delivery assignment, active GPS tracking, and OTP handover service."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.core.permissions import get_shop_role_for_user, verify_shop_roles
from app.core.security import generate_numeric_otp, hash_secret_code, verify_secret_code
from app.modules.audit.service import record_audit
from app.modules.auth.models import User, UserRole
from app.modules.documents.storage import get_storage_adapter
from app.modules.logistics.models import (
    DeliveryAgent,
    DeliveryLocationLog,
    DeliveryOrder,
    DeliveryStatus,
)
from app.modules.logistics.routing import StopNode, get_road_router, get_route_optimizer
from app.modules.logistics.schemas import (
    DeliveryAgentRegister,
    DeliveryAssignRequest,
    DeliveryCompleteRequest,
    DeliveryCreateRequest,
    DeliveryExceptionRequest,
    DeliveryLocationUpdate,
    DeliveryOrderRead,
    RouteOptimizeRequest,
)
from app.modules.shops.models import Shop
from app.modules.transactions.models import Transaction
from app.modules.transactions.state_machine import TransactionState

_ACTIVE_GPS_STATES = {
    DeliveryStatus.ASSIGNED,
    DeliveryStatus.ACCEPTED,
    DeliveryStatus.PICKED_UP,
    DeliveryStatus.IN_TRANSIT,
    DeliveryStatus.ARRIVED,
}


async def register_delivery_agent(
    db: AsyncSession,
    *,
    actor: User,
    payload: DeliveryAgentRegister,
) -> DeliveryAgent:
    await verify_shop_roles(db, shop_id=payload.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.DELIVERY_AGENT])
    target_user = actor
    if payload.user_phone:
        found = (await db.execute(select(User).where(User.phone == payload.user_phone))).scalar_one_or_none()
        if found is None:
            raise NotFoundError("Delivery user phone is not registered.")
        target_user = found

    existing = (
        await db.execute(
            select(DeliveryAgent).where(
                DeliveryAgent.shop_id == payload.shop_id,
                DeliveryAgent.user_id == target_user.id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.vehicle_type = payload.vehicle_type
        existing.capacity_kg = payload.capacity_kg
        existing.is_available = True
        agent = existing
    else:
        agent = DeliveryAgent(
            user_id=target_user.id,
            shop_id=payload.shop_id,
            vehicle_type=payload.vehicle_type,
            capacity_kg=payload.capacity_kg,
            max_concurrent_orders=payload.max_concurrent_orders,
            current_lat=payload.current_lat,
            current_lng=payload.current_lng,
            last_location_at=datetime.now(timezone.utc) if payload.current_lat is not None else None,
        )
        db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return agent


async def create_delivery_order(
    db: AsyncSession,
    *,
    actor: User,
    payload: DeliveryCreateRequest,
    request_id: Optional[str] = None,
) -> DeliveryOrderRead:
    tx = (await db.execute(select(Transaction).where(Transaction.id == payload.transaction_id))).scalar_one_or_none()
    if tx is None:
        raise NotFoundError("Transaction not found.")
    await verify_shop_roles(
        db,
        shop_id=tx.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.CUSTOMER],
    )
    if tx.state != TransactionState.COMMITTED:
        raise ConflictError("Delivery order can only be created for a COMMITTED transaction.")

    settings = get_settings()
    otp_code = settings.otp_dev_fixed_code if (settings.otp_dev_mode and settings.otp_dev_fixed_code) else generate_numeric_otp(6)

    picking_list = [
        {
            "product_id": str(it.product_id),
            "name": it.product_name_snapshot,
            "quantity": str(it.quantity),
            "unit": it.unit_snapshot,
            "picked": False,
        }
        for it in tx.items
    ]

    order = DeliveryOrder(
        shop_id=tx.shop_id,
        transaction_id=tx.id,
        customer_user_id=tx.customer_user_id,
        status=DeliveryStatus.CREATED,
        delivery_address=payload.delivery_address,
        destination_lat=payload.destination_lat,
        destination_lng=payload.destination_lng,
        deadline_at=payload.deadline_at,
        weight_kg=payload.weight_kg,
        picking_list_json=picking_list,
        customer_otp_hash=hash_secret_code(otp_code),
    )
    db.add(order)
    await db.flush()
    await record_audit(
        db,
        action="delivery.create",
        resource_type="delivery_order",
        resource_id=str(order.id),
        actor_id=actor.id,
        shop_id=tx.shop_id,
        details={"transaction_id": str(tx.id)},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(order)
    out = DeliveryOrderRead.model_validate(order)
    if settings.otp_dev_mode:
        out.dev_otp_preview = otp_code
    return out


async def advance_fulfillment(
    db: AsyncSession,
    *,
    delivery_id: uuid.UUID,
    actor: User,
    target_status: DeliveryStatus,
    packing_verified: Optional[bool] = None,
) -> DeliveryOrder:
    order = (
        await db.execute(select(DeliveryOrder).where(DeliveryOrder.id == delivery_id).with_for_update())
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Delivery order not found.")
    await verify_shop_roles(db, shop_id=order.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])

    if target_status == DeliveryStatus.PICKING:
        order.picking_list_json = [{**item, "picked": True} for item in (order.picking_list_json or [])]
    if packing_verified is not None:
        order.packing_verified = packing_verified
    order.status = target_status
    await db.commit()
    await db.refresh(order)
    return order


async def assign_delivery(
    db: AsyncSession,
    *,
    delivery_id: uuid.UUID,
    actor: User,
    payload: DeliveryAssignRequest,
) -> DeliveryOrder:
    order = (
        await db.execute(select(DeliveryOrder).where(DeliveryOrder.id == delivery_id).with_for_update())
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Delivery order not found.")
    await verify_shop_roles(db, shop_id=order.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])

    shop = (await db.execute(select(Shop).where(Shop.id == order.shop_id))).scalar_one()
    router = get_road_router()

    if payload.agent_id is not None:
        chosen_agent = (
            await db.execute(
                select(DeliveryAgent).where(
                    DeliveryAgent.id == payload.agent_id,
                    DeliveryAgent.shop_id == order.shop_id,
                ).with_for_update()
            )
        ).scalar_one_or_none()
        if chosen_agent is None:
            raise NotFoundError("Delivery agent not found in shop.")
        if chosen_agent.capacity_kg < order.weight_kg:
            raise ConflictError("Delivery agent vehicle capacity insufficient for order weight.")
    else:
        candidates = list(
            (
                await db.execute(
                    select(DeliveryAgent).where(
                        DeliveryAgent.shop_id == order.shop_id,
                        DeliveryAgent.is_available.is_(True),
                    ).with_for_update()
                )
            )
            .scalars()
            .all()
        )
        eligible = [
            a for a in candidates if a.active_load < a.max_concurrent_orders and a.capacity_kg >= order.weight_kg
        ]
        if not eligible:
            raise ConflictError("No available delivery agent meets capacity and workload constraints.")

        shop_coords = (shop.latitude or 12.9716, shop.longitude or 77.5946)
        dest_coords = (order.destination_lat or shop_coords[0] + 0.01, order.destination_lng or shop_coords[1] + 0.01)

        best_score = float("inf")
        chosen_agent = eligible[0]
        for ag in eligible:
            ag_coords = (ag.current_lat or shop_coords[0], ag.current_lng or shop_coords[1])
            to_shop = await router.estimate_route(ag_coords, shop_coords)
            to_dest = await router.estimate_route(shop_coords, dest_coords)
            score = to_shop.duration_minutes + to_dest.duration_minutes + (ag.active_load * 8.0)
            if score < best_score:
                best_score = score
                chosen_agent = ag

    # Decrement previous agent if reassigning
    if order.assigned_agent_id and order.assigned_agent_id != chosen_agent.id:
        prev = (
            await db.execute(select(DeliveryAgent).where(DeliveryAgent.id == order.assigned_agent_id).with_for_update())
        ).scalar_one_or_none()
        if prev is not None:
            prev.active_load = max(0, prev.active_load - 1)

    if order.assigned_agent_id != chosen_agent.id:
        chosen_agent.active_load += 1
    order.assigned_agent_id = chosen_agent.id
    order.status = DeliveryStatus.ASSIGNED

    if shop.latitude is not None and shop.longitude is not None and order.destination_lat is not None and order.destination_lng is not None:
        est = await router.estimate_route((shop.latitude, shop.longitude), (order.destination_lat, order.destination_lng))
        order.estimated_arrival_at = datetime.now(timezone.utc) + timedelta(minutes=est.duration_minutes)

    await db.commit()
    await db.refresh(order)
    return order


async def _get_agent_for_order(db: AsyncSession, *, order: DeliveryOrder, actor: User) -> DeliveryAgent:
    if order.assigned_agent_id is None:
        raise ConflictError("No delivery agent assigned to this order.")
    agent = (await db.execute(select(DeliveryAgent).where(DeliveryAgent.id == order.assigned_agent_id))).scalar_one()
    role = await get_shop_role_for_user(db, shop_id=order.shop_id, user=actor)
    if agent.user_id != actor.id and role not in (UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.PLATFORM_ADMIN):
        raise AuthorizationError("Only the assigned delivery agent or shop manager can perform this action.")
    return agent


async def accept_or_reject_delivery(
    db: AsyncSession,
    *,
    delivery_id: uuid.UUID,
    actor: User,
    accept: bool,
    reason: Optional[str] = None,
) -> DeliveryOrder:
    order = (
        await db.execute(select(DeliveryOrder).where(DeliveryOrder.id == delivery_id).with_for_update())
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Delivery order not found.")
    agent = await _get_agent_for_order(db, order=order, actor=actor)
    if order.status != DeliveryStatus.ASSIGNED:
        raise ConflictError(f"Delivery must be ASSIGNED to respond (current: {order.status.value}).")

    if accept:
        order.status = DeliveryStatus.ACCEPTED
    else:
        agent.active_load = max(0, agent.active_load - 1)
        order.assigned_agent_id = None
        order.status = DeliveryStatus.READY_FOR_DISPATCH
        order.failure_reason = reason or "agent_rejected"
    await db.commit()
    await db.refresh(order)
    return order


async def update_delivery_location(
    db: AsyncSession,
    *,
    delivery_id: uuid.UUID,
    actor: User,
    payload: DeliveryLocationUpdate,
) -> Dict[str, Any]:
    order = (
        await db.execute(select(DeliveryOrder).where(DeliveryOrder.id == delivery_id).with_for_update())
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Delivery order not found.")
    if order.status not in _ACTIVE_GPS_STATES:
        raise ConflictError(
            "GPS location updates are only permitted while delivery is active.",
            code="delivery_not_active_for_gps",
        )
    agent = await _get_agent_for_order(db, order=order, actor=actor)

    now = datetime.now(timezone.utc)
    settings = get_settings()
    agent.current_lat = payload.latitude
    agent.current_lng = payload.longitude
    agent.last_location_at = now

    if order.status in (DeliveryStatus.ACCEPTED, DeliveryStatus.PICKED_UP):
        order.status = DeliveryStatus.IN_TRANSIT

    eta_minutes = None
    if order.destination_lat is not None and order.destination_lng is not None:
        est = await get_road_router().estimate_route(
            (payload.latitude, payload.longitude),
            (order.destination_lat, order.destination_lng),
        )
        eta_minutes = est.duration_minutes
        order.estimated_arrival_at = now + timedelta(minutes=eta_minutes)

    log = DeliveryLocationLog(
        delivery_order_id=order.id,
        agent_id=agent.id,
        device_id=payload.device_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        accuracy_meters=payload.accuracy_meters,
        recorded_at=now,
        expires_at=now + timedelta(hours=settings.location_retention_hours),
    )
    db.add(log)
    await db.commit()
    return {
        "delivery_id": str(order.id),
        "status": order.status.value,
        "eta_minutes": eta_minutes,
        "estimated_arrival_at": order.estimated_arrival_at.isoformat() if order.estimated_arrival_at else None,
    }


async def upload_delivery_proof(
    db: AsyncSession,
    *,
    delivery_id: uuid.UUID,
    actor: User,
    file_bytes: bytes,
    filename: str,
) -> DeliveryOrder:
    order = (
        await db.execute(select(DeliveryOrder).where(DeliveryOrder.id == delivery_id).with_for_update())
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Delivery order not found.")
    await _get_agent_for_order(db, order=order, actor=actor)
    storage = get_storage_adapter()
    key = await storage.save_bytes(prefix=f"delivery_proof/{order.shop_id}/{order.id}", filename=filename, data=file_bytes)
    order.proof_storage_key = key
    await db.commit()
    await db.refresh(order)
    return order


async def complete_delivery_with_otp(
    db: AsyncSession,
    *,
    delivery_id: uuid.UUID,
    actor: User,
    payload: DeliveryCompleteRequest,
) -> DeliveryOrder:
    order = (
        await db.execute(select(DeliveryOrder).where(DeliveryOrder.id == delivery_id).with_for_update())
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Delivery order not found.")
    agent = await _get_agent_for_order(db, order=order, actor=actor)
    if order.status in (DeliveryStatus.DELIVERED, DeliveryStatus.CANCELLED):
        raise ConflictError(f"Delivery is already {order.status.value}.")
    if not order.customer_otp_hash or not verify_secret_code(payload.otp_code, order.customer_otp_hash):
        order.attempts_count += 1
        await db.commit()
        raise ValidationError("Invalid customer handover OTP.", code="invalid_delivery_otp")

    now = datetime.now(timezone.utc)
    order.otp_verified_at = now
    order.completed_at = now
    order.status = DeliveryStatus.DELIVERED
    agent.active_load = max(0, agent.active_load - 1)

    handover_distance_km = None
    if (
        agent.current_lat is not None
        and agent.current_lng is not None
        and order.destination_lat is not None
        and order.destination_lng is not None
    ):
        est = await get_road_router().estimate_route(
            (agent.current_lat, agent.current_lng),
            (order.destination_lat, order.destination_lng),
        )
        handover_distance_km = est.road_distance_km

    await record_audit(
        db,
        action="delivery.complete_otp",
        resource_type="delivery_order",
        resource_id=str(order.id),
        actor_id=actor.id,
        shop_id=order.shop_id,
        details={"handover_road_distance_km": handover_distance_km, "proof_uploaded": bool(order.proof_storage_key)},
    )
    await db.commit()
    await db.refresh(order)
    return order


async def purge_expired_location_logs(db: AsyncSession) -> int:
    """Enforce location retention policy by deleting expired GPS breadcrumbs."""
    now = datetime.now(timezone.utc)
    res = await db.execute(delete(DeliveryLocationLog).where(DeliveryLocationLog.expires_at < now))
    await db.commit()
    return int(res.rowcount or 0)


async def report_delivery_exception(
    db: AsyncSession,
    *,
    delivery_id: uuid.UUID,
    actor: User,
    payload: DeliveryExceptionRequest,
) -> DeliveryOrder:
    order = (
        await db.execute(select(DeliveryOrder).where(DeliveryOrder.id == delivery_id).with_for_update())
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Delivery order not found.")
    agent = await _get_agent_for_order(db, order=order, actor=actor)
    order.attempts_count += 1
    order.status = DeliveryStatus.FAILED
    order.failure_reason = payload.reason
    agent.active_load = max(0, agent.active_load - 1)
    await db.commit()
    await db.refresh(order)
    return order


async def get_delivery_tracking(
    db: AsyncSession,
    *,
    delivery_id: uuid.UUID,
    actor: User,
) -> Dict[str, Any]:
    order = (await db.execute(select(DeliveryOrder).where(DeliveryOrder.id == delivery_id))).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Delivery order not found.")

    role = await get_shop_role_for_user(db, shop_id=order.shop_id, user=actor)
    is_assigned_agent = False
    if order.assigned_agent_id:
        ag = (await db.execute(select(DeliveryAgent).where(DeliveryAgent.id == order.assigned_agent_id))).scalar_one_or_none()
        if ag and ag.user_id == actor.id:
            is_assigned_agent = True

    is_order_customer = order.customer_user_id == actor.id
    if not (
        role in (UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.PLATFORM_ADMIN)
        or is_assigned_agent
        or is_order_customer
    ):
        raise AuthorizationError("Not authorized to access this delivery tracking info.")

    # Never expose agent GPS after delivery completes or cancels
    latest_loc = None
    if order.status in _ACTIVE_GPS_STATES:
        loc = (
            await db.execute(
                select(DeliveryLocationLog)
                .where(DeliveryLocationLog.delivery_order_id == order.id)
                .order_by(DeliveryLocationLog.recorded_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if loc:
            latest_loc = {
                "latitude": loc.latitude,
                "longitude": loc.longitude,
                "accuracy_meters": loc.accuracy_meters,
                "recorded_at": loc.recorded_at.isoformat(),
            }

    return {
        "delivery_id": str(order.id),
        "status": order.status.value,
        "estimated_arrival_at": order.estimated_arrival_at.isoformat() if order.estimated_arrival_at else None,
        "latest_location": latest_loc,
        "otp_verified": order.otp_verified_at is not None,
    }


async def optimize_shop_routes(
    db: AsyncSession,
    *,
    actor: User,
    payload: RouteOptimizeRequest,
) -> Dict[str, Any]:
    await verify_shop_roles(db, shop_id=payload.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    shop = (await db.execute(select(Shop).where(Shop.id == payload.shop_id))).scalar_one()
    orders = list(
        (
            await db.execute(
                select(DeliveryOrder).where(
                    DeliveryOrder.shop_id == payload.shop_id,
                    DeliveryOrder.id.in_(payload.delivery_ids),
                )
            )
        )
        .scalars()
        .all()
    )
    depot = (shop.latitude or 12.9716, shop.longitude or 77.5946)
    stops = [
        StopNode(
            delivery_id=str(o.id),
            lat=o.destination_lat if o.destination_lat is not None else depot[0] + 0.01 * (i + 1),
            lng=o.destination_lng if o.destination_lng is not None else depot[1] + 0.01 * (i + 1),
            weight_kg=o.weight_kg,
        )
        for i, o in enumerate(orders)
    ]
    optimizer = get_route_optimizer()
    ordered = optimizer.optimize(depot, stops)
    order_map = {str(o.id): o for o in orders}
    for idx, stop in enumerate(ordered, start=1):
        order_map[stop.delivery_id].route_stop_index = idx
    await db.commit()
    return {
        "algorithm": optimizer.name,
        "ordered_stops": [
            {"stop_index": idx, "delivery_id": s.delivery_id, "lat": s.lat, "lng": s.lng}
            for idx, s in enumerate(ordered, start=1)
        ],
    }


async def list_shop_deliveries(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    status: Optional[DeliveryStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[List[DeliveryOrderRead], int]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    filters = [DeliveryOrder.shop_id == shop_id]
    if status is not None:
        filters.append(DeliveryOrder.status == status)
    total = int((await db.execute(select(func.count(DeliveryOrder.id)).where(*filters))).scalar_one())
    rows = list(
        (
            await db.execute(
                select(DeliveryOrder).where(*filters).order_by(DeliveryOrder.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return [DeliveryOrderRead.model_validate(r) for r in rows], total


async def list_shop_delivery_agents(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
) -> List[DeliveryAgent]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    return list(
        (await db.execute(select(DeliveryAgent).where(DeliveryAgent.shop_id == shop_id).order_by(DeliveryAgent.created_at.desc())))
        .scalars()
        .all()
    )


async def list_agent_assignments(
    db: AsyncSession,
    *,
    actor: User,
    scope: str = "all",
    status: Optional[DeliveryStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[List[DeliveryOrderRead], int]:
    agent_ids = list(
        (await db.execute(select(DeliveryAgent.id).where(DeliveryAgent.user_id == actor.id))).scalars().all()
    )
    if not agent_ids:
        return [], 0
    filters = [DeliveryOrder.assigned_agent_id.in_(agent_ids)]
    if status is not None:
        filters.append(DeliveryOrder.status == status)
    elif scope == "active":
        filters.append(
            DeliveryOrder.status.in_(
                [
                    DeliveryStatus.ASSIGNED,
                    DeliveryStatus.ACCEPTED,
                    DeliveryStatus.PICKED_UP,
                    DeliveryStatus.IN_TRANSIT,
                    DeliveryStatus.ARRIVED,
                ]
            )
        )
    elif scope == "history":
        filters.append(DeliveryOrder.status.in_([DeliveryStatus.DELIVERED, DeliveryStatus.FAILED, DeliveryStatus.CANCELLED]))

    total = int((await db.execute(select(func.count(DeliveryOrder.id)).where(*filters))).scalar_one())
    rows = list(
        (
            await db.execute(
                select(DeliveryOrder).where(*filters).order_by(DeliveryOrder.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return [DeliveryOrderRead.model_validate(r) for r in rows], total

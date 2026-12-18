"""Advisory predictive intelligence service (depletion, reorder, demand, anomalies, delay & discrepancy risk)."""
from __future__ import annotations

import math
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import verify_shop_roles
from app.modules.auth.models import User, UserRole
from app.modules.inventory.models import InventoryBalance, MovementType, StockMovement
from app.modules.logistics.models import DeliveryOrder, DeliveryStatus
from app.modules.products.models import Product

MODEL_VERSION = "kshan-heuristic-forecast-v1"


async def generate_shop_predictions(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    window_days: int = 14,
) -> Dict[str, Any]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=window_days)

    products = {
        p.id: p
        for p in (await db.execute(select(Product).where(Product.shop_id == shop_id, Product.is_active.is_(True)))).scalars().all()
    }
    balances = {
        b.product_id: b
        for b in (await db.execute(select(InventoryBalance).where(InventoryBalance.shop_id == shop_id))).scalars().all()
    }
    movements = list(
        (
            await db.execute(
                select(StockMovement).where(
                    StockMovement.shop_id == shop_id,
                    StockMovement.created_at >= cutoff,
                )
            )
        )
        .scalars()
        .all()
    )

    daily_sales_by_prod: Dict[uuid.UUID, Dict[str, float]] = {}
    for mv in movements:
        if mv.movement_type == MovementType.SALE_DEDUCTION:
            day_key = mv.created_at.strftime("%Y-%m-%d")
            bucket = daily_sales_by_prod.setdefault(mv.product_id, {})
            bucket[day_key] = bucket.get(day_key, 0.0) + float(abs(mv.base_quantity))

    predictions: List[Dict[str, Any]] = []

    for pid, prod in products.items():
        bal = balances.get(pid)
        if bal is None:
            continue
        day_map = daily_sales_by_prod.get(pid, {})
        total_sold = sum(day_map.values())
        avg_daily_burn = total_sold / max(1, window_days)
        available = float(bal.available_qty)

        # 1. Stock depletion & reorder suggestion (advisory only)
        if avg_daily_burn > 0:
            days_left = round(available / avg_daily_burn, 1)
            forecast_7d = round(avg_daily_burn * 7, 2)
            if days_left <= 5.0 or available <= float(bal.reorder_threshold):
                suggested_qty = round(max(float(bal.reorder_threshold) * 2, forecast_7d * 2 - available), 2)
                predictions.append(
                    {
                        "prediction_type": "STOCK_DEPLETION_AND_REORDER",
                        "product_id": str(pid),
                        "product_name": prod.name,
                        "model_version": MODEL_VERSION,
                        "timestamp": now.isoformat(),
                        "input_window": f"last_{window_days}_days",
                        "confidence": 0.78 if len(day_map) >= 3 else 0.52,
                        "estimated_days_remaining": days_left,
                        "forecast_7d_demand": forecast_7d,
                        "explanation": f"Observed {total_sold:.2f} {prod.unit} sold over {window_days} days ({avg_daily_burn:.2f}/day); available={available}.",
                        "recommendation": f"Advisory: consider creating a draft PO for ~{suggested_qty} {prod.unit} (requires owner confirmation).",
                    }
                )

        # 2. Unusual sales spike detection (Z-score)
        vals = list(day_map.values())
        if len(vals) >= 4:
            mean_v = sum(vals) / len(vals)
            std_v = math.sqrt(sum((v - mean_v) ** 2 for v in vals) / len(vals))
            latest_v = vals[-1]
            if std_v > 0 and (latest_v - mean_v) / std_v >= 2.0:
                predictions.append(
                    {
                        "prediction_type": "UNUSUAL_SALES_SPIKE",
                        "product_id": str(pid),
                        "product_name": prod.name,
                        "model_version": MODEL_VERSION,
                        "timestamp": now.isoformat(),
                        "input_window": f"last_{window_days}_days",
                        "confidence": 0.74,
                        "explanation": f"Latest daily demand ({latest_v:.2f}) exceeded rolling mean ({mean_v:.2f}) by >2 std devs.",
                        "recommendation": "Verify shelf availability and check for local event or bulk-buying spike.",
                    }
                )

        # 3. Inventory discrepancy risk alert
        if bal.unverified_movements_count >= 2 or bal.last_verified_at is None:
            predictions.append(
                {
                    "prediction_type": "INVENTORY_DISCREPANCY_RISK",
                    "product_id": str(pid),
                    "product_name": prod.name,
                    "model_version": MODEL_VERSION,
                    "timestamp": now.isoformat(),
                    "input_window": "current_balance_state",
                    "confidence": 0.82,
                    "explanation": f"unverified_movements={bal.unverified_movements_count}, last_verified_at={bal.last_verified_at}.",
                    "recommendation": "Perform a physical cycle count to confirm recorded on-hand quantity.",
                }
            )

    # 4. Delivery delay risk
    active_deliveries = list(
        (
            await db.execute(
                select(DeliveryOrder).where(
                    DeliveryOrder.shop_id == shop_id,
                    DeliveryOrder.status.in_(
                        [DeliveryStatus.ASSIGNED, DeliveryStatus.IN_TRANSIT, DeliveryStatus.ARRIVED]
                    ),
                )
            )
        )
        .scalars()
        .all()
    )
    for d in active_deliveries:
        if d.deadline_at and d.estimated_arrival_at:
            dl = d.deadline_at if d.deadline_at.tzinfo else d.deadline_at.replace(tzinfo=timezone.utc)
            eta = d.estimated_arrival_at if d.estimated_arrival_at.tzinfo else d.estimated_arrival_at.replace(tzinfo=timezone.utc)
            if eta > dl:
                predictions.append(
                    {
                        "prediction_type": "DELIVERY_DELAY_RISK",
                        "delivery_id": str(d.id),
                        "model_version": MODEL_VERSION,
                        "timestamp": now.isoformat(),
                        "input_window": "active_delivery_eta",
                        "confidence": 0.80,
                        "explanation": f"Estimated arrival ({eta.isoformat()}) exceeds deadline ({dl.isoformat()}).",
                        "recommendation": "Notify customer proactively or consider route reassignment.",
                    }
                )

    return {
        "shop_id": str(shop_id),
        "advisory_only": True,
        "predictions": predictions,
    }

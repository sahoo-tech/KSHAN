"""Stock confidence intelligence service evaluating reliability of recorded stock."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.inventory.models import InventoryBalance, MovementType, StockMovement
from app.modules.inventory.schemas import StockConfidenceRead


async def evaluate_stock_confidence(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
) -> StockConfidenceRead:
    balance = (
        await db.execute(
            select(InventoryBalance).where(
                InventoryBalance.shop_id == shop_id,
                InventoryBalance.product_id == product_id,
            )
        )
    ).scalar_one_or_none()
    if balance is None:
        raise NotFoundError("Inventory balance not found for product.", code="inventory_not_found")

    score = 1.0
    evidence: List[str] = []
    reasons: List[str] = []
    now = datetime.now(timezone.utc)

    # 1. Time since physical verification
    if balance.last_verified_at is None:
        score -= 0.30
        reasons.append("No physical stock verification recorded yet.")
    else:
        verified_at = balance.last_verified_at
        if verified_at.tzinfo is None:
            verified_at = verified_at.replace(tzinfo=timezone.utc)
        days_since = (now - verified_at).total_seconds() / 86400.0
        evidence.append(f"Last physically verified {days_since:.1f} days ago.")
        if days_since > 30:
            score -= 0.25
            reasons.append("Physical verification is older than 30 days.")
        elif days_since > 14:
            score -= 0.12
            reasons.append("Physical verification is older than 14 days.")

    # 2. Unverified movements count
    if balance.unverified_movements_count > 0:
        penalty = min(0.25, balance.unverified_movements_count * 0.03)
        score -= penalty
        reasons.append(f"{balance.unverified_movements_count} unverified stock movement(s) since last count.")
    else:
        evidence.append("Zero unverified movements since last verification.")

    # 3. Recent manual adjustments, damaged/wastage, and uncertain camera movements
    adj_count = int(
        (
            await db.execute(
                select(func.count(StockMovement.id)).where(
                    StockMovement.shop_id == shop_id,
                    StockMovement.product_id == product_id,
                    StockMovement.movement_type.in_(
                        [MovementType.ADJUSTMENT, MovementType.DAMAGED, MovementType.WASTAGE]
                    ),
                )
            )
        ).scalar_one()
    )
    if adj_count >= 3:
        score -= 0.15
        reasons.append(f"Frequent manual adjustments/wastage ({adj_count} movements).")
    elif adj_count > 0:
        score -= 0.05
        evidence.append(f"{adj_count} manual adjustment/damage record(s) logged.")

    uncertain_count = int(
        (
            await db.execute(
                select(func.count(StockMovement.id)).where(
                    StockMovement.shop_id == shop_id,
                    StockMovement.product_id == product_id,
                    StockMovement.confidence_flag != "VERIFIED",
                )
            )
        ).scalar_one()
    )
    if uncertain_count > 0:
        score -= min(0.25, uncertain_count * 0.08)
        reasons.append(f"{uncertain_count} movement(s) flagged with camera/estimated uncertainty.")

    if Decimal(balance.on_hand_qty) < Decimal("0"):
        score -= 0.30
        reasons.append("Negative recorded on-hand quantity detected.")

    clamped = round(max(0.0, min(1.0, score)), 3)
    if clamped >= 0.80:
        category = "HIGH"
        action = "No immediate action required."
    elif clamped >= 0.55:
        category = "MEDIUM"
        action = "Schedule routine cycle count during next shelf restock."
    elif clamped >= 0.35:
        category = "LOW"
        action = "Perform physical shelf count before accepting large orders."
    else:
        category = "CRITICAL"
        action = "Immediate physical stock verification required; do not rely on recorded count."

    return StockConfidenceRead(
        product_id=product_id,
        shop_id=shop_id,
        on_hand_qty=balance.on_hand_qty,
        available_qty=balance.available_qty,
        confidence_score=clamped,
        confidence_category=category,
        evidence=evidence,
        uncertainty_reasons=reasons,
        recommended_action=action,
    )

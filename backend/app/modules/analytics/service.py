"""Shop analytics service aggregating real sales, margin, stock turnover, supplier, delivery, and payment metrics."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import verify_shop_roles
from app.modules.auth.models import User, UserRole
from app.modules.inventory.models import InventoryBalance, MovementType, StockMovement
from app.modules.logistics.models import DeliveryOrder, DeliveryStatus
from app.modules.payments.models import ComponentStatus, Payment
from app.modules.procurement.models import Supplier
from app.modules.products.models import Product
from app.modules.returns.models import ReturnRequest
from app.modules.transactions.models import Transaction, TransactionItem
from app.modules.transactions.state_machine import TransactionState


async def compute_shop_analytics(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
) -> Dict[str, Any]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(days=1)
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    txs = list((await db.execute(select(Transaction).where(Transaction.shop_id == shop_id))).scalars().all())
    committed = [t for t in txs if t.state in (TransactionState.COMMITTED, TransactionState.RETURNED, TransactionState.EXCHANGED)]

    def _ts(dt: datetime | None) -> datetime:
        if dt is None:
            return now
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    daily_rev = sum((Decimal(t.total_amount) for t in committed if _ts(t.committed_at) >= day_ago), Decimal("0.00"))
    weekly_rev = sum((Decimal(t.total_amount) for t in committed if _ts(t.committed_at) >= week_ago), Decimal("0.00"))
    monthly_rev = sum((Decimal(t.total_amount) for t in committed if _ts(t.committed_at) >= month_ago), Decimal("0.00"))

    # Gross margin where purchase_cost > 0
    products = {
        p.id: p
        for p in (await db.execute(select(Product).where(Product.shop_id == shop_id))).scalars().all()
    }
    tx_ids = [t.id for t in committed]
    qty_by_prod: Dict[uuid.UUID, Decimal] = {}
    gross_margin = Decimal("0.00")
    known_cost_rev = Decimal("0.00")

    if tx_ids:
        items = list((await db.execute(select(TransactionItem).where(TransactionItem.transaction_id.in_(tx_ids)))).scalars().all())
        for it in items:
            qty_by_prod[it.product_id] = qty_by_prod.get(it.product_id, Decimal("0.000")) + Decimal(it.quantity)
            prod = products.get(it.product_id)
            if prod and Decimal(prod.purchase_cost) > Decimal("0"):
                cost = Decimal(prod.purchase_cost) * Decimal(it.quantity)
                rev = Decimal(it.unit_price) * Decimal(it.quantity) - Decimal(it.discount_amount)
                known_cost_rev += rev
                gross_margin += rev - cost

    top_selling = sorted(
        [
            {"product_id": str(pid), "name": products[pid].name if pid in products else "Unknown", "units_sold": float(qty)}
            for pid, qty in qty_by_prod.items()
        ],
        key=lambda x: x["units_sold"],
        reverse=True,
    )[:5]

    slow_moving = [
        {"product_id": str(pid), "name": p.name, "units_sold": float(qty_by_prod.get(pid, Decimal("0")))}
        for pid, p in products.items()
        if qty_by_prod.get(pid, Decimal("0")) <= Decimal("1")
    ][:5]

    # Inventory reorder & turnover
    balances = list((await db.execute(select(InventoryBalance).where(InventoryBalance.shop_id == shop_id))).scalars().all())
    reorder_required = [
        {
            "product_id": str(b.product_id),
            "name": products[b.product_id].name if b.product_id in products else "Unknown",
            "available_qty": float(b.available_qty),
            "reorder_threshold": float(b.reorder_threshold),
        }
        for b in balances
        if b.available_qty <= Decimal(b.reorder_threshold)
    ]
    total_on_hand = sum((Decimal(b.on_hand_qty) for b in balances), Decimal("0.000"))
    total_sold_units = sum(qty_by_prod.values(), Decimal("0.000"))
    stock_turnover = round(float(total_sold_units / total_on_hand), 3) if total_on_hand > 0 else 0.0

    # Supplier reliability
    suppliers = list((await db.execute(select(Supplier).where(Supplier.shop_id == shop_id))).scalars().all())
    supplier_stats = [
        {"supplier_id": str(s.id), "name": s.name, "reliability_score": s.reliability_score}
        for s in suppliers
    ]

    # Delivery performance
    deliveries = list((await db.execute(select(DeliveryOrder).where(DeliveryOrder.shop_id == shop_id))).scalars().all())
    delivered_cnt = sum(1 for d in deliveries if d.status == DeliveryStatus.DELIVERED)
    failed_deliv = sum(1 for d in deliveries if d.status == DeliveryStatus.FAILED)

    # Return & transaction failure rates
    return_cnt = int((await db.execute(select(func.count(ReturnRequest.id)).where(ReturnRequest.shop_id == shop_id))).scalar_one())
    tx_failed_cnt = sum(1 for t in txs if t.state in (TransactionState.PAYMENT_FAILED, TransactionState.EXCEPTION))

    # Payment discrepancies
    payments = list((await db.execute(select(Payment).where(Payment.shop_id == shop_id))).scalars().all())
    pay_discrepancies = 0
    for p in payments:
        comp_sum = sum(
            (Decimal(c.amount) for c in p.components if c.status in (ComponentStatus.CAPTURED, ComponentStatus.AUTHORIZED)),
            Decimal("0.00"),
        )
        if comp_sum != Decimal(p.settled_amount):
            pay_discrepancies += 1

    return {
        "shop_id": str(shop_id),
        "generated_at": now.isoformat(),
        "sales": {
            "daily_revenue": str(daily_rev.quantize(Decimal("0.01"))),
            "weekly_revenue": str(weekly_rev.quantize(Decimal("0.01"))),
            "monthly_revenue": str(monthly_rev.quantize(Decimal("0.01"))),
            "committed_transactions": len(committed),
            "total_transactions": len(txs),
        },
        "gross_margin": {
            "amount": str(gross_margin.quantize(Decimal("0.01"))),
            "margin_pct": round(float(gross_margin / known_cost_rev * 100), 2) if known_cost_rev > 0 else None,
        },
        "top_selling_products": top_selling,
        "slow_moving_products": slow_moving,
        "inventory": {
            "stock_turnover_ratio": stock_turnover,
            "reorder_requirements": reorder_required,
        },
        "suppliers": supplier_stats,
        "delivery_performance": {
            "total_deliveries": len(deliveries),
            "delivered": delivered_cnt,
            "failed": failed_deliv,
            "success_rate": round(delivered_cnt / max(1, len(deliveries)), 3),
        },
        "risk_metrics": {
            "return_rate": round(return_cnt / max(1, len(committed)), 3),
            "transaction_failure_rate": round(tx_failed_cnt / max(1, len(txs)), 3),
            "payment_reconciliation_discrepancies": pay_discrepancies,
        },
    }

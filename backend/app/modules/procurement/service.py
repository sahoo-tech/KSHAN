"""Procurement, supplier, shipment lifecycle, invoice ingestion, and goods receipt services."""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ExternalServiceError, NotFoundError, ValidationError
from app.core.permissions import verify_shop_roles
from app.modules.audit.service import record_audit
from app.modules.auth.models import User, UserRole
from app.modules.documents.storage import get_storage_adapter
from app.modules.geniffy.provider import GeniffyMemoryAdapter, build_space_name
from app.modules.geniffy.schemas import GeniffyMemorySaveRequest
from app.modules.geniffy.service import save_memory_context
from app.modules.inventory.models import InventoryBalance, MovementType
from app.modules.inventory.service import receive_stock_in_tx
from app.modules.procurement.invoice_ocr import extract_supplier_invoice
from app.modules.procurement.models import (
    GoodsReceipt,
    GoodsReceiptItem,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderStatus,
    Shipment,
    ShipmentStatus,
    Supplier,
    SupplierInvoice,
)
from app.modules.procurement.schemas import (
    GoodsReceiptCreate,
    PurchaseOrderCreate,
    ShipmentCreate,
    ShipmentTransitionRequest,
    SupplierCreate,
)
from app.modules.product_resolution.providers import get_embedding_provider
from app.modules.products.models import Product
from app.modules.products.units import normalize_unit

SHIPMENT_TRANSITIONS: Dict[ShipmentStatus, Set[ShipmentStatus]] = {
    ShipmentStatus.DRAFT: {ShipmentStatus.CONFIRMED, ShipmentStatus.CANCELLED},
    ShipmentStatus.CONFIRMED: {ShipmentStatus.PACKED, ShipmentStatus.CANCELLED},
    ShipmentStatus.PACKED: {ShipmentStatus.DISPATCHED, ShipmentStatus.CANCELLED},
    ShipmentStatus.DISPATCHED: {ShipmentStatus.IN_TRANSIT, ShipmentStatus.ARRIVED, ShipmentStatus.DISCREPANCY},
    ShipmentStatus.IN_TRANSIT: {ShipmentStatus.ARRIVED, ShipmentStatus.DISCREPANCY},
    ShipmentStatus.ARRIVED: {ShipmentStatus.RECEIVING, ShipmentStatus.DISCREPANCY},
    ShipmentStatus.RECEIVING: {
        ShipmentStatus.PARTIALLY_RECEIVED,
        ShipmentStatus.RECEIVED,
        ShipmentStatus.DISCREPANCY,
    },
    ShipmentStatus.PARTIALLY_RECEIVED: {
        ShipmentStatus.RECEIVING,
        ShipmentStatus.RECEIVED,
        ShipmentStatus.DISCREPANCY,
    },
    ShipmentStatus.DISCREPANCY: {ShipmentStatus.RECEIVING, ShipmentStatus.RECEIVED, ShipmentStatus.CANCELLED},
    ShipmentStatus.RECEIVED: set(),
    ShipmentStatus.CANCELLED: set(),
}


async def create_supplier(
    db: AsyncSession,
    *,
    actor: User,
    payload: SupplierCreate,
) -> Supplier:
    await verify_shop_roles(db, shop_id=payload.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    existing = (
        await db.execute(
            select(Supplier).where(Supplier.shop_id == payload.shop_id, Supplier.phone == payload.phone)
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Supplier with this phone already exists in shop.")
    linked_user = (await db.execute(select(User).where(User.phone == payload.phone))).scalar_one_or_none()
    sup = Supplier(
        shop_id=payload.shop_id,
        user_id=linked_user.id if linked_user else None,
        name=payload.name,
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        payment_terms=payload.payment_terms,
        products_supplied_json=payload.products_supplied_json,
    )
    db.add(sup)
    await db.commit()
    await db.refresh(sup)
    return sup


async def list_suppliers(db: AsyncSession, *, shop_id: uuid.UUID, actor: User) -> List[Supplier]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    return list((await db.execute(select(Supplier).where(Supplier.shop_id == shop_id))).scalars().all())


async def create_purchase_order(
    db: AsyncSession,
    *,
    actor: User,
    payload: PurchaseOrderCreate,
    request_id: Optional[str] = None,
) -> PurchaseOrder:
    await verify_shop_roles(db, shop_id=payload.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    sup = (
        await db.execute(
            select(Supplier).where(Supplier.id == payload.supplier_id, Supplier.shop_id == payload.shop_id)
        )
    ).scalar_one_or_none()
    if sup is None:
        raise NotFoundError("Supplier not found in shop.")

    po = PurchaseOrder(
        shop_id=payload.shop_id,
        supplier_id=sup.id,
        created_by=actor.id,
        status=PurchaseOrderStatus.DRAFT,
        expected_arrival_at=payload.expected_arrival_at,
        notes=payload.notes,
    )
    db.add(po)
    await db.flush()

    total = Decimal("0.00")
    for it in payload.items:
        prod = (
            await db.execute(select(Product).where(Product.id == it.product_id, Product.shop_id == payload.shop_id))
        ).scalar_one_or_none()
        if prod is None:
            raise NotFoundError(f"Product {it.product_id} not found in shop.")
        unit_used = normalize_unit(it.unit or prod.unit)
        db.add(
            PurchaseOrderItem(
                purchase_order_id=po.id,
                product_id=prod.id,
                ordered_qty=it.ordered_qty,
                unit=unit_used,
                unit_cost=it.unit_cost,
            )
        )
        total += (it.ordered_qty * it.unit_cost).quantize(Decimal("0.01"))

    po.total_amount = total
    await record_audit(
        db,
        action="procurement.po_create",
        resource_type="purchase_order",
        resource_id=str(po.id),
        actor_id=actor.id,
        shop_id=payload.shop_id,
        details={"total_amount": str(total)},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(po)
    return po


async def get_purchase_order(db: AsyncSession, *, po_id: uuid.UUID, actor: User) -> PurchaseOrder:
    po = (await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == po_id))).scalar_one_or_none()
    if po is None:
        raise NotFoundError("Purchase order not found.")
    await verify_shop_roles(
        db,
        shop_id=po.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.SUPPLIER],
    )
    return po


async def approve_purchase_order(db: AsyncSession, *, po_id: uuid.UUID, actor: User) -> PurchaseOrder:
    po = (await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == po_id).with_for_update())).scalar_one_or_none()
    if po is None:
        raise NotFoundError("Purchase order not found.")
    role = await verify_shop_roles(
        db,
        shop_id=po.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.SUPPLIER],
    )
    if role == UserRole.SUPPLIER:
        sup = (
            await db.execute(
                select(Supplier).where(
                    Supplier.id == po.supplier_id,
                    or_(Supplier.user_id == actor.id, Supplier.phone == actor.phone),
                )
            )
        ).scalar_one_or_none()
        if sup is None:
            raise NotFoundError("Purchase order not found for this supplier.")
    if po.status not in (PurchaseOrderStatus.DRAFT, PurchaseOrderStatus.SUBMITTED):
        raise ConflictError(f"Cannot approve PO in status {po.status.value}.")
    po.status = PurchaseOrderStatus.APPROVED
    po.version += 1
    for item in po.items:
        bal = (
            await db.execute(
                select(InventoryBalance)
                .where(InventoryBalance.shop_id == po.shop_id, InventoryBalance.product_id == item.product_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if bal is not None:
            bal.incoming_qty = (Decimal(bal.incoming_qty) + Decimal(item.ordered_qty)).quantize(Decimal("0.001"))
    await db.commit()
    await db.refresh(po)
    return po


async def dispatch_purchase_order(db: AsyncSession, *, po_id: uuid.UUID, actor: User) -> PurchaseOrder:
    po = (await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == po_id).with_for_update())).scalar_one_or_none()
    if po is None:
        raise NotFoundError("Purchase order not found.")
    await verify_shop_roles(
        db,
        shop_id=po.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.SUPPLIER],
    )
    if po.status != PurchaseOrderStatus.APPROVED:
        raise ConflictError(f"PO must be APPROVED before dispatch (current: {po.status.value}).")
    po.status = PurchaseOrderStatus.DISPATCHED
    await db.commit()
    await db.refresh(po)
    return po


async def create_shipment(db: AsyncSession, *, actor: User, payload: ShipmentCreate) -> Shipment:
    await verify_shop_roles(
        db,
        shop_id=payload.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.SUPPLIER],
    )
    po = (
        await db.execute(
            select(PurchaseOrder).where(
                PurchaseOrder.id == payload.purchase_order_id,
                PurchaseOrder.shop_id == payload.shop_id,
            )
        )
    ).scalar_one_or_none()
    if po is None:
        raise NotFoundError("Purchase order not found in shop.")

    shipment = Shipment(
        shop_id=payload.shop_id,
        supplier_id=payload.supplier_id,
        purchase_order_id=po.id,
        origin=payload.origin,
        destination=payload.destination,
        items_json=payload.items_json or [
            {"product_id": str(i.product_id), "quantity": str(i.ordered_qty), "unit": i.unit} for i in po.items
        ],
        expected_arrival_at=payload.expected_arrival_at,
        status=ShipmentStatus.DRAFT,
    )
    db.add(shipment)
    await db.commit()
    await db.refresh(shipment)
    return shipment


async def get_shipment(db: AsyncSession, *, shipment_id: uuid.UUID, actor: User) -> Shipment:
    sh = (await db.execute(select(Shipment).where(Shipment.id == shipment_id))).scalar_one_or_none()
    if sh is None:
        raise NotFoundError("Shipment not found.")
    await verify_shop_roles(
        db,
        shop_id=sh.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.SUPPLIER, UserRole.DELIVERY_AGENT],
    )
    return sh


async def transition_shipment(
    db: AsyncSession,
    *,
    shipment_id: uuid.UUID,
    actor: User,
    payload: ShipmentTransitionRequest,
) -> Shipment:
    sh = (await db.execute(select(Shipment).where(Shipment.id == shipment_id).with_for_update())).scalar_one_or_none()
    if sh is None:
        raise NotFoundError("Shipment not found.")
    await verify_shop_roles(
        db,
        shop_id=sh.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.SUPPLIER, UserRole.DELIVERY_AGENT],
    )
    allowed = SHIPMENT_TRANSITIONS.get(sh.status, set())
    if payload.target_status not in allowed:
        raise ConflictError(
            f"Invalid shipment transition from {sh.status.value} to {payload.target_status.value}.",
            code="invalid_shipment_transition",
        )
    sh.status = payload.target_status
    events = list(sh.location_events_json or [])
    events.append(
        {
            "status": payload.target_status.value,
            "lat": payload.latitude,
            "lng": payload.longitude,
            "note": payload.note,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "actor_id": str(actor.id),
        }
    )
    sh.location_events_json = events
    await db.commit()
    await db.refresh(sh)
    return sh


async def ingest_supplier_invoice(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    file_bytes: bytes,
    filename: str,
    supplier_id: Optional[uuid.UUID] = None,
    purchase_order_id: Optional[uuid.UUID] = None,
) -> SupplierInvoice:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    storage = get_storage_adapter()
    storage_key = await storage.save_bytes(prefix=f"invoices/{shop_id}", filename=filename, data=file_bytes)
    file_hash = hashlib.sha256(file_bytes).hexdigest()

    extracted = extract_supplier_invoice(file_bytes, filename)
    dup = (
        await db.execute(
            select(SupplierInvoice).where(
                SupplierInvoice.shop_id == shop_id,
                SupplierInvoice.file_hash == file_hash,
            )
        )
    ).scalar_one_or_none()
    dup_by_num = None
    if extracted.invoice_number:
        dup_by_num = (
            await db.execute(
                select(SupplierInvoice).where(
                    SupplierInvoice.shop_id == shop_id,
                    SupplierInvoice.invoice_number == extracted.invoice_number,
                )
            )
        ).scalar_one_or_none()

    # Match extracted product descriptions against shop catalogue (read-only suggestion, NEVER updates stock!)
    shop_products = list((await db.execute(select(Product).where(Product.shop_id == shop_id))).scalars().all())
    sim_provider = get_embedding_provider()
    enriched_lines = []
    for line in extracted.lines:
        best_prod = None
        best_score = 0.0
        for p in shop_products:
            s = sim_provider.similarity(line["description"], p.name)
            if s > best_score:
                best_score = s
                best_prod = p
        enriched_lines.append(
            {
                **line,
                "matched_product_id": str(best_prod.id) if best_prod and best_score >= 0.45 else None,
                "matched_product_name": best_prod.name if best_prod and best_score >= 0.45 else None,
                "match_confidence": round(best_score, 3),
            }
        )

    invoice = SupplierInvoice(
        shop_id=shop_id,
        supplier_id=supplier_id,
        purchase_order_id=purchase_order_id,
        storage_key=storage_key,
        file_hash=file_hash,
        invoice_number=extracted.invoice_number,
        invoice_date=extracted.invoice_date,
        supplier_name_extracted=extracted.supplier_name,
        total_amount=extracted.total_amount,
        tax_amount=extracted.tax_amount,
        discount_amount=extracted.discount_amount,
        extracted_lines_json=enriched_lines,
        ocr_engine=extracted.ocr_engine,
        confidence=extracted.confidence,
        duplicate_detected=bool(dup or dup_by_num),
        status="DUPLICATE_FLAGGED" if (dup or dup_by_num) else "NEEDS_HUMAN_CONFIRMATION",
    )
    db.add(invoice)
    await db.commit()
    await db.refresh(invoice)
    return invoice


async def confirm_supplier_invoice(
    db: AsyncSession,
    *,
    invoice_id: uuid.UUID,
    actor: User,
) -> SupplierInvoice:
    inv = (await db.execute(select(SupplierInvoice).where(SupplierInvoice.id == invoice_id))).scalar_one_or_none()
    if inv is None:
        raise NotFoundError("Supplier invoice not found.")
    await verify_shop_roles(db, shop_id=inv.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    inv.confirmed_by = actor.id
    inv.confirmed_at = datetime.now(timezone.utc)
    inv.status = "CONFIRMED_AWAITING_RECEIPT"  # Still does NOT touch stock until physical GoodsReceipt!
    await db.commit()
    await db.refresh(inv)
    return inv


async def create_goods_receipt(
    db: AsyncSession,
    *,
    actor: User,
    payload: GoodsReceiptCreate,
    request_id: Optional[str] = None,
    geniffy_adapter: Optional[GeniffyMemoryAdapter] = None,
) -> GoodsReceipt:
    await verify_shop_roles(db, shop_id=payload.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    po = (
        await db.execute(
            select(PurchaseOrder)
            .where(PurchaseOrder.id == payload.purchase_order_id, PurchaseOrder.shop_id == payload.shop_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if po is None:
        raise NotFoundError("Purchase order not found in shop.")
    if po.status in (PurchaseOrderStatus.CANCELLED, PurchaseOrderStatus.RECEIVED):
        raise ConflictError(f"Cannot receive goods against PO in status {po.status.value}.")

    po_items_by_prod = {i.product_id: i for i in po.items}
    has_discrepancy = False

    receipt = GoodsReceipt(
        shop_id=payload.shop_id,
        purchase_order_id=po.id,
        shipment_id=payload.shipment_id,
        supplier_invoice_id=payload.supplier_invoice_id,
        received_by=actor.id,
        notes=payload.notes,
    )
    db.add(receipt)
    await db.flush()

    for it in payload.items:
        po_item = po_items_by_prod.get(it.product_id)
        if po_item is None:
            raise ValidationError(f"Product {it.product_id} is not on Purchase Order {po.id}.")
        if it.approved_received_qty > it.physically_received_qty:
            raise ValidationError("approved_received_qty cannot exceed physically_received_qty.")

        item_discrepancy = any(
            q > Decimal("0")
            for q in (it.missing_qty, it.extra_qty, it.damaged_qty, it.incorrect_qty, it.expired_qty)
        ) or (it.physically_received_qty != po_item.ordered_qty)
        if item_discrepancy:
            has_discrepancy = True

        db.add(
            GoodsReceiptItem(
                goods_receipt_id=receipt.id,
                product_id=it.product_id,
                po_qty=po_item.ordered_qty,
                invoice_qty=it.invoice_qty,
                physically_received_qty=it.physically_received_qty,
                approved_received_qty=it.approved_received_qty,
                missing_qty=it.missing_qty,
                extra_qty=it.extra_qty,
                damaged_qty=it.damaged_qty,
                incorrect_qty=it.incorrect_qty,
                expired_qty=it.expired_qty,
            )
        )

        # ONLY approved_received_qty updates available inventory!
        if it.approved_received_qty > Decimal("0"):
            await receive_stock_in_tx(
                db,
                shop_id=payload.shop_id,
                product_id=it.product_id,
                quantity=it.approved_received_qty,
                unit=po_item.unit,
                actor_id=actor.id,
                source_event="goods_receipt",
                movement_type=MovementType.SUPPLIER_RECEIPT,
                reference_type="goods_receipt",
                reference_id=str(receipt.id),
                physically_verified=True,
            )
            po_item.received_qty = (Decimal(po_item.received_qty) + it.approved_received_qty).quantize(Decimal("0.001"))

        bal = (
            await db.execute(
                select(InventoryBalance)
                .where(InventoryBalance.shop_id == payload.shop_id, InventoryBalance.product_id == it.product_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if bal is not None:
            bal.incoming_qty = max(
                Decimal("0.000"), (Decimal(bal.incoming_qty) - it.physically_received_qty)
            ).quantize(Decimal("0.001"))
            if it.damaged_qty > Decimal("0"):
                bal.damaged_qty = (Decimal(bal.damaged_qty) + it.damaged_qty).quantize(Decimal("0.001"))

    receipt.has_discrepancy = has_discrepancy
    all_received = all(Decimal(pi.received_qty) >= Decimal(pi.ordered_qty) for pi in po.items)
    po.status = PurchaseOrderStatus.RECEIVED if all_received else PurchaseOrderStatus.PARTIALLY_RECEIVED

    if payload.shipment_id:
        sh = (await db.execute(select(Shipment).where(Shipment.id == payload.shipment_id).with_for_update())).scalar_one_or_none()
        if sh is not None:
            sh.status = (
                ShipmentStatus.DISCREPANCY
                if has_discrepancy
                else (ShipmentStatus.RECEIVED if all_received else ShipmentStatus.PARTIALLY_RECEIVED)
            )

    # Update supplier reliability metrics
    sup = (await db.execute(select(Supplier).where(Supplier.id == po.supplier_id))).scalar_one()
    sup.total_deliveries += 1
    if not has_discrepancy:
        sup.on_time_deliveries += 1
    sup.reliability_score = round(sup.on_time_deliveries / max(1, sup.total_deliveries), 3)

    await record_audit(
        db,
        action="procurement.goods_receipt",
        resource_type="goods_receipt",
        resource_id=str(receipt.id),
        actor_id=actor.id,
        shop_id=payload.shop_id,
        details={"po_id": str(po.id), "has_discrepancy": has_discrepancy},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(receipt)

    # Automatically persist GRN discrepancies to shop-isolated Geniffy supplier memory
    mem_status: Optional[str] = None
    mem_source_id: Optional[str] = None
    mem_space: Optional[str] = None
    if has_discrepancy:
        prod_rows = list(
            (
                await db.execute(
                    select(Product).where(Product.id.in_([i.product_id for i in payload.items]))
                )
            )
            .scalars()
            .all()
        )
        prod_names = {p.id: p.name for p in prod_rows}
        issue_lines: List[str] = []
        for it in payload.items:
            po_item = po_items_by_prod[it.product_id]
            pname = prod_names.get(it.product_id, str(it.product_id)[:8])
            parts = [
                f"{pname}: ordered {po_item.ordered_qty} {po_item.unit}, "
                f"received {it.physically_received_qty}, approved {it.approved_received_qty}"
            ]
            if it.missing_qty > Decimal("0"):
                parts.append(f"missing {it.missing_qty}")
            if it.damaged_qty > Decimal("0"):
                parts.append(f"damaged {it.damaged_qty}")
            if it.expired_qty > Decimal("0"):
                parts.append(f"expired {it.expired_qty}")
            if it.incorrect_qty > Decimal("0"):
                parts.append(f"incorrect {it.incorrect_qty}")
            if it.extra_qty > Decimal("0"):
                parts.append(f"extra {it.extra_qty}")
            issue_lines.append("; ".join(parts))

        discrepancy_text = (
            f"Unresolved GRN discrepancy with supplier {sup.name} on PO {str(po.id)[:8]} "
            f"(GRN {str(receipt.id)[:8]}): "
            + " | ".join(issue_lines)
            + (f". Notes: {payload.notes}" if payload.notes else "")
            + ". Action required on next PO: verify physical count before approving settlement and request credit note/replacement."
        )
        mem_space = build_space_name(str(payload.shop_id), "SUPPLIER", str(po.supplier_id))
        adapter = geniffy_adapter or GeniffyMemoryAdapter()
        if not adapter.is_configured():
            mem_status = "awaiting_credentials"
        else:
            try:
                saved = await save_memory_context(
                    db,
                    actor=actor,
                    payload=GeniffyMemorySaveRequest(
                        shop_id=payload.shop_id,
                        scope_type="SUPPLIER",
                        scope_id=str(po.supplier_id),
                        title=f"GRN Discrepancy — {sup.name} (PO {str(po.id)[:8]})",
                        text=discrepancy_text,
                        external_id=f"grn:{receipt.id}",
                        labels={
                            "event": "grn_discrepancy",
                            "supplier_id": str(po.supplier_id),
                            "po_id": str(po.id),
                            "receipt_id": str(receipt.id),
                        },
                    ),
                    adapter=adapter,
                    request_id=request_id,
                )
                mem_status = "saved"
                mem_source_id = saved.source_id
            except ExternalServiceError:
                mem_status = "unavailable"

    receipt.geniffy_memory_status = mem_status
    receipt.geniffy_source_id = mem_source_id
    receipt.geniffy_space_name = mem_space
    return receipt


async def get_supplier_memory_briefing(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    supplier_id: uuid.UUID,
    actor: User,
    adapter: Optional[GeniffyMemoryAdapter] = None,
) -> Dict[str, Any]:
    """Automatically recall shop-isolated Geniffy discrepancy memory before creating the next PO."""
    await verify_shop_roles(
        db,
        shop_id=shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF],
    )
    sup = (
        await db.execute(
            select(Supplier).where(Supplier.id == supplier_id, Supplier.shop_id == shop_id)
        )
    ).scalar_one_or_none()
    if sup is None:
        raise NotFoundError("Supplier not found in shop.")

    space_name = build_space_name(str(shop_id), "SUPPLIER", str(supplier_id))
    adapter = adapter or GeniffyMemoryAdapter()
    if not adapter.is_configured():
        return {
            "shop_id": shop_id,
            "supplier_id": supplier_id,
            "supplier_name": sup.name,
            "space_name": space_name,
            "geniffy_available": False,
            "status": "awaiting_credentials",
            "has_prior_discrepancies": False,
            "briefing": None,
            "recommended_action": "Geniffy memory is offline — prior supplier discrepancy context cannot be recalled automatically. Perform manual count verification.",
            "suggested_po_note": None,
            "memories": [],
        }

    try:
        retrieved = await adapter.retrieve_memory(
            space_name=space_name,
            query=f"discrepancy missing damaged expired short delivery {sup.name}",
            project=f"kshan-{shop_id}",
            limit=8,
        )
    except ExternalServiceError as exc:
        return {
            "shop_id": shop_id,
            "supplier_id": supplier_id,
            "supplier_name": sup.name,
            "space_name": space_name,
            "geniffy_available": False,
            "status": exc.code,
            "has_prior_discrepancies": False,
            "briefing": None,
            "recommended_action": "Geniffy memory is temporarily unavailable — unable to recall prior supplier discrepancy history automatically.",
            "suggested_po_note": None,
            "memories": [],
        }

    memories = retrieved.get("memories") or []
    briefing = retrieved.get("briefing") or ""
    has_prior = bool(memories) or (bool(briefing) and "no memories" not in briefing.lower())
    latest_text = memories[0]["text"] if memories else (briefing.splitlines()[0] if briefing else "")
    suggested_note = (
        f"FOLLOW-UP (Geniffy Recall): Resolve prior discrepancy with {sup.name} before settlement. "
        f"{latest_text[:180]}"
        if has_prior
        else None
    )
    recommended = (
        f"Prior discrepancy recalled for {sup.name}. Verify physical count before approving settlement and attach follow-up note to this PO."
        if has_prior
        else f"No unresolved discrepancies recalled for {sup.name} in Geniffy."
    )
    return {
        "shop_id": shop_id,
        "supplier_id": supplier_id,
        "supplier_name": sup.name,
        "space_name": space_name,
        "geniffy_available": True,
        "status": "connected",
        "has_prior_discrepancies": has_prior,
        "briefing": briefing or None,
        "recommended_action": recommended,
        "suggested_po_note": suggested_note,
        "memories": memories,
    }


async def _supplier_ids_for_actor(db: AsyncSession, actor: User, shop_id: Optional[uuid.UUID] = None) -> List[uuid.UUID]:
    filters = [Supplier.is_active.is_(True), or_(Supplier.user_id == actor.id, Supplier.phone == actor.phone)]
    if shop_id is not None:
        filters.append(Supplier.shop_id == shop_id)
    rows = list((await db.execute(select(Supplier.id).where(*filters))).scalars().all())
    return rows


async def list_shop_purchase_orders(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    status: Optional[PurchaseOrderStatus] = None,
    supplier_id: Optional[uuid.UUID] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[PurchaseOrder], int]:
    role = await verify_shop_roles(
        db,
        shop_id=shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.SUPPLIER],
    )
    filters = [PurchaseOrder.shop_id == shop_id]
    if role == UserRole.SUPPLIER:
        sup_ids = await _supplier_ids_for_actor(db, actor, shop_id=shop_id)
        if not sup_ids:
            return [], 0
        filters.append(PurchaseOrder.supplier_id.in_(sup_ids))
    elif supplier_id is not None:
        filters.append(PurchaseOrder.supplier_id == supplier_id)
    if status is not None:
        filters.append(PurchaseOrder.status == status)

    total = int((await db.execute(select(func.count(PurchaseOrder.id)).where(*filters))).scalar_one())
    items = list(
        (
            await db.execute(
                select(PurchaseOrder).where(*filters).order_by(PurchaseOrder.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return items, total


async def list_supplier_purchase_orders(
    db: AsyncSession,
    *,
    actor: User,
    status: Optional[PurchaseOrderStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[PurchaseOrder], int]:
    sup_ids = await _supplier_ids_for_actor(db, actor)
    if not sup_ids:
        return [], 0
    filters = [PurchaseOrder.supplier_id.in_(sup_ids)]
    if status is not None:
        filters.append(PurchaseOrder.status == status)
    total = int((await db.execute(select(func.count(PurchaseOrder.id)).where(*filters))).scalar_one())
    items = list(
        (
            await db.execute(
                select(PurchaseOrder).where(*filters).order_by(PurchaseOrder.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return items, total


async def list_shop_shipments(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    status: Optional[ShipmentStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[Shipment], int]:
    role = await verify_shop_roles(
        db,
        shop_id=shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.SUPPLIER],
    )
    filters = [Shipment.shop_id == shop_id]
    if role == UserRole.SUPPLIER:
        sup_ids = await _supplier_ids_for_actor(db, actor, shop_id=shop_id)
        if not sup_ids:
            return [], 0
        filters.append(Shipment.supplier_id.in_(sup_ids))
    if status is not None:
        filters.append(Shipment.status == status)

    total = int((await db.execute(select(func.count(Shipment.id)).where(*filters))).scalar_one())
    items = list(
        (await db.execute(select(Shipment).where(*filters).order_by(Shipment.created_at.desc()).limit(limit).offset(offset)))
        .scalars()
        .all()
    )
    return items, total


async def list_supplier_shipments(
    db: AsyncSession,
    *,
    actor: User,
    status: Optional[ShipmentStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[Shipment], int]:
    sup_ids = await _supplier_ids_for_actor(db, actor)
    if not sup_ids:
        return [], 0
    filters = [Shipment.supplier_id.in_(sup_ids)]
    if status is not None:
        filters.append(Shipment.status == status)
    total = int((await db.execute(select(func.count(Shipment.id)).where(*filters))).scalar_one())
    items = list(
        (await db.execute(select(Shipment).where(*filters).order_by(Shipment.created_at.desc()).limit(limit).offset(offset)))
        .scalars()
        .all()
    )
    return items, total


async def list_shop_invoices(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[SupplierInvoice], int]:
    role = await verify_shop_roles(
        db,
        shop_id=shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.SUPPLIER],
    )
    filters = [SupplierInvoice.shop_id == shop_id]
    if role == UserRole.SUPPLIER:
        sup_ids = await _supplier_ids_for_actor(db, actor, shop_id=shop_id)
        if not sup_ids:
            return [], 0
        filters.append(SupplierInvoice.supplier_id.in_(sup_ids))
    if status:
        filters.append(SupplierInvoice.status == status)

    total = int((await db.execute(select(func.count(SupplierInvoice.id)).where(*filters))).scalar_one())
    items = list(
        (
            await db.execute(
                select(SupplierInvoice).where(*filters).order_by(SupplierInvoice.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return items, total


async def list_supplier_invoices(
    db: AsyncSession,
    *,
    actor: User,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[SupplierInvoice], int]:
    sup_ids = await _supplier_ids_for_actor(db, actor)
    if not sup_ids:
        return [], 0
    filters = [SupplierInvoice.supplier_id.in_(sup_ids)]
    total = int((await db.execute(select(func.count(SupplierInvoice.id)).where(*filters))).scalar_one())
    items = list(
        (
            await db.execute(
                select(SupplierInvoice).where(*filters).order_by(SupplierInvoice.created_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return items, total

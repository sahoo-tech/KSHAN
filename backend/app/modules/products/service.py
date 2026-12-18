"""Product catalog and alias management service."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.permissions import verify_shop_roles
from app.modules.audit.service import record_audit
from app.modules.auth.models import User, UserRole
from app.modules.documents.storage import get_storage_adapter
from app.modules.inventory.models import InventoryBalance, MovementType, StockMovement
from app.modules.product_resolution.providers import ImageFeatureExtractor
from app.modules.products.models import Product, ProductAlias
from app.modules.products.schemas import (
    ProductAliasCreate,
    ProductCreate,
    ProductUpdate,
)
from app.modules.products.units import normalize_unit


async def create_product(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    payload: ProductCreate,
    request_id: Optional[str] = None,
) -> Product:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    norm_unit = normalize_unit(payload.unit)
    norm_base = normalize_unit(payload.base_unit or norm_unit)

    product = Product(
        shop_id=shop_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        brand=payload.brand.strip() if payload.brand else None,
        category=payload.category.strip().lower(),
        sku=payload.sku.strip() if payload.sku else None,
        barcode=payload.barcode.strip() if payload.barcode else None,
        qr_code=payload.qr_code.strip() if payload.qr_code else None,
        variant_info=payload.variant_info,
        unit=norm_unit,
        base_unit=norm_base,
        unit_conversion_factor=payload.unit_conversion_factor,
        is_loose=payload.is_loose,
        selling_price=payload.selling_price,
        purchase_cost=payload.purchase_cost,
        tax_rate=payload.tax_rate,
        tax_classification=payload.tax_classification,
        expiry_date=payload.expiry_date,
        image_urls=payload.image_urls,
        metadata_json=payload.metadata_json,
    )
    db.add(product)
    await db.flush()

    seen_aliases = set()
    for alias in payload.aliases:
        cleaned = alias.strip()
        if cleaned and cleaned.lower() not in seen_aliases:
            seen_aliases.add(cleaned.lower())
            db.add(
                ProductAlias(
                    shop_id=shop_id,
                    product_id=product.id,
                    alias_text=cleaned,
                    source="manual",
                )
            )

    now = datetime.now(timezone.utc)
    balance = InventoryBalance(
        shop_id=shop_id,
        product_id=product.id,
        on_hand_qty=payload.initial_stock,
        reserved_qty=Decimal("0.000"),
        damaged_qty=Decimal("0.000"),
        incoming_qty=Decimal("0.000"),
        reorder_threshold=payload.reorder_threshold,
        last_verified_at=now if payload.initial_stock > 0 else None,
    )
    db.add(balance)

    if payload.initial_stock > 0:
        db.add(
            StockMovement(
                shop_id=shop_id,
                product_id=product.id,
                quantity=payload.initial_stock,
                unit=norm_unit,
                base_quantity=payload.initial_stock,
                movement_type=MovementType.INTAKE,
                source_event="product_creation_opening_stock",
                actor_id=actor.id,
                reference_type="product",
                reference_id=str(product.id),
                confidence_flag="VERIFIED",
            )
        )

    await record_audit(
        db,
        action="product.create",
        resource_type="product",
        resource_id=str(product.id),
        actor_id=actor.id,
        shop_id=shop_id,
        details={"name": product.name, "unit": product.unit, "initial_stock": str(payload.initial_stock)},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(product)
    return product


async def list_products(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    q: Optional[str] = None,
    category: Optional[str] = None,
    active_only: bool = True,
    limit: int = 50,
    offset: int = 0,
) -> tuple[List[Product], int]:
    await verify_shop_roles(
        db,
        shop_id=shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.CUSTOMER, UserRole.SUPPLIER],
    )
    filters = [Product.shop_id == shop_id]
    if active_only:
        filters.append(Product.is_active.is_(True))
    if category:
        filters.append(Product.category == category.strip().lower())
    if q:
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                Product.name.ilike(pattern),
                Product.brand.ilike(pattern),
                Product.barcode.ilike(pattern),
                Product.sku.ilike(pattern),
            )
        )

    total = int((await db.execute(select(func.count(Product.id)).where(*filters))).scalar_one())
    stmt = select(Product).where(*filters).order_by(Product.name.asc()).limit(limit).offset(offset)
    items = list((await db.execute(stmt)).scalars().all())
    return items, total


async def update_product(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    actor: User,
    payload: ProductUpdate,
    request_id: Optional[str] = None,
) -> Product:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    product = (
        await db.execute(select(Product).where(Product.id == product_id, Product.shop_id == shop_id))
    ).scalar_one_or_none()
    if product is None:
        raise NotFoundError("Product not found in this shop.", code="product_not_found")

    updates = payload.model_dump(exclude_unset=True)
    if "unit" in updates and updates["unit"]:
        updates["unit"] = normalize_unit(updates["unit"])
    if "category" in updates and updates["category"]:
        updates["category"] = updates["category"].strip().lower()
    for field, value in updates.items():
        setattr(product, field, value)

    await record_audit(
        db,
        action="product.update",
        resource_type="product",
        resource_id=str(product.id),
        actor_id=actor.id,
        shop_id=shop_id,
        details={"updated_fields": sorted(updates.keys())},
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(product)
    return product


async def add_product_alias(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    actor: User,
    payload: ProductAliasCreate,
) -> ProductAlias:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    product = (
        await db.execute(select(Product).where(Product.id == product_id, Product.shop_id == shop_id))
    ).scalar_one_or_none()
    if product is None:
        raise NotFoundError("Product not found in this shop.", code="product_not_found")

    existing = (
        await db.execute(
            select(ProductAlias).where(
                ProductAlias.shop_id == shop_id,
                ProductAlias.product_id == product_id,
                ProductAlias.alias_text == payload.alias_text.strip(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    alias = ProductAlias(
        shop_id=shop_id,
        product_id=product_id,
        alias_text=payload.alias_text.strip(),
        language=payload.language,
        source=payload.source,
    )
    db.add(alias)
    await db.commit()
    await db.refresh(alias)
    return alias


async def enroll_product_image(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    actor: User,
    image_bytes: bytes,
    filename: str,
) -> Product:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    product = (
        await db.execute(select(Product).where(Product.id == product_id, Product.shop_id == shop_id))
    ).scalar_one_or_none()
    if product is None:
        raise NotFoundError("Product not found in this shop.", code="product_not_found")

    storage = get_storage_adapter()
    key = await storage.save_bytes(prefix=f"products/{shop_id}/{product_id}", filename=filename, data=image_bytes)
    sig = ImageFeatureExtractor().extract_signature(image_bytes)

    product.image_urls = [*(product.image_urls or []), key]
    product.metadata_json = {**(product.metadata_json or {}), "visual_signature": sig}
    await db.commit()
    await db.refresh(product)
    return product

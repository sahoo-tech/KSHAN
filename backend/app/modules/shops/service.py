"""Shop, membership, and customer profile domain services."""
from __future__ import annotations

import uuid
from typing import Dict, List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import verify_shop_roles
from app.modules.audit.service import record_audit
from app.modules.auth.models import User, UserRole
from app.modules.inventory.models import InventoryBalance
from app.modules.logistics.models import DeliveryAgent
from app.modules.procurement.models import Supplier
from app.modules.products.models import Product
from app.modules.products.schemas import PublicProductRead
from app.modules.shops.models import CustomerProfile, Shop, ShopCategory, ShopMembership
from app.modules.shops.schemas import (
    AccessibleShopItem,
    CustomerProfileCreate,
    ShopCreate,
    ShopMemberAdd,
    ShopUpdate,
)


async def create_shop(
    db: AsyncSession,
    *,
    owner: User,
    payload: ShopCreate,
    request_id: Optional[str] = None,
) -> Shop:
    if payload.category == ShopCategory.PHARMACY and not payload.pharmacy_license_no:
        raise ValidationError(
            "Pharmacy shops must provide a pharmacy_license_no for regulatory compliance.",
            code="pharmacy_license_required",
        )
    shop = Shop(
        name=payload.name,
        category=payload.category,
        owner_id=owner.id,
        phone=payload.phone,
        address=payload.address,
        city=payload.city,
        latitude=payload.latitude,
        longitude=payload.longitude,
        gstin=payload.gstin,
        currency=payload.currency,
        allow_negative_stock=payload.allow_negative_stock,
        default_credit_limit=payload.default_credit_limit,
        pharmacy_license_no=payload.pharmacy_license_no,
        settings_json=payload.settings_json,
    )
    db.add(shop)
    await db.flush()

    membership = ShopMembership(
        shop_id=shop.id,
        user_id=owner.id,
        role=UserRole.SHOP_OWNER,
        is_active=True,
    )
    db.add(membership)
    await record_audit(
        db,
        action="shop.create",
        resource_type="shop",
        resource_id=str(shop.id),
        actor_id=owner.id,
        shop_id=shop.id,
        details={"name": shop.name, "category": shop.category.value},
        request_id=request_id,
    )
    await db.commit()
    return shop


async def get_shop_for_actor(db: AsyncSession, *, shop_id: uuid.UUID, actor: User) -> Shop:
    await verify_shop_roles(
        db,
        shop_id=shop_id,
        user=actor,
        allowed_roles=[
            UserRole.SHOP_OWNER,
            UserRole.SHOP_STAFF,
            UserRole.SUPPLIER,
            UserRole.DELIVERY_AGENT,
            UserRole.CUSTOMER,
        ],
    )
    shop = (await db.execute(select(Shop).where(Shop.id == shop_id))).scalar_one_or_none()
    if shop is None:
        raise NotFoundError("Shop not found.", code="shop_not_found")
    return shop


async def update_shop(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    payload: ShopUpdate,
    request_id: Optional[str] = None,
) -> Shop:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER])
    shop = (await db.execute(select(Shop).where(Shop.id == shop_id))).scalar_one_or_none()
    if shop is None:
        raise NotFoundError("Shop not found.", code="shop_not_found")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(shop, field, value)

    if shop.category == ShopCategory.PHARMACY and not shop.pharmacy_license_no:
        raise ValidationError(
            "Pharmacy shops must maintain a valid pharmacy_license_no.",
            code="pharmacy_license_required",
        )

    await record_audit(
        db,
        action="shop.update",
        resource_type="shop",
        resource_id=str(shop.id),
        actor_id=actor.id,
        shop_id=shop.id,
        details={"updated_fields": sorted(updates.keys())},
        request_id=request_id,
    )
    await db.commit()
    return shop


async def add_shop_member(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    payload: ShopMemberAdd,
    request_id: Optional[str] = None,
) -> ShopMembership:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER])
    if payload.role == UserRole.PLATFORM_ADMIN:
        raise ValidationError("Cannot assign PLATFORM_ADMIN at shop level.")

    target_user = (await db.execute(select(User).where(User.phone == payload.user_phone))).scalar_one_or_none()
    if target_user is None:
        raise NotFoundError("Target user phone is not registered.", code="user_not_found")

    existing = (
        await db.execute(
            select(ShopMembership).where(
                ShopMembership.shop_id == shop_id,
                ShopMembership.user_id == target_user.id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.role = payload.role
        existing.is_active = True
        existing.permissions_json = payload.permissions_json
        membership = existing
    else:
        membership = ShopMembership(
            shop_id=shop_id,
            user_id=target_user.id,
            role=payload.role,
            is_active=True,
            permissions_json=payload.permissions_json,
        )
        db.add(membership)

    await record_audit(
        db,
        action="shop.member_upsert",
        resource_type="shop_membership",
        resource_id=str(target_user.id),
        actor_id=actor.id,
        shop_id=shop_id,
        details={"role": payload.role.value},
        request_id=request_id,
    )
    await db.commit()
    return membership


async def list_shop_members(db: AsyncSession, *, shop_id: uuid.UUID, actor: User) -> List[ShopMembership]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    stmt = select(ShopMembership).where(ShopMembership.shop_id == shop_id, ShopMembership.is_active.is_(True))
    return list((await db.execute(stmt)).scalars().all())


async def upsert_customer_profile(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    payload: CustomerProfileCreate,
    request_id: Optional[str] = None,
) -> CustomerProfile:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    linked_user = (await db.execute(select(User).where(User.phone == payload.phone))).scalar_one_or_none()
    existing = (
        await db.execute(
            select(CustomerProfile).where(
                CustomerProfile.shop_id == shop_id,
                CustomerProfile.phone == payload.phone,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Customer with this phone already exists in this shop.", code="customer_exists")

    profile = CustomerProfile(
        shop_id=shop_id,
        user_id=linked_user.id if linked_user else None,
        name=payload.name,
        phone=payload.phone,
        address=payload.address,
        credit_limit=payload.credit_limit,
        store_credit_approved=payload.store_credit_approved,
        geniffy_consent=payload.geniffy_consent,
        notes=payload.notes,
    )
    db.add(profile)
    await db.flush()
    await record_audit(
        db,
        action="shop.customer_create",
        resource_type="customer_profile",
        resource_id=str(profile.id),
        actor_id=actor.id,
        shop_id=shop_id,
        details={"store_credit_approved": payload.store_credit_approved},
        request_id=request_id,
    )
    await db.commit()
    return profile


async def list_customers(db: AsyncSession, *, shop_id: uuid.UUID, actor: User) -> List[CustomerProfile]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    stmt = select(CustomerProfile).where(CustomerProfile.shop_id == shop_id).order_by(CustomerProfile.name.asc())
    return list((await db.execute(stmt)).scalars().all())


_ROLE_PRECEDENCE: Dict[UserRole, int] = {
    UserRole.PLATFORM_ADMIN: 6,
    UserRole.SHOP_OWNER: 5,
    UserRole.SHOP_STAFF: 4,
    UserRole.SUPPLIER: 3,
    UserRole.DELIVERY_AGENT: 2,
    UserRole.CUSTOMER: 1,
}


async def list_accessible_shops(db: AsyncSession, *, actor: User) -> List[AccessibleShopItem]:
    role_by_shop: Dict[uuid.UUID, UserRole] = {}

    def _put(sid: uuid.UUID, role: UserRole) -> None:
        prev = role_by_shop.get(sid)
        if prev is None or _ROLE_PRECEDENCE.get(role, 0) > _ROLE_PRECEDENCE.get(prev, 0):
            role_by_shop[sid] = role

    if actor.global_role == UserRole.PLATFORM_ADMIN:
        all_shops = list((await db.execute(select(Shop).order_by(Shop.name.asc()))).scalars().all())
        return [
            AccessibleShopItem(
                shop_id=s.id,
                name=s.name,
                category=s.category,
                city=s.city,
                address=s.address,
                currency=s.currency,
                is_active=s.is_active,
                role=UserRole.PLATFORM_ADMIN,
            )
            for s in all_shops
        ]

    owned = list((await db.execute(select(Shop).where(Shop.owner_id == actor.id))).scalars().all())
    for s in owned:
        _put(s.id, UserRole.SHOP_OWNER)

    memberships = list(
        (
            await db.execute(
                select(ShopMembership).where(ShopMembership.user_id == actor.id, ShopMembership.is_active.is_(True))
            )
        )
        .scalars()
        .all()
    )
    for m in memberships:
        _put(m.shop_id, m.role)

    suppliers = list(
        (
            await db.execute(
                select(Supplier).where(
                    Supplier.is_active.is_(True),
                    or_(Supplier.user_id == actor.id, Supplier.phone == actor.phone),
                )
            )
        )
        .scalars()
        .all()
    )
    for sup in suppliers:
        _put(sup.shop_id, UserRole.SUPPLIER)

    agents = list((await db.execute(select(DeliveryAgent).where(DeliveryAgent.user_id == actor.id))).scalars().all())
    for ag in agents:
        _put(ag.shop_id, UserRole.DELIVERY_AGENT)

    customers = list(
        (
            await db.execute(
                select(CustomerProfile).where(
                    or_(CustomerProfile.user_id == actor.id, CustomerProfile.phone == actor.phone)
                )
            )
        )
        .scalars()
        .all()
    )
    for c in customers:
        _put(c.shop_id, UserRole.CUSTOMER)

    if not role_by_shop:
        return []

    shops = list(
        (await db.execute(select(Shop).where(Shop.id.in_(list(role_by_shop.keys()))).order_by(Shop.name.asc())))
        .scalars()
        .all()
    )
    return [
        AccessibleShopItem(
            shop_id=s.id,
            name=s.name,
            category=s.category,
            city=s.city,
            address=s.address,
            currency=s.currency,
            is_active=s.is_active,
            role=role_by_shop[s.id],
        )
        for s in shops
    ]


async def discover_public_shops(
    db: AsyncSession,
    *,
    q: Optional[str] = None,
    category: Optional[ShopCategory] = None,
    city: Optional[str] = None,
    sort: str = "name",
    limit: int = 20,
    offset: int = 0,
) -> Tuple[List[Shop], int]:
    filters = [Shop.is_active.is_(True)]
    if category is not None:
        filters.append(Shop.category == category)
    if city:
        filters.append(Shop.city.ilike(f"%{city.strip()}%"))
    if q:
        pat = f"%{q.strip()}%"
        filters.append(or_(Shop.name.ilike(pat), Shop.city.ilike(pat), Shop.address.ilike(pat)))

    total = int((await db.execute(select(func.count(Shop.id)).where(*filters))).scalar_one())
    order_col = Shop.created_at.desc() if sort == "newest" else Shop.name.asc()
    stmt = select(Shop).where(*filters).order_by(order_col).limit(limit).offset(offset)
    items = list((await db.execute(stmt)).scalars().all())
    return items, total


async def get_public_shop(db: AsyncSession, *, shop_id: uuid.UUID) -> Shop:
    shop = (await db.execute(select(Shop).where(Shop.id == shop_id, Shop.is_active.is_(True)))).scalar_one_or_none()
    if shop is None:
        raise NotFoundError("Shop not found or inactive.", code="shop_not_found")
    return shop


async def list_public_shop_products(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    q: Optional[str] = None,
    category: Optional[str] = None,
    sort: str = "name",
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[PublicProductRead], int]:
    await get_public_shop(db, shop_id=shop_id)
    filters = [Product.shop_id == shop_id, Product.is_active.is_(True)]
    if category:
        filters.append(Product.category == category.strip().lower())
    if q:
        pat = f"%{q.strip()}%"
        filters.append(or_(Product.name.ilike(pat), Product.brand.ilike(pat), Product.description.ilike(pat)))

    total = int((await db.execute(select(func.count(Product.id)).where(*filters))).scalar_one())
    if sort == "price_asc":
        order_col = Product.selling_price.asc()
    elif sort == "price_desc":
        order_col = Product.selling_price.desc()
    else:
        order_col = Product.name.asc()

    items = list((await db.execute(select(Product).where(*filters).order_by(order_col).limit(limit).offset(offset))).scalars().all())
    if not items:
        return [], total

    prod_ids = [p.id for p in items]
    balances = {
        b.product_id: b
        for b in (
            await db.execute(
                select(InventoryBalance).where(
                    InventoryBalance.shop_id == shop_id,
                    InventoryBalance.product_id.in_(prod_ids),
                )
            )
        )
        .scalars()
        .all()
    }
    out: List[PublicProductRead] = []
    for p in items:
        bal = balances.get(p.id)
        in_stock = True if bal is None else bal.available_qty > 0
        dto = PublicProductRead.model_validate(p)
        dto.in_stock = in_stock
        out.append(dto)
    return out, total


async def get_public_shop_product(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
) -> PublicProductRead:
    await get_public_shop(db, shop_id=shop_id)
    prod = (
        await db.execute(
            select(Product).where(Product.id == product_id, Product.shop_id == shop_id, Product.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if prod is None:
        raise NotFoundError("Product not found.", code="product_not_found")
    bal = (
        await db.execute(
            select(InventoryBalance).where(InventoryBalance.shop_id == shop_id, InventoryBalance.product_id == prod.id)
        )
    ).scalar_one_or_none()
    dto = PublicProductRead.model_validate(prod)
    dto.in_stock = True if bal is None else bal.available_qty > 0
    return dto


async def connect_customer_to_shop(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
) -> CustomerProfile:
    await get_public_shop(db, shop_id=shop_id)
    existing = (
        await db.execute(
            select(CustomerProfile).where(
                CustomerProfile.shop_id == shop_id,
                or_(CustomerProfile.user_id == actor.id, CustomerProfile.phone == actor.phone),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        if existing.user_id is None:
            existing.user_id = actor.id
            await db.commit()
            await db.refresh(existing)
        return existing

    profile = CustomerProfile(
        shop_id=shop_id,
        user_id=actor.id,
        name=actor.full_name,
        phone=actor.phone,
        address="",
        store_credit_approved=False,
        geniffy_consent=False,
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile

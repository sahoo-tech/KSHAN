"""Shop, membership, and customer API routes."""
from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import get_current_user
from app.modules.auth.models import User
from app.modules.products.schemas import PublicProductListResponse, PublicProductRead
from app.modules.shops import service
from app.modules.shops.models import ShopCategory
from app.modules.shops.schemas import (
    AccessibleShopsResponse,
    CustomerProfileCreate,
    CustomerProfileRead,
    PublicShopListResponse,
    PublicShopRead,
    ShopCreate,
    ShopMemberAdd,
    ShopMemberRead,
    ShopRead,
    ShopUpdate,
)

router = APIRouter(prefix="/shops", tags=["Shops & Multi-Tenancy"])


@router.get("/accessible", response_model=AccessibleShopsResponse)
async def get_accessible_shops(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AccessibleShopsResponse:
    items = await service.list_accessible_shops(db, actor=user)
    return AccessibleShopsResponse(items=items, total=len(items))


@router.get("/discover", response_model=PublicShopListResponse)
async def discover_shops(
    q: Optional[str] = Query(default=None),
    category: Optional[ShopCategory] = Query(default=None),
    city: Optional[str] = Query(default=None),
    sort: str = Query(default="name", pattern="^(name|newest)$"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> PublicShopListResponse:
    items, total = await service.discover_public_shops(
        db, q=q, category=category, city=city, sort=sort, limit=limit, offset=offset
    )
    return PublicShopListResponse(
        items=[PublicShopRead.model_validate(s) for s in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/discover/{shop_id}", response_model=PublicShopRead)
async def get_discover_shop(
    shop_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> PublicShopRead:
    shop = await service.get_public_shop(db, shop_id=shop_id)
    return PublicShopRead.model_validate(shop)


@router.get("/discover/{shop_id}/products", response_model=PublicProductListResponse)
async def get_discover_shop_products(
    shop_id: uuid.UUID,
    q: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    sort: str = Query(default="name", pattern="^(name|price_asc|price_desc)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> PublicProductListResponse:
    items, total = await service.list_public_shop_products(
        db, shop_id=shop_id, q=q, category=category, sort=sort, limit=limit, offset=offset
    )
    return PublicProductListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/discover/{shop_id}/products/{product_id}", response_model=PublicProductRead)
async def get_discover_product_detail(
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> PublicProductRead:
    return await service.get_public_shop_product(db, shop_id=shop_id, product_id=product_id)


@router.post("/discover/{shop_id}/connect", response_model=CustomerProfileRead)
async def connect_customer_storefront(
    shop_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CustomerProfileRead:
    profile = await service.connect_customer_to_shop(db, shop_id=shop_id, actor=user)
    return CustomerProfileRead.model_validate(profile)


@router.post("", response_model=ShopRead, status_code=status.HTTP_201_CREATED)
async def create_shop(
    payload: ShopCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ShopRead:
    shop = await service.create_shop(
        db,
        owner=user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return ShopRead.model_validate(shop)


@router.get("/{shop_id}", response_model=ShopRead)
async def get_shop(
    shop_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ShopRead:
    shop = await service.get_shop_for_actor(db, shop_id=shop_id, actor=user)
    return ShopRead.model_validate(shop)


@router.patch("/{shop_id}", response_model=ShopRead)
async def patch_shop(
    shop_id: uuid.UUID,
    payload: ShopUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ShopRead:
    shop = await service.update_shop(
        db,
        shop_id=shop_id,
        actor=user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return ShopRead.model_validate(shop)


@router.post("/{shop_id}/members", response_model=ShopMemberRead, status_code=status.HTTP_201_CREATED)
async def add_member(
    shop_id: uuid.UUID,
    payload: ShopMemberAdd,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ShopMemberRead:
    member = await service.add_shop_member(
        db,
        shop_id=shop_id,
        actor=user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return ShopMemberRead.model_validate(member)


@router.get("/{shop_id}/members", response_model=List[ShopMemberRead])
async def get_members(
    shop_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ShopMemberRead]:
    members = await service.list_shop_members(db, shop_id=shop_id, actor=user)
    return [ShopMemberRead.model_validate(m) for m in members]


@router.post("/{shop_id}/customers", response_model=CustomerProfileRead, status_code=status.HTTP_201_CREATED)
async def create_customer(
    shop_id: uuid.UUID,
    payload: CustomerProfileCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CustomerProfileRead:
    customer = await service.upsert_customer_profile(
        db,
        shop_id=shop_id,
        actor=user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return CustomerProfileRead.model_validate(customer)


@router.get("/{shop_id}/customers", response_model=List[CustomerProfileRead])
async def get_customers(
    shop_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[CustomerProfileRead]:
    customers = await service.list_customers(db, shop_id=shop_id, actor=user)
    return [CustomerProfileRead.model_validate(c) for c in customers]

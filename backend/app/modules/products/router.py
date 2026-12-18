"""Product catalog API routes."""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ValidationError
from app.core.permissions import get_current_user
from app.modules.auth.models import User
from app.modules.products import service
from app.modules.products.schemas import (
    ProductAliasCreate,
    ProductAliasRead,
    ProductCreate,
    ProductListResponse,
    ProductRead,
    ProductUpdate,
)

router = APIRouter(tags=["Products & Catalog"])


@router.post("/shops/{shop_id}/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_product(
    shop_id: uuid.UUID,
    payload: ProductCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProductRead:
    product = await service.create_product(
        db,
        shop_id=shop_id,
        actor=user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return ProductRead.model_validate(product)


@router.get("/shops/{shop_id}/products", response_model=ProductListResponse)
async def list_products(
    shop_id: uuid.UUID,
    q: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    active_only: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProductListResponse:
    items, total = await service.list_products(
        db,
        shop_id=shop_id,
        actor=user,
        q=q,
        category=category,
        active_only=active_only,
        limit=limit,
        offset=offset,
    )
    return ProductListResponse(
        items=[ProductRead.model_validate(p) for p in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch("/shops/{shop_id}/products/{product_id}", response_model=ProductRead)
async def update_product(
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    payload: ProductUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProductRead:
    product = await service.update_product(
        db,
        shop_id=shop_id,
        product_id=product_id,
        actor=user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return ProductRead.model_validate(product)


@router.post(
    "/shops/{shop_id}/products/{product_id}/aliases",
    response_model=ProductAliasRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_alias(
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    payload: ProductAliasCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProductAliasRead:
    alias = await service.add_product_alias(
        db, shop_id=shop_id, product_id=product_id, actor=user, payload=payload
    )
    return ProductAliasRead.model_validate(alias)


@router.post("/shops/{shop_id}/products/{product_id}/image", response_model=ProductRead)
async def upload_product_image(
    shop_id: uuid.UUID,
    product_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProductRead:
    settings = get_settings()
    if file.content_type and not file.content_type.startswith("image/"):
        raise ValidationError("Uploaded file must be an image.", code="invalid_image_type")
    data = await file.read()
    if not data or len(data) > settings.max_upload_bytes:
        raise ValidationError("Image is empty or exceeds maximum allowed size.", code="invalid_image_size")
    try:
        product = await service.enroll_product_image(
            db,
            shop_id=shop_id,
            product_id=product_id,
            actor=user,
            image_bytes=data,
            filename=file.filename or "product.png",
        )
    except ValueError as exc:
        raise ValidationError(str(exc), code="invalid_image_data") from exc
    return ProductRead.model_validate(product)

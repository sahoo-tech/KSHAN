"""Product resolution and image recognition API routes."""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ValidationError
from app.core.permissions import get_current_user
from app.modules.auth.models import User
from app.modules.product_resolution import service
from app.modules.product_resolution.schemas import ProductResolveRequest, ProductResolveResponse

router = APIRouter(prefix="/products", tags=["Product Resolution Intelligence"])


@router.post("/resolve", response_model=ProductResolveResponse)
async def resolve_product(
    payload: ProductResolveRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProductResolveResponse:
    return await service.resolve_product(db, actor=user, payload=payload)


@router.post("/recognise-image", response_model=ProductResolveResponse)
async def recognise_image(
    shop_id: uuid.UUID = Form(...),
    hint_text: Optional[str] = Form(default=None),
    limit: int = Form(default=5),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProductResolveResponse:
    settings = get_settings()
    if file.content_type and not file.content_type.startswith("image/"):
        raise ValidationError("Uploaded file must be an image.", code="invalid_image_type")
    data = await file.read()
    if not data or len(data) > settings.max_upload_bytes:
        raise ValidationError("Image is empty or exceeds maximum allowed size.", code="invalid_image_size")
    try:
        return await service.recognise_product_image(
            db, shop_id=shop_id, actor=user, image_bytes=data, hint_text=hint_text, limit=limit
        )
    except ValueError as exc:
        raise ValidationError(str(exc), code="invalid_image_data") from exc

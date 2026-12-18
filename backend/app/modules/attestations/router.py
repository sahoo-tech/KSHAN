"""Physical-to-digital packing verification API routes."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ValidationError
from app.core.permissions import get_current_user
from app.modules.attestations import service
from app.modules.auth.models import User

router = APIRouter(tags=["Physical-to-Digital Verification"])


@router.post("/transactions/{transaction_id}/verify-packing")
async def verify_packing(
    transaction_id: uuid.UUID,
    file: UploadFile = File(...),
    observed_product_ids_csv: Optional[str] = Form(default=None),
    device_id: str = Form(default="smartphone"),
    manual_confirmed: bool = Form(default=False),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    settings = get_settings()
    data = await file.read()
    if not data or len(data) > settings.max_upload_bytes:
        raise ValidationError("Packing evidence image is empty or exceeds max upload size.")

    observed_ids: Optional[List[uuid.UUID]] = None
    if observed_product_ids_csv:
        try:
            observed_ids = [uuid.UUID(x.strip()) for x in observed_product_ids_csv.split(",") if x.strip()]
        except ValueError as exc:
            raise ValidationError("Invalid UUID in observed_product_ids_csv.") from exc

    return await service.verify_packing_with_evidence(
        db,
        transaction_id=transaction_id,
        actor=user,
        image_bytes=data,
        filename=file.filename or "packing.jpg",
        observed_product_ids=observed_ids,
        device_id=device_id,
        manual_confirmed=manual_confirmed,
    )

"""Physical-to-digital camera evidence and packing verification service."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.permissions import verify_shop_roles
from app.modules.attestations.models import CameraEvidence
from app.modules.auth.models import User, UserRole
from app.modules.documents.storage import get_storage_adapter
from app.modules.product_resolution.providers import ImageFeatureExtractor
from app.modules.products.models import Product
from app.modules.transactions.models import Transaction


async def verify_packing_with_evidence(
    db: AsyncSession,
    *,
    transaction_id: uuid.UUID,
    actor: User,
    image_bytes: bytes,
    filename: str,
    observed_product_ids: Optional[List[uuid.UUID]] = None,
    device_id: str = "smartphone",
    manual_confirmed: bool = False,
) -> Dict[str, Any]:
    tx = (await db.execute(select(Transaction).where(Transaction.id == transaction_id))).scalar_one_or_none()
    if tx is None:
        raise NotFoundError("Transaction not found.")
    await verify_shop_roles(db, shop_id=tx.shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])

    settings = get_settings()
    storage = get_storage_adapter()
    storage_key = await storage.save_bytes(prefix=f"packing/{tx.shop_id}/{tx.id}", filename=filename, data=image_bytes)

    extractor = ImageFeatureExtractor()
    sig = extractor.extract_signature(image_bytes)

    basket_product_ids = {it.product_id for it in tx.items}
    products = list(
        (await db.execute(select(Product).where(Product.id.in_(list(basket_product_ids))))).scalars().all()
    ) if basket_product_ids else []

    matched_ids: List[uuid.UUID] = []
    best_candidate: Optional[uuid.UUID] = None
    best_conf = 0.0

    for prod in products:
        vis_sig = (prod.metadata_json or {}).get("visual_signature")
        if isinstance(vis_sig, dict) and vis_sig.get("hist"):
            conf = extractor.compare_signatures(sig, vis_sig)
            if conf > best_conf:
                best_conf = conf
                best_candidate = prod.id
            if conf >= settings.image_verification_confidence_threshold:
                matched_ids.append(prod.id)

    if observed_product_ids:
        for oid in observed_product_ids:
            if oid in basket_product_ids and oid not in matched_ids:
                matched_ids.append(oid)

    missing_items = [str(pid) for pid in basket_product_ids if pid not in set(matched_ids)]
    unexpected_items = [str(oid) for oid in (observed_product_ids or []) if oid not in basket_product_ids]

    requires_manual = bool(missing_items or unexpected_items or best_conf < settings.image_verification_confidence_threshold) and not manual_confirmed
    verification_status = "MANUALLY_CONFIRMED" if manual_confirmed else ("VERIFIED_OBSERVATION" if not requires_manual else "NEEDS_MANUAL_CONFIRMATION")

    evidence = CameraEvidence(
        shop_id=tx.shop_id,
        transaction_id=tx.id,
        evidence_type="PACKING",
        image_storage_key=storage_key,
        product_candidate_id=best_candidate,
        model_version=extractor.model_version,
        confidence=round(best_conf, 4),
        device_id=device_id,
        processing_status=verification_status,
        requires_manual_confirmation=requires_manual,
        manual_confirmed_by=actor.id if manual_confirmed else None,
        verification_result={
            "matched_product_ids": [str(x) for x in matched_ids],
            "missing_product_ids": missing_items,
            "unexpected_product_ids": unexpected_items,
            "disclaimer": "Camera evidence assists packing verification and does not guarantee item identity or physical handover.",
        },
    )
    db.add(evidence)
    await db.commit()
    await db.refresh(evidence)

    return {
        "evidence_id": str(evidence.id),
        "transaction_id": str(tx.id),
        "model_version": evidence.model_version,
        "confidence": evidence.confidence,
        "processing_status": evidence.processing_status,
        "requires_manual_confirmation": evidence.requires_manual_confirmation,
        "verification_result": evidence.verification_result,
    }

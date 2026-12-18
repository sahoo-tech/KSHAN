"""Multi-modal product resolution service (deterministic + embedding + voice + image)."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.permissions import verify_shop_roles
from app.modules.auth.models import User, UserRole
from app.modules.product_resolution.providers import (
    ImageFeatureExtractor,
    get_embedding_provider,
    normalize_text,
    parse_spoken_description,
)
from app.modules.product_resolution.schemas import (
    ProductCandidate,
    ProductResolveRequest,
    ProductResolveResponse,
)
from app.modules.products.models import Product
from app.modules.products.units import normalize_unit


async def resolve_product(
    db: AsyncSession,
    *,
    actor: User,
    payload: ProductResolveRequest,
) -> ProductResolveResponse:
    await verify_shop_roles(
        db,
        shop_id=payload.shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.CUSTOMER, UserRole.SUPPLIER],
    )
    settings = get_settings()
    provider = get_embedding_provider(settings.embedding_provider)

    products = list(
        (
            await db.execute(
                select(Product).where(Product.shop_id == payload.shop_id, Product.is_active.is_(True))
            )
        )
        .scalars()
        .all()
    )

    parsed_qty: Optional[float] = None
    parsed_unit: Optional[str] = normalize_unit(payload.unit_hint) if payload.unit_hint else None

    raw_query = payload.query_text or payload.invoice_description or ""
    if payload.spoken_text:
        sqty, sunit, cleaned_spoken = parse_spoken_description(payload.spoken_text)
        parsed_qty = sqty
        if sunit and not parsed_unit:
            parsed_unit = normalize_unit(sunit)
        raw_query = cleaned_spoken if not raw_query else f"{raw_query} {cleaned_spoken}"

    norm_query = normalize_text(raw_query)
    candidates: List[ProductCandidate] = []

    for prod in products:
        score = 0.0
        evidence: List[str] = []
        matched_alias: Optional[str] = None

        # 1. Deterministic identifier checks first
        if payload.barcode and prod.barcode and payload.barcode.strip() == prod.barcode.strip():
            score = 0.99
            evidence.append("exact_barcode_match")
        elif payload.qr_code and prod.qr_code and payload.qr_code.strip() == prod.qr_code.strip():
            score = 0.99
            evidence.append("exact_qr_match")
        elif payload.sku and prod.sku and payload.sku.strip().lower() == prod.sku.strip().lower():
            score = 0.97
            evidence.append("exact_sku_match")
        else:
            # 2. Alias & name/description matching
            prod_name_norm = normalize_text(prod.name)
            if norm_query and prod_name_norm == norm_query:
                score = 0.94
                evidence.append("exact_name_match")
            else:
                for alias in prod.aliases:
                    alias_norm = normalize_text(alias.alias_text)
                    if norm_query and alias_norm == norm_query:
                        score = max(score, 0.93)
                        matched_alias = alias.alias_text
                        evidence.append(f"exact_alias_match:{alias.alias_text}")
                        break

                if norm_query:
                    best_text = prod.name
                    text_sim = provider.similarity(norm_query, best_text)
                    for alias in prod.aliases:
                        asim = provider.similarity(norm_query, alias.alias_text)
                        if asim > text_sim:
                            text_sim = asim
                            matched_alias = alias.alias_text
                    if prod.description:
                        dsim = provider.similarity(norm_query, f"{prod.name} {prod.description}")
                        text_sim = max(text_sim, dsim)

                    score = max(score, round(text_sim * 0.85, 4))
                    if text_sim >= 0.25:
                        evidence.append(f"text_similarity:{text_sim:.2f}")

            # 3. Attribute boosts (brand, category, unit, variant)
            if payload.brand and prod.brand and normalize_text(payload.brand) == normalize_text(prod.brand):
                score = min(0.96, score + 0.12)
                evidence.append(f"brand_match:{prod.brand}")
            if payload.category and normalize_text(payload.category) == normalize_text(prod.category):
                score = min(0.95, score + 0.06)
                evidence.append(f"category_match:{prod.category}")
            if parsed_unit and parsed_unit == normalize_unit(prod.unit):
                score = min(0.96, score + 0.05)
                evidence.append(f"unit_match:{prod.unit}")
            if payload.variant_hint and prod.variant_info:
                variant_blob = normalize_text(" ".join(str(v) for v in prod.variant_info.values()))
                if normalize_text(payload.variant_hint) in variant_blob:
                    score = min(0.96, score + 0.08)
                    evidence.append("variant_match")

        if score >= settings.product_resolution_candidate_threshold:
            candidates.append(
                ProductCandidate(
                    product_id=prod.id,
                    name=prod.name,
                    brand=prod.brand,
                    category=prod.category,
                    unit=prod.unit,
                    selling_price=prod.selling_price,
                    confidence=round(min(1.0, score), 4),
                    evidence=evidence,
                    matched_alias=matched_alias,
                )
            )

    candidates.sort(key=lambda c: c.confidence, reverse=True)
    top_candidates = candidates[: payload.limit]

    auto_id: Optional[uuid.UUID] = None
    requires_confirmation = True
    if not top_candidates:
        status_str = "NO_MATCH"
    else:
        top = top_candidates[0]
        ambiguous_gap = len(top_candidates) > 1 and (top.confidence - top_candidates[1].confidence) < 0.08
        if top.confidence >= settings.product_resolution_auto_threshold and not ambiguous_gap:
            status_str = "MATCHED"
            requires_confirmation = False
            auto_id = top.product_id
        elif ambiguous_gap:
            status_str = "AMBIGUOUS"
        else:
            status_str = "CONFIRMATION_REQUIRED"

    return ProductResolveResponse(
        shop_id=payload.shop_id,
        normalized_query=norm_query,
        parsed_quantity=parsed_qty,
        parsed_unit=parsed_unit,
        resolution_status=status_str,
        requires_confirmation=requires_confirmation,
        auto_selected_product_id=auto_id,
        confidence_threshold=settings.product_resolution_auto_threshold,
        model_version=provider.version,
        candidates=top_candidates,
    )


async def recognise_product_image(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    image_bytes: bytes,
    hint_text: Optional[str] = None,
    limit: int = 5,
) -> ProductResolveResponse:
    await verify_shop_roles(
        db,
        shop_id=shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.CUSTOMER],
    )
    settings = get_settings()
    extractor = ImageFeatureExtractor()
    query_sig = extractor.extract_signature(image_bytes)
    text_provider = get_embedding_provider(settings.embedding_provider)

    products = list(
        (
            await db.execute(
                select(Product).where(Product.shop_id == shop_id, Product.is_active.is_(True))
            )
        )
        .scalars()
        .all()
    )

    candidates: List[ProductCandidate] = []
    for prod in products:
        evidence: List[str] = []
        vis_sig = (prod.metadata_json or {}).get("visual_signature")
        score = 0.0
        if isinstance(vis_sig, dict) and vis_sig.get("hist"):
            sim = extractor.compare_signatures(query_sig, vis_sig)
            score = max(score, sim)
            evidence.append(f"visual_signature_similarity:{sim:.2f}")
        if hint_text:
            tsim = text_provider.similarity(hint_text, prod.name)
            score = max(score, round(tsim * 0.85, 4))
            if tsim >= 0.25:
                evidence.append(f"hint_text_similarity:{tsim:.2f}")

        if score >= settings.product_resolution_candidate_threshold:
            candidates.append(
                ProductCandidate(
                    product_id=prod.id,
                    name=prod.name,
                    brand=prod.brand,
                    category=prod.category,
                    unit=prod.unit,
                    selling_price=prod.selling_price,
                    confidence=round(min(1.0, score), 4),
                    evidence=evidence,
                )
            )

    candidates.sort(key=lambda c: c.confidence, reverse=True)
    top_candidates = candidates[:limit]

    # Never auto-select solely from uncertain camera recognition
    auto_id: Optional[uuid.UUID] = None
    requires_confirmation = True
    if not top_candidates:
        status_str = "NO_MATCH"
    else:
        top = top_candidates[0]
        ambiguous_gap = len(top_candidates) > 1 and (top.confidence - top_candidates[1].confidence) < 0.08
        if top.confidence >= settings.image_verification_confidence_threshold and not ambiguous_gap:
            status_str = "CONFIRMATION_REQUIRED"  # Explicit human confirmation recommended for image-based match
        elif ambiguous_gap:
            status_str = "AMBIGUOUS"
        else:
            status_str = "CONFIRMATION_REQUIRED"

    return ProductResolveResponse(
        shop_id=shop_id,
        normalized_query=normalize_text(hint_text or ""),
        resolution_status=status_str,
        requires_confirmation=requires_confirmation,
        auto_selected_product_id=auto_id,
        confidence_threshold=settings.image_verification_confidence_threshold,
        model_version=extractor.model_version,
        candidates=top_candidates,
        metadata={"image_dimensions": f"{query_sig['width']}x{query_sig['height']}", "edge_energy": query_sig["edge_energy"]},
    )

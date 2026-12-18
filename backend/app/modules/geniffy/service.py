"""Geniffy persistent memory orchestration service with tenant permissions, consent checks, and resilience."""
from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthorizationError, ExternalServiceError, NotFoundError
from app.core.permissions import verify_shop_roles
from app.modules.audit.service import record_audit
from app.modules.auth.models import User, UserRole
from app.modules.geniffy.models import GeniffyMemoryRef
from app.modules.geniffy.provider import GeniffyMemoryAdapter, build_space_name
from app.modules.geniffy.schemas import (
    GeniffyMemoryCorrectRequest,
    GeniffyMemoryRetrieveRequest,
    GeniffyMemorySaveRequest,
    GeniffyMemorySaveResponse,
    GeniffyWorkflowContinueRequest,
)
from app.modules.shops.models import CustomerProfile


async def _enforce_scope_permission_and_consent(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    actor: User,
    scope_type: str,
    scope_id: str,
    consent_granted: bool = False,
) -> None:
    role = await verify_shop_roles(
        db,
        shop_id=shop_id,
        user=actor,
        allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF, UserRole.CUSTOMER, UserRole.SUPPLIER],
    )
    if scope_type in ("SHOP", "WORKFLOW", "SUPPLIER") and role not in (
        UserRole.SHOP_OWNER,
        UserRole.SHOP_STAFF,
        UserRole.PLATFORM_ADMIN,
    ):
        raise AuthorizationError("Only shop owner or staff can access shop/workflow/supplier memory.")

    if scope_type == "CUSTOMER":
        try:
            cust_uuid = uuid.UUID(scope_id)
        except ValueError:
            cust_uuid = None
        if cust_uuid is not None:
            cust = (
                await db.execute(
                    select(CustomerProfile).where(CustomerProfile.id == cust_uuid, CustomerProfile.shop_id == shop_id)
                )
            ).scalar_one_or_none()
            if cust is None:
                raise NotFoundError("Customer profile not found in this shop.")
            if role == UserRole.CUSTOMER and cust.user_id != actor.id:
                raise AuthorizationError("Cannot access another customer's Geniffy memory.")
            if not cust.geniffy_consent and not consent_granted:
                raise AuthorizationError(
                    "Explicit customer consent is required before saving/reading customer memory in Geniffy.",
                    code="customer_geniffy_consent_required",
                )


async def save_memory_context(
    db: AsyncSession,
    *,
    actor: User,
    payload: GeniffyMemorySaveRequest,
    adapter: Optional[GeniffyMemoryAdapter] = None,
    request_id: Optional[str] = None,
) -> GeniffyMemorySaveResponse:
    await _enforce_scope_permission_and_consent(
        db,
        shop_id=payload.shop_id,
        actor=actor,
        scope_type=payload.scope_type,
        scope_id=payload.scope_id,
        consent_granted=payload.consent_granted,
    )
    adapter = adapter or GeniffyMemoryAdapter()
    space_name = build_space_name(str(payload.shop_id), payload.scope_type, payload.scope_id)
    ext_id = payload.external_id or f"kshan:{payload.scope_type.lower()}:{uuid.uuid4().hex[:12]}"
    labels = {
        **payload.labels,
        "project": f"kshan-{payload.shop_id}",
        "scope_type": payload.scope_type,
        "scope_id": payload.scope_id,
    }

    out = await adapter.save_memory(
        space_name=space_name,
        text=payload.text,
        title=payload.title,
        external_id=ext_id,
        labels=labels,
    )

    ref = GeniffyMemoryRef(
        shop_id=payload.shop_id,
        actor_id=actor.id,
        scope_type=payload.scope_type,
        scope_id=payload.scope_id,
        space_name=space_name,
        external_id=ext_id,
        source_id=out.source_id,
        geniffy_status=out.status,
        consent_verified=True,
        labels_json=labels,
    )
    db.add(ref)
    await record_audit(
        db,
        action="geniffy.memory_save",
        resource_type="geniffy_memory_ref",
        resource_id=str(ref.id),
        actor_id=actor.id,
        shop_id=payload.shop_id,
        details={"source_id": out.source_id, "space_name": space_name, "scope_type": payload.scope_type},
        request_id=request_id,
    )
    await db.commit()
    return GeniffyMemorySaveResponse(
        ref_id=ref.id,
        space_name=space_name,
        source_id=out.source_id,
        external_id=ext_id,
        geniffy_status=out.status,
    )


async def retrieve_memory_context(
    db: AsyncSession,
    *,
    actor: User,
    payload: GeniffyMemoryRetrieveRequest,
    adapter: Optional[GeniffyMemoryAdapter] = None,
) -> Dict[str, Any]:
    await _enforce_scope_permission_and_consent(
        db,
        shop_id=payload.shop_id,
        actor=actor,
        scope_type=payload.scope_type,
        scope_id=payload.scope_id,
        consent_granted=True,
    )
    adapter = adapter or GeniffyMemoryAdapter()
    space_name = build_space_name(str(payload.shop_id), payload.scope_type, payload.scope_id)
    return await adapter.retrieve_memory(
        space_name=space_name,
        query=payload.query,
        project=f"kshan-{payload.shop_id}",
        labels=payload.labels,
        limit=payload.limit,
        question=payload.question,
    )


async def continue_workflow_from_memory(
    db: AsyncSession,
    *,
    actor: User,
    payload: GeniffyWorkflowContinueRequest,
    adapter: Optional[GeniffyMemoryAdapter] = None,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    await _enforce_scope_permission_and_consent(
        db,
        shop_id=payload.shop_id,
        actor=actor,
        scope_type="WORKFLOW",
        scope_id=payload.workflow_id,
    )
    adapter = adapter or GeniffyMemoryAdapter()
    space_name = build_space_name(str(payload.shop_id), "WORKFLOW", payload.workflow_id)

    try:
        retrieved = await adapter.retrieve_memory(
            space_name=space_name,
            query=payload.query,
            project=f"kshan-{payload.shop_id}",
            limit=10,
            question=payload.query,
        )
    except ExternalServiceError as exc:
        # Resilient fallback: report unavailable Geniffy without breaking core retail operations
        return {
            "workflow_id": payload.workflow_id,
            "continued": False,
            "geniffy_available": False,
            "error_code": exc.code,
            "message": exc.message,
        }

    # Record workflow continuation checkpoint back to Geniffy
    has_prior_context = bool(
        retrieved.get("memories") or retrieved.get("saved_matches") or retrieved.get("briefing")
    )
    save_note = (
        f"Workflow '{payload.workflow_id}' continued in a new independent session with action "
        f"'{payload.continuation_action}'. Notes: {payload.notes or 'Resumed from Geniffy context.'}"
    )
    saved_next = await adapter.save_memory(
        space_name=space_name,
        text=save_note,
        title=f"Workflow Continuation: {payload.workflow_id}",
        external_id=f"workflow:{payload.workflow_id}:continued:{uuid.uuid4().hex[:8]}",
        labels={"project": f"kshan-{payload.shop_id}", "scope_type": "WORKFLOW", "scope_id": payload.workflow_id},
    )

    await record_audit(
        db,
        action="geniffy.workflow_continue",
        resource_type="geniffy_workflow",
        resource_id=payload.workflow_id,
        actor_id=actor.id,
        shop_id=payload.shop_id,
        details={"source_id": saved_next.source_id, "prior_context_found": has_prior_context},
        request_id=request_id,
    )
    await db.commit()

    return {
        "workflow_id": payload.workflow_id,
        "continued": True,
        "geniffy_available": True,
        "prior_context_found": has_prior_context,
        "retrieved_context": retrieved,
        "continuation_source_id": saved_next.source_id,
    }


async def correct_memory_entry(
    db: AsyncSession,
    *,
    actor: User,
    payload: GeniffyMemoryCorrectRequest,
    adapter: Optional[GeniffyMemoryAdapter] = None,
) -> Dict[str, Any]:
    await _enforce_scope_permission_and_consent(
        db,
        shop_id=payload.shop_id,
        actor=actor,
        scope_type=payload.scope_type,
        scope_id=payload.scope_id,
        consent_granted=True,
    )
    adapter = adapter or GeniffyMemoryAdapter()
    space_name = build_space_name(str(payload.shop_id), payload.scope_type, payload.scope_id)
    return await adapter.correct_memory(
        space_name=space_name,
        memory_id=payload.memory_id,
        corrected_text=payload.corrected_text,
    )


async def delete_memory_source(
    db: AsyncSession,
    *,
    actor: User,
    shop_id: uuid.UUID,
    source_id: str,
    adapter: Optional[GeniffyMemoryAdapter] = None,
) -> Dict[str, Any]:
    await verify_shop_roles(db, shop_id=shop_id, user=actor, allowed_roles=[UserRole.SHOP_OWNER, UserRole.SHOP_STAFF])
    ref = (
        await db.execute(
            select(GeniffyMemoryRef).where(
                GeniffyMemoryRef.shop_id == shop_id,
                GeniffyMemoryRef.source_id == source_id,
            )
        )
    ).scalar_one_or_none()
    if ref is None:
        raise NotFoundError("Geniffy memory reference not found for this shop.")
    adapter = adapter or GeniffyMemoryAdapter()
    await adapter.delete_source(space_name=ref.space_name, source_id=source_id)
    ref.geniffy_status = "forgotten"
    await db.commit()
    return {"deleted_source_id": source_id, "status": "forgotten"}

"""Geniffy persistent memory integration tests: cross-session persistence, safety, permissions, and resilience."""
from __future__ import annotations

import json
import os

import httpx
import pytest
from httpx import AsyncClient

from app.core.exceptions import ExternalServiceError, ValidationError
from app.modules.geniffy.provider import GeniffyMemoryAdapter
from app.modules.geniffy.schemas import GeniffyMemorySaveRequest, GeniffyWorkflowContinueRequest
from app.modules.geniffy.service import continue_workflow_from_memory, save_memory_context
from app.tests.conftest import auth_headers, register_and_auth


def _in_memory_geniffy_transport(backing_store: dict) -> httpx.MockTransport:
    """HTTP transport implementing the real Geniffy /v1 REST contract for deterministic offline testing."""

    def handler(request: httpx.Request) -> httpx.Response:
        auth = request.headers.get("authorization", "")
        if auth == "Bearer gnf_live_invalid_key":
            return httpx.Response(401, json={"error": {"code": "unauthorized", "message": "Invalid API key."}})
        if request.headers.get("x-geniffy-space") == "simulate_timeout":
            raise httpx.ReadTimeout("Simulated Geniffy timeout", request=request)

        space = request.headers.get("x-geniffy-space", "default")
        space_bucket = backing_store.setdefault(space, [])
        path = request.url.path

        if request.method == "GET" and path == "/v1/me":
            return httpx.Response(200, json={"space": space})
        if request.method == "GET" and path == "/v1/usage":
            return httpx.Response(200, json={"state": "ok"})
        if request.method == "POST" and path == "/v1/memories":
            body = json.loads(request.content.decode("utf-8"))
            src_id = f"source:test_{len(space_bucket) + 1}"
            rec = {
                "id": len(space_bucket) + 1,
                "source_id": src_id,
                "text": body["text"],
                "title": body.get("title", ""),
                "external_id": body.get("external_id"),
                "labels": body.get("labels", {}),
            }
            space_bucket.append(rec)
            return httpx.Response(
                200,
                json={"source": {"id": src_id, "kind": "note", "title": rec["title"], "status": "learned", "external_id": rec["external_id"]}},
            )
        if request.method == "POST" and path == "/v1/search":
            body = json.loads(request.content.decode("utf-8"))
            q = body.get("q", "").lower()
            matches = [r for r in space_bucket if any(tok in r["text"].lower() for tok in q.split() if len(tok) > 2)]
            if not matches:
                matches = list(space_bucket)
            return httpx.Response(
                200,
                json={
                    "memories": [
                        {
                            "id": m["id"],
                            "text": m["text"],
                            "kind": "detail",
                            "source": {"id": m["source_id"], "kind": "note", "title": m["title"], "labels": m["labels"]},
                        }
                        for m in matches
                    ],
                    "saved": [{"text": m["text"], "status": "learned"} for m in matches],
                    "episodes": [],
                    "lessons": [],
                    "intentions": [],
                },
            )
        if request.method == "POST" and path == "/v1/briefing":
            lines = [f"- {m['text']}" for m in space_bucket]
            return httpx.Response(200, json={"briefing": "\n".join(lines) or "No memories yet."})
        if request.method == "POST" and path == "/v1/ask":
            body = json.loads(request.content.decode("utf-8"))
            text = space_bucket[-1]["text"] if space_bucket else None
            return httpx.Response(
                200,
                json={
                    "question": body["question"],
                    "answer": text,
                    "memories": [],
                    "message": None if text else "Nothing stored supports this.",
                },
            )
        return httpx.Response(404, json={"error": {"code": "not_found", "message": "Not found"}})

    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_geniffy_cross_session_persistence_and_workflow_continuation(client: AsyncClient, test_db) -> None:
    owner = await register_and_auth(client, phone="+919800000501", full_name="Geniffy Owner", role="SHOP_OWNER")
    outsider = await register_and_auth(client, phone="+919800000502", full_name="Outsider", role="SHOP_OWNER")
    cust_user = await register_and_auth(client, phone="+919800000503", full_name="NoConsent Cust", role="CUSTOMER")

    shop = (
        await client.post(
            "/api/v1/shops",
            json={"name": "Geniffy Kirana", "category": "GROCERY_KIRANA", "phone": "+919800000501"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    shop_id = shop["id"]

    cust = (
        await client.post(
            f"/api/v1/shops/{shop_id}/customers",
            json={"name": "NoConsent", "phone": "+919800000503", "geniffy_consent": False},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()

    # Shared external Geniffy store across independent adapter/session instances
    external_geniffy_store: dict = {}
    transport = _in_memory_geniffy_transport(external_geniffy_store)

    # 1. Session 1: Save shop workflow context through real AsyncGeniffy client
    from app.modules.auth.models import User
    from sqlalchemy import select
    import uuid

    owner_model = (await test_db.execute(select(User).where(User.id == uuid.UUID(owner["user"]["id"])))).scalar_one()
    outsider_model = (await test_db.execute(select(User).where(User.id == uuid.UUID(outsider["user"]["id"])))).scalar_one()

    async with httpx.AsyncClient(transport=transport) as http1:
        adapter1 = GeniffyMemoryAdapter(api_key="gnf_live_test_valid_key", http_client=http1)
        saved = await save_memory_context(
            test_db,
            actor=owner_model,
            payload=GeniffyMemorySaveRequest(
                shop_id=uuid.UUID(shop_id),
                scope_type="WORKFLOW",
                scope_id="restock-rice-friday",
                title="Friday Basmati Restock Instruction",
                text="Order 50 kg India Gate Basmati from Metro Wholesale before Friday 10 AM; local alias is chawal.",
            ),
            adapter=adapter1,
        )
        assert saved.source_id.startswith("source:")
        assert saved.geniffy_status == "learned"

    # Session 1 is now closed! Verify Session 2 with a brand-new adapter & HTTP client retrieves and continues workflow!
    async with httpx.AsyncClient(transport=transport) as http2:
        adapter2 = GeniffyMemoryAdapter(api_key="gnf_live_test_valid_key", http_client=http2)
        cont = await continue_workflow_from_memory(
            test_db,
            actor=owner_model,
            payload=GeniffyWorkflowContinueRequest(
                shop_id=uuid.UUID(shop_id),
                workflow_id="restock-rice-friday",
                query="Basmati restock instruction",
                continuation_action="prepare_draft_po",
            ),
            adapter=adapter2,
        )
        assert cont["continued"] is True
        assert cont["prior_context_found"] is True
        assert "Metro Wholesale" in cont["retrieved_context"]["briefing"]

    # 2. Secret/OTP scrubbing blocks sensitive data from reaching Geniffy
    async with httpx.AsyncClient(transport=transport) as http3:
        adapter3 = GeniffyMemoryAdapter(api_key="gnf_live_test_valid_key", http_client=http3)
        with pytest.raises(ValidationError):
            await save_memory_context(
                test_db,
                actor=owner_model,
                payload=GeniffyMemorySaveRequest(
                    shop_id=uuid.UUID(shop_id),
                    scope_type="SHOP",
                    scope_id="bad",
                    title="Secret leak",
                    text="Customer otp=123456 and upi_pin=9876",
                ),
                adapter=adapter3,
            )

    # 3. Cross-tenant permission & customer consent enforcement
    from app.core.exceptions import AuthorizationError

    async with httpx.AsyncClient(transport=transport) as http4:
        adapter4 = GeniffyMemoryAdapter(api_key="gnf_live_test_valid_key", http_client=http4)
        with pytest.raises(AuthorizationError):
            await save_memory_context(
                test_db,
                actor=outsider_model,
                payload=GeniffyMemorySaveRequest(
                    shop_id=uuid.UUID(shop_id),
                    scope_type="SHOP",
                    scope_id="hijack",
                    title="Unauthorized",
                    text="Should fail",
                ),
                adapter=adapter4,
            )
        with pytest.raises(AuthorizationError):
            await save_memory_context(
                test_db,
                actor=owner_model,
                payload=GeniffyMemorySaveRequest(
                    shop_id=uuid.UUID(shop_id),
                    scope_type="CUSTOMER",
                    scope_id=cust["id"],
                    title="Unconsented",
                    text="Customer prefers evening delivery",
                    consent_granted=False,
                ),
                adapter=adapter4,
            )

    # 4. Invalid credentials, timeout, and unavailable provider graceful handling
    async with httpx.AsyncClient(transport=transport) as http_err:
        bad_cred = GeniffyMemoryAdapter(api_key="gnf_live_invalid_key", http_client=http_err)
        st = await bad_cred.status()
        assert st["available"] is False and st["status"] == "invalid_credentials"

        timeout_adapter = GeniffyMemoryAdapter(api_key="gnf_live_test_valid_key", http_client=http_err)
        with pytest.raises(ExternalServiceError):
            await timeout_adapter.retrieve_memory(space_name="simulate_timeout", query="anything")

        missing_cred = GeniffyMemoryAdapter(api_key="", http_client=http_err)
        degraded = await continue_workflow_from_memory(
            test_db,
            actor=owner_model,
            payload=GeniffyWorkflowContinueRequest(
                shop_id=uuid.UUID(shop_id),
                workflow_id="restock-rice-friday",
                query="Basmati",
            ),
            adapter=missing_cred,
        )
        assert degraded["continued"] is False
        assert degraded["geniffy_available"] is False

    # 5. API endpoint /api/v1/geniffy/status works cleanly without exposing key
    status_resp = await client.get("/api/v1/geniffy/status", headers=auth_headers(owner["access_token"]))
    assert status_resp.status_code == 200
    assert "api_key" not in status_resp.json()

    # Optional live Geniffy cloud check if GENIFFY_API_KEY is present in environment
    if os.getenv("GENIFFY_API_KEY"):
        live_adapter = GeniffyMemoryAdapter()
        live_status = await live_adapter.status()
        assert live_status["configured"] is True

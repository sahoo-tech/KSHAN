"""Real Geniffy SDK provider adapter with secret scrubbing, timeouts, and graceful degradation."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import httpx
from geniffy import (
    APIConnectionError,
    AsyncGeniffy,
    AuthenticationError as GeniffyAuthError,
    GeniffyError,
    NotFoundError as GeniffyNotFoundError,
    RateLimitError,
    UsageLimitError,
)

from app.core.config import get_settings
from app.core.exceptions import ExternalServiceError, ValidationError
from app.core.logging import get_logger

logger = get_logger("kshan.geniffy")

# Refuse sending OTPs, API keys, JWTs, or payment credentials to Geniffy
_FORBIDDEN_PATTERNS = [
    re.compile(r"gnf_live_[A-Za-z0-9_\-]+", re.I),
    re.compile(r"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+"),  # JWT
    re.compile(r"\b(?:otp|pin|cvv|password|upi_pin|secret_key)\s*[:=]\s*\S+", re.I),
    re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.I),
]


def validate_memory_safety(text: str) -> None:
    for pat in _FORBIDDEN_PATTERNS:
        if pat.search(text or ""):
            raise ValidationError(
                "Memory text appears to contain secrets, tokens, OTPs, or payment credentials and was rejected.",
                code="geniffy_sensitive_data_blocked",
            )


def build_space_name(shop_id: str, scope_type: str, scope_id: str) -> str:
    raw = f"kshan_{scope_type.lower()}_{shop_id[:8]}_{scope_id}"
    cleaned = re.sub(r"[^A-Za-z0-9._@+\-]", "_", raw)
    return cleaned[:128]


@dataclass
class GeniffySaveOutput:
    source_id: str
    status: str
    title: str
    external_id: Optional[str]


class GeniffyMemoryAdapter:
    """Adapter encapsulating the official AsyncGeniffy SDK."""

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        region: Optional[str] = None,
        timeout: Optional[float] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.geniffy_api_key
        self.base_url = base_url if base_url is not None else settings.geniffy_base_url
        self.region = region or settings.geniffy_region
        self.timeout = timeout if timeout is not None else settings.geniffy_timeout_seconds
        self.enabled = settings.geniffy_enabled
        self._http_client = http_client

    def is_configured(self) -> bool:
        return bool(self.enabled and self.api_key and self.api_key.strip())

    def _client(self) -> AsyncGeniffy:
        if not self.enabled:
            raise ExternalServiceError("Geniffy integration is disabled by configuration.", code="geniffy_disabled")
        if not self.api_key or not self.api_key.strip():
            raise ExternalServiceError(
                "GENIFFY_API_KEY is not configured; cannot reach Geniffy.",
                code="geniffy_missing_credentials",
            )
        try:
            return AsyncGeniffy(
                api_key=self.api_key,
                base_url=self.base_url or None,
                region=self.region,
                timeout=self.timeout,
                max_retries=2,
                http_client=self._http_client,
                integration="kshan-backend/0.1.0",
            )
        except GeniffyAuthError as exc:
            raise ExternalServiceError(str(exc), code="geniffy_auth_config_error") from exc

    async def status(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "configured": False,
                "available": False,
                "status": "awaiting_credentials",
                "sdk_package": "geniffy",
            }
        client = self._client()
        try:
            me = await client.me()
            usage = await client.usage()
            return {
                "configured": True,
                "available": True,
                "status": "connected",
                "region": self.region,
                "account_space": me.get("space"),
                "plan_state": usage.get("state"),
            }
        except GeniffyAuthError as exc:
            return {"configured": True, "available": False, "status": "invalid_credentials", "detail": str(exc)}
        except (APIConnectionError, RateLimitError, UsageLimitError, GeniffyError) as exc:
            return {"configured": True, "available": False, "status": "unavailable", "detail": str(exc)}
        finally:
            if self._http_client is None:
                await client.close()

    async def save_memory(
        self,
        *,
        space_name: str,
        text: str,
        title: str,
        external_id: str,
        labels: Dict[str, str],
    ) -> GeniffySaveOutput:
        validate_memory_safety(text)
        client = self._client()
        try:
            mem = client.space(space_name)
            source = await mem.memories.add(
                text=text,
                title=title,
                external_id=external_id,
                labels=labels,
            )
            return GeniffySaveOutput(
                source_id=source.id,
                status=source.status,
                title=source.title,
                external_id=source.external_id,
            )
        except GeniffyAuthError as exc:
            raise ExternalServiceError(f"Geniffy authentication failed: {exc}", code="geniffy_auth_failed") from exc
        except (APIConnectionError, RateLimitError, UsageLimitError, GeniffyError) as exc:
            raise ExternalServiceError(f"Geniffy service unavailable: {exc}", code="geniffy_unavailable") from exc
        finally:
            if self._http_client is None:
                await client.close()

    async def retrieve_memory(
        self,
        *,
        space_name: str,
        query: str,
        project: Optional[str] = None,
        labels: Optional[Dict[str, str]] = None,
        limit: int = 10,
        question: Optional[str] = None,
    ) -> Dict[str, Any]:
        client = self._client()
        try:
            mem = client.space(space_name)
            search_res = await mem.search_full(query, limit=limit, labels=labels)
            briefing_text = await mem.briefing(project=project, cue=query, budget_chars=4000)
            answer_data = None
            if question:
                ans = await mem.ask(question, labels=labels)
                answer_data = {
                    "question": ans.question,
                    "answer": ans.answer,
                    "message": ans.message,
                    "why": ans.why,
                }
            return {
                "space": space_name,
                "memories": [
                    {
                        "id": m.id,
                        "text": m.text,
                        "kind": m.kind,
                        "about": m.about,
                        "said_at": m.said_at,
                        "source_id": m.source.id if m.source else None,
                    }
                    for m in search_res.get("memories", [])
                ],
                "saved_matches": search_res.get("saved", []),
                "episodes": search_res.get("episodes", []),
                "lessons": search_res.get("lessons", []),
                "intentions": search_res.get("intentions", []),
                "briefing": briefing_text,
                "answer": answer_data,
            }
        except GeniffyAuthError as exc:
            raise ExternalServiceError(f"Geniffy authentication failed: {exc}", code="geniffy_auth_failed") from exc
        except (APIConnectionError, RateLimitError, UsageLimitError, GeniffyError) as exc:
            raise ExternalServiceError(f"Geniffy service unavailable: {exc}", code="geniffy_unavailable") from exc
        finally:
            if self._http_client is None:
                await client.close()

    async def correct_memory(self, *, space_name: str, memory_id: int, corrected_text: str) -> Dict[str, Any]:
        validate_memory_safety(corrected_text)
        client = self._client()
        try:
            return await client.space(space_name).memories.correct(memory_id, corrected_text)
        except GeniffyNotFoundError as exc:
            raise ExternalServiceError(f"Memory {memory_id} not found in Geniffy.", code="geniffy_not_found") from exc
        except (APIConnectionError, GeniffyAuthError, GeniffyError) as exc:
            raise ExternalServiceError(f"Geniffy correction failed: {exc}", code="geniffy_unavailable") from exc
        finally:
            if self._http_client is None:
                await client.close()

    async def delete_source(self, *, space_name: str, source_id: str) -> None:
        client = self._client()
        try:
            await client.space(space_name).sources.delete(source_id=source_id)
        except GeniffyNotFoundError:
            return
        except (APIConnectionError, GeniffyAuthError, GeniffyError) as exc:
            raise ExternalServiceError(f"Geniffy delete failed: {exc}", code="geniffy_unavailable") from exc
        finally:
            if self._http_client is None:
                await client.close()

"""Sliding-window rate limiter with optional Redis backend and local memory fallback."""
from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import Request

from app.core.exceptions import RateLimitExceededError


class InMemoryRateLimiter:
    def __init__(self) -> None:
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        async with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise RateLimitExceededError(
                    f"Rate limit exceeded for {key}. Try again later.",
                    details={"limit": limit, "window_seconds": window_seconds},
                )
            bucket.append(now)

    async def reset(self) -> None:
        async with self._lock:
            self._buckets.clear()


rate_limiter = InMemoryRateLimiter()


def rate_limit_dependency(scope: str, limit: int, window_seconds: int = 60):
    async def _dep(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        await rate_limiter.check(f"{scope}:{client_ip}", limit=limit, window_seconds=window_seconds)

    return _dep

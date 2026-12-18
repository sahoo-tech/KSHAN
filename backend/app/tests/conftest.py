"""Pytest fixtures for KSHAN backend tests (supports PostgreSQL via TEST_DATABASE_URL or isolated async SQLite)."""
from __future__ import annotations

import os
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

import app.core.models_registry  # noqa: F401
from app.core.database import Base, get_engine, get_session_factory, reset_engine
from app.core.rate_limit import rate_limiter
from app.main import app


@pytest_asyncio.fixture(scope="function")
async def test_db(tmp_path) -> AsyncGenerator[AsyncSession, None]:
    db_url = os.getenv("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path / 'kshan_test.db'}"
    os.environ["LOCAL_STORAGE_PATH"] = str(tmp_path / "storage")
    await rate_limiter.reset()
    reset_engine(db_url)
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    factory = get_session_factory()
    async with factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(test_db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


async def register_and_auth(
    client: AsyncClient,
    *,
    phone: str,
    full_name: str,
    role: str = "CUSTOMER",
    device_id: str = "phone-1",
) -> dict:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "phone": phone,
            "full_name": full_name,
            "role": role,
            "password": "StrongPassword123!",
            "device_id": device_id,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def auth_headers(token: str, extra: dict | None = None) -> dict:
    h = {"Authorization": f"Bearer {token}"}
    if extra:
        h.update(extra)
    return h

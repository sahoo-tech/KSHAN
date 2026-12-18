"""KSHAN FastAPI application entrypoint with observability, security headers, health, and versioned APIs."""
from __future__ import annotations

import shutil
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

import app.core.models_registry  # noqa: F401
from app.core.config import get_settings
from app.core.database import get_db, get_engine
from app.core.event_bus import event_bus
from app.core.exceptions import register_exception_handlers
from app.core.logging import bind_log_context, clear_log_context, configure_logging, get_logger
from app.modules.analytics.router import router as analytics_router
from app.modules.attestations.router import router as attestations_router
from app.modules.auth.router import router as auth_router
from app.modules.geniffy.provider import GeniffyMemoryAdapter
from app.modules.geniffy.router import router as geniffy_router
from app.modules.inventory.router import router as inventory_router
from app.modules.logistics.router import router as logistics_router
from app.modules.payments.router import router as payments_router
from app.modules.procurement.router import router as procurement_router
from app.modules.product_resolution.router import router as resolution_router
from app.modules.products.router import router as products_router
from app.modules.returns.router import router as returns_router
from app.modules.shops.router import router as shops_router
from app.modules.transactions.router import router as transactions_router
from app.workers.models import OutboxEvent, OutboxStatus

logger = get_logger("kshan.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.debug)
    logger.info("kshan_startup", env=settings.app_env, otp_dev_mode=settings.otp_dev_mode)
    yield
    await get_engine().dispose()
    logger.info("kshan_shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Smartphone-Native Intelligent Retail, Transaction & Logistics Operating System",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_and_security_headers(request: Request, call_next) -> Response:
        clear_log_context()
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        corr_id = request.headers.get("X-Correlation-ID") or req_id
        request.state.request_id = req_id
        request.state.correlation_id = corr_id
        bind_log_context(request_id=req_id, correlation_id=corr_id)

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        response.headers["X-Request-ID"] = req_id
        response.headers["X-Correlation-ID"] = corr_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"

        logger.info(
            "http_request",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
        )
        return response

    register_exception_handlers(app)

    prefix = settings.api_v1_prefix
    app.include_router(auth_router, prefix=prefix)
    app.include_router(shops_router, prefix=prefix)
    app.include_router(products_router, prefix=prefix)
    app.include_router(resolution_router, prefix=prefix)
    app.include_router(inventory_router, prefix=prefix)
    app.include_router(transactions_router, prefix=prefix)
    app.include_router(attestations_router, prefix=prefix)
    app.include_router(payments_router, prefix=prefix)
    app.include_router(procurement_router, prefix=prefix)
    app.include_router(logistics_router, prefix=prefix)
    app.include_router(returns_router, prefix=prefix)
    app.include_router(analytics_router, prefix=prefix)
    app.include_router(geniffy_router, prefix=prefix)

    @app.get("/health", tags=["Health & Observability"])
    async def health() -> Dict[str, Any]:
        return {"status": "ok", "service": settings.app_name, "env": settings.app_env}

    @app.get("/health/ready", tags=["Health & Observability"])
    async def health_ready(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
        await db.execute(text("SELECT 1"))
        dead_letters = int(
            (
                await db.execute(
                    select(func.count(OutboxEvent.id)).where(OutboxEvent.status == OutboxStatus.DEAD_LETTER)
                )
            ).scalar_one()
        )
        pending_outbox = int(
            (
                await db.execute(
                    select(func.count(OutboxEvent.id)).where(
                        OutboxEvent.status.in_([OutboxStatus.PENDING, OutboxStatus.FAILED])
                    )
                )
            ).scalar_one()
        )
        return {
            "status": "ready",
            "database": "connected",
            "websocket_metrics": event_bus.snapshot_metrics(),
            "outbox": {"pending": pending_outbox, "dead_letters": dead_letters},
        }

    @app.get("/health/integrations", tags=["Health & Observability"])
    async def health_integrations() -> Dict[str, Any]:
        geniffy_status = await GeniffyMemoryAdapter().status()
        tesseract_path = shutil.which("tesseract")
        razorpay_configured = bool(settings.razorpay_key_id and settings.razorpay_key_secret)
        return {
            "otp_provider": {
                "provider": settings.otp_provider,
                "dev_mode": settings.otp_dev_mode,
                "status": "sandbox_dev" if settings.otp_dev_mode else "awaiting_credentials",
            },
            "payments": {
                "default_provider": settings.payment_default_provider,
                "sandbox_upi": "available",
                "razorpay": "configured" if razorpay_configured else "awaiting_credentials",
            },
            "storage": {
                "backend": settings.storage_backend,
                "s3_configured": bool(settings.s3_access_key_id and settings.s3_secret_access_key),
            },
            "ocr": {
                "pdfplumber": "available",
                "tesseract_binary": "available" if tesseract_path else "not_installed_fallback_active",
            },
            "geniffy": geniffy_status,
        }

    return app


app = create_app()

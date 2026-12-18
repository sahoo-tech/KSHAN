"""Domain exceptions and uniform HTTP error responses."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class KshanError(Exception):
    """Base domain exception with structured code and HTTP mapping."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "kshan_error"

    def __init__(
        self,
        message: str,
        *,
        code: Optional[str] = None,
        status_code: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}


class AuthenticationError(KshanError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "authentication_failed"


class AuthorizationError(KshanError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "forbidden"


class NotFoundError(KshanError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(KshanError):
    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class ValidationError(KshanError):
    status_code = 422
    code = "validation_error"


class RateLimitExceededError(KshanError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "rate_limit_exceeded"


class ExternalServiceError(KshanError):
    status_code = status.HTTP_502_BAD_GATEWAY
    code = "external_service_error"


def register_exception_handlers(app: Any) -> None:
    @app.exception_handler(KshanError)
    async def _handle_kshan_error(request: Request, exc: KshanError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                    "request_id": request_id,
                }
            },
        )

    @app.exception_handler(HTTPException)
    async def _handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "http_error",
                    "message": str(exc.detail),
                    "details": {},
                    "request_id": request_id,
                }
            },
        )

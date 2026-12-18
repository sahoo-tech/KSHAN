"""Structured logging with correlation context and sensitive-data redaction."""
from __future__ import annotations

import logging
import re
from contextvars import ContextVar
from typing import Any, Dict

import structlog

_correlation_ctx: ContextVar[Dict[str, Any]] = ContextVar("kshan_log_ctx", default={})

_SENSITIVE_KEYS = {
    "otp",
    "otp_code",
    "code",
    "password",
    "password_hash",
    "access_token",
    "refresh_token",
    "token",
    "authorization",
    "secret",
    "api_key",
    "geniffy_api_key",
    "webhook_secret",
    "payment_credential",
    "upi_pin",
    "cvv",
}

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)


def bind_log_context(**kwargs: Any) -> None:
    current = dict(_correlation_ctx.get())
    for k, v in kwargs.items():
        if v is not None:
            current[k] = str(v)
    _correlation_ctx.set(current)


def clear_log_context() -> None:
    _correlation_ctx.set({})


def _redact_value(key: str, value: Any) -> Any:
    if key.lower() in _SENSITIVE_KEYS:
        return "[REDACTED]"
    if isinstance(value, dict):
        return {k: _redact_value(k, v) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_value(key, item) for item in value]
    if isinstance(value, str):
        return _BEARER_RE.sub(r"\1[REDACTED]", value)
    return value


def _inject_context_and_redact(_logger: Any, _method_name: str, event_dict: Dict[str, Any]) -> Dict[str, Any]:
    ctx = _correlation_ctx.get()
    for k, v in ctx.items():
        event_dict.setdefault(k, v)
    return {k: _redact_value(k, v) for k, v in event_dict.items()}


def configure_logging(debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(level=level, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.stdlib.add_log_level,
            _inject_context_and_redact,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = "kshan") -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)

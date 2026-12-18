"""OTP provider abstraction with explicit development-only simulator."""
from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from app.core.config import get_settings
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.core.security import generate_numeric_otp

logger = get_logger("kshan.otp")


@dataclass
class OtpDispatchResult:
    provider: str
    provider_ref: str
    dev_otp_preview: Optional[str] = None


class OtpProvider(ABC):
    name: str

    @abstractmethod
    async def send_otp(self, phone: str, otp_code: str, purpose: str) -> OtpDispatchResult:
        """Dispatch an OTP to the user's phone."""


class DevOtpProvider(OtpProvider):
    """Development-only OTP provider. Never enabled in production mode."""

    name = "dev_sandbox"

    async def send_otp(self, phone: str, otp_code: str, purpose: str) -> OtpDispatchResult:
        ref = f"dev-otp-{uuid.uuid4().hex[:12]}"
        # Never log raw OTP value even in dev logs; return preview only in explicit dev_mode response.
        logger.info("otp_dispatched_dev_sandbox", phone_suffix=phone[-4:], purpose=purpose, provider_ref=ref)
        return OtpDispatchResult(provider=self.name, provider_ref=ref, dev_otp_preview=otp_code)


class SmsGatewayOtpProvider(OtpProvider):
    """Production SMS/WhatsApp OTP provider interface awaiting credentials."""

    name = "sms_gateway"

    async def send_otp(self, phone: str, otp_code: str, purpose: str) -> OtpDispatchResult:
        raise ExternalServiceError(
            "SMS OTP gateway credentials are not configured.",
            code="otp_provider_unconfigured",
        )


def get_otp_provider() -> tuple[OtpProvider, str]:
    settings = get_settings()
    if settings.otp_dev_mode and settings.otp_provider == "dev":
        code = settings.otp_dev_fixed_code or generate_numeric_otp(6)
        return DevOtpProvider(), code
    if settings.otp_provider == "dev" and not settings.otp_dev_mode:
        raise ExternalServiceError(
            "Development OTP mode is disabled; configure a production OTP provider.",
            code="otp_dev_mode_disabled",
        )
    return SmsGatewayOtpProvider(), generate_numeric_otp(6)

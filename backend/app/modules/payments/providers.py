"""Provider-independent payment gateway abstractions, Sandbox UPI, and Razorpay interface."""
from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, Optional

import httpx

from app.core.config import get_settings
from app.core.exceptions import ExternalServiceError
from app.core.security import verify_webhook_hmac


@dataclass
class PaymentInitiationResult:
    provider: str
    provider_ref: str
    upi_intent_uri: Optional[str] = None
    metadata: Dict[str, Any] | None = None


@dataclass
class RefundResult:
    provider_refund_ref: str
    status: str


class PaymentProvider(ABC):
    name: str
    is_sandbox: bool

    @abstractmethod
    async def initiate_upi(
        self,
        *,
        amount: Decimal,
        currency: str,
        transaction_id: str,
        shop_name: str,
    ) -> PaymentInitiationResult:
        """Create a payment reference and UPI intent URI."""

    @abstractmethod
    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        """Verify cryptographic signature of provider webhook."""

    @abstractmethod
    async def verify_payment_status(self, provider_ref: str) -> str:
        """Verify payment status directly with provider."""

    @abstractmethod
    async def execute_refund(self, provider_ref: str, amount: Decimal, reason: str) -> RefundResult:
        """Initiate refund against provider reference."""


class SandboxUPIProvider(PaymentProvider):
    """Explicitly labeled Sandbox UPI provider for deterministic local & test verification."""

    name = "sandbox_upi"
    is_sandbox = True

    async def initiate_upi(
        self,
        *,
        amount: Decimal,
        currency: str,
        transaction_id: str,
        shop_name: str,
    ) -> PaymentInitiationResult:
        ref = f"sbx_upi_{uuid.uuid4().hex[:14]}"
        uri = f"upi://pay?pa=kshan.sandbox@upi&pn={shop_name.replace(' ', '%20')}&tr={ref}&am={amount}&cu={currency}"
        return PaymentInitiationResult(
            provider=self.name,
            provider_ref=ref,
            upi_intent_uri=uri,
            metadata={"sandbox": True, "transaction_id": transaction_id},
        )

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        secret = get_settings().upi_webhook_secret
        return verify_webhook_hmac(raw_body, signature, secret)

    async def verify_payment_status(self, provider_ref: str) -> str:
        # In sandbox mode, status comes from signed webhook/confirmation verification, never blindly CAPTURED.
        return "PENDING_VERIFICATION"

    async def execute_refund(self, provider_ref: str, amount: Decimal, reason: str) -> RefundResult:
        return RefundResult(provider_refund_ref=f"sbx_rfnd_{uuid.uuid4().hex[:12]}", status="COMPLETED")


class RazorpayProvider(PaymentProvider):
    """Production Razorpay REST adapter (requires RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET)."""

    name = "razorpay"
    is_sandbox = False

    def _creds(self) -> tuple[str, str]:
        s = get_settings()
        if not s.razorpay_key_id or not s.razorpay_key_secret:
            raise ExternalServiceError(
                "Razorpay credentials are not configured.",
                code="razorpay_awaiting_credentials",
            )
        return s.razorpay_key_id, s.razorpay_key_secret

    async def initiate_upi(
        self,
        *,
        amount: Decimal,
        currency: str,
        transaction_id: str,
        shop_name: str,
    ) -> PaymentInitiationResult:
        key_id, key_secret = self._creds()
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.razorpay.com/v1/orders",
                auth=(key_id, key_secret),
                json={
                    "amount": int((amount * 100).to_integral_value()),
                    "currency": currency,
                    "receipt": transaction_id[:40],
                },
            )
            if resp.status_code >= 400:
                raise ExternalServiceError(f"Razorpay order creation failed: {resp.status_code}")
            data = resp.json()
            return PaymentInitiationResult(
                provider=self.name,
                provider_ref=data["id"],
                metadata={"razorpay_order": data},
            )

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        secret = get_settings().razorpay_webhook_secret or ""
        return verify_webhook_hmac(raw_body, signature, secret)

    async def verify_payment_status(self, provider_ref: str) -> str:
        key_id, key_secret = self._creds()
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://api.razorpay.com/v1/orders/{provider_ref}",
                auth=(key_id, key_secret),
            )
            if resp.status_code >= 400:
                raise ExternalServiceError(f"Razorpay order check failed: {resp.status_code}")
            return str(resp.json().get("status", "unknown")).upper()

    async def execute_refund(self, provider_ref: str, amount: Decimal, reason: str) -> RefundResult:
        key_id, key_secret = self._creds()
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"https://api.razorpay.com/v1/payments/{provider_ref}/refund",
                auth=(key_id, key_secret),
                json={"amount": int((amount * 100).to_integral_value()), "notes": {"reason": reason}},
            )
            if resp.status_code >= 400:
                raise ExternalServiceError(f"Razorpay refund failed: {resp.status_code}")
            data = resp.json()
            return RefundResult(provider_refund_ref=data["id"], status=str(data.get("status", "processed")).upper())


def get_payment_provider(provider_name: Optional[str] = None) -> PaymentProvider:
    name = (provider_name or get_settings().payment_default_provider).lower()
    if name == "razorpay":
        return RazorpayProvider()
    return SandboxUPIProvider()

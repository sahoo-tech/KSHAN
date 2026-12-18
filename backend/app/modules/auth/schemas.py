"""Pydantic schemas for authentication and device session management."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.core.security import validate_ed25519_public_key
from app.modules.auth.models import UserRole


def _normalize_phone(v: str) -> str:
    cleaned = "".join(ch for ch in v.strip() if ch.isdigit() or ch == "+")
    if len(cleaned) < 8 or len(cleaned) > 20:
        raise ValueError("Phone number must contain 8 to 20 digits/characters.")
    return cleaned


class RegisterRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=24)
    full_name: str = Field(..., min_length=2, max_length=160)
    email: Optional[str] = Field(default=None, max_length=255)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    role: UserRole = Field(default=UserRole.CUSTOMER)
    device_id: str = Field(default="primary-phone", min_length=2, max_length=128)
    device_name: str = Field(default="Smartphone", min_length=1, max_length=160)
    platform: str = Field(default="android", max_length=40)
    device_public_key: Optional[str] = Field(default=None, max_length=128)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return _normalize_phone(v)

    @field_validator("device_public_key")
    @classmethod
    def check_pub_key(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            validate_ed25519_public_key(v)
        return v


class SendOtpRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=24)
    purpose: str = Field(default="login", pattern="^(login|register|verification)$")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return _normalize_phone(v)


class SendOtpResponse(BaseModel):
    challenge_id: uuid.UUID
    phone: str
    purpose: str
    provider: str
    expires_at: datetime
    dev_mode: bool
    dev_otp_preview: Optional[str] = None


class VerifyOtpRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=24)
    otp_code: str = Field(..., min_length=4, max_length=10)
    purpose: str = Field(default="login", pattern="^(login|register|verification)$")
    device_id: str = Field(default="primary-phone", min_length=2, max_length=128)
    device_name: str = Field(default="Smartphone", min_length=1, max_length=160)
    platform: str = Field(default="android", max_length=40)
    device_public_key: Optional[str] = Field(default=None, max_length=128)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return _normalize_phone(v)

    @field_validator("device_public_key")
    @classmethod
    def check_pub_key(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            validate_ed25519_public_key(v)
        return v


class PasswordLoginRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=24)
    password: str = Field(..., min_length=1, max_length=128)
    device_id: str = Field(default="primary-phone", min_length=2, max_length=128)
    device_name: str = Field(default="Smartphone", min_length=1, max_length=160)
    platform: str = Field(default="android", max_length=40)
    device_public_key: Optional[str] = Field(default=None, max_length=128)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return _normalize_phone(v)

    @field_validator("device_public_key")
    @classmethod
    def check_pub_key(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            validate_ed25519_public_key(v)
        return v


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class LogoutRequest(BaseModel):
    all_sessions: bool = False


class UserRead(BaseModel):
    id: uuid.UUID
    phone: str
    full_name: str
    email: Optional[str]
    global_role: UserRole
    phone_verified: bool
    is_active: bool

    model_config = {"from_attributes": True}


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_at: datetime
    session_id: uuid.UUID
    user: UserRead


class DeviceSessionRead(BaseModel):
    id: uuid.UUID
    device_id: str
    device_name: str
    platform: str
    last_seen_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime]
    revocation_reason: Optional[str]

    model_config = {"from_attributes": True}

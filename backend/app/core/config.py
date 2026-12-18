"""Central application configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_BACKEND_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "KSHAN Operating System"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Database
    database_url: str = "postgresql+asyncpg://kshan:kshan_dev_password@localhost:5432/kshan"
    database_sync_url: str = "postgresql+psycopg2://kshan:kshan_dev_password@localhost:5432/kshan"
    db_echo: bool = False

    # Redis (optional)
    redis_url: str = "redis://localhost:6379/0"
    redis_enabled: bool = False

    # Security & JWT
    jwt_secret_key: str = "dev-only-kshan-jwt-secret-key-change-in-production-32b"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    attestation_hmac_secret: str = "dev-only-kshan-attestation-hmac-secret-change-prod"

    # OTP
    otp_provider: str = "dev"
    otp_dev_mode: bool = True
    otp_dev_fixed_code: Optional[str] = "123456"
    otp_expire_seconds: int = 300
    otp_max_attempts: int = 5

    # Payments
    payment_default_provider: str = "sandbox_upi"
    upi_webhook_secret: str = "dev-sandbox-upi-webhook-secret"
    razorpay_key_id: Optional[str] = None
    razorpay_key_secret: Optional[str] = None
    razorpay_webhook_secret: Optional[str] = None

    # Storage
    storage_backend: str = "local"
    local_storage_path: str = "./storage_data"
    s3_bucket: str = "kshan-artifacts"
    s3_endpoint_url: Optional[str] = None
    s3_access_key_id: Optional[str] = None
    s3_secret_access_key: Optional[str] = None
    s3_region: str = "ap-south-1"
    max_upload_bytes: int = 10 * 1024 * 1024

    # AI / Product Resolution
    product_resolution_auto_threshold: float = 0.85
    product_resolution_candidate_threshold: float = 0.35
    image_verification_confidence_threshold: float = 0.75
    embedding_provider: str = "tfidf_ngram"

    # Geniffy
    geniffy_api_key: Optional[str] = None
    geniffy_base_url: Optional[str] = None
    geniffy_region: str = "in"
    geniffy_timeout_seconds: float = 15.0
    geniffy_enabled: bool = True

    # Transaction & Location Policies
    transaction_expiry_minutes: int = 120
    location_retention_hours: int = 24
    osrm_base_url: Optional[str] = None

    # CORS
    cors_origins: List[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://localhost:8080"])


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

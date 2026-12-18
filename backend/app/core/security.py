"""Cryptographic primitives: JWT, bcrypt password hashing, OTP hashing, HMAC digests & webhook verification."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import bcrypt
import jwt
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def hash_secret_code(code: str) -> str:
    settings = get_settings()
    key = settings.jwt_secret_key.encode("utf-8")
    return hmac.new(key, code.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_secret_code(code: str, expected_hash: str) -> bool:
    candidate = hash_secret_code(code)
    return hmac.compare_digest(candidate, expected_hash)


def generate_numeric_otp(length: int = 6) -> str:
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def create_access_token(
    *,
    user_id: str,
    session_id: str,
    global_role: str,
    expires_delta: Optional[timedelta] = None,
) -> tuple[str, str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    jti = str(uuid.uuid4())
    payload = {
        "sub": user_id,
        "sid": session_id,
        "role": global_role,
        "type": "access",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, exp


def create_refresh_token(
    *,
    user_id: str,
    session_id: str,
    token_family: str,
    expires_delta: Optional[timedelta] = None,
) -> tuple[str, str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + (expires_delta or timedelta(days=settings.refresh_token_expire_days))
    jti = str(uuid.uuid4())
    payload = {
        "sub": user_id,
        "sid": session_id,
        "fam": token_family,
        "type": "refresh",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, exp


def decode_token(token: str, expected_type: str = "access") -> Dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub", "jti", "type", "sid"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Token has expired.", code="token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid authentication token.", code="invalid_token") from exc
    if payload.get("type") != expected_type:
        raise AuthenticationError("Invalid token type.", code="invalid_token_type")
    return payload


def canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def compute_canonical_digest(payload: Dict[str, Any]) -> str:
    encoded = canonical_json(payload).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def sign_attestation_digest(digest: str) -> str:
    settings = get_settings()
    return hmac.new(
        settings.attestation_hmac_secret.encode("utf-8"),
        digest.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_webhook_hmac(raw_body: bytes, signature: str, secret: str) -> bool:
    if not signature or not secret:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    normalized = signature.removeprefix("sha256=").strip()
    return hmac.compare_digest(expected, normalized)


def validate_ed25519_public_key(public_key_b64: str) -> None:
    try:
        raw = base64.b64decode(public_key_b64.strip(), validate=True)
        Ed25519PublicKey.from_public_bytes(raw)
    except Exception as exc:
        raise ValueError("Invalid base64-encoded Ed25519 public key (expected 32 raw bytes).") from exc


def verify_ed25519_signature(public_key_b64: str, message: str, signature_b64: str) -> bool:
    try:
        pub_bytes = base64.b64decode(public_key_b64.strip(), validate=True)
        sig_bytes = base64.b64decode(signature_b64.strip(), validate=True)
        pub = Ed25519PublicKey.from_public_bytes(pub_bytes)
        pub.verify(sig_bytes, message.encode("utf-8"))
        return True
    except (InvalidSignature, ValueError):
        return False


def generate_ed25519_keypair() -> tuple[Ed25519PrivateKey, str]:
    priv = Ed25519PrivateKey.generate()
    pub_raw = priv.public_key().public_bytes_raw()
    return priv, base64.b64encode(pub_raw).decode("ascii")


def sign_ed25519_message(private_key: Ed25519PrivateKey, message: str) -> str:
    return base64.b64encode(private_key.sign(message.encode("utf-8"))).decode("ascii")

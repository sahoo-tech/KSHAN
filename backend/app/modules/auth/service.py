"""Authentication, OTP verification, refresh token rotation, and device session service."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_secret_code,
    verify_password,
    verify_secret_code,
)
from app.modules.audit.service import record_audit
from app.modules.auth.models import DeviceSession, OtpChallenge, User, UserRole
from app.modules.auth.otp_provider import get_otp_provider
from app.modules.auth.schemas import (
    PasswordLoginRequest,
    RegisterRequest,
    SendOtpRequest,
    SendOtpResponse,
    TokenPairResponse,
    UserRead,
    VerifyOtpRequest,
)


async def _issue_session_tokens(
    db: AsyncSession,
    *,
    user: User,
    device_id: str,
    device_name: str,
    platform: str,
    device_public_key: Optional[str] = None,
) -> TokenPairResponse:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    session_id = uuid.uuid4()
    token_family = uuid.uuid4().hex

    refresh_token, refresh_jti, refresh_exp = create_refresh_token(
        user_id=str(user.id),
        session_id=str(session_id),
        token_family=token_family,
    )
    access_token, _access_jti, access_exp = create_access_token(
        user_id=str(user.id),
        session_id=str(session_id),
        global_role=user.global_role.value,
    )

    session = DeviceSession(
        id=session_id,
        user_id=user.id,
        device_id=device_id,
        device_name=device_name,
        platform=platform,
        device_public_key=device_public_key,
        token_family=token_family,
        refresh_token_jti=refresh_jti,
        last_seen_at=now,
        expires_at=refresh_exp,
    )
    db.add(session)
    await db.flush()

    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_at=access_exp,
        session_id=session.id,
        user=UserRead.model_validate(user),
    )


async def register_user(
    db: AsyncSession,
    payload: RegisterRequest,
    *,
    ip_address: Optional[str] = None,
    request_id: Optional[str] = None,
) -> TokenPairResponse:
    existing = (await db.execute(select(User).where(User.phone == payload.phone))).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("A user with this phone number is already registered.", code="phone_already_registered")
    if payload.email:
        existing_email = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
        if existing_email is not None:
            raise ConflictError("A user with this email is already registered.", code="email_already_registered")

    # Self-registration cannot mint PLATFORM_ADMIN without an existing admin; force CUSTOMER if attempted.
    assigned_role = payload.role if payload.role != UserRole.PLATFORM_ADMIN else UserRole.CUSTOMER

    user = User(
        phone=payload.phone,
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password) if payload.password else None,
        global_role=assigned_role,
        phone_verified=False,
    )
    db.add(user)
    await db.flush()

    tokens = await _issue_session_tokens(
        db,
        user=user,
        device_id=payload.device_id,
        device_name=payload.device_name,
        platform=payload.platform,
        device_public_key=payload.device_public_key,
    )
    await record_audit(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=str(user.id),
        actor_id=user.id,
        details={"role": assigned_role.value, "device_id": payload.device_id},
        ip_address=ip_address,
        request_id=request_id,
    )
    await db.commit()
    return tokens


async def send_otp(
    db: AsyncSession,
    payload: SendOtpRequest,
    *,
    ip_address: Optional[str] = None,
    request_id: Optional[str] = None,
) -> SendOtpResponse:
    settings = get_settings()
    provider, otp_code = get_otp_provider()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=settings.otp_expire_seconds)

    dispatch_res = await provider.send_otp(payload.phone, otp_code, payload.purpose)
    challenge = OtpChallenge(
        phone=payload.phone,
        purpose=payload.purpose,
        code_hash=hash_secret_code(otp_code),
        provider=dispatch_res.provider,
        provider_ref=dispatch_res.provider_ref,
        attempts=0,
        max_attempts=settings.otp_max_attempts,
        expires_at=expires_at,
    )
    db.add(challenge)
    await db.flush()

    await record_audit(
        db,
        action="auth.send_otp",
        resource_type="otp_challenge",
        resource_id=str(challenge.id),
        details={"purpose": payload.purpose, "provider": dispatch_res.provider},
        ip_address=ip_address,
        request_id=request_id,
    )
    await db.commit()

    return SendOtpResponse(
        challenge_id=challenge.id,
        phone=payload.phone,
        purpose=payload.purpose,
        provider=dispatch_res.provider,
        expires_at=expires_at,
        dev_mode=settings.otp_dev_mode,
        dev_otp_preview=dispatch_res.dev_otp_preview if settings.otp_dev_mode else None,
    )


async def verify_otp_and_login(
    db: AsyncSession,
    payload: VerifyOtpRequest,
    *,
    ip_address: Optional[str] = None,
    request_id: Optional[str] = None,
) -> TokenPairResponse:
    now = datetime.now(timezone.utc)
    stmt = (
        select(OtpChallenge)
        .where(
            OtpChallenge.phone == payload.phone,
            OtpChallenge.purpose == payload.purpose,
            OtpChallenge.consumed_at.is_(None),
        )
        .order_by(OtpChallenge.created_at.desc())
        .limit(1)
    )
    challenge = (await db.execute(stmt)).scalar_one_or_none()
    if challenge is None:
        raise AuthenticationError("No active OTP challenge found for this phone.", code="otp_not_found")

    expires_at = challenge.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise AuthenticationError("OTP has expired.", code="otp_expired")
    if challenge.attempts >= challenge.max_attempts:
        raise AuthenticationError("Maximum OTP verification attempts exceeded.", code="otp_locked")

    challenge.attempts += 1
    if not verify_secret_code(payload.otp_code, challenge.code_hash):
        await db.commit()
        raise AuthenticationError("Invalid OTP code.", code="otp_invalid")

    challenge.consumed_at = now
    user = (await db.execute(select(User).where(User.phone == payload.phone))).scalar_one_or_none()
    if user is None:
        user = User(
            phone=payload.phone,
            full_name=f"User {payload.phone[-4:]}",
            global_role=UserRole.CUSTOMER,
            phone_verified=True,
        )
        db.add(user)
        await db.flush()
    else:
        user.phone_verified = True

    if not user.is_active:
        raise AuthenticationError("User account is disabled.", code="user_inactive")

    tokens = await _issue_session_tokens(
        db,
        user=user,
        device_id=payload.device_id,
        device_name=payload.device_name,
        platform=payload.platform,
        device_public_key=payload.device_public_key,
    )
    await record_audit(
        db,
        action="auth.verify_otp",
        resource_type="user",
        resource_id=str(user.id),
        actor_id=user.id,
        details={"device_id": payload.device_id, "challenge_id": str(challenge.id)},
        ip_address=ip_address,
        request_id=request_id,
    )
    await db.commit()
    return tokens


async def login_with_password(
    db: AsyncSession,
    payload: PasswordLoginRequest,
    *,
    ip_address: Optional[str] = None,
    request_id: Optional[str] = None,
) -> TokenPairResponse:
    user = (await db.execute(select(User).where(User.phone == payload.phone))).scalar_one_or_none()
    if user is None or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise AuthenticationError("Invalid phone number or password.", code="invalid_credentials")
    if not user.is_active:
        raise AuthenticationError("User account is disabled.", code="user_inactive")

    tokens = await _issue_session_tokens(
        db,
        user=user,
        device_id=payload.device_id,
        device_name=payload.device_name,
        platform=payload.platform,
        device_public_key=payload.device_public_key,
    )
    await record_audit(
        db,
        action="auth.password_login",
        resource_type="user",
        resource_id=str(user.id),
        actor_id=user.id,
        details={"device_id": payload.device_id},
        ip_address=ip_address,
        request_id=request_id,
    )
    await db.commit()
    return tokens


async def rotate_refresh_token(
    db: AsyncSession,
    refresh_token: str,
    *,
    ip_address: Optional[str] = None,
    request_id: Optional[str] = None,
) -> TokenPairResponse:
    payload = decode_token(refresh_token, expected_type="refresh")
    user_id = uuid.UUID(payload["sub"])
    session_id = uuid.UUID(payload["sid"])
    token_jti = payload["jti"]
    token_family = payload.get("fam", "")

    session = (await db.execute(select(DeviceSession).where(DeviceSession.id == session_id))).scalar_one_or_none()
    if session is None or session.user_id != user_id:
        raise AuthenticationError("Refresh session does not exist.", code="session_not_found")
    if session.revoked_at is not None:
        raise AuthenticationError("Session has been revoked.", code="session_revoked")

    now = datetime.now(timezone.utc)
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise AuthenticationError("Refresh session has expired.", code="session_expired")

    # Refresh token reuse detection: if JTI does not match latest rotated JTI, revoke entire token family!
    if session.refresh_token_jti != token_jti:
        await db.execute(
            update(DeviceSession)
            .where(DeviceSession.token_family == token_family)
            .values(revoked_at=now, revocation_reason="refresh_token_reuse_detected")
        )
        await record_audit(
            db,
            action="auth.refresh_reuse_detected",
            resource_type="device_session",
            resource_id=str(session.id),
            actor_id=user_id,
            details={"token_family": token_family},
            ip_address=ip_address,
            request_id=request_id,
        )
        await db.commit()
        raise AuthenticationError("Refresh token reuse detected; session family revoked.", code="token_reuse_detected")

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise AuthenticationError("User is inactive or missing.", code="user_inactive")

    new_refresh, new_refresh_jti, new_refresh_exp = create_refresh_token(
        user_id=str(user.id),
        session_id=str(session.id),
        token_family=session.token_family,
    )
    new_access, _new_access_jti, new_access_exp = create_access_token(
        user_id=str(user.id),
        session_id=str(session.id),
        global_role=user.global_role.value,
    )

    session.refresh_token_jti = new_refresh_jti
    session.last_seen_at = now
    session.expires_at = new_refresh_exp
    await db.commit()

    return TokenPairResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        expires_at=new_access_exp,
        session_id=session.id,
        user=UserRead.model_validate(user),
    )


async def logout_session(
    db: AsyncSession,
    *,
    user: User,
    current_session: DeviceSession,
    all_sessions: bool = False,
    ip_address: Optional[str] = None,
    request_id: Optional[str] = None,
) -> int:
    now = datetime.now(timezone.utc)
    if all_sessions:
        stmt = (
            update(DeviceSession)
            .where(DeviceSession.user_id == user.id, DeviceSession.revoked_at.is_(None))
            .values(revoked_at=now, revocation_reason="user_logout_all")
        )
        result = await db.execute(stmt)
        revoked_count = int(result.rowcount or 0)
    else:
        current_session.revoked_at = now
        current_session.revocation_reason = "user_logout"
        revoked_count = 1

    await record_audit(
        db,
        action="auth.logout",
        resource_type="device_session",
        resource_id=str(current_session.id),
        actor_id=user.id,
        details={"all_sessions": all_sessions, "revoked_count": revoked_count},
        ip_address=ip_address,
        request_id=request_id,
    )
    await db.commit()
    return revoked_count


async def list_user_sessions(db: AsyncSession, user_id: uuid.UUID) -> List[DeviceSession]:
    stmt = (
        select(DeviceSession)
        .where(DeviceSession.user_id == user_id)
        .order_by(DeviceSession.last_seen_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def revoke_specific_session(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    target_session_id: uuid.UUID,
) -> DeviceSession:
    session = (
        await db.execute(
            select(DeviceSession).where(
                DeviceSession.id == target_session_id,
                DeviceSession.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if session is None:
        raise NotFoundError("Device session not found.", code="session_not_found")
    if session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        session.revocation_reason = "revoked_by_user"
        await db.commit()
    return session

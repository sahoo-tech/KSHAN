"""Authentication API routes."""
from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import AuthContext, get_auth_context, get_current_user
from app.core.rate_limit import rate_limit_dependency
from app.modules.auth import service
from app.modules.auth.models import User
from app.modules.auth.schemas import (
    DeviceSessionRead,
    LogoutRequest,
    PasswordLoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    SendOtpRequest,
    SendOtpResponse,
    TokenPairResponse,
    UserRead,
    VerifyOtpRequest,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency("auth_register", limit=20, window_seconds=60)),
) -> TokenPairResponse:
    return await service.register_user(
        db,
        payload,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/send-otp", response_model=SendOtpResponse)
async def send_otp(
    payload: SendOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency("auth_send_otp", limit=10, window_seconds=60)),
) -> SendOtpResponse:
    return await service.send_otp(
        db,
        payload,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/verify-otp", response_model=TokenPairResponse)
async def verify_otp(
    payload: VerifyOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency("auth_verify_otp", limit=20, window_seconds=60)),
) -> TokenPairResponse:
    return await service.verify_otp_and_login(
        db,
        payload,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/login", response_model=TokenPairResponse)
async def login(
    payload: PasswordLoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency("auth_login", limit=20, window_seconds=60)),
) -> TokenPairResponse:
    return await service.login_with_password(
        db,
        payload,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/refresh", response_model=TokenPairResponse)
async def refresh(
    payload: RefreshTokenRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenPairResponse:
    return await service.rotate_refresh_token(
        db,
        payload.refresh_token,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/logout")
async def logout(
    request: Request,
    payload: LogoutRequest = LogoutRequest(),
    auth: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict:
    revoked = await service.logout_session(
        db,
        user=auth.user,
        current_session=auth.session,
        all_sessions=payload.all_sessions,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    return {"revoked_sessions": revoked}


@router.get("/me", response_model=UserRead)
async def get_me(user: User = Depends(get_current_user)) -> UserRead:
    return UserRead.model_validate(user)


@router.get("/sessions", response_model=List[DeviceSessionRead])
async def list_sessions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[DeviceSessionRead]:
    sessions = await service.list_user_sessions(db, user.id)
    return [DeviceSessionRead.model_validate(s) for s in sessions]


@router.post("/sessions/{session_id}/revoke", response_model=DeviceSessionRead)
async def revoke_session(
    session_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeviceSessionRead:
    session = await service.revoke_specific_session(db, user_id=user.id, target_session_id=session_id)
    return DeviceSessionRead.model_validate(session)

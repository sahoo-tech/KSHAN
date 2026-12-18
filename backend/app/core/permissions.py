"""Authentication dependencies and strict multi-tenant shop/object authorization."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Iterable, Optional

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import AuthenticationError, AuthorizationError, NotFoundError
from app.core.logging import bind_log_context
from app.core.security import decode_token
from app.modules.auth.models import DeviceSession, User, UserRole
from app.modules.logistics.models import DeliveryAgent
from app.modules.procurement.models import Supplier
from app.modules.shops.models import CustomerProfile, Shop, ShopMembership

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User
    session: DeviceSession


async def get_auth_context(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> AuthContext:
    if credentials is None or not credentials.credentials:
        raise AuthenticationError("Authentication credentials were not provided.", code="missing_token")
    payload = decode_token(credentials.credentials, expected_type="access")
    user_id = uuid.UUID(payload["sub"])
    session_id = uuid.UUID(payload["sid"])

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise AuthenticationError("User account is inactive or missing.", code="user_inactive")

    session = (await db.execute(select(DeviceSession).where(DeviceSession.id == session_id))).scalar_one_or_none()
    if session is None or session.user_id != user.id or session.revoked_at is not None:
        raise AuthenticationError("Device session has been revoked or does not exist.", code="session_revoked")

    bind_log_context(actor_id=str(user.id))
    return AuthContext(user=user, session=session)


async def get_current_user(auth: AuthContext = Depends(get_auth_context)) -> User:
    return auth.user


def require_global_roles(*allowed_roles: UserRole):
    async def _dep(user: User = Depends(get_current_user)) -> User:
        if user.global_role not in allowed_roles:
            raise AuthorizationError("Insufficient global role permissions.")
        return user

    return _dep


async def get_shop_role_for_user(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    user: User,
) -> Optional[UserRole]:
    if user.global_role == UserRole.PLATFORM_ADMIN:
        return UserRole.PLATFORM_ADMIN

    shop = (await db.execute(select(Shop).where(Shop.id == shop_id))).scalar_one_or_none()
    if shop is None:
        raise NotFoundError("Shop not found.", code="shop_not_found")
    if shop.owner_id == user.id:
        return UserRole.SHOP_OWNER

    membership = (
        await db.execute(
            select(ShopMembership).where(
                ShopMembership.shop_id == shop_id,
                ShopMembership.user_id == user.id,
                ShopMembership.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if membership is not None:
        return membership.role

    customer = (
        await db.execute(
            select(CustomerProfile).where(
                CustomerProfile.shop_id == shop_id,
                CustomerProfile.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if customer is not None:
        return UserRole.CUSTOMER

    supplier = (
        await db.execute(
            select(Supplier).where(
                Supplier.shop_id == shop_id,
                Supplier.is_active.is_(True),
                or_(Supplier.user_id == user.id, Supplier.phone == user.phone),
            )
        )
    ).scalar_one_or_none()
    if supplier is not None:
        return UserRole.SUPPLIER

    agent = (
        await db.execute(
            select(DeliveryAgent).where(
                DeliveryAgent.shop_id == shop_id,
                DeliveryAgent.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if agent is not None:
        return UserRole.DELIVERY_AGENT
    return None


async def verify_shop_roles(
    db: AsyncSession,
    *,
    shop_id: uuid.UUID,
    user: User,
    allowed_roles: Iterable[UserRole],
) -> UserRole:
    role = await get_shop_role_for_user(db, shop_id=shop_id, user=user)
    if role is None or (role != UserRole.PLATFORM_ADMIN and role not in set(allowed_roles)):
        raise AuthorizationError(
            "You do not have permission to access this shop resource.",
            details={"shop_id": str(shop_id)},
        )
    bind_log_context(shop_id=str(shop_id))
    return role


def require_shop_roles(*allowed_roles: UserRole):
    async def _dep(
        shop_id: uuid.UUID,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> UserRole:
        return await verify_shop_roles(db, shop_id=shop_id, user=user, allowed_roles=allowed_roles)

    return _dep


def get_idempotency_key(
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
) -> Optional[str]:
    return idempotency_key.strip() if idempotency_key else None

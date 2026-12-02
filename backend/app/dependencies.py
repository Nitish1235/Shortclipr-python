from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import asyncpg
from fastapi import Depends, Header, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .core.config import Settings, get_settings
from .core.security import decode_access_token, valid_internal_secret
from .db import get_pool
from .services.entitlements import effective_subscription_status


bearer = HTTPBearer(auto_error=False)
ADMIN_EMAIL_ALLOWLIST = frozenset({"nitantig@gmail.com", "jainnitish432@gmail.com"})


@dataclass(frozen=True)
class CurrentUser:
    id: UUID
    email: str
    full_name: str
    avatar_url: str | None
    plan: str
    subscription_status: str
    is_admin: bool
    plan_expires_at: datetime | None = None


async def _resolve_user_from_token(
    raw_token: str | None,
    settings: Settings,
    pool: asyncpg.Pool,
) -> CurrentUser:
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = decode_access_token(raw_token, settings)
        user_id = UUID(payload["sub"])
    except (ValueError, KeyError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token") from None
    row = await pool.fetchrow(
        "SELECT id,email,full_name,avatar_url,plan,subscription_status,plan_expires_at FROM users WHERE id=$1",
        user_id,
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account no longer exists")
    email = row["email"].lower()
    effective_status = effective_subscription_status(row["plan"], row["subscription_status"], row["plan_expires_at"])
    # Admin access is intentionally code-owned rather than environment-owned.
    # This prevents a deployment configuration mistake from expanding the media desk.
    return CurrentUser(
        id=row["id"],
        email=row["email"],
        full_name=row["full_name"],
        avatar_url=row["avatar_url"],
        plan=row["plan"],
        subscription_status=effective_status,
        plan_expires_at=row["plan_expires_at"],
        is_admin=email in ADMIN_EMAIL_ALLOWLIST,
    )


async def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
    pool: asyncpg.Pool = Depends(get_pool),
) -> CurrentUser:
    return await _resolve_user_from_token(
        credentials.credentials if credentials is not None else None,
        settings,
        pool,
    )


async def current_user_media(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    token: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),
    pool: asyncpg.Pool = Depends(get_pool),
) -> CurrentUser:
    raw = credentials.credentials if credentials is not None else token
    return await _resolve_user_from_token(raw, settings, pool)


async def admin_user(user: CurrentUser = Depends(current_user)) -> CurrentUser:
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user


async def internal_request(
    x_internal_secret: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    if not valid_internal_secret(x_internal_secret, settings):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid internal credential")

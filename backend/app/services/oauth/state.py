"""OAuth state 的签发与校验。

state 是防 CSRF 的短期凭证：里面带登录成功后的本地跳转路径，用 JWT_SECRET
签名，并通过 `purpose` 与业务 access/refresh token 隔离，不能互相冒用。
"""

from __future__ import annotations

import secrets
from datetime import timedelta

import jwt

from app.core.clock import utcnow
from app.core.config import settings
from app.services.oauth.base import OAuthError

PURPOSE = "oauth_state"


def create_oauth_state(redirect: str, *, ttl_seconds: int | None = None) -> str:
    now = utcnow()
    ttl = settings.oauth_state_ttl_seconds if ttl_seconds is None else ttl_seconds
    payload = {
        "purpose": PURPOSE,
        "redirect": redirect,
        "nonce": secrets.token_urlsafe(16),
        "iat": now,
        "exp": now + timedelta(seconds=ttl),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_oauth_state(state: str) -> str:
    try:
        payload = jwt.decode(state, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise OAuthError("OAUTH_STATE_EXPIRED", "统一认证登录已过期") from exc
    except jwt.PyJWTError as exc:
        raise OAuthError("OAUTH_STATE_INVALID", "统一认证登录状态无效") from exc

    if payload.get("purpose") != PURPOSE:
        raise OAuthError("OAUTH_STATE_INVALID", "统一认证登录状态无效")

    redirect = payload.get("redirect")
    if not isinstance(redirect, str) or not redirect:
        raise OAuthError("OAUTH_STATE_INVALID", "统一认证登录状态无效")
    return redirect

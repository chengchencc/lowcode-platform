"""统一认证登录编排：授权地址、state 校验、code 换 token、本地账号匹配。"""

from __future__ import annotations

import logging
from urllib.parse import unquote, urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import UserStatus
from app.core.errors import BadRequestError, UnauthorizedError
from app.models import User
from app.schemas.auth import OAuthLoginResponse
from app.services import auth_service
from app.services.oauth.base import OAuthError, OAuthProvider
from app.services.oauth.factory import build_provider
from app.services.oauth.state import create_oauth_state, decode_oauth_state

logger = logging.getLogger(__name__)

DEFAULT_REDIRECT = "/dashboard"


def safe_local_redirect(raw: str | None) -> str:
    """只允许站内路径，防开放重定向；空值回落到首页。"""
    value = (raw or "").strip()
    if not value:
        return DEFAULT_REDIRECT
    if len(value) > 512 or any(ord(ch) < 0x20 for ch in value) or "\\" in value:
        raise BadRequestError("登录后跳转地址不合法", code="INVALID_REDIRECT")

    parts = urlsplit(value)
    if parts.scheme or parts.netloc or not parts.path.startswith("/") or parts.path.startswith("//"):
        raise BadRequestError("登录后跳转地址不合法", code="INVALID_REDIRECT")

    # 浏览器/路由可能对百分号编码再做一次归一化，解码后复查
    decoded = unquote(value)
    if decoded.startswith("//") or decoded.startswith("/\\") or "\\" in decoded:
        raise BadRequestError("登录后跳转地址不合法", code="INVALID_REDIRECT")
    return value


def _ensure_enabled() -> None:
    if not settings.oauth_enabled:
        raise BadRequestError("统一认证登录未启用", code="OAUTH_DISABLED")


def authorize_url(redirect: str | None) -> tuple[str, str]:
    _ensure_enabled()
    target = safe_local_redirect(redirect)
    state = create_oauth_state(target)
    provider = build_provider(settings)
    return provider.build_authorize_url(state), state


def exchange_code(
    db: Session,
    *,
    code: str,
    state: str,
    provider: OAuthProvider | None = None,
) -> OAuthLoginResponse:
    _ensure_enabled()

    try:
        redirect = decode_oauth_state(state)
    except OAuthError as exc:
        logger.warning("OAuth state 校验失败：%s", exc.code)
        raise UnauthorizedError("统一认证登录已失效，请重新登录", code=exc.code) from exc

    provider = provider or build_provider(settings)
    try:
        token = provider.exchange_code(code)
        external = provider.fetch_user(token)
    except OAuthError as exc:
        logger.warning("OAuth 登录失败：%s provider=%s", exc.code, settings.oauth_provider)
        raise UnauthorizedError("统一认证登录失败，请重试", code=exc.code) from exc

    username = external.username.strip()
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        logger.warning("OAuth 登录失败：本地账号不存在 user=%s", username)
        raise UnauthorizedError(
            "统一认证账号未开通本系统权限，请联系管理员",
            code="OAUTH_USER_NOT_FOUND",
        )
    if user.status != UserStatus.ACTIVE:
        logger.warning("OAuth 登录失败：账号已停用 user=%s", username)
        raise UnauthorizedError("账号已停用，请联系管理员", code="ACCOUNT_DISABLED")

    login = auth_service.login_external(db, user)
    # state 由本系统签发，正常不会走到这里；仍复查一次本地路径，防签名配置错误
    target = safe_local_redirect(redirect)
    logger.info("OAuth 登录成功 provider=%s user=%s", settings.oauth_provider, username)
    return OAuthLoginResponse(**login.model_dump(), redirect=target)

"""Provider 注册表。新增认证平台时实现 OAuthProvider 并在此登记。"""

from __future__ import annotations

from collections.abc import Callable

import httpx

from app.core.config import Settings
from app.services.oauth.base import OAuthError, OAuthProvider
from app.services.oauth.xiam import XIAMProvider

ProviderFactory = Callable[[Settings, httpx.Client | None], OAuthProvider]

PROVIDERS: dict[str, ProviderFactory] = {
    "xiam": XIAMProvider,
}


def build_provider(settings: Settings, client: httpx.Client | None = None) -> OAuthProvider:
    key = settings.oauth_provider.strip().lower()
    factory = PROVIDERS.get(key)
    if factory is None:
        raise OAuthError("OAUTH_PROVIDER_UNSUPPORTED", f"不支持的 OAuth Provider：{key}")
    return factory(settings, client)

"""OAuth 2.0 Provider 抽象与通用工具。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class OAuthError(Exception):
    """Provider / 协议层错误。message 只用于日志，不直接回给前端。"""

    def __init__(self, code: str, message: str = "统一认证失败") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class OAuthToken:
    access_token: str
    token_type: str = "Bearer"
    expires_in: int | None = None
    refresh_token: str | None = None


@dataclass(frozen=True, slots=True)
class OAuthUser:
    username: str
    external_id: str | None = None
    real_name: str | None = None
    phone: str | None = None


def get_path(data: Any, path: str | None) -> Any:
    """按 `a.b.0.c` 取值；数字段可索引 list。空路径返回原值。

    XIAM 返回体被包在 `datas` 里，不同平台的字段层级也不一样；
    用配置化的路径取值，避免为每种返回结构写分支。
    """
    if not path:
        return data
    current = data
    for part in path.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and part.isdigit():
            index = int(part)
            current = current[index] if 0 <= index < len(current) else None
        else:
            return None
        if current is None:
            return None
    return current


class OAuthProvider(Protocol):
    """新认证平台实现这三个方法并在 factory 中注册即可。"""

    def build_authorize_url(self, state: str) -> str: ...

    def exchange_code(self, code: str) -> OAuthToken: ...

    def fetch_user(self, token: OAuthToken) -> OAuthUser: ...

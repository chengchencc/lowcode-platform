"""联软 XIAM 授权码模式适配器。

接口文档的返回体是 `resp_code / resp_msg / datas` 非标准包装，且字段名与
标准 OAuth 不同；这里全部通过 Settings 中的路径/字段配置解析，换平台或
对方调整字段时优先改配置，不改代码。
"""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from app.core.config import Settings
from app.services.oauth.base import OAuthError, OAuthToken, OAuthUser, get_path


class XIAMProvider:
    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        #: 测试可注入 MockTransport；生产按请求创建短连接客户端
        self._client = client

    # ------------------------------------------------------------------ 授权
    def build_authorize_url(self, state: str) -> str:
        params: dict[str, str] = dict(self.settings.oauth_authorize_extra_params)
        params.update(
            {
                "response_type": "code",
                "client_id": self.settings.oauth_client_id,
                "scope": self.settings.oauth_scope,
                "redirect_uri": self.settings.oauth_redirect_uri,
                "state": state,
            }
        )
        parts = urlsplit(self.settings.oauth_authorize_url)
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        query.update(params)
        return urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
        )

    # ------------------------------------------------------------------ 换 token
    def exchange_code(self, code: str) -> OAuthToken:
        data: dict[str, str] = dict(self.settings.oauth_token_extra_params)
        data.update(
            {
                "code": code,
                "grant_type": "authorization_code",
                "client_id": self.settings.oauth_client_id,
                "client_secret": self.settings.oauth_client_secret,
            }
        )
        auth: tuple[str, str] | None = None
        if self.settings.oauth_token_auth_method == "client_secret_basic":
            auth = (self.settings.oauth_client_id, self.settings.oauth_client_secret)
            data.pop("client_secret", None)

        headers = {"Accept": "application/json", **self.settings.oauth_token_headers}
        kwargs: dict[str, Any] = {"headers": headers}
        if self.settings.oauth_token_request_format == "json":
            kwargs["json"] = data
        else:
            kwargs["data"] = data
        if auth is not None:
            kwargs["auth"] = auth

        body = self._json(self._request("POST", self.settings.oauth_token_url, **kwargs))
        self._check_success(body)

        access_token = get_path(body, self.settings.oauth_token_path)
        if not isinstance(access_token, str) or not access_token:
            raise OAuthError("OAUTH_TOKEN_MISSING", "统一认证未返回 access_token")

        # 这三个字段是可选的：路径留空表示「该平台不返回」，不能把整个响应体取出来
        def optional(path: str) -> Any:
            return get_path(body, path) if path.strip() else None

        token_type = optional(self.settings.oauth_token_type_path)
        expires_raw = optional(self.settings.oauth_expires_in_path)
        refresh_token = optional(self.settings.oauth_refresh_token_path)
        try:
            expires_in = int(expires_raw) if expires_raw is not None else None
        except (TypeError, ValueError):
            expires_in = None

        return OAuthToken(
            access_token=access_token,
            token_type=str(token_type) if token_type else "Bearer",
            expires_in=expires_in,
            refresh_token=str(refresh_token) if refresh_token else None,
        )

    # ------------------------------------------------------------------ 用户信息
    def fetch_user(self, token: OAuthToken) -> OAuthUser:
        headers = {"Accept": "application/json", **self.settings.oauth_userinfo_headers}
        params: dict[str, str] = dict(self.settings.oauth_userinfo_extra_params)
        location = self.settings.oauth_userinfo_token_location
        if location in ("header", "both"):
            scheme = (token.token_type or "Bearer").strip() or "Bearer"
            # 文档示例返回小写 bearer；Authorization 的 scheme 大小写不敏感，
            # 但统一成标准写法兼容对大小写敏感的上游实现
            if scheme.lower() == "bearer":
                scheme = "Bearer"
            headers["Authorization"] = f"{scheme} {token.access_token}"
        if location in ("query", "both"):
            params["token"] = token.access_token

        body = self._json(
            self._request(
                "GET",
                self.settings.oauth_userinfo_url,
                headers=headers,
                params=params,
            )
        )
        self._check_success(body)

        root = get_path(body, self.settings.oauth_userinfo_root)
        if not isinstance(root, dict):
            raise OAuthError("OAUTH_USERINFO_INVALID", "统一认证未返回用户信息")

        username = root.get(self.settings.oauth_username_field)
        if not isinstance(username, str) or not username.strip():
            raise OAuthError("OAUTH_USERNAME_MISSING", "统一认证未返回账号")

        def text_or_none(key: str) -> str | None:
            value = root.get(key)
            return str(value).strip() if value is not None and str(value).strip() else None

        return OAuthUser(
            username=username.strip(),
            external_id=text_or_none(self.settings.oauth_user_id_field),
            real_name=text_or_none(self.settings.oauth_real_name_field),
            phone=text_or_none(self.settings.oauth_phone_field),
        )

    # ------------------------------------------------------------------ HTTP
    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            if self._client is not None:
                response = self._client.request(method, url, **kwargs)
            else:
                with httpx.Client(
                    timeout=self.settings.oauth_http_timeout_seconds,
                    verify=self.settings.oauth_verify_tls,
                ) as client:
                    response = client.request(method, url, **kwargs)
            response.raise_for_status()
            return response
        except httpx.HTTPError as exc:
            # 不要把 URL/响应体带进日志：userinfo 的 token 可能在 query 里
            raise OAuthError(
                "OAUTH_PROVIDER_UNAVAILABLE",
                f"统一认证服务不可用：{exc.__class__.__name__}",
            ) from exc

    def _json(self, response: httpx.Response) -> dict[str, Any]:
        try:
            body = response.json()
        except ValueError as exc:
            raise OAuthError("OAUTH_RESPONSE_INVALID", "统一认证返回非 JSON") from exc
        if not isinstance(body, dict):
            raise OAuthError("OAUTH_RESPONSE_INVALID", "统一认证返回格式异常")
        return body

    def _check_success(self, body: dict[str, Any]) -> None:
        path = self.settings.oauth_success_path.strip()
        if not path:
            return
        actual = get_path(body, path)
        if str(actual) != self.settings.oauth_success_value:
            message = get_path(body, "resp_msg") or get_path(body, "message") or "统一认证返回失败"
            raise OAuthError("OAUTH_PROVIDER_REJECTED", str(message)[:200])

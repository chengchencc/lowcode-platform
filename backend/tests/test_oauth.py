"""统一认证 OAuth 2.0：Provider 解析、state、账号映射与公开接口。"""

from __future__ import annotations

import json
from datetime import timedelta
from urllib.parse import parse_qsl, urlsplit

import httpx
import jwt
import pytest
from pydantic import ValidationError

from app.core.clock import utcnow
from app.core.config import Settings, settings
from app.core.constants import UserStatus
from app.services.oauth.base import OAuthError, OAuthToken, OAuthUser
from app.services.oauth.service import safe_local_redirect
from app.services.oauth.state import create_oauth_state, decode_oauth_state
from app.services.oauth.xiam import XIAMProvider

BASE = "/api/v1"


@pytest.fixture
def oauth_settings(monkeypatch: pytest.MonkeyPatch):
    """把全局配置切成一套可用的 XIAM 测试参数（测试结束自动还原）。"""
    values = {
        "oauth_enabled": True,
        "oauth_provider": "xiam",
        "oauth_login_label": "统一认证登录",
        "oauth_client_id": "test-client",
        "oauth_client_secret": "test-secret",
        "oauth_authorize_url": "https://iam.example/oauth/authorize",
        "oauth_token_url": "https://iam.example/api/code2Token",
        "oauth_userinfo_url": "https://iam.example/api/userinfo",
        "oauth_redirect_uri": "https://app.example/oauth/callback",
        "oauth_scope": "all",
        "oauth_token_request_format": "form",
        "oauth_token_auth_method": "client_secret_post",
        "oauth_userinfo_token_location": "header",
    }
    for key, value in values.items():
        monkeypatch.setattr(settings, key, value)
    return settings


class FakeProvider:
    """绕过真实 HTTP 的 Provider 替身，用于账号映射/接口测试。"""

    def __init__(self, username: str) -> None:
        self.username = username

    def build_authorize_url(self, state: str) -> str:
        return f"https://iam.example/oauth/authorize?state={state}"

    def exchange_code(self, code: str) -> OAuthToken:
        assert code == "good-code"
        return OAuthToken(access_token="access-token", token_type="bearer")

    def fetch_user(self, token: OAuthToken) -> OAuthUser:
        assert token.access_token == "access-token"
        return OAuthUser(username=self.username, real_name="外部姓名")


# --------------------------------------------------------------------------- 配置校验


def test_settings_require_complete_oauth_configuration():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            oauth_enabled=True,
            oauth_client_id="only-id",
            oauth_redirect_uri="https://app.example/oauth/callback",
        )


def test_settings_require_callback_path():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            oauth_enabled=True,
            oauth_client_id="id",
            oauth_client_secret="secret",
            oauth_redirect_uri="https://app.example/wrong-path",
            oauth_authorize_url="https://idp.example/authorize",
            oauth_token_url="https://idp.example/token",
            oauth_userinfo_url="https://idp.example/userinfo",
        )


# --------------------------------------------------------------------------- 接口


def test_authorize_url_is_disabled_by_default(client):
    resp = client.get(f"{BASE}/auth/oauth/authorize-url")
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "OAUTH_DISABLED"


def test_meta_exposes_oauth_flag_without_secrets(client, oauth_settings, monkeypatch):
    monkeypatch.setattr(settings, "oauth_login_label", "公司统一认证")
    resp = client.get(f"{BASE}/meta")
    assert resp.status_code == 200
    body = resp.json()
    assert body["oauth_enabled"] is True
    assert body["oauth_login_label"] == "公司统一认证"
    assert "test-secret" not in resp.text
    assert settings.oauth_token_url not in resp.text


def test_authorize_url_contains_configured_params(client, oauth_settings):
    resp = client.get(
        f"{BASE}/auth/oauth/authorize-url",
        params={"redirect": "/workbench?tab=todo"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    parts = urlsplit(body["url"])
    query = dict(parse_qsl(parts.query))
    assert parts.scheme == "https"
    assert parts.netloc == "iam.example"
    assert query["response_type"] == "code"
    assert query["client_id"] == "test-client"
    assert query["scope"] == "all"
    assert query["redirect_uri"] == "https://app.example/oauth/callback"
    assert query["state"] == body["state"]
    assert decode_oauth_state(body["state"]) == "/workbench?tab=todo"


@pytest.mark.parametrize(
    "redirect",
    ["https://evil.example", "//evil.example", "/\\evil.example", "javascript:alert(1)"],
)
def test_authorize_url_rejects_open_redirect(client, oauth_settings, redirect):
    resp = client.get(
        f"{BASE}/auth/oauth/authorize-url",
        params={"redirect": redirect},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "INVALID_REDIRECT"


def test_exchange_success_maps_existing_local_user(
    client, db, normal_user, oauth_settings, monkeypatch
):
    fake = FakeProvider(normal_user.username)
    monkeypatch.setattr("app.services.oauth.service.build_provider", lambda _settings: fake)
    state = create_oauth_state("/workbench")

    resp = client.post(
        f"{BASE}/auth/oauth/exchange",
        json={"code": "good-code", "state": state},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["access_token"] and body["refresh_token"]
    assert body["user"]["username"] == normal_user.username
    assert body["redirect"] == "/workbench"

    db.refresh(normal_user)
    assert normal_user.last_login_at is not None


def test_exchange_unknown_user_is_rejected(
    client, oauth_settings, monkeypatch
):
    fake = FakeProvider("not-created")
    monkeypatch.setattr("app.services.oauth.service.build_provider", lambda _settings: fake)
    state = create_oauth_state("/dashboard")

    resp = client.post(
        f"{BASE}/auth/oauth/exchange",
        json={"code": "good-code", "state": state},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "OAUTH_USER_NOT_FOUND"


def test_exchange_disabled_user_is_rejected(
    client, db, normal_user, oauth_settings, monkeypatch
):
    normal_user.status = UserStatus.DISABLED
    db.commit()
    fake = FakeProvider(normal_user.username)
    monkeypatch.setattr("app.services.oauth.service.build_provider", lambda _settings: fake)
    state = create_oauth_state("/dashboard")

    resp = client.post(
        f"{BASE}/auth/oauth/exchange",
        json={"code": "good-code", "state": state},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "ACCOUNT_DISABLED"


def test_exchange_rejects_invalid_state(client, oauth_settings):
    resp = client.post(
        f"{BASE}/auth/oauth/exchange",
        json={"code": "good-code", "state": "not-a-jwt"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "OAUTH_STATE_INVALID"


# --------------------------------------------------------------------------- state / redirect


def test_state_round_trip():
    state = create_oauth_state("/instance/12?tab=timeline")
    assert decode_oauth_state(state) == "/instance/12?tab=timeline"


def test_state_rejects_expired():
    state = create_oauth_state("/dashboard", ttl_seconds=-1)
    with pytest.raises(OAuthError) as exc:
        decode_oauth_state(state)
    assert exc.value.code == "OAUTH_STATE_EXPIRED"


def test_state_rejects_tampered():
    state = create_oauth_state("/dashboard")
    with pytest.raises(OAuthError) as exc:
        decode_oauth_state(state + "x")
    assert exc.value.code == "OAUTH_STATE_INVALID"


def test_state_rejects_other_purpose():
    now = utcnow()
    token = jwt.encode(
        {
            "purpose": "access_token",
            "redirect": "/dashboard",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(OAuthError) as exc:
        decode_oauth_state(token)
    assert exc.value.code == "OAUTH_STATE_INVALID"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("", "/dashboard"),
        ("/workbench", "/workbench"),
        ("/instance/1?tab=timeline", "/instance/1?tab=timeline"),
    ],
)
def test_safe_local_redirect_accepts(value, expected):
    assert safe_local_redirect(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "https://evil.example/path",
        "//evil.example/path",
        "/\\evil.example/path",
        "/%2F%2Fevil.example",
        "javascript:alert(1)",
        "/ok\r\nset-cookie: x",
    ],
)
def test_safe_local_redirect_rejects(value):
    with pytest.raises(Exception) as exc:
        safe_local_redirect(value)
    assert getattr(exc.value, "code", "") == "INVALID_REDIRECT"


# --------------------------------------------------------------------------- XIAM Provider


def _provider(handler, **overrides) -> XIAMProvider:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return XIAMProvider(settings, client=client)


def test_xiam_exchange_parses_datas_wrapper(oauth_settings):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        form = dict(parse_qsl(request.content.decode()))
        assert form["grant_type"] == "authorization_code"
        assert form["client_id"] == "test-client"
        assert form["client_secret"] == "test-secret"
        return httpx.Response(
            200,
            json={
                "resp_code": 0,
                "resp_msg": "ok",
                "datas": {
                    "access_token": "at-1",
                    "token_type": "bearer",
                    "expires_in": 3599,
                    "refresh_token": "rt-1",
                    "id_token": None,
                },
            },
        )

    token = _provider(handler).exchange_code("code-1")
    assert token.access_token == "at-1"
    assert token.token_type == "bearer"
    assert token.expires_in == 3599
    assert token.refresh_token == "rt-1"


def test_xiam_exchange_rejects_business_failure(oauth_settings):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"resp_code": 1, "resp_msg": "bad code"})

    with pytest.raises(OAuthError) as exc:
        _provider(handler).exchange_code("code-1")
    assert exc.value.code == "OAUTH_PROVIDER_REJECTED"


def test_xiam_exchange_maps_http_error_to_provider_unavailable(oauth_settings):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"message": "down"})

    with pytest.raises(OAuthError) as exc:
        _provider(handler).exchange_code("code-1")
    assert exc.value.code == "OAUTH_PROVIDER_UNAVAILABLE"


def test_xiam_exchange_supports_json_and_basic_auth(oauth_settings, monkeypatch):
    monkeypatch.setattr(settings, "oauth_token_request_format", "json")
    monkeypatch.setattr(settings, "oauth_token_auth_method", "client_secret_basic")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["content-type"].startswith("application/json")
        assert request.headers["authorization"].startswith("Basic ")
        payload = json.loads(request.content)
        assert payload["code"] == "code-1"
        assert "client_secret" not in payload
        return httpx.Response(
            200, json={"resp_code": 0, "datas": {"access_token": "at-1"}}
        )

    token = _provider(handler).exchange_code("code-1")
    assert token.access_token == "at-1"


def test_xiam_userinfo_sends_bearer_and_parses_fields(oauth_settings):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.headers["authorization"] == "Bearer at-1"
        return httpx.Response(
            200,
            json={
                "resp_code": 0,
                "datas": {
                    "userId": "u-1",
                    "userName": "zhangsan",
                    "realName": "张三",
                    "phoneNumber": "13800000000",
                },
            },
        )

    user = _provider(handler).fetch_user(OAuthToken(access_token="at-1", token_type="bearer"))
    assert user.username == "zhangsan"
    assert user.external_id == "u-1"
    assert user.real_name == "张三"
    assert user.phone == "13800000000"


def test_xiam_userinfo_can_put_token_in_query(oauth_settings, monkeypatch):
    monkeypatch.setattr(settings, "oauth_userinfo_token_location", "both")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer at-1"
        assert request.url.params["token"] == "at-1"
        return httpx.Response(
            200, json={"resp_code": 0, "datas": {"userName": "zhangsan"}}
        )

    user = _provider(handler).fetch_user(OAuthToken(access_token="at-1"))
    assert user.username == "zhangsan"


def test_xiam_userinfo_rejects_missing_username(oauth_settings):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"resp_code": 0, "datas": {"realName": "张三"}})

    with pytest.raises(OAuthError) as exc:
        _provider(handler).fetch_user(OAuthToken(access_token="at-1"))
    assert exc.value.code == "OAUTH_USERNAME_MISSING"


def test_paths_and_fields_are_configurable(oauth_settings, monkeypatch):
    monkeypatch.setattr(settings, "oauth_success_path", "code")
    monkeypatch.setattr(settings, "oauth_success_value", "ok")
    monkeypatch.setattr(settings, "oauth_token_path", "result.token.value")
    monkeypatch.setattr(settings, "oauth_token_type_path", "")
    monkeypatch.setattr(settings, "oauth_expires_in_path", "")
    monkeypatch.setattr(settings, "oauth_refresh_token_path", "")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"code": "ok", "result": {"token": {"value": "at-x"}}})

    token = _provider(handler).exchange_code("code-1")
    assert token.access_token == "at-x"
    assert token.token_type == "Bearer"

"""统一认证（OAuth 2.0）HTTP 黑盒。

依赖 api.sh 注入的 OAUTH_* 环境变量，以及本文件启动的本地 mock XIAM。
只走 HTTP，不 import backend 业务实现。
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, quote, urlsplit

import pytest

from support.client import ApiClient

MOCK_PORT = 8899
OAUTH_BASE = f"http://127.0.0.1:{MOCK_PORT}"


class _MockXIAM(BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:  # 测试日志保持干净
        pass

    def do_GET(self) -> None:  # noqa: N802
        parts = urlsplit(self.path)
        if parts.path == "/authorize":
            query = dict(parse_qsl(parts.query))
            redirect_uri = query.get("redirect_uri", "")
            state = query.get("state", "")
            sep = "&" if "?" in redirect_uri else "?"
            location = f"{redirect_uri}{sep}code=e2e-code&state={quote(state)}"
            self.send_response(302)
            self.send_header("Location", location)
            self.end_headers()
            return
        if parts.path == "/userinfo":
            authorization = self.headers.get("Authorization", "")
            # XIAM 文档示例返回小写 bearer，scheme 本身大小写不敏感
            token = authorization.split(" ", 1)[-1].strip()
            username = "nobody" if token == "unknown-user-token" else "zhangsan"
            self._json(
                {
                    "resp_code": 0,
                    "resp_msg": "ok",
                    "datas": {
                        "userId": "u-1",
                        "userName": username,
                        "realName": "张三",
                        "phoneNumber": "13800000000",
                    },
                }
            )
            return
        self.send_error(404)

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        form = dict(parse_qsl(self.rfile.read(length).decode()))
        if urlsplit(self.path).path == "/code2Token":
            token = (
                "unknown-user-token"
                if form.get("code") == "unknown-user-code"
                else "e2e-token"
            )
            self._json(
                {
                    "resp_code": 0,
                    "resp_msg": "ok",
                    "datas": {
                        "access_token": token,
                        "token_type": "bearer",
                        "expires_in": 3600,
                        "refresh_token": "e2e-refresh",
                        "id_token": None,
                    },
                }
            )
            return
        self.send_error(404)

    def _json(self, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def mock_xiam() -> None:
    try:
        server = ThreadingHTTPServer(("127.0.0.1", MOCK_PORT), _MockXIAM)
    except OSError as exc:
        pytest.skip(f"mock XIAM 端口 {MOCK_PORT} 不可用：{exc}")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="module")
def anon(mock_xiam: None) -> ApiClient:
    client = ApiClient()
    meta = client.get("meta")
    assert meta.status_code == 200, meta.text
    if not meta.json().get("oauth_enabled"):
        pytest.skip("后端未启用 OAUTH（api.sh 应注入 OAUTH_* 测试配置）")
    yield client
    client.close()


def _state(anon: ApiClient, redirect: str = "/workbench") -> tuple[str, str]:
    response = anon.get("auth/oauth/authorize-url", params={"redirect": redirect})
    assert response.status_code == 200, response.text
    body = response.json()
    return body["url"], body["state"]


def test_meta_exposes_oauth_but_not_secrets(anon: ApiClient) -> None:
    response = anon.get("meta")
    body = response.json()
    assert body["oauth_enabled"] is True
    assert body["oauth_login_label"].strip()
    assert "e2e-secret" not in response.text
    assert OAUTH_BASE not in response.text


def test_authorize_url_has_configured_params(anon: ApiClient) -> None:
    url, state = _state(anon, "/workbench?tab=todo")
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))

    assert url.startswith(f"{OAUTH_BASE}/authorize")
    assert query["response_type"] == "code"
    assert query["client_id"] == "e2e-client"
    assert query["scope"] == "all"
    assert query["redirect_uri"].endswith("/oauth/callback")
    assert query["state"] == state


@pytest.mark.parametrize(
    "redirect",
    ["https://evil.example", "//evil.example", "/\\evil.example"],
)
def test_authorize_url_rejects_open_redirect(anon: ApiClient, redirect: str) -> None:
    response = anon.get("auth/oauth/authorize-url", params={"redirect": redirect})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "INVALID_REDIRECT"


def test_exchange_success_issues_local_token(anon: ApiClient) -> None:
    _, state = _state(anon, "/workbench")
    response = anon.post(
        "auth/oauth/exchange",
        json={"code": "e2e-code", "state": state},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user"]["username"] == "zhangsan"
    assert body["redirect"] == "/workbench"
    assert body["access_token"] and body["refresh_token"]

    # 拿本地 token 继续访问受保护接口，证明登录态可用
    authed = ApiClient(token=body["access_token"])
    try:
        me = authed.get("auth/me")
        assert me.status_code == 200, me.text
        assert me.json()["user"]["username"] == "zhangsan"
    finally:
        authed.close()


def test_exchange_unknown_local_user_is_rejected(anon: ApiClient) -> None:
    _, state = _state(anon, "/dashboard")
    response = anon.post(
        "auth/oauth/exchange",
        json={"code": "unknown-user-code", "state": state},
    )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "OAUTH_USER_NOT_FOUND"


def test_exchange_invalid_state_is_rejected(anon: ApiClient) -> None:
    response = anon.post(
        "auth/oauth/exchange",
        json={"code": "e2e-code", "state": "not-a-valid-state"},
    )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "OAUTH_STATE_INVALID"

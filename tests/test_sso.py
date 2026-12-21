"""Đăng nhập một lần từ hồ sơ điện tử eCamLe (/sso/ecamle)."""
import base64
import hashlib
import hmac
import json
import secrets
import time

import pytest
from fastapi.testclient import TestClient

import app as appmod

SECRET = "k" * 40


def token(secret=SECRET, **over):
    now = int(time.time())
    data = {"iss": "ecamle", "uid": "gv_001", "name": "Nguyễn Văn A", "school": "THPT Cẩm Lệ",
            "iat": now, "exp": now + 120, "jti": secrets.token_hex(8)}
    data.update(over)
    body = base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
    return body + "." + hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()


@pytest.fixture
def sso(monkeypatch):
    monkeypatch.setenv("SMARTSHUFFLE_MODE", "web")
    monkeypatch.setattr(appmod, "ECAMLE_SECRET", SECRET)
    monkeypatch.setattr(appmod, "ECAMLE_URL", "https://ecamle.example")


def test_off_by_default(monkeypatch):
    monkeypatch.setenv("SMARTSHUFFLE_MODE", "web")
    monkeypatch.setattr(appmod, "ECAMLE_SECRET", "")
    c = TestClient(appmod.app)
    assert c.get("/sso/ecamle", params={"t": token()}).status_code == 404
    assert c.get("/api/info").json()["ecamle"] == ""


def test_sso_login_and_reuse(sso):
    c = TestClient(appmod.app)
    assert c.get("/api/info").json()["ecamle"] == "https://ecamle.example"
    r = c.get("/sso/ecamle", params={"t": token()}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"
    me = c.get("/api/me").json()["user"]
    assert me["name"] == "Nguyễn Văn A" and me["email"] == "gv_001@ecamle.sso"
    assert c.get("/api/exams").status_code == 200
    # lần sau: cùng tài khoản, cập nhật tên
    c2 = TestClient(appmod.app)
    c2.get("/sso/ecamle", params={"t": token(name="Nguyễn Văn B")}, follow_redirects=False)
    me2 = c2.get("/api/me").json()["user"]
    assert me2["id"] == me["id"] and me2["name"] == "Nguyễn Văn B"
    # không đăng nhập được bằng mật khẩu
    assert c2.post("/api/auth/login", data={"email": "gv_001@ecamle.sso", "password": "x" * 10}).status_code == 400


@pytest.mark.parametrize("bad", [
    lambda: token(secret="z" * 40),                                    # sai chữ ký
    lambda: token(exp=int(time.time()) - 5),                           # hết hạn
    lambda: token(exp=int(time.time()) + 3600),                        # sống quá lâu
    lambda: token(iss="khac"),                                         # sai nơi phát hành
    lambda: token(uid="../admin"),                                     # mã người dùng lạ
    lambda: "khong-phai-ma",
])
def test_rejects_bad_tokens(sso, bad):
    c = TestClient(appmod.app)
    assert c.get("/sso/ecamle", params={"t": bad()}, follow_redirects=False).status_code == 401
    assert c.get("/api/me").json()["user"] is None


def test_token_single_use(sso):
    t = token()
    assert TestClient(appmod.app).get("/sso/ecamle", params={"t": t}, follow_redirects=False).status_code == 303
    assert TestClient(appmod.app).get("/sso/ecamle", params={"t": t}, follow_redirects=False).status_code == 401

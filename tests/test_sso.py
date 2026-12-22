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


def test_publish_to_ecamle(sso, monkeypatch):
    """Một mã đề → bài kiểm tra eCamLe: đúng đáp án, ký đúng khóa, chỉ cho tài khoản vào từ eCamLe."""
    import os
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    got = {}

    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            ts = self.headers["X-SS-Timestamp"]
            good = hmac.new(SECRET.encode(), ts.encode() + b"." + raw, hashlib.sha256).hexdigest()
            got.update(path=self.path, ok_sig=self.headers["X-SS-Signature"] == good,
                       csrf=self.headers["X-EduFlow"], body=json.loads(raw))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"id":"x","url":"https://ecamle.example/hoc-lieu#bai-tap"}')

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(appmod, "ECAMLE_URL", f"http://127.0.0.1:{srv.server_port}")
    try:
        c = TestClient(appmod.app)
        c.get("/sso/ecamle", params={"t": token(uid="AbC123xyz")}, follow_redirects=False)
        root = os.path.join(os.path.dirname(__file__), "..")
        with open(os.path.join(root, "samples", "de_goc_toan.docx"), "rb") as f:
            p = c.post("/api/parse", files={"file": ("de.docx", f.read())}, data={"subject": "toan"}).json()
        m = c.post("/api/generate", data={"token": p["token"], "subject": "toan", "n_versions": 2}).json()
        v = m["versions"][1]
        r = c.post(f"/api/exams/{m['id']}/ecamle", data={"code": v["code"]})
        assert r.status_code == 200, r.text
        assert r.json()["n_questions"] == 22
        assert got["path"] == "/api/smartshuffle/quiz" and got["ok_sig"] and got["csrf"] == "1"
        body = got["body"]
        assert body["uid"] == "AbC123xyz" and body["title"].endswith(v["code"])
        qs = body["questions"]
        assert ["ABCD"[q["answer"]] for q in qs if q["type"] == "single"] == v["key"]["mcq"]
        assert ["".join("Đ" if a else "S" for a in q["answers"]) for q in qs if q["type"] == "tf"] == v["key"]["tf"]
        assert [q["key"] for q in qs if q["type"] == "short"] == v["key"]["short"]
    finally:
        srv.shutdown()
    # tài khoản thường (không vào từ eCamLe) không đăng được
    c2 = TestClient(appmod.app)
    c2.post("/api/auth/register", data={"email": "thuong@x.vn", "password": "matkhau123"})
    m2 = c2.post("/api/generate", data={"token": c2.post("/api/parse", files={"file": ("de.docx", open(os.path.join(root, "samples", "de_goc_toan.docx"), "rb").read())}, data={"subject": "toan"}).json()["token"], "subject": "toan", "n_versions": 1}).json()
    assert c2.post(f"/api/exams/{m2['id']}/ecamle", data={"code": m2["versions"][0]["code"]}).status_code == 400

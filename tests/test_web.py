"""Kiểm thử chế độ web nhiều giáo viên: tài khoản, tách dữ liệu, mã kết nối điện thoại, tải ứng dụng, in PDF."""
import os

import pytest
from fastapi.testclient import TestClient

import app as appmod
from smartshuffle import service

ROOT = os.path.join(os.path.dirname(__file__), "..")


@pytest.fixture
def web(monkeypatch):
    monkeypatch.setenv("SMARTSHUFFLE_MODE", "web")


def _register(email):
    c = TestClient(appmod.app)
    r = c.post("/api/auth/register", data={"email": email, "password": "matkhau123", "name": "GV", "school": "THPT A"})
    assert r.status_code == 200, r.text
    return c


def _make_exam(c):
    with open(os.path.join(ROOT, "samples", "de_goc_toan.docx"), "rb") as f:
        p = c.post("/api/parse", files={"file": ("de.docx", f.read())}, data={"subject": "toan"}).json()
    return c.post("/api/generate", data={"token": p["token"], "subject": "toan", "n_versions": 2}).json()


def test_requires_login(web):
    c = TestClient(appmod.app)
    assert c.get("/api/exams").status_code == 401
    assert c.get("/api/me").json()["user"] is None
    assert c.get("/api/info").json()["mode"] == "web"
    # trang công khai
    assert c.get("/").status_code == 200
    assert c.get("/api/sheet.pdf").status_code == 200
    d = c.get("/api/downloads").json()
    assert d["apk"].endswith("SmartShuffle-ChamBai.apk") and d["webapp"].endswith("/m/")
    q = c.get("/api/qr", params={"text": d["apk"]})
    assert q.status_code == 200 and q.content[:4] == b"\x89PNG"


def test_accounts_and_isolation(web):
    a = _register("a@truong.vn")
    b = _register("b@truong.vn")
    assert TestClient(appmod.app).post("/api/auth/register",
                                       data={"email": "a@truong.vn", "password": "matkhau123"}).status_code == 400
    bad = TestClient(appmod.app).post("/api/auth/login", data={"email": "a@truong.vn", "password": "sai-mat-khau"})
    assert bad.status_code == 400

    m = _make_exam(a)
    assert len(m["versions"]) == 2
    assert [e["id"] for e in a.get("/api/exams").json()] == [m["id"]]
    assert b.get("/api/exams").json() == []                         # B không thấy đề của A
    assert b.get(f"/api/exams/{m['id']}").status_code == 404
    assert b.get(f"/api/exams/{m['id']}/files/De_101.docx").status_code == 404
    assert a.get(f"/api/exams/{m['id']}/files/De_101.docx").status_code == 200

    # điện thoại: mã kết nối của A
    pair = a.get("/api/pair").json()
    tok = pair["pin"]
    assert len(tok) == 8 and pair["url"].endswith(f"/m/#pair={tok}")
    phone = TestClient(appmod.app)
    assert phone.get("/api/m/exams", headers={"X-SS-Token": "SAIMA123"}).status_code == 401
    keys = phone.get("/api/m/exams", headers={"X-SS-Token": tok}).json()
    assert [k["id"] for k in keys] == [m["id"]] and "key" in keys[0]["versions"][0]
    res = {"sbd": "000123", "made": "101", "code_used": "101", "total": 7.5, "answers": {"p1": [], "p2": [], "p3": []}}
    r = phone.post(f"/api/m/results/{m['id']}", json=[res], headers={"X-SS-Token": tok})
    assert r.json()["saved"] == 1
    assert a.get(f"/api/exams/{m['id']}/results").json()[0]["sbd"] == "000123"
    # B không gửi được kết quả vào đề của A
    tok_b = b.get("/api/pair").json()["pin"]
    assert phone.post(f"/api/m/results/{m['id']}", json=[res], headers={"X-SS-Token": tok_b}).status_code == 404
    # đổi mã kết nối -> mã cũ hết hiệu lực
    new = a.post("/api/pair/reset").json()["pin"]
    assert new != tok and phone.get("/api/m/exams", headers={"X-SS-Token": tok}).status_code == 401

    # đăng xuất
    a.post("/api/auth/logout")
    assert a.get("/api/exams").status_code == 401


@pytest.mark.skipif(service.find_soffice() is None, reason="chưa cài LibreOffice")
def test_print_pdf(web):
    c = _register("print@truong.vn")
    m = _make_exam(c)
    r = c.get(f"/api/exams/{m['id']}/print/De_101.docx")
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    assert c.get(f"/api/exams/{m['id']}/print/Phieu_tra_loi.pdf").content[:4] == b"%PDF"

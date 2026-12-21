"""Kiểm thử nhanh bản đã đóng gói (.exe) đang chạy: xáo đề, xuất file, chấm ảnh, Excel, phiếu, ứng dụng điện thoại.

    python tools/smoke_test.py http://127.0.0.1:8765          # bản cài máy tính
    python tools/smoke_test.py http://127.0.0.1:8000 --web    # bản web (tự tạo tài khoản, thử in PDF)
"""
import os
import random
import sys

import httpx

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from smartshuffle import sheet  # noqa: E402
from tests.test_omr import blank_sheet, fill, simulate_photo  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
WEB = "--web" in sys.argv
B = args[0] if args else "http://127.0.0.1:8765"
c = httpx.Client(base_url=B, timeout=180)

assert c.get("/api/m/ping").json()["app"] == "SmartShuffle"
if WEB:
    assert c.get("/api/exams").status_code == 401
    email = f"smoke{random.randrange(10**9)}@example.com"
    c.post("/api/auth/register", data={"email": email, "password": "smoke-test-123", "name": "Smoke"}).raise_for_status()
    assert c.get("/api/downloads").status_code == 200 and c.get("/api/qr", params={"text": "x"}).status_code == 200
with open(os.path.join(ROOT, "samples", "de_goc_toan.docx"), "rb") as f:
    p = c.post("/api/parse", files={"file": ("de.docx", f.read())}, data={"subject": "toan"}).raise_for_status().json()
assert (p["n_mcq"], p["n_tf"], p["n_short"]) == (12, 4, 6), p
m = c.post("/api/generate", data={"token": p["token"], "subject": "toan", "n_versions": 2, "seed": "1"}).raise_for_status().json()
for name in m["files"]:
    assert c.get(f"/api/exams/{m['id']}/files/{name}").status_code == 200, name

v = m["versions"][0]
rng = random.Random(1)
img, lay = blank_sheet(), sheet.layout()
for col, d in enumerate("246810"[:6]):
    fill(img, lay["sbd"][col][int(d)], rng)
for col, d in enumerate(v["code"]):
    fill(img, lay["made"][col][int(d)], rng)
for i, a in enumerate(v["key"]["mcq"]):
    fill(img, lay["p1"][i]["ABCD".index(a)], rng)
for i, s in enumerate(v["key"]["tf"]):
    for k, ch in enumerate(s):
        fill(img, lay["p2"][i][k][0 if ch == "Đ" else 1], rng)
for i, a in enumerate(v["key"]["short"]):
    for col, ch in enumerate(a):
        fill(img, lay["p3"][i][col][ch], rng)
data, _ = simulate_photo(img, rng, 0)
r = c.post(f"/api/exams/{m['id']}/grade", files={"files": ("p.jpg", data)}).json()[0]
assert r["ok"] and r["total"] == 10.0, r
for u in ("/api/sheet.pdf", f"/api/exams/{m['id']}/results.xlsx", "/m/", "/m/omr.js", "/api/pair",
          f"/api/exams/{m['id']}/mobile.json"):
    assert c.get(u).status_code == 200, u
if WEB:
    pdf = c.get(f"/api/exams/{m['id']}/print/De_{v['code']}.docx")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF", pdf.text[:300]
    tok = c.get("/api/pair").json()["pin"]
    assert c.get("/api/m/exams", headers={"X-SS-Token": tok}).status_code == 200
print("SMOKE TEST OK - score:", r["total"])

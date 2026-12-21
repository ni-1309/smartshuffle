"""Kiểm thử đầu-cuối: tải đề gốc -> xáo -> tô phiếu theo đáp án mã đề -> chụp mô phỏng -> chấm."""
import os, random, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402
import app as appmod  # noqa: E402
from smartshuffle import sheet  # noqa: E402
from tests.test_omr import blank_sheet, fill, simulate_photo  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


def test_full_flow(monkeypatch):
    """Chế độ bản cài máy tính (một người dùng, không đăng nhập)."""
    monkeypatch.setenv("SMARTSHUFFLE_MODE", "desktop")
    c = TestClient(appmod.app)
    with open(os.path.join(ROOT, "samples", "de_goc_toan.docx"), "rb") as f:
        r = c.post("/api/parse", files={"file": ("de.docx", f.read())}, data={"subject": "toan"})
    assert r.status_code == 200, r.text
    p = r.json()
    assert (p["n_mcq"], p["n_tf"], p["n_short"]) == (12, 4, 6) and not p["warnings"]
    r = c.post("/api/generate", data={"token": p["token"], "subject": "toan", "n_versions": 3,
                                      "school": "THPT Thử", "seed": "7"})
    assert r.status_code == 200, r.text
    m = r.json()
    assert len(m["versions"]) == 3 and "TronDe.zip" in m["files"]
    for name in m["files"]:
        assert c.get(f"/api/exams/{m['id']}/files/{name}").status_code == 200

    v = m["versions"][1]
    key = v["key"]
    rng = random.Random(3)
    img = blank_sheet(); lay = sheet.layout()
    for col, d in enumerate("123456"):
        fill(img, lay["sbd"][col][int(d)], rng)
    for col, d in enumerate(v["code"]):
        fill(img, lay["made"][col][int(d)], rng)
    for i, a in enumerate(key["mcq"]):
        a = a if i != 0 else "ABCD"[("ABCD".index(a) + 1) % 4]   # cố ý sai câu 1
        fill(img, lay["p1"][i]["ABCD".index(a)], rng)
    for i, s in enumerate(key["tf"]):
        for k, ch in enumerate(s):
            if i == 0 and k == 3:
                ch = "S" if ch == "Đ" else "Đ"                     # sai 1 ý câu 1 -> 0,5đ
            fill(img, lay["p2"][i][k][0 if ch == "Đ" else 1], rng)
    for i, a in enumerate(key["short"]):
        for col, ch in enumerate(a):
            fill(img, lay["p3"][i][col][ch], rng)
    data, _ = simulate_photo(img, rng, 0)
    r = c.post(f"/api/exams/{m['id']}/grade", files={"files": ("p.jpg", data)})
    res = r.json()[0]
    assert res["ok"], res
    assert res["sbd"] == "123456" and res["code_used"] == v["code"]
    assert res["score_p1"] == 2.75 and res["score_p2"] == 3.5 and res["score_p3"] == 3.0
    assert res["total"] == 9.25
    assert c.get(f"/api/exams/{m['id']}/results.xlsx").status_code == 200
    assert len(c.get(f"/api/exams/{m['id']}/results").json()) == 1

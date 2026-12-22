"""Tệp Excel "Đáp án cho điện thoại": đúng bảng đáp án, đủ thông tin bài thi, nạp được vào ứng dụng."""
import io
import json
import os
import subprocess
import tempfile

import pytest
from openpyxl import load_workbook

from smartshuffle.service import mobile_exam, mobile_xlsx
from tests.test_omr_js import ENV, ROOT

META = {
    "id": "20261222-abc123", "title": "=Kiểm tra giữa kì I", "created": "2026-12-22 15:00:00",
    "subject": {"code": "toan", "name": "Toán", "n_mcq": 3, "n_tf": 2, "n_short": 3, "mcq_point": 0.25, "short_point": 0.5},
    "versions": [
        {"code": "101", "key": {"mcq": ["A", "B", "C"], "tf": ["ĐSĐS", "SSĐĐ"], "short": ["0,50", "-1,5", "12"]}},
        {"code": "012", "key": {"mcq": ["D", "C", "A"], "tf": ["SĐSĐ", "ĐĐĐĐ"], "short": ["007", "3", "-2"]}},
    ],
}


def test_workbook_content():
    wb = load_workbook(io.BytesIO(mobile_xlsx(META)))
    rows = [list(r) for r in wb["Dap an"].iter_rows(values_only=True)]
    assert rows[0] == ["Mã đề", "I.1", "I.2", "I.3", "II.1", "II.2", "III.1", "III.2", "III.3"]
    assert rows[1] == ["101", "A", "B", "C", "ĐSĐS", "SSĐĐ", "0,50", "-1,5", "12"]
    assert rows[2] == ["012", "D", "C", "A", "SĐSĐ", "ĐĐĐĐ", "007", "3", "-2"]
    info = {r[2]: r[1] for r in wb["Thong tin"].iter_rows(min_row=2, values_only=True)}
    assert info["title"] == META["title"] and info["subject.mcq_point"] == 0.25
    assert wb["Thong tin"]["B4"].data_type == "s"      # không thành công thức


@pytest.mark.skipif(ENV is None, reason="chưa có Node.js + Playwright")
def test_import_on_phone():
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "DapAn.xlsx")
        with open(path, "wb") as f:
            f.write(mobile_xlsx(META))
        page = "file://" + os.path.abspath(os.path.join(ROOT, "mobile", "index.html"))
        script = f"""
        const {{ chromium }} = require('playwright');
        (async () => {{
          const b = await chromium.launch(); const p = await b.newPage();
          await p.goto({json.dumps(page)}); await p.click('[data-go=cfg]');
          await p.setInputFiles('#importKey', {json.dumps(path)}); await p.waitForTimeout(500);
          process.stdout.write(await p.evaluate(() => localStorage.ss_exams || '{{}}')); await b.close();
        }})();"""
        res = subprocess.run(["node", "-e", script], env=ENV, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert res.returncode == 0, res.stderr
    got, want = json.loads(res.stdout)[META["id"]], mobile_exam(META)
    got["versions"].sort(key=lambda v: v["code"])
    want["versions"].sort(key=lambda v: v["code"])
    want.pop("format"), got.pop("format", None)
    assert got == want

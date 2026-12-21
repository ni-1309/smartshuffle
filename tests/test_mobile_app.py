"""Ứng dụng chấm bài (mobile/index.html) chạy trọn quy trình trong Chromium:
tạo bài thi → nhập đáp án (bấm tay + tệp Excel) → chấm ảnh phiếu → bài đã chấm → kết quả.
Bỏ qua nếu máy không có Node.js + Playwright."""
import json
import os
import random
import subprocess
import tempfile

import pytest
from openpyxl import Workbook

from smartshuffle import sheet
from tests.test_omr import blank_sheet, fill, fill_answers, simulate_photo
from tests.test_omr_js import ENV, ROOT


@pytest.mark.skipif(ENV is None, reason="chưa có Node.js + Playwright")
def test_mobile_app_flow():
    rng = random.Random(7)
    dims = (12, 4, 6)                                   # Toán: phiếu 12-4-6, mẫu giữa kì
    img = blank_sheet(dims, form="gk")
    lay = sheet.layout(*dims, 6, 3)
    p1, p2, p3 = fill_answers(img, lay, rng, *dims)
    for c, d in enumerate("135790"):
        fill(img, lay["sbd"][c][int(d)], rng)
    for c, d in enumerate("102"):
        fill(img, lay["made"][c][int(d)], rng)
    data, _ = simulate_photo(img, rng, 0)

    with tempfile.TemporaryDirectory() as td:
        photo, key = os.path.join(td, "phieu.jpg"), os.path.join(td, "dapan.xlsx")
        with open(photo, "wb") as f:
            f.write(data)
        wb = Workbook()
        ws = wb.active
        ws.append(["Mã đề"] + [f"I.{i}" for i in range(1, 13)] + [f"II.{i}" for i in range(1, 5)]
                  + [f"III.{i}" for i in range(1, 7)])
        ws.append(["101"] + ["A"] * 12 + ["ĐĐĐĐ"] * 4 + ["1"] * 6)
        wrong = "B" if p1[0] != "B" else "C"            # câu I.1 sai cố ý → 9,75 điểm
        p3_cells = [float(x.replace(",", ".")) if "," in x else x for x in p3]   # Excel lưu dạng số
        ws.append(["102", wrong] + p1[1:] + [" ".join(p2[0]).replace("Đ", "D")] + ["".join(x) for x in p2[1:]] + p3_cells)
        wb.save(key)
        page = "file://" + os.path.abspath(os.path.join(ROOT, "mobile", "index.html"))
        script = f"""
        const {{ chromium }} = require('playwright');
        (async () => {{
          const b = await chromium.launch(); const p = await b.newPage({{ viewport: {{ width: 390, height: 844 }} }});
          const errs = []; p.on('pageerror', e => errs.push(e.message)); p.on('dialog', d => d.accept());
          await p.goto({json.dumps(page)}); await p.waitForTimeout(300);
          await p.click('[data-go=cfg]'); await p.click('#newExam');
          await p.click('#e_form button[data-f=gk]');
          await p.fill('#e_title', 'Giữa kì I');
          await p.click('#e_save');
          await p.setInputFiles('#keyFile', {json.dumps(key)}); await p.waitForTimeout(400);
          const key102 = await p.evaluate(() => Object.values(JSON.parse(localStorage.ss_exams))[0].versions.find(v => v.code === '102').key);
          await p.goBack(); await p.goBack();
          await p.click('[data-go=grade]'); await p.setInputFiles('#pick', {json.dumps(photo)});
          await p.waitForSelector('#out .res', {{ timeout: 60000 }});
          const score = (await p.textContent('#out .score')).trim();
          await p.goBack(); await p.click('[data-go=graded]'); await p.waitForTimeout(300);
          const graded = await p.locator('#glist .item').count();
          await p.click('#glist .item'); await p.waitForTimeout(300);
          const hasImg = await p.locator('#detail img').count();
          await p.goBack(); await p.goBack(); await p.click('[data-go=kq]');
          const kpi = await p.textContent('#kq .kpis');
          process.stdout.write(JSON.stringify({{ key102, score, graded, hasImg, kpi, errs }})); await b.close();
        }})();"""
        res = subprocess.run(["node", "-e", script], env=ENV, capture_output=True, text=True, timeout=300)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["errs"] == []
    assert out["key102"] == {"mcq": [wrong] + p1[1:], "tf": ["".join(x) for x in p2], "short": p3}
    assert out["score"].startswith("9,75")
    assert out["graded"] == 1 and out["hasImg"] == 1
    assert "9,75" in out["kpi"]

"""Nhận dạng phiếu ngay trên điện thoại (mobile/omr.js) – chạy trong Chromium (Playwright cho Node.js).
Bỏ qua nếu máy không có Node.js + Playwright."""
import base64
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from smartshuffle import sheet  # noqa: E402
from tests.test_omr import blank_sheet, fill, fill_answers, simulate_photo  # noqa: E402


def _node_playwright():
    node, npm = shutil.which("node"), shutil.which("npm")     # trên Windows: npm.cmd
    if not node:
        return None
    try:
        root = subprocess.run([npm, "root", "-g"], capture_output=True, text=True).stdout.strip() if npm else ""
        env = dict(os.environ, NODE_PATH=root)
        ok = subprocess.run([node, "-e", "require('playwright')"], env=env, capture_output=True).returncode == 0
    except OSError:
        return None
    return env if ok else None


ENV = _node_playwright()


@pytest.mark.skipif(ENV is None, reason="chưa có Node.js + Playwright")
def test_js_reads_all_templates():
    cases = [((12, 4, 6), 0), ((24, 4, 0), 1), ((40, 0, 0), 2), ((0, 0, 6), 3), ((18, 4, 6), 0), ((40, 8, 6), 0),
             ((40, 8, 6), 1)]
    expected, photos = [], []
    for i, (dims, rot) in enumerate(cases):
        rng = random.Random(500 + i)
        tn = i == len(cases) - 1                    # mẫu thi tốt nghiệp: SBD 8 số, mã đề 4 số
        img = blank_sheet(dims, legacy=(i == len(cases) - 2), form="tn" if tn else "ck")
        ids = (8, 4) if tn else (6, 3)
        lay = sheet.layout(*dims, *ids)
        sbd, made = ("13579024", "0314") if tn else ("135790", "314")
        p1, p2, p3 = fill_answers(img, lay, rng, *dims)
        for c, d in enumerate(sbd):
            fill(img, lay["sbd"][c][int(d)], rng)
        for c, d in enumerate(made):
            fill(img, lay["made"][c][int(d)], rng)
        data, _ = simulate_photo(img, rng, rot)
        photos.append("data:image/jpeg;base64," + base64.b64encode(data).decode())
        expected.append({"sheet": list(dims) + list(ids), "sbd": sbd, "made": made, "p1": p1, "p2": p2, "p3": p3})
    with tempfile.TemporaryDirectory() as td:
        pj = os.path.join(td, "photos.json")
        with open(pj, "w") as f:
            json.dump(photos, f)
        mobile = os.path.abspath(os.path.join(ROOT, "mobile"))
        script = f"""
        const {{ chromium }} = require('playwright');
        (async () => {{
          const b = await chromium.launch(); const p = await b.newPage();
          await p.setContent('<html><body></body></html>');
          await p.addScriptTag({{ path: {json.dumps(mobile + '/layout.js')} }});
          await p.addScriptTag({{ path: {json.dumps(mobile + '/omr.js')} }});
          const photos = require({json.dumps(pj)});
          const out = [];
          for (const u of photos) out.push(await p.evaluate(async u => {{
            const blob = await (await fetch(u)).blob();
            try {{ const r = SSOMR.read(await SSOMR.loadImage(blob)); return r.result; }} catch (e) {{ return {{ error: e.message }}; }}
          }}, u));
          process.stdout.write(JSON.stringify(out)); await b.close();
        }})();"""
        res = subprocess.run(["node", "-e", script], env=ENV, capture_output=True, text=True, timeout=300)
        assert res.returncode == 0, res.stderr
        got = json.loads(res.stdout)
    for (dims, _), want, g in zip(cases, expected, got):
        assert g == want, (dims, g, want)

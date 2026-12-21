"""Sinh mobile/layout.js từ bố cục phiếu (smartshuffle/sheet.py) – nguồn duy nhất cho cả máy tính & điện thoại.

    python tools/gen_mobile_layout.py
"""
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from smartshuffle import sheet  # noqa: E402

lay = sheet.layout()
data = {
    "page": [sheet.PAGE_W, sheet.PAGE_H], "markers": sheet.MARKERS, "orient": sheet.ORIENT,
    "orientSize": sheet.ORIENT_SIZE, "R": sheet.R,
    "sbd": lay["sbd"], "made": lay["made"], "p1": lay["p1"], "p2": lay["p2"],
    "p3": [[[[sym, xy[0], xy[1]] for sym, xy in col.items()] for col in q] for q in lay["p3"]],
    "p3Box": {"x0": sheet.P3_X0, "w": sheet.P3_W},
}
out = os.path.join(ROOT, "mobile", "layout.js")
with open(out, "w", encoding="utf-8") as f:
    f.write("// Tự sinh bởi tools/gen_mobile_layout.py – không sửa tay\n")
    f.write("window.SS_LAYOUT = " + json.dumps(data, separators=(",", ":")) + ";\n")
print(out)

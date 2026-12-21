"""Bố cục phiếu bản JavaScript (mobile/layout.js) phải trùng khớp bản Python (smartshuffle/sheet.py)."""
import json
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from smartshuffle import sheet  # noqa: E402

DIMS = [(40, 8, 6, 6, 3), (40, 8, 6, 8, 4), (12, 4, 6, 6, 4), (18, 4, 6, 8, 3), (24, 4, 0, 6, 3), (40, 0, 0, 6, 3),
        (0, 0, 6, 6, 3), (15, 0, 3, 8, 4), (1, 1, 1, 6, 3), (33, 7, 5, 6, 3)]


def _norm(lay: dict) -> dict:
    return {
        "dims": list(lay["dims"]), "ids": list(lay["ids"]), "idx": lay["idx"], "sbd": lay["sbd"], "made": lay["made"], "p1": lay["p1"], "p2": lay["p2"],
        "p3": [[[[sym, x, y] for sym, (x, y) in col.items()] if isinstance(col, dict) else col for col in q]
               for q in lay["p3"]],
        "p3box": lay["p3box"], "code": lay["code"], "bits": lay["bits"], "sec": lay["sec"],
    }


def _close(a, b, path="") -> None:
    if isinstance(a, (list, tuple)):
        assert isinstance(b, (list, tuple)) and len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            _close(x, y, f"{path}[{i}]")
    elif isinstance(a, dict):
        assert set(a) == set(b), (path, set(a), set(b))
        for k in a:
            _close(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, (int, float)) and not isinstance(a, bool):
        assert abs(a - b) < 1e-9, (path, a, b)
    else:
        assert a == b, (path, a, b)


@pytest.mark.skipif(shutil.which("node") is None, reason="chưa cài Node.js")
def test_layout_js_matches_python():
    script = f"""
      require({json.dumps(os.path.abspath(os.path.join(ROOT, "mobile", "layout.js")))});
      const dims = {json.dumps(DIMS)};
      const out = dims.map(d => {{ const L = SSLayout.layout(...d);
        return {{dims: L.dims, ids: L.ids, idx: L.idx, sbd: L.sbd, made: L.made, p1: L.p1, p2: L.p2, p3: L.p3, p3box: L.p3box,
                 code: L.code, bits: L.bits, sec: L.sec}}; }});
      out.push(dims.map(d => SSLayout.decodeBits(SSLayout.codeBits(...d))));
      process.stdout.write(JSON.stringify(out));
    """
    js = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    for d, got in zip(DIMS, js):
        _close(_norm(sheet.layout(*d)), got, str(d))
    assert [tuple(x) for x in js[-1]] == DIMS
    for d in DIMS:
        assert sheet.decode_bits(sheet.code_bits(*d)) == d

"""Kiểm thử nhận dạng phiếu với ảnh mô phỏng chụp điện thoại (nghiêng, phối cảnh, đổ bóng)."""
import io
import os
import random
import sys

import cv2
import numpy as np
import pymupdf

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from smartshuffle import omr, sheet  # noqa: E402
from smartshuffle.grading import score  # noqa: E402
from smartshuffle.structure import get_subject  # noqa: E402

DPI = 150


def blank_sheet(dims=(40, 8, 6), legacy=False, form="ck", ids=None) -> np.ndarray:
    buf = io.BytesIO()
    sheet.render_pdf(buf, dims=dims, form=form, ids=ids)
    doc = pymupdf.open(stream=buf.getvalue(), filetype="pdf")
    pix = doc[0].get_pixmap(dpi=DPI)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3]
    img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR).copy()
    if legacy:  # phiếu các phiên bản cũ: không có dải mã mẫu phiếu
        k = DPI / 25.4
        cv2.rectangle(img, (int(45 * k), int(281 * k)), (int(160 * k), int(289 * k)), (255, 255, 255), -1)
    return img


def fill(img, pt_mm, rng, strength=1.0):
    s = DPI / 25.4
    cx, cy = pt_mm[0] * s + rng.uniform(-1.5, 1.5), pt_mm[1] * s + rng.uniform(-1.5, 1.5)
    r = sheet.R * s * rng.uniform(0.85, 1.05)
    col = int(40 + 60 * (1 - strength))
    cv2.ellipse(img, (int(cx), int(cy)), (int(r), int(r * rng.uniform(0.85, 1.0))), rng.uniform(0, 180),
                0, 360, (col, col, col), -1)


def simulate_photo(img, rng, rotate=0):
    h, w = img.shape[:2]
    canvas_w, canvas_h = int(w * 1.35), int(h * 1.3)
    bg = np.full((canvas_h, canvas_w, 3), (90, 110, 130), np.uint8)
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    j = lambda: rng.uniform(-0.04, 0.04) * w  # noqa: E731
    ox, oy = (canvas_w - w) / 2, (canvas_h - h) / 2
    dst = np.float32([[ox + j(), oy + j()], [ox + w + j(), oy + j()],
                      [ox + w + j() * 1.5, oy + h + j()], [ox + j() * 1.5, oy + h + j()]])
    M = cv2.getPerspectiveTransform(src, dst)
    out = cv2.warpPerspective(img, M, (canvas_w, canvas_h), dst=bg, borderMode=cv2.BORDER_TRANSPARENT)
    # đổ bóng / ánh sáng không đều
    gx = np.linspace(0.65, 1.05, canvas_w)[None, :]
    gy = np.linspace(1.0, 0.8, canvas_h)[:, None]
    out = np.clip(out.astype(np.float32) * (gx * gy)[:, :, None] + np.random.default_rng(rng.randint(0, 999)).normal(0, 6, out.shape), 0, 255)
    out = cv2.GaussianBlur(out.astype(np.uint8), (3, 3), 0)
    for _ in range(rotate):
        out = cv2.rotate(out, cv2.ROTATE_90_CLOCKWISE)
    ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 75])
    return buf.tobytes(), out


def run_case(seed, rotate):
    rng = random.Random(seed)
    img = blank_sheet()
    lay = sheet.layout()
    sbd = "".join(str(rng.randint(0, 9)) for _ in range(6))
    made = rng.choice(["101", "102", "203", "418"])
    for c, d in enumerate(sbd):
        fill(img, lay["sbd"][c][int(d)], rng)
    for c, d in enumerate(made):
        fill(img, lay["made"][c][int(d)], rng)
    p1 = []
    for q in range(12):
        a = rng.choice("ABCD" + "A")  # đôi khi bỏ trống
        if q == 5:
            a = ""
        if a:
            fill(img, lay["p1"][q]["ABCD".index(a)], rng, rng.uniform(0.7, 1.0))
        p1.append(a)
    p2 = []
    for q in range(4):
        row = []
        for k in range(4):
            v = rng.choice("ĐS")
            fill(img, lay["p2"][q][k][0 if v == "Đ" else 1], rng)
            row.append(v)
        p2.append(row)
    answers3 = ["4", "-0,5", "3", "12", "0,17", "80"]
    for q, ans in enumerate(answers3):
        for c, ch in enumerate(ans):
            fill(img, lay["p3"][q][c][ch], rng)
    data, _ = simulate_photo(img, rng, rotate)
    res = omr.read_sheet(omr.load_image(data))
    errors = []
    if res.sbd != sbd:
        errors.append(f"SBD {res.sbd} != {sbd}")
    if res.made != made:
        errors.append(f"Mã đề {res.made} != {made}")
    if res.p1[:12] != p1:
        errors.append(f"P1 {res.p1[:12]} != {p1}")
    if any(x for x in res.p1[12:]):
        errors.append(f"P1 dư {res.p1[12:]}")
    if res.p2[:4] != p2:
        errors.append(f"P2 {res.p2[:4]} != {p2}")
    if res.p3 != answers3:
        errors.append(f"P3 {res.p3} != {answers3}")
    key = {"mcq": [a or "A" for a in p1], "tf": ["".join(r) for r in p2], "short": answers3}
    sc = score(res.to_dict(), key, get_subject("toan"))
    return errors, sc, res


def test_omr_cases():
    for seed, rot in [(1, 0), (2, 2), (3, 1), (4, 3), (5, 0)]:
        errors, sc, _ = run_case(seed, rot)
        assert not errors, f"seed={seed} rot={rot}: {errors}"
        assert sc["score_p2"] == 4.0 and sc["score_p3"] == 3.0


if __name__ == "__main__":
    for seed, rot in [(1, 0), (2, 2), (3, 1), (4, 3), (5, 0)]:
        errors, sc, res = run_case(seed, rot)
        print(seed, rot, "OK" if not errors else errors, sc["total"])


def fill_answers(img, lay, rng, n1, n2, n3):
    """Tô ngẫu nhiên đáp án cho đủ số câu của mẫu phiếu; trả về đáp án đã tô."""
    p1 = []
    for q in range(n1):
        a = rng.choice("ABCD")
        fill(img, lay["p1"][q]["ABCD".index(a)], rng, rng.uniform(0.75, 1.0))
        p1.append(a)
    p2 = []
    for q in range(n2):
        row = [rng.choice("ĐS") for _ in range(4)]
        for k, v in enumerate(row):
            fill(img, lay["p2"][q][k][0 if v == "Đ" else 1], rng)
        p2.append(row)
    pool = ["4", "-0,5", "3", "12", "0,17", "80", "-12", "2025", "1,5"]
    p3 = [rng.choice(pool) for _ in range(n3)]
    for q, ans in enumerate(p3):
        for c, ch in enumerate(ans):
            fill(img, lay["p3"][q][c][ch], rng)
    return p1, p2, p3


def test_templates():
    """Mọi mẫu phiếu (chỉ Phần I, I–II, I–II–III, số câu tùy chọn) đều đọc đúng mẫu và đáp án."""
    cases = [((12, 4, 6), 0), ((18, 4, 6), 1), ((24, 4, 0), 2), ((40, 0, 0), 3), ((10, 0, 0), 0),
             ((0, 0, 6), 1), ((15, 0, 3), 0), ((30, 8, 0), 2), ((1, 1, 1), 0)]
    for i, (dims, rot) in enumerate(cases):
        rng = random.Random(100 + i)
        img = blank_sheet(dims)
        lay = sheet.layout(*dims)
        p1, p2, p3 = fill_answers(img, lay, rng, *dims)
        for c, d in enumerate("123456"):
            fill(img, lay["sbd"][c][int(d)], rng)
        for c, d in enumerate("207"):
            fill(img, lay["made"][c][int(d)], rng)
        data, _ = simulate_photo(img, rng, rot)
        res = omr.read_sheet(omr.load_image(data))
        assert res.dims == dims, (dims, res.dims)
        assert (res.sbd, res.made) == ("123456", "207"), dims
        assert res.p1 == p1 and res.p2 == p2 and res.p3 == p3, (dims, res.p1, p1, res.p2, p2, res.p3, p3)
        key = {"mcq": p1, "tf": ["".join(r) for r in p2], "short": p3}
        sc = score(res.to_dict(), key, get_subject("toan"))
        assert sc["n_p1_correct"] == dims[0] and sc["n_p3_correct"] == dims[2]
        omr.annotate(res, key, sc)


def test_forms_and_ids():
    """Các loại phiếu (tốt nghiệp: SBD 8 số, mã đề 4 số; cuối kì; thường xuyên) đều đọc đúng."""
    cases = [("tn", (40, 8, 6), None, "01234567", "0102"), ("ck", (12, 4, 6), (6, 4), "123456", "0207"),
             ("tx", (10, 0, 0), None, "000031", "101"), ("gk", (24, 4, 0), (8, 3), "45001234", "312")]
    for i, (form, dims, ids, sbd, made) in enumerate(cases):
        rng = random.Random(900 + i)
        img = blank_sheet(dims, form=form, ids=ids)
        F = sheet.FORMS[form]
        lay = sheet.layout(*dims, *(ids or (F["sbd"], F["made"])))
        p1, p2, p3 = fill_answers(img, lay, rng, *dims)
        for c, d in enumerate(sbd):
            fill(img, lay["sbd"][c][int(d)], rng)
        for c, d in enumerate(made):
            fill(img, lay["made"][c][int(d)], rng)
        data, _ = simulate_photo(img, rng, i % 4)
        res = omr.read_sheet(omr.load_image(data))
        assert (res.sbd, res.made, res.dims) == (sbd, made, dims), (form, res.sbd, res.made, res.dims)
        assert res.p1 == p1 and res.p2 == p2 and res.p3 == p3, form


def test_legacy_sheet():
    """Phiếu chung in từ phiên bản cũ (không có dải mã) vẫn chấm như mẫu 40-8-6."""
    rng = random.Random(7)
    img = blank_sheet(legacy=True)
    lay = sheet.layout()
    p1, p2, p3 = fill_answers(img, lay, rng, 40, 8, 6)
    data, _ = simulate_photo(img, rng, 0)
    res = omr.read_sheet(omr.load_image(data))
    assert res.dims == (40, 8, 6) and res.p1 == p1 and res.p2 == p2 and res.p3 == p3

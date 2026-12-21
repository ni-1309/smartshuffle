"""Nhận dạng phiếu trả lời (OMR) từ ảnh chụp bằng điện thoại.

Quy trình:
 1. Tìm 4 ô vuông đen định vị ở 4 góc phiếu.
 2. Nắn phối cảnh về phiếu chuẩn (8 px/mm), tự xoay đúng chiều nhờ ô nhận dạng chiều.
 3. Chuẩn hóa độ sáng, đo độ tô của từng ô tròn và giải mã.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field

import cv2
import numpy as np

from . import sheet

PX = 8.0  # pixel / mm của ảnh đã nắn
W, H = int(sheet.PAGE_W * PX), int(sheet.PAGE_H * PX)

FILL_MIN = 0.42     # tỉ lệ điểm tối tối thiểu để coi là đã tô
FILL_REL = 0.62     # so với ô tô đậm nhất trong cùng nhóm


class OMRError(Exception):
    pass


@dataclass
class SheetResult:
    sbd: str
    made: str
    p1: list[str]                 # 'A'..'D', '' (bỏ trống), 'X' (tô nhiều ô)
    p2: list[list[str]]           # 'Đ' | 'S' | '' | 'X'
    p3: list[str]                 # chuỗi đáp án, '' hoặc 'X'
    fills: dict = field(default_factory=dict)
    warped: np.ndarray | None = None
    dims: tuple = (40, 8, 6)          # mẫu phiếu (số câu Phần I, II, III) đọc từ dải mã
    ids: tuple = (6, 3)               # số chữ số SBD, mã đề

    def to_dict(self) -> dict:
        return {"sbd": self.sbd, "made": self.made, "p1": self.p1, "p2": self.p2, "p3": self.p3,
                "sheet": list(self.dims) + list(self.ids)}


# ---------------------------------------------------------------- tiền xử lý
def load_image(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise OMRError("Không đọc được ảnh. Hãy dùng ảnh JPG/PNG.")
    img = _exif_rotate(data, img)
    h, w = img.shape[:2]
    scale = 2200.0 / max(h, w)
    if scale < 1:
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def _exif_rotate(data: bytes, img):
    try:
        from PIL import Image
        import io
        o = Image.open(io.BytesIO(data)).getexif().get(274, 1)
        if o == 3:
            return cv2.rotate(img, cv2.ROTATE_180)
        if o == 6:
            return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        if o == 8:
            return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
    except Exception:
        pass
    return img


def _find_markers(gray: np.ndarray) -> np.ndarray:
    h, w = gray.shape
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    block = max(31, (min(h, w) // 25) | 1)
    th = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, block, 15)
    _, otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    cands = []
    for binimg in (otsu, th):
        contours, _ = cv2.findContours(binimg, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        area_img = h * w
        for cnt in contours:
            a = cv2.contourArea(cnt)
            if a < area_img * 0.00006 or a > area_img * 0.02:
                continue
            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.06 * peri, True)
            if len(approx) != 4 or not cv2.isContourConvex(approx):
                continue
            rect = cv2.minAreaRect(cnt)
            (cx, cy), (rw, rh), _ = rect
            if rw == 0 or rh == 0:
                continue
            ar = rw / rh
            if ar < 0.6 or ar > 1.67:
                continue
            if a / (rw * rh) < 0.82:
                continue
            # ô định vị phải tối đặc và nằm trên nền sáng
            bx, by, bw, bh = cv2.boundingRect(cnt)
            pad = max(4, int(max(bw, bh) * 0.6))
            inner = gray[by + bh // 4: by + 3 * bh // 4, bx + bw // 4: bx + 3 * bw // 4]
            outer = gray[max(0, by - pad): by + bh + pad, max(0, bx - pad): bx + bw + pad]
            if inner.size == 0 or outer.size == 0:
                continue
            ring_mean = (outer.astype(np.float32).sum() - gray[by:by + bh, bx:bx + bw].astype(np.float32).sum()) \
                / max(1, outer.size - bw * bh)
            if float(inner.mean()) > 0.55 * ring_mean:
                continue
            M = cv2.moments(cnt)
            cands.append((a, M["m10"] / M["m00"], M["m01"] / M["m00"]))
        if len(cands) >= 4:
            break
    if len(cands) < 4:
        raise OMRError("Không tìm thấy đủ 4 ô vuông định vị. Hãy chụp trọn cả tờ phiếu, đủ sáng, không bị che.")
    cands.sort(key=lambda c: -c[0])
    # gộp ứng viên trùng nhau (từ 2 ngưỡng)
    uniq = []
    for c in cands:
        if all((c[1] - u[1]) ** 2 + (c[2] - u[2]) ** 2 > 25 for u in uniq):
            uniq.append(c)
    amax = uniq[0][0]
    big = [c for c in uniq if c[0] >= 0.45 * amax]
    if len(big) < 4:
        big = uniq[:max(4, len(big))]
    corners = [(0, 0), (w, 0), (w, h), (0, h)]
    chosen = []
    for (x0, y0) in corners:
        best = min((c for c in big if c not in chosen),
                   key=lambda c: (c[1] - x0) ** 2 + (c[2] - y0) ** 2)
        chosen.append(best)
    pts = np.array([[c[1], c[2]] for c in chosen], dtype=np.float32)
    # kiểm tra tứ giác hợp lệ
    if cv2.contourArea(pts) < h * w * 0.08:
        raise OMRError("Phiếu quá nhỏ trong ảnh hoặc nhận nhầm ô định vị. Hãy chụp gần hơn.")
    return pts


def _dark_map(warped_gray: np.ndarray) -> np.ndarray:
    bg = cv2.GaussianBlur(warped_gray, (0, 0), 20)
    norm = warped_gray.astype(np.float32) / np.maximum(bg.astype(np.float32), 1)
    return (norm < 0.68).astype(np.uint8)


def _box_dark(dark: np.ndarray, x_mm: float, y_mm: float, half_mm: float) -> float:
    x0, x1 = int((x_mm - half_mm) * PX), int((x_mm + half_mm) * PX)
    y0, y1 = int((y_mm - half_mm) * PX), int((y_mm + half_mm) * PX)
    roi = dark[max(0, y0):y1, max(0, x0):x1]
    return float(roi.mean()) if roi.size else 0.0


def warp(img: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    src = _find_markers(gray)
    dst_base = np.array([[x * PX, y * PX] for (x, y) in sheet.MARKERS], dtype=np.float32)
    best, best_score = None, -1e9
    for k in range(4):
        dst = np.roll(dst_base, k, axis=0)
        M = cv2.getPerspectiveTransform(src, dst)
        wg = cv2.warpPerspective(gray, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=255)
        dark = _dark_map(wg)
        s = sheet.ORIENT_SIZE / 2 * 0.7
        score = _box_dark(dark, *sheet.ORIENT, s) - _box_dark(
            dark, sheet.PAGE_W - sheet.ORIENT[0], sheet.PAGE_H - sheet.ORIENT[1], s) \
            - _box_dark(dark, sheet.ORIENT[1], sheet.PAGE_H - sheet.ORIENT[0], s) \
            - _box_dark(dark, sheet.PAGE_W - sheet.ORIENT[1], sheet.ORIENT[0], s)
        if score > best_score:
            best_score = score
            best = cv2.warpPerspective(img, M, (W, H), flags=cv2.INTER_LINEAR,
                                       borderValue=(255, 255, 255))
    if best_score < 0.4:
        raise OMRError("Không xác định được chiều của phiếu (ô nhận dạng cạnh góc trên-trái bị mờ/che).")
    return best


# ---------------------------------------------------------------- đọc ô
def _fill(dark: np.ndarray, x_mm: float, y_mm: float) -> float:
    r = sheet.R * 0.62 * PX
    cx, cy = x_mm * PX, y_mm * PX
    x0, x1 = int(cx - r), int(cx + r) + 1
    y0, y1 = int(cy - r), int(cy + r) + 1
    roi = dark[y0:y1, x0:x1]
    yy, xx = np.mgrid[y0:y1, x0:x1]
    mask = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    return float(roi[mask].mean()) if mask.any() else 0.0


def _choose(values: list[float]) -> list[int]:
    m = max(values) if values else 0
    if m < FILL_MIN:
        return []
    return [i for i, v in enumerate(values) if v >= max(FILL_MIN, FILL_REL * m)]


def read_template(dark: np.ndarray) -> tuple:
    """Đọc dải mã mẫu phiếu ở mép dưới; phiếu cũ không có dải mã → mẫu chung 40-8-6."""
    hs = sheet.CODE_SIZE / 2 * 0.7
    bits = [1 if _box_dark(dark, x, y, hs) > 0.5 else 0 for (x, y) in sheet.layout()["code"]]
    try:
        dims = sheet.decode_bits(bits)
    except ValueError:
        raise OMRError("Không đọc được mã mẫu phiếu (dải ô vuông nhỏ ở mép dưới bị che hoặc mờ).")
    return dims or (40, 8, 6, 6, 3)


def read_sheet(img: np.ndarray) -> SheetResult:
    warped = warp(img)
    gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
    dark = _dark_map(gray)
    tpl = read_template(dark)
    lay = sheet.layout(*tpl)
    fills: dict = {}

    def digits(name):
        out = ""
        fills[name] = []
        for col in lay[name]:
            vals = [_fill(dark, x, y) for (x, y) in col]
            fills[name].append(vals)
            ch = _choose(vals)
            out += str(ch[0]) if len(ch) == 1 else ("?" if not ch else "*")
        return out

    sbd = digits("sbd")
    made = digits("made")

    p1, fills["p1"] = [], []
    for q in lay["p1"]:
        vals = [_fill(dark, x, y) for (x, y) in q]
        fills["p1"].append(vals)
        ch = _choose(vals)
        p1.append("" if not ch else ("ABCD"[ch[0]] if len(ch) == 1 else "X"))

    p2, fills["p2"] = [], []
    for q in lay["p2"]:
        row_out, row_f = [], []
        for pair in q:
            vals = [_fill(dark, x, y) for (x, y) in pair]
            row_f.append(vals)
            ch = _choose(vals)
            row_out.append("" if not ch else ("ĐS"[ch[0]] if len(ch) == 1 else "X"))
        p2.append(row_out)
        fills["p2"].append(row_f)

    p3, fills["p3"] = [], []
    for q in lay["p3"]:
        s, bad, qf = "", False, []
        for col in q:
            syms = list(col.keys())
            vals = [_fill(dark, *col[sym]) for sym in syms]
            qf.append(dict(zip(syms, vals)))
            ch = _choose(vals)
            if len(ch) > 1:
                bad = True
            elif ch:
                s += syms[ch[0]]
        p3.append("X" if bad else s)
        fills["p3"].append(qf)

    return SheetResult(sbd, made, p1, p2, p3, fills, warped, tuple(tpl[:3]), tuple(tpl[3:]))


# ---------------------------------------------------------------- vẽ kết quả
GREEN, RED, BLUE = (40, 170, 40), (30, 30, 220), (220, 120, 0)


def annotate(res: SheetResult, key: dict | None, detail: dict | None) -> str:
    """Vẽ kết quả lên ảnh đã nắn; trả về JPEG base64."""
    img = res.warped.copy()
    lay = sheet.layout(*res.dims, *res.ids)
    r = int(sheet.R * PX) + 3

    def circ(pt, color, th=3):
        cv2.circle(img, (int(pt[0] * PX), int(pt[1] * PX)), r, color, th)

    if key:
        for i, ans in enumerate(key.get("mcq", [])):
            if i >= len(lay["p1"]) or not ans:
                continue
            got = res.p1[i]
            correct = "ABCD".index(ans)
            if got == ans:
                circ(lay["p1"][i][correct], GREEN)
            else:
                circ(lay["p1"][i][correct], BLUE, 2)
                if got in ("A", "B", "C", "D"):
                    circ(lay["p1"][i]["ABCD".index(got)], RED)
        for i, s in enumerate(key.get("tf", [])):
            if i >= len(lay["p2"]):
                continue
            for k, ch in enumerate(s):
                want = 0 if ch == "Đ" else 1
                got = res.p2[i][k]
                if got == ch:
                    circ(lay["p2"][i][k][want], GREEN)
                else:
                    circ(lay["p2"][i][k][want], BLUE, 2)
                    if got in ("Đ", "S"):
                        circ(lay["p2"][i][k][0 if got == "Đ" else 1], RED)
        for i, ans in enumerate(key.get("short", [])):
            if i >= len(lay["p3"]):
                continue
            ok = detail and detail.get("p3_ok") and detail["p3_ok"][i]
            x0, y0, x1, y1 = lay["p3box"][i]
            cv2.rectangle(img, (int(x0 * PX), int(y0 * PX)), (int(x1 * PX), int(y1 * PX)),
                          GREEN if ok else RED, 3)
            cv2.putText(img, f"DA: {ans}", (int(x0 * PX + 8), int((y1 + 3.5) * PX)), cv2.FONT_HERSHEY_SIMPLEX,
                        0.8, GREEN if ok else RED, 2)
    if detail:
        cv2.putText(img, f"SBD {res.sbd}  Ma de {res.made}  Diem: {detail.get('total', 0):.2f}",
                    (int(40 * PX), int(276 * PX)), cv2.FONT_HERSHEY_SIMPLEX, 1.3, RED, 3)
    small = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return base64.b64encode(buf.tobytes()).decode()

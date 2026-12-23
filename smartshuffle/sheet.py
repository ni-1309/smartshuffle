"""Phiếu trả lời trắc nghiệm (A4) – bố cục dùng chung cho việc in (PDF) và chấm (OMR).

Mọi tọa độ tính bằng mm, gốc ở góc trên-trái, trục y hướng xuống.
Phiếu theo cấu trúc phiếu trả lời trắc nghiệm thi tốt nghiệp THPT từ năm 2025 (Bộ GD&ĐT):
Số báo danh (6 hoặc 8 chữ số), Mã đề (3 hoặc 4 chữ số) và tùy chọn từng phần:
  Phần I  : 0–40 câu A–D, Phần II : 0–8 câu × 4 ý Đúng/Sai, Phần III: 0–6 câu × 4 ký tự (- , 0-9).
Số câu mỗi phần và số chữ số SBD/mã đề được mã hóa trong dải "mã mẫu phiếu" (18 ô vuông nhỏ ở
mép dưới) để máy chấm tự nhận ra bố cục. Phiếu không có dải mã (bản cũ) = mẫu chung 40-8-6, SBD 6, mã đề 3.
Bố cục 40-8-6 trùng khớp tọa độ của phiếu chung các phiên bản trước.

Bản JavaScript tương ứng: mobile/layout.js (kiểm thử tests/test_layout_js.py bảo đảm hai bản giống nhau).
"""
from __future__ import annotations

import math
import os
from functools import lru_cache

PAGE_W, PAGE_H = 210.0, 297.0
MARKER = 8.0                    # cạnh ô định vị (mm)
MARKERS = [(12.0, 12.0), (198.0, 12.0), (198.0, 285.0), (12.0, 285.0)]  # TL, TR, BR, BL
ORIENT = (25.0, 12.0)           # ô nhận dạng chiều (chỉ có ở góc trên-trái)
ORIENT_SIZE = 5.0
R = 1.9                         # bán kính ô tròn (mm)

SBD_DIGITS = 6                  # mặc định (phiếu cũ); có thể 6 hoặc 8
MADE_DIGITS = 3                 # mặc định (phiếu cũ); có thể 3 hoặc 4
MAX_N = (40, 8, 6)              # số câu tối đa mỗi phần
P1_N, P2_N, P3_N = MAX_N
P3_COLS = 4
P3_ROWS = ["-", ","] + [str(d) for d in range(10)]

# --- vị trí các vùng
ID_TOP = 37.0          # hàng chữ số 0
ID_STEP = 4.8
SBD_X0, MADE_X0, ID_DX = 122.0, 168.0, 5.6

P1_STEP, P1_COLX, P1_COLW = 5.0, [16.0, 64.0, 112.0, 160.0], 48.0
P1_BX, P1_BDX = 12.0, 7.5
P2_STEP, P2_W, P2_X0 = 5.0, 23.0, 15.0
P3_STEP, P3_W, P3_X0 = 4.6, 30.5, 15.0
P3_BX, P3_BDX = 7.0, 5.8
SECTION_Y0 = 86.0

# --- dải mã mẫu phiếu
CODE_N, CODE_X0, CODE_DX, CODE_Y, CODE_SIZE = 18, 52.0, 6.0, 285.0, 3.6
ID_LEFT, ID_GAP = 120.0, 4.0     # vị trí khối SBD/mã đề khi không phải bố cục cũ (6 + 3)


def clamp_dims(n1, n2, n3) -> tuple[int, int, int]:
    d = tuple(max(0, min(int(v or 0), m)) for v, m in zip((n1, n2, n3), MAX_N))
    if not any(d):
        raise ValueError("Phiếu phải có ít nhất một phần.")
    return d


def clamp_ids(sbd: int, made: int) -> tuple[int, int]:
    return (8 if int(sbd or 6) >= 8 else 6), (4 if int(made or 3) >= 4 else 3)


def code_bits(n1: int, n2: int, n3: int, sbd: int = 6, made: int = 3) -> list[int]:
    data = [(n1 >> i) & 1 for i in range(5, -1, -1)] + [(n2 >> i) & 1 for i in range(3, -1, -1)] \
        + [(n3 >> i) & 1 for i in range(2, -1, -1)] + [int(sbd == 8), int(made == 4)]
    return [1] + data + [sum(data) % 2] + [1]


def decode_bits(bits: list[int]):
    """Trả về (n1, n2, n3, sbd, made); None nếu phiếu không có dải mã (phiếu cũ); ValueError nếu mã hỏng."""
    if not any(bits):
        return None
    data = bits[1:16]
    if bits[0] != 1 or bits[17] != 1 or bits[16] != sum(data) % 2:
        raise ValueError("mã mẫu phiếu không hợp lệ")
    n1 = int("".join(map(str, data[0:6])), 2)
    n2 = int("".join(map(str, data[6:10])), 2)
    n3 = int("".join(map(str, data[10:13])), 2)
    if n1 > MAX_N[0] or n2 > MAX_N[1] or n3 > MAX_N[2] or not (n1 or n2 or n3):
        raise ValueError("mã mẫu phiếu không hợp lệ")
    return n1, n2, n3, 8 if data[13] else 6, 4 if data[14] else 3


@lru_cache(maxsize=512)
def layout(n1: int = 40, n2: int = 8, n3: int = 6, sbd: int = 6, made: int = 3) -> dict:
    n1, n2, n3 = clamp_dims(n1, n2, n3)
    sbd, made = clamp_ids(sbd, made)
    lay: dict = {"dims": [n1, n2, n3], "ids": [sbd, made], "sec": {}}
    if (sbd, made) == (6, 3):           # trùng phiếu chung các phiên bản trước
        sx, mx = SBD_X0, MADE_X0
    else:
        sx = ID_LEFT + ID_DX / 2
        mx = ID_LEFT + sbd * ID_DX + ID_GAP + ID_DX / 2
    lay["idx"] = [sx, mx]
    lay["sbd"] = [[(sx + c * ID_DX, ID_TOP + d * ID_STEP) for d in range(10)] for c in range(sbd)]
    lay["made"] = [[(mx + c * ID_DX, ID_TOP + d * ID_STEP) for d in range(10)] for c in range(made)]
    y = SECTION_Y0
    p1 = []
    if n1:
        cols = min(4, math.ceil(n1 / 10))
        rows = math.ceil(n1 / cols)
        off = (4 - cols) * P1_COLW / 2
        colx = [P1_COLX[i] + off for i in range(cols)]
        top = y + 13
        h = 7 + (rows - 1) * P1_STEP + 4
        for q in range(n1):
            col, row = divmod(q, rows)
            p1.append([(colx[col] + P1_BX + k * P1_BDX, top + row * P1_STEP) for k in range(4)])
        lay["sec"]["p1"] = {"y0": y, "box": [14.0, y + 6, 184.0, h], "cols": colx, "rows": rows, "top": top}
        y = y + 6 + h + 1
    lay["p1"] = p1
    p2 = []
    if n2:
        x00 = P2_X0 + (MAX_N[1] - n2) * P2_W / 2
        top = y + 18
        for q in range(n2):
            x0 = x00 + q * P2_W
            p2.append([[(x0 + 10.0, top + r * P2_STEP), (x0 + 17.0, top + r * P2_STEP)] for r in range(4)])
        lay["sec"]["p2"] = {"y0": y, "box": [14.0, y + 6, 184.0, 31.0], "x0": x00, "top": top}
        y = y + 37 + 3
    lay["p2"] = p2
    p3, p3box = [], []
    if n3:
        x00 = P3_X0 + (MAX_N[2] - n3) * P3_W / 2
        top = y + 22
        for q in range(n3):
            x0 = x00 + q * P3_W
            cols = []
            for c in range(P3_COLS):
                cx = x0 + P3_BX + c * P3_BDX
                opts = {}
                for ri, sym in enumerate(P3_ROWS):
                    if sym == "-" and c != 0:
                        continue
                    if sym == "," and c not in (1, 2):
                        continue
                    opts[sym] = (cx, top + ri * P3_STEP)
                cols.append(opts)
            p3.append(cols)
            p3box.append([x0 + 1, y + 7, x0 + P3_W - 1, y + 76])
        lay["sec"]["p3"] = {"y0": y, "box": [14.0, y + 6, 184.0, 71.0], "x0": x00, "top": top}
    lay["p3"] = p3
    lay["p3box"] = p3box
    lay["code"] = [(CODE_X0 + i * CODE_DX, CODE_Y) for i in range(CODE_N)]
    lay["bits"] = code_bits(n1, n2, n3, sbd, made)
    return lay


def template_name(n1: int, n2: int, n3: int, sbd: int = 6, made: int = 3) -> str:
    return "-".join(str(n) for n in (n1, n2, n3)) + ("" if (sbd, made) == (6, 3) else f" · SBD {sbd} · MĐ {made}")


# ====================================================================== LOẠI PHIẾU
# Thông tin in ở đầu phiếu theo từng hình thức kiểm tra. "tn" theo cấu trúc phiếu thi tốt nghiệp THPT
# của Bộ GD&ĐT (SBD 8 số, mã đề 4 số, Phần I 40 câu, Phần II 8 câu, Phần III 6 câu).
FORMS = {
    "tn": {"name": "Thi tốt nghiệp THPT", "subtitle": "KỲ THI THỬ TỐT NGHIỆP TRUNG HỌC PHỔ THÔNG",
           "fields": ["Điểm thi", "Phòng thi số", "Họ và tên thí sinh", "Ngày sinh", "Chữ ký của thí sinh",
                      "Môn thi", "Ngày thi"],
           "sign": ["Chữ ký CBCT 1", "Chữ ký CBCT 2"], "sbd": 8, "made": 4,
           "sbd_label": "Số báo danh", "made_label": "Mã đề thi", "dims": (40, 8, 6)},
    "ck": {"name": "Kiểm tra cuối kì", "subtitle": "KIỂM TRA CUỐI KÌ",
           "fields": ["Họ và tên", "Lớp", "Phòng kiểm tra", "Môn", "Ngày kiểm tra", "Chữ ký học sinh"],
           "sign": ["Chữ ký giám thị 1", "Chữ ký giám thị 2"], "sbd": 6, "made": 3,
           "sbd_label": "Số báo danh", "made_label": "Mã đề"},
    "gk": {"name": "Kiểm tra giữa kì", "subtitle": "KIỂM TRA GIỮA KÌ",
           "fields": ["Họ và tên", "Lớp", "Phòng kiểm tra", "Môn", "Ngày kiểm tra", "Chữ ký học sinh"],
           "sign": ["Chữ ký giám thị 1", "Chữ ký giám thị 2"], "sbd": 6, "made": 3,
           "sbd_label": "Số báo danh", "made_label": "Mã đề"},
    "tx": {"name": "Kiểm tra thường xuyên", "subtitle": "KIỂM TRA THƯỜNG XUYÊN",
           "fields": ["Họ và tên", "Lớp", "Môn", "Ngày kiểm tra"],
           "sign": [], "sbd": 6, "made": 3, "sbd_label": "Số báo danh", "made_label": "Mã đề"},
}


# ====================================================================== PDF
FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")


def _fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "SS" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("SS", os.path.join(FONT_DIR, "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("SSB", os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")))


def subject_with_grade(subject: str, grade: str = "") -> str:
    """Tên môn in trên phiếu: ("Toán", "12") -> "Toán 12"; không lặp nếu tên môn đã ghi khối."""
    subject, grade = subject.strip(), str(grade or "").strip()
    if not subject or grade not in ("10", "11", "12") or subject.split()[-1] in ("10", "11", "12"):
        return subject
    return f"{subject} {grade}"


def render_pdf(path_or_stream, copies: int = 1, title: str = "PHIẾU TRẢ LỜI TRẮC NGHIỆM",
               subtitle: str = "", school: str = "", dims=(40, 8, 6), subject: str = "",
               form: str = "ck", ids=None):
    """form: tn | ck | gk | tx (xem FORMS); ids: (số chữ số SBD, số chữ số mã đề) – mặc định theo form."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    _fonts()
    c = canvas.Canvas(path_or_stream, pagesize=A4)
    F = FORMS.get(form, FORMS["ck"])
    sbd_n, made_n = clamp_ids(*(ids or (F["sbd"], F["made"])))
    lay = layout(*clamp_dims(*dims), sbd_n, made_n)
    n1, n2, n3 = lay["dims"]
    c.setTitle(f"Phiếu trả lời {template_name(n1, n2, n3, sbd_n, made_n)}")

    def Y(y):  # đổi trục
        return (PAGE_H - y) * mm

    def text(x, y, s, size=7, bold=False, anchor="l"):
        c.setFont("SSB" if bold else "SS", size)
        yy = Y(y) - size * 0.35
        if anchor == "c":
            c.drawCentredString(x * mm, yy, s)
        elif anchor == "r":
            c.drawRightString(x * mm, yy, s)
        else:
            c.drawString(x * mm, yy, s)

    def bubble(x, y):
        c.setLineWidth(0.5)
        c.circle(x * mm, Y(y), R * mm, stroke=1, fill=0)

    def box(x, y, w, h, lw=0.6):
        c.setLineWidth(lw)
        c.rect(x * mm, Y(y + h), w * mm, h * mm, stroke=1, fill=0)

    def vline(x, y0, y1):
        c.setLineWidth(0.3)
        c.line(x * mm, Y(y0), x * mm, Y(y1))

    for _ in range(copies):
        c.setStrokeColorRGB(0, 0, 0)
        c.setFillColorRGB(0, 0, 0)
        for (mx, my) in MARKERS:
            c.rect((mx - MARKER / 2) * mm, Y(my + MARKER / 2), MARKER * mm, MARKER * mm, stroke=0, fill=1)
        ox, oy = ORIENT
        c.rect((ox - ORIENT_SIZE / 2) * mm, Y(oy + ORIENT_SIZE / 2), ORIENT_SIZE * mm,
               ORIENT_SIZE * mm, stroke=0, fill=1)
        h = CODE_SIZE / 2
        for (x, y), bit in zip(lay["code"], lay["bits"]):
            if bit:
                c.rect((x - h) * mm, Y(y + h), CODE_SIZE * mm, CODE_SIZE * mm, stroke=0, fill=1)

        # ---- tiêu đề
        if school:
            text(105, 9.5, school.upper(), 8, True, "c")
        text(105, 14.5, title, 12, True, "c")
        if subtitle:
            text(105, 19.5, subtitle, 8, False, "c")
        text(105, 271.5, "Tô kín một ô tròn bằng bút chì 2B hoặc bút mực đen. "
                       "Không gấp, không làm bẩn, không viết vào các ô vuông đen.", 6.3, False, "c")
        text(186, 290.0, f"SmartShuffle · {F['name']} · mẫu {template_name(n1, n2, n3)}", 6, False, "r")

        # ---- thông tin thí sinh
        from reportlab.pdfbase.pdfmetrics import stringWidth
        box(15, 24, 100, 58)
        rows = F["fields"] + ([" " * 0] if F["sign"] else [])
        step = min(7.5, 52.0 / max(1, len(rows)))
        for i, name in enumerate(F["fields"]):
            y = 30 + i * step
            s = f"{i + 1}. {name}: "
            text(18, y, s, 8)
            x1 = 18 + stringWidth(s, "SS", 8) / mm + 1
            if name in ("Môn thi", "Môn") and subject:
                text(x1, y, subject, 8, True)
                continue
            c.setDash(0.6, 1.2); c.setLineWidth(0.3)
            c.line(x1 * mm, Y(y + 1.2), 112 * mm, Y(y + 1.2))
            c.setDash()
        if F["sign"]:
            y = 30 + len(F["fields"]) * step
            for k, lab in enumerate(F["sign"]):
                text(18 + k * 48, y, lab + ":", 7.5)
            box(15, y + 2, 100, 82 - (y + 2), 0.3)
            c.setLineWidth(0.3); c.line(65 * mm, Y(y + 2), 65 * mm, Y(82))

        # ---- SBD & mã đề
        k0 = len(F["fields"]) + 1
        for name, x0, n, label in (("sbd", lay["idx"][0], sbd_n, f"{k0}. {F['sbd_label']}"),
                                   ("made", lay["idx"][1], made_n, f"{k0 + 1}. {F['made_label']}")):
            left = x0 - ID_DX / 2
            text(left + n * ID_DX / 2, 25.5, label, 7.5, True, "c")
            for col in range(n):
                box(left + col * ID_DX, 28.0, ID_DX, 5.0, 0.5)
            box(left, 24.0, n * ID_DX, 59.5, 0.8)
            for pts in lay[name]:
                for (x, y) in pts:
                    bubble(x, y)
            for d in range(10):
                text(left - 1.0, ID_TOP + d * ID_STEP, str(d), 6.5, False, "r")

        sec = lay["sec"]
        # ---- Phần I
        if n1:
            g = sec["p1"]; y0 = g["y0"]; bx, by, bw, bh = g["box"]
            text(15, y0 + 2.5, "PHẦN I", 9, True)
            text(31, y0 + 2.5, "Trắc nghiệm nhiều phương án lựa chọn (tô 1 ô cho mỗi câu)", 7.5)
            box(bx, by, bw, bh, 0.8)
            for ci, x0 in enumerate(g["cols"]):
                for k, L in enumerate("ABCD"):
                    text(x0 + P1_BX + k * P1_BDX, y0 + 8.8, L, 7.5, True, "c")
                for row in range(g["rows"]):
                    q = ci * g["rows"] + row
                    if q >= n1:
                        break
                    text(x0 + 7.0, g["top"] + row * P1_STEP, str(q + 1), 7.5, True, "r")
                    for (x, yy) in lay["p1"][q]:
                        bubble(x, yy)
                if ci:
                    vline(x0 - 2, by + 1, by + bh - 1)

        # ---- Phần II
        if n2:
            g = sec["p2"]; y0 = g["y0"]; bx, by, bw, bh = g["box"]
            text(15, y0 + 2.5, "PHẦN II", 9, True)
            text(33, y0 + 2.5, "Trắc nghiệm đúng sai (mỗi ý tô Đ hoặc S)", 7.5)
            box(bx, by, bw, bh, 0.8)
            for q in range(n2):
                x0 = g["x0"] + q * P2_W
                text(x0 + 11.5, y0 + 9.5, f"Câu {q + 1}", 7.5, True, "c")
                text(x0 + 10.0, y0 + 13.8, "Đ", 7, True, "c")
                text(x0 + 17.0, y0 + 13.8, "S", 7, True, "c")
                for r in range(4):
                    text(x0 + 4.0, g["top"] + r * P2_STEP, "abcd"[r] + ")", 7.5, False, "c")
                    for (x, y) in lay["p2"][q][r]:
                        bubble(x, y)
                if q:
                    vline(x0 - 0.5, by + 1, by + bh - 1)

        # ---- Phần III
        if n3:
            g = sec["p3"]; y0 = g["y0"]; bx, by, bw, bh = g["box"]
            text(15, y0 + 2.5, "PHẦN III", 9, True)
            text(35, y0 + 2.5, "Trắc nghiệm trả lời ngắn (ghi đáp án vào ô, tô dấu −, dấu phẩy và chữ số)", 7.5)
            box(bx, by, bw, bh, 0.8)
            for q in range(n3):
                x0 = g["x0"] + q * P3_W
                text(x0 + P3_BX + 1.5 * P3_BDX, y0 + 9.3, f"Câu {q + 1}", 7.5, True, "c")
                for col in range(P3_COLS):
                    box(x0 + P3_BX + col * P3_BDX - P3_BDX / 2, y0 + 12.0, P3_BDX, 5.0, 0.5)
                for ri, sym in enumerate(P3_ROWS):
                    lab = "−" if sym == "-" else sym
                    text(x0 + 2.6, g["top"] + ri * P3_STEP, lab, 7, sym in "-,", "c")
                for col in lay["p3"][q]:
                    for sym, (x, y) in col.items():
                        bubble(x, y)
                if q:
                    vline(x0 - 0.5, by + 1, by + bh - 1)
        c.showPage()
    c.save()

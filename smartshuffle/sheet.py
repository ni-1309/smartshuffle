"""Phiếu trả lời trắc nghiệm (A4) – bố cục dùng chung cho việc in (PDF) và chấm (OMR).

Mọi tọa độ tính bằng mm, gốc ở góc trên-trái, trục y hướng xuống.
Phiếu gồm: Số báo danh (6 chữ số), Mã đề (3 chữ số),
Phần I (40 câu A-D), Phần II (8 câu × 4 ý Đúng/Sai), Phần III (6 câu × 4 ký tự: - , 0-9).
"""
from __future__ import annotations

import os
from functools import lru_cache

PAGE_W, PAGE_H = 210.0, 297.0
MARKER = 8.0                    # cạnh ô định vị (mm)
MARKERS = [(12.0, 12.0), (198.0, 12.0), (198.0, 285.0), (12.0, 285.0)]  # TL, TR, BR, BL
ORIENT = (25.0, 12.0)           # ô nhận dạng chiều (chỉ có ở góc trên-trái)
ORIENT_SIZE = 5.0
R = 1.9                         # bán kính ô tròn (mm)

SBD_DIGITS = 6
MADE_DIGITS = 3
P1_N, P2_N, P3_N = 40, 8, 6
P3_COLS = 4
P3_ROWS = ["-", ","] + [str(d) for d in range(10)]

# --- vị trí các vùng
ID_TOP = 37.0          # hàng chữ số 0
ID_STEP = 4.8
SBD_X0, MADE_X0, ID_DX = 122.0, 168.0, 5.6

P1_TOP, P1_STEP, P1_COLX = 99.0, 5.0, [16.0, 64.0, 112.0, 160.0]
P1_BX, P1_BDX = 12.0, 7.5

P2_TOP, P2_STEP, P2_W, P2_X0 = 167.0, 5.0, 23.0, 15.0
P3_TOP, P3_STEP, P3_W, P3_X0 = 211.0, 4.6, 30.5, 15.0
P3_BX, P3_BDX = 7.0, 5.8


@lru_cache(maxsize=1)
def layout() -> dict:
    lay: dict = {}
    lay["sbd"] = [[(SBD_X0 + c * ID_DX, ID_TOP + d * ID_STEP) for d in range(10)]
                  for c in range(SBD_DIGITS)]
    lay["made"] = [[(MADE_X0 + c * ID_DX, ID_TOP + d * ID_STEP) for d in range(10)]
                   for c in range(MADE_DIGITS)]
    p1 = []
    for q in range(P1_N):
        col, row = divmod(q, 10)
        x0 = P1_COLX[col]
        y = P1_TOP + row * P1_STEP
        p1.append([(x0 + P1_BX + k * P1_BDX, y) for k in range(4)])
    lay["p1"] = p1
    p2 = []
    for q in range(P2_N):
        x0 = P2_X0 + q * P2_W
        p2.append([[(x0 + 10.0, P2_TOP + r * P2_STEP), (x0 + 17.0, P2_TOP + r * P2_STEP)]
                   for r in range(4)])
    lay["p2"] = p2
    p3 = []
    for q in range(P3_N):
        x0 = P3_X0 + q * P3_W
        cols = []
        for c in range(P3_COLS):
            cx = x0 + P3_BX + c * P3_BDX
            opts = {}
            for ri, sym in enumerate(P3_ROWS):
                if sym == "-" and c != 0:
                    continue
                if sym == "," and c not in (1, 2):
                    continue
                opts[sym] = (cx, P3_TOP + ri * P3_STEP)
            cols.append(opts)
        p3.append(cols)
    lay["p3"] = p3
    return lay


# ====================================================================== PDF
FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")


def _fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "SS" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("SS", os.path.join(FONT_DIR, "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("SSB", os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")))


def render_pdf(path_or_stream, copies: int = 1, title: str = "PHIẾU TRẢ LỜI TRẮC NGHIỆM",
               subtitle: str = "", school: str = ""):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    _fonts()
    c = canvas.Canvas(path_or_stream, pagesize=A4)
    lay = layout()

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

    for _ in range(copies):
        c.setStrokeColorRGB(0, 0, 0)
        c.setFillColorRGB(0, 0, 0)
        for (mx, my) in MARKERS:
            c.rect((mx - MARKER / 2) * mm, Y(my + MARKER / 2), MARKER * mm, MARKER * mm, stroke=0, fill=1)
        ox, oy = ORIENT
        c.rect((ox - ORIENT_SIZE / 2) * mm, Y(oy + ORIENT_SIZE / 2), ORIENT_SIZE * mm,
               ORIENT_SIZE * mm, stroke=0, fill=1)

        # ---- tiêu đề
        if school:
            text(105, 9.5, school.upper(), 8, True, "c")
        text(105, 14.5, title, 12, True, "c")
        if subtitle:
            text(105, 19.5, subtitle, 8, False, "c")
        text(105, 271.5, "SmartShuffle · Tô kín một ô tròn bằng bút chì 2B hoặc bút mực đen. "
                       "Không gấp, không làm bẩn, không viết vào 4 ô vuông đen.", 6.3, False, "c")

        # ---- thông tin thí sinh
        box(15, 24, 100, 58)
        lines = ["1. Sở GD&ĐT: ", "2. Trường: ", "3. Họ và tên thí sinh: ", "4. Lớp: ",
                 "5. Môn thi: ", "6. Ngày thi: ", "7. Chữ ký thí sinh: "]
        for i, s in enumerate(lines):
            y = 30 + i * 7.5
            text(18, y, s, 8)
            c.setDash(0.6, 1.2); c.setLineWidth(0.3)
            c.line((18 + len(s) * 1.45) * mm, Y(y + 1.2), 112 * mm, Y(y + 1.2))
            c.setDash()

        # ---- SBD & mã đề
        for name, x0, n, label in (("sbd", SBD_X0, SBD_DIGITS, "8. Số báo danh"),
                                   ("made", MADE_X0, MADE_DIGITS, "9. Mã đề")):
            left = x0 - ID_DX / 2
            text(left + n * ID_DX / 2, 25.5, label, 7.5, True, "c")
            for col in range(n):
                box(left + col * ID_DX, 28.0, ID_DX, 5.0, 0.5)
            box(left, 24.0, n * ID_DX, 59.5, 0.8)
            for col, pts in enumerate(lay[name]):
                for d, (x, y) in enumerate(pts):
                    bubble(x, y)
            # nhãn chữ số
            for d in range(10):
                text(left - 1.0, ID_TOP + d * ID_STEP, str(d), 6.5, False, "r")

        # ---- Phần I
        text(15, 88.5, "PHẦN I", 9, True)
        text(31, 88.5, "Trắc nghiệm nhiều phương án lựa chọn (tô 1 ô cho mỗi câu)", 7.5)
        box(14, 92, 184, 56, 0.8)
        for col, x0 in enumerate(P1_COLX):
            for k, L in enumerate("ABCD"):
                text(x0 + P1_BX + k * P1_BDX, 94.8, L, 7.5, True, "c")
            for row in range(10):
                q = col * 10 + row
                y = P1_TOP + row * P1_STEP
                text(x0 + 7.0, y, str(q + 1), 7.5, True, "r")
                for (x, yy) in lay["p1"][q]:
                    bubble(x, yy)
            if col:
                c.setLineWidth(0.3)
                c.line((x0 - 2) * mm, Y(93), (x0 - 2) * mm, Y(147))

        # ---- Phần II
        text(15, 151.5, "PHẦN II", 9, True)
        text(33, 151.5, "Trắc nghiệm đúng sai (mỗi ý tô Đ hoặc S)", 7.5)
        box(14, 155, 184, 31, 0.8)
        for q in range(P2_N):
            x0 = P2_X0 + q * P2_W
            text(x0 + 11.5, 158.5, f"Câu {q + 1}", 7.5, True, "c")
            text(x0 + 10.0, 162.8, "Đ", 7, True, "c")
            text(x0 + 17.0, 162.8, "S", 7, True, "c")
            for r in range(4):
                text(x0 + 4.0, P2_TOP + r * P2_STEP, "abcd"[r] + ")", 7.5, False, "c")
                for (x, y) in lay["p2"][q][r]:
                    bubble(x, y)
            if q:
                c.setLineWidth(0.3)
                c.line((x0 - 0.5) * mm, Y(156), (x0 - 0.5) * mm, Y(185))

        # ---- Phần III
        text(15, 191.5, "PHẦN III", 9, True)
        text(35, 191.5, "Trắc nghiệm trả lời ngắn (ghi đáp án vào ô, tô dấu −, dấu phẩy và chữ số)", 7.5)
        box(14, 195, 184, 71, 0.8)
        for q in range(P3_N):
            x0 = P3_X0 + q * P3_W
            text(x0 + P3_BX + 1.5 * P3_BDX, 198.3, f"Câu {q + 1}", 7.5, True, "c")
            for col in range(P3_COLS):
                box(x0 + P3_BX + col * P3_BDX - P3_BDX / 2, 201.0, P3_BDX, 5.0, 0.5)
            for ri, sym in enumerate(P3_ROWS):
                lab = "−" if sym == "-" else sym
                text(x0 + 2.6, P3_TOP + ri * P3_STEP, lab, 7, sym in "-,", "c")
            for col in lay["p3"][q]:
                for sym, (x, y) in col.items():
                    bubble(x, y)
            if q:
                c.setLineWidth(0.3)
                c.line((x0 - 0.5) * mm, Y(196), (x0 - 0.5) * mm, Y(265))
        c.showPage()
    c.save()

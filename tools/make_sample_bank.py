"""Tạo file Word ngân hàng câu hỏi mẫu (Toán, Tiếng Anh) để thử hệ thống.

    python tools/make_sample_bank.py  -> samples/de_goc_toan.docx, samples/de_goc_tieng_anh.docx
"""
import io
import os
import sys

from docx import Document
from docx.oxml import parse_xml
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(__file__), "..", "samples")
M = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'


def omml_frac(num, den):
    return parse_xml(
        f'<m:oMath {M}><m:f><m:num><m:r><m:t>{num}</m:t></m:r></m:num>'
        f'<m:den><m:r><m:t>{den}</m:t></m:r></m:den></m:f></m:oMath>')


def omml_text(s):
    return parse_xml(f'<m:oMath {M}><m:r><m:t>{s}</m:t></m:r></m:oMath>')


def para_with(doc, *parts):
    """parts: str | ('u', str) gạch chân | ('red', str) | ('math', element) | ('tab',)"""
    p = doc.add_paragraph()
    for part in parts:
        if isinstance(part, str):
            p.add_run(part)
        elif part[0] == "b":
            p.add_run(part[1]).bold = True
        elif part[0] == "u":
            r = p.add_run(part[1]); r.underline = True; r.bold = True
        elif part[0] == "red":
            r = p.add_run(part[1]); r.font.color.rgb = RGBColor(0xFF, 0, 0)
        elif part[0] == "math":
            p._p.append(part[1])
        elif part[0] == "tab":
            p.add_run("\t")
    return p


def picture():
    img = Image.new("RGB", (360, 220), "white")
    d = ImageDraw.Draw(img)
    d.line((30, 190, 340, 190), fill="black", width=2)
    d.line((40, 200, 40, 10), fill="black", width=2)
    pts = [(40 + x, 190 - int(0.004 * (x - 150) ** 2 * -1 + 150) + 60) for x in range(0, 300, 5)]
    d.line(pts, fill="blue", width=3)
    d.text((300, 195), "x", fill="black"); d.text((25, 10), "y", fill="black")
    buf = io.BytesIO(); img.save(buf, "PNG"); buf.seek(0)
    return buf


def make_math():
    doc = Document()
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(12)
    doc.add_paragraph("ĐỀ GỐC – TOÁN 12 (dùng để thử SmartShuffle)")
    para_with(doc, ("b", "PHẦN I. Câu trắc nghiệm nhiều phương án lựa chọn."))
    # 12 câu MCQ
    mcq = [
        ("Nguyên hàm của hàm số f(x) = 2x là", ["x² + C", "2x² + C", "x + C", "2 + C"], 0),
        ("Tập xác định của hàm số y = log₂(x − 1) là", ["(1; +∞)", "[1; +∞)", "ℝ", "(0; +∞)"], 0),
        ("Cho cấp số cộng có u₁ = 2, d = 3. Số hạng u₅ bằng", ["14", "17", "11", "15"], 0),
        ("Thể tích khối lập phương cạnh 2a là", ["8a³", "6a³", "4a³", "2a³"], 0),
        ("Đạo hàm của hàm số y = eˣ là", ["eˣ", "x·eˣ⁻¹", "eˣ⁺¹", "ln x"], 0),
        ("Số nghiệm của phương trình x² − 4 = 0 là", ["2", "1", "0", "3"], 0),
        ("Trong không gian Oxyz, vectơ pháp tuyến của mặt phẳng x + 2y − z + 1 = 0 là",
         ["(1; 2; −1)", "(1; 2; 1)", "(2; 1; −1)", "(1; −2; 1)"], 0),
        ("Giá trị lớn nhất của hàm số y = −x² + 4 trên ℝ là", ["4", "0", "2", "−4"], 0),
        ("Khoảng tứ phân vị của mẫu số liệu ghép nhóm dùng để đo", [
            "mức độ phân tán của nửa giữa mẫu số liệu", "giá trị trung bình",
            "giá trị xuất hiện nhiều nhất", "số phần tử của mẫu"], 0),
        ("Cho hai biến cố độc lập A, B có P(A) = 0,5 và P(B) = 0,4. Khi đó P(AB) bằng",
         ["0,2", "0,9", "0,1", "0,45"], 0),
        ("Chọn khẳng định đúng.", ["Cả A, B, C đều sai", "1 > 2", "3 < 1", "2 = 5"], 0),
        ("Hình vẽ dưới đây là đồ thị của hàm số nào?", ["y = −x² + 2x + 3", "y = x² − 2x", "y = x³", "y = 2x + 1"], 0),
    ]
    for i, (stem, opts, ans) in enumerate(mcq, 1):
        para_with(doc, ("b", f"Câu {i}. "), stem)
        if i == 12:
            doc.add_picture(picture(), width=Cm(6))
        if i == 3:  # đáp án nằm ở dòng 'Đáp án:'
            para_with(doc, "A. ", opts[1], ("tab",), "B. ", opts[2], ("tab",), "C. ", opts[0], ("tab",), "D. ", opts[3])
            para_with(doc, "Đáp án: C")
            continue
        if i == 4:  # dùng dấu * và công thức
            p = para_with(doc, "A. ", ("math", omml_frac("8a³", "3")))
            para_with(doc, "*B. ", opts[0])
            para_with(doc, "C. ", opts[2])
            para_with(doc, "D. ", opts[3])
            continue
        if i % 2 == 0:  # bốn phương án cùng một dòng, đáp án gạch chân
            para_with(doc, ("u", "A."), " " + opts[0], ("tab",), ("b", "B."), " " + opts[1], ("tab",),
                      ("b", "C."), " " + opts[2], ("tab",), ("b", "D."), " " + opts[3])
        else:  # mỗi phương án một dòng, đáp án tô đỏ
            para_with(doc, ("red", "A."), " " + opts[0])
            para_with(doc, "B. " + opts[1])
            para_with(doc, "C. " + opts[2])
            para_with(doc, "D. " + opts[3])
        if i == 1:
            para_with(doc, "Lời giải: Ta có ∫2x dx = x² + C.")

    para_with(doc, ("b", "PHẦN II. Câu trắc nghiệm đúng sai."))
    tf = [
        ("Cho hàm số f(x) = x³ − 3x.", ["f'(x) = 3x² − 3.", "Hàm số đồng biến trên ℝ.",
                                       "Hàm số đạt cực đại tại x = −1.", "Giá trị cực tiểu bằng 2."],
         [1, 0, 1, 0]),
        ("Một hộp có 5 bi đỏ và 3 bi xanh. Lấy ngẫu nhiên 2 bi.", ["Số cách lấy là 28.",
                                                                   "Xác suất lấy được 2 bi đỏ là 5/14.",
                                                                   "Xác suất lấy được 2 bi xanh là 1/4.",
                                                                   "Xác suất lấy được ít nhất 1 bi đỏ là 25/28."],
         [1, 1, 0, 1]),
        ("Trong không gian Oxyz, cho A(1; 0; 0), B(0; 2; 0).", ["AB = √5.", "Trung điểm AB là (1/2; 1; 0).",
                                                               "Vectơ AB = (1; 2; 0).", "O, A, B thẳng hàng."],
         [1, 1, 0, 0]),
        ("Cho dãy số uₙ = 2ⁿ.", ["u₁ = 2.", "Dãy số là cấp số nhân.", "u₁₀ = 1000.", "Dãy số giảm."],
         [1, 1, 0, 0]),
    ]
    for i, (stem, sts, ans) in enumerate(tf, 1):
        para_with(doc, ("b", f"Câu {i}. "), stem)
        for k, s in enumerate(sts):
            lab = "abcd"[k] + ")"
            if i == 4:
                para_with(doc, lab + " " + s)
            elif ans[k]:
                para_with(doc, ("u", lab), " " + s)
            else:
                para_with(doc, lab + " " + s)
        if i == 4:
            para_with(doc, "Đáp án: ĐĐSS")

    para_with(doc, ("b", "PHẦN III. Câu trắc nghiệm trả lời ngắn."))
    short = [("Tính tích phân ∫₀² 2x dx.", "4"), ("Giải phương trình 2x + 1 = 0.", "-0,5"),
             ("Tính log₂ 8.", "3"), ("Tính giới hạn lim (3n + 1)/n.", "3"),
             ("Một xe đi 120 km trong 1,5 giờ. Vận tốc trung bình (km/h)?", "80"),
             ("Tính xác suất lấy được mặt 6 khi gieo 1 con xúc xắc (làm tròn đến hàng phần trăm).", "0,17")]
    for i, (stem, a) in enumerate(short, 1):
        para_with(doc, ("b", f"Câu {i}. "), stem)
        para_with(doc, f"Đáp án: {a}")
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "de_goc_toan.docx")
    doc.save(path)
    return path


def make_english():
    doc = Document()
    doc.add_paragraph("ĐỀ GỐC – TIẾNG ANH (thử nghiệm)")
    n = 1
    para_with(doc, "#NHÓM")
    para_with(doc, ("b", "Read the following passage and mark the letter A, B, C or D to indicate the "
                         "correct answer to each of the questions from {start} to {end}."))
    para_with(doc, "Vietnam is a country in Southeast Asia. Its capital is Hanoi and its largest city "
                   "is Ho Chi Minh City. The country is famous for its food, beaches and history.")
    for stem, opts in [("What is the capital of Vietnam?", ["Hanoi", "Hue", "Da Nang", "Can Tho"]),
                       ("Which city is the largest?", ["Ho Chi Minh City", "Hanoi", "Hai Phong", "Vinh"]),
                       ("The passage mainly mentions Vietnam's", ["food, beaches and history", "rivers",
                                                                  "mountains", "music"])]:
        para_with(doc, ("b", f"Câu {n}. "), stem)
        para_with(doc, ("u", "A."), " " + opts[0], ("tab",), "B. " + opts[1], ("tab",),
                  "C. " + opts[2], ("tab",), "D. " + opts[3])
        n += 1
    para_with(doc, "#HẾT NHÓM")
    words = ["go", "eat", "read", "write", "play", "swim", "run", "sing", "draw", "cook"]
    while n <= 40:
        w = words[n % len(words)]
        para_with(doc, ("b", f"Câu {n}. "), f"She usually ______ every day. (verb: {w})")
        para_with(doc, ("u", "A."), f" {w}s", ("tab",), f"B. {w}", ("tab",), f"C. {w}ing", ("tab",), f"D. to {w}")
        n += 1
    path = os.path.join(OUT, "de_goc_tieng_anh.docx")
    doc.save(path)
    return path


if __name__ == "__main__":
    print(make_math())
    print(make_english())

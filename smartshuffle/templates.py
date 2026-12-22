"""Khung đề gốc (Word) theo môn và số câu từng phần – giáo viên thay nội dung rồi tải lên để xáo đề."""
from __future__ import annotations

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

from .structure import SubjectStructure

GRAY = RGBColor(0x6B, 0x72, 0x80)
BLUE = RGBColor(0x1F, 0x5F, 0xAD)


def _fmt(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def make_template_docx(stream, subject: SubjectStructure, n1: int, n2: int, n3: int,
                       mcq_point: float | None = None, short_point: float | None = None,
                       n4: int = 0, essay_point: float = 1.0):
    mcq_point = subject.mcq_point if mcq_point is None else mcq_point
    short_point = subject.short_point if short_point is None else short_point
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Times New Roman", Pt(12)
    st.paragraph_format.space_after = Pt(2)

    def para(text="", bold=False, italic=False, color=None, size=None, align=None):
        p = doc.add_paragraph()
        if text:
            r = p.add_run(text)
            r.bold, r.italic = bold, italic
            if color:
                r.font.color.rgb = color
            if size:
                r.font.size = Pt(size)
        if align:
            p.alignment = align
        return p

    name = subject.exam_name or "MÔN HỌC"
    para(f"KHUNG ĐỀ GỐC – {name}", True, size=14, color=BLUE, align=WD_ALIGN_PARAGRAPH.CENTER)
    total = n1 * mcq_point + n2 * 1.0 + n3 * short_point + n4 * essay_point
    parts = [f"Phần I: {n1} câu" if n1 else "", f"Phần II: {n2} câu" if n2 else "",
             f"Phần III: {n3} câu" if n3 else "", f"Tự luận: {n4} câu" if n4 else ""]
    para(" · ".join(p for p in parts if p) + f" · Tổng điểm tối đa: {_fmt(total)}", italic=True,
         color=GRAY, align=WD_ALIGN_PARAGRAPH.CENTER)
    for line in ("Hướng dẫn: thay nội dung trong dấu [ ] bằng câu hỏi của thầy/cô (được dùng công thức, hình ảnh, bảng).",
                 "Ghi đáp án sau chữ “Đáp án:” (Phần I: A/B/C/D; Phần II: 4 chữ Đ/S, ví dụ ĐSĐS; Phần III: số, tối đa 4 ký tự).",
                 "Có thể ghi lời giải sau chữ “Lời giải:”. Xóa 4 dòng hướng dẫn này trước khi tải lên SmartShuffle."):
        para(line, italic=True, color=GRAY, size=10)

    if n1:
        p = para()
        p.add_run("PHẦN I. ").bold = True
        p.add_run(f"Câu trắc nghiệm nhiều phương án lựa chọn. Thí sinh trả lời từ câu 1 đến câu {n1}. "
                  f"Mỗi câu hỏi thí sinh chỉ chọn một phương án. (Mỗi câu {_fmt(mcq_point)} điểm)")
        for q in range(1, n1 + 1):
            p = para()
            p.add_run(f"Câu {q}. ").bold = True
            p.add_run(f"[Nội dung câu hỏi {q}]")
            para("A. [Phương án A]\tB. [Phương án B]\tC. [Phương án C]\tD. [Phương án D]")
            para("Đáp án: ")
    if n2:
        p = para()
        p.add_run("PHẦN II. ").bold = True
        p.add_run(f"Câu trắc nghiệm đúng sai. Thí sinh trả lời từ câu 1 đến câu {n2}. "
                  "Trong mỗi ý a), b), c), d) ở mỗi câu, thí sinh chọn đúng hoặc sai.")
        for q in range(1, n2 + 1):
            p = para()
            p.add_run(f"Câu {q}. ").bold = True
            p.add_run(f"[Nội dung, dữ kiện câu {q}]")
            for k in "abcd":
                para(f"{k}) [Mệnh đề {k}]")
            para("Đáp án: ")
    if n3:
        p = para()
        p.add_run("PHẦN III. ").bold = True
        p.add_run(f"Câu trắc nghiệm trả lời ngắn. Thí sinh trả lời từ câu 1 đến câu {n3}. "
                  f"(Mỗi câu {_fmt(short_point)} điểm)")
        for q in range(1, n3 + 1):
            p = para()
            p.add_run(f"Câu {q}. ").bold = True
            p.add_run(f"[Nội dung câu hỏi {q}]")
            para("Đáp án: ")
    if n4:
        p = para()
        p.add_run("PHẦN IV. TỰ LUẬN").bold = True
        for q in range(1, n4 + 1):
            p = para()
            p.add_run(f"Câu {q} ({_fmt(essay_point)} điểm). ").bold = True
            p.add_run(f"[Nội dung câu tự luận {q} – giữ nguyên ở mọi mã đề]")
            para("Hướng dẫn chấm: ")
    para("------ HẾT ------", True, align=WD_ALIGN_PARAGRAPH.CENTER)
    doc.save(stream)

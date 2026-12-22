"""Xuất đề thi ra Word (.docx) theo định dạng đề tốt nghiệp THPT 2025 (GDPT 2018)."""
from __future__ import annotations

import copy
import io
import re
from dataclasses import dataclass

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from . import ooxml
from .ooxml import Piece
from .parser import Bank, Block, Choice, Question
from .shuffler import Version, VItem
from .structure import MCQ, TF, SHORT, SubjectStructure

FONT = "Times New Roman"
TEXT_WIDTH_CM = 17.5
CHAR_CM = 0.22


@dataclass
class ExamInfo:
    department: str = "SỞ GIÁO DỤC VÀ ĐÀO TẠO"
    school: str = "TRƯỜNG THPT"
    exam_title: str = "KỲ THI THỬ TỐT NGHIỆP THPT"
    school_year: str = ""
    subject_name: str = ""
    minutes: int = 50
    official: bool = True        # "ĐỀ CHÍNH THỨC" / "ĐỀ THI THỬ"


PART_TITLES = {
    MCQ: "PHẦN I. Câu trắc nghiệm nhiều phương án lựa chọn. Thí sinh trả lời từ câu 1 đến câu {n}. "
         "Mỗi câu hỏi thí sinh chỉ chọn một phương án.",
    TF: "PHẦN II. Câu trắc nghiệm đúng sai. Thí sinh trả lời từ câu 1 đến câu {n}. "
        "Trong mỗi ý a), b), c), d) ở mỗi câu, thí sinh chọn đúng hoặc sai.",
    SHORT: "PHẦN III. Câu trắc nghiệm trả lời ngắn. Thí sinh trả lời từ câu 1 đến câu {n}.",
}
PART_ROMAN = {MCQ: "I", TF: "II", SHORT: "III"}


# ================================================================== helpers
def _set_cell_border_none(table):
    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for b in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{b}")
        e.set(qn("w:val"), "nil")
        borders.append(e)
    tblPr.append(borders)


def _add_field(paragraph, instr: str, bold=False):
    run = paragraph.add_run()
    run.bold = bold
    f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = f" {instr} "
    f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t"); t.text = "1"
    f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "end")
    for e in (f1, it, f2, t, f3):
        run._r.append(e)
    return run


def _para_fmt(p, before=0, after=0, line=1.0):
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line


def _new_document() -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin, sec.right_margin = Cm(2.0), Cm(1.5)
    sec.top_margin, sec.bottom_margin = Cm(1.5), Cm(1.5)
    sec.header_distance, sec.footer_distance = Cm(0.8), Cm(0.8)
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(12)
    rpr = st.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts"); rpr.append(rfonts)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(a), FONT)
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.space_before = Pt(0)
    st.paragraph_format.line_spacing = 1.08
    return doc


class _Importer:
    """Sao chép phần tử XML từ tài liệu nguồn sang tài liệu đích, kèm ảnh/đối tượng."""

    _STRIP = {qn(t) for t in ("w:footnoteReference", "w:endnoteReference", "w:commentReference",
                              "w:commentRangeStart", "w:commentRangeEnd",
                              "w:bookmarkStart", "w:bookmarkEnd")}

    def __init__(self, src_doc, dst_doc):
        self.src = src_doc.part if src_doc is not None else None
        self.dst = dst_doc.part
        self.cache: dict[str, str] = {}
        self.docpr_id = 1000

    def el(self, el):
        el = copy.deepcopy(el)
        for node in list(el.iter()):
            if node.tag in self._STRIP and node.getparent() is not None:
                node.getparent().remove(node)
        for node in el.iter():
            if node.tag == "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}docPr":
                self.docpr_id += 1
                node.set("id", str(self.docpr_id))
        if self.src is not None:
            for node, attr in ooxml.rel_ids(el):
                node.set(attr, self._remap(node.get(attr)))
        return el

    def _remap(self, rid: str) -> str:
        if rid in self.cache:
            return self.cache[rid]
        try:
            rel = self.src.rels[rid]
        except KeyError:
            return rid
        if rel.is_external:
            new = self.dst.relate_to(rel.target_ref, rel.reltype, is_external=True)
        elif rel.reltype == RT.IMAGE:
            try:
                new, _ = self.dst.get_or_add_image(io.BytesIO(rel.target_part.blob))
            except Exception:  # WMF/EMF… – gắn nguyên part
                new = self.dst.relate_to(rel.target_part, rel.reltype)
        else:
            new = self.dst.relate_to(rel.target_part, rel.reltype)
        self.cache[rid] = new
        return new


def _clean_ppr(ppr, keep_ind=False):
    if ppr is None:
        return None
    ppr = copy.deepcopy(ppr)
    for tag in ("w:numPr", "w:pStyle", "w:sectPr", "w:rPr", "w:ind", "w:framePr", "w:pageBreakBefore"):
        if keep_ind and tag == "w:ind":
            continue
        e = ppr.find(qn(tag))
        if e is not None:
            ppr.remove(e)
    return ppr


def _make_run(text: str, bold=False, italic=False, color: str | None = None,
              underline=False, size: float | None = None):
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    if bold:
        rpr.append(OxmlElement("w:b"))
    if italic:
        rpr.append(OxmlElement("w:i"))
    if color:
        c = OxmlElement("w:color"); c.set(qn("w:val"), color); rpr.append(c)
    if size:
        s = OxmlElement("w:sz"); s.set(qn("w:val"), str(int(size * 2))); rpr.append(s)
    if underline:
        u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rpr.append(u)
    r.append(rpr)
    t = OxmlElement("w:t"); t.set(qn("xml:space"), "preserve"); t.text = text
    r.append(t)
    return r


def _tab_run():
    r = OxmlElement("w:r")
    r.append(OxmlElement("w:tab"))
    return r


def _pieces_width_chars(pieces: list[Piece]) -> float:
    w = 0.0
    for pc in pieces:
        if pc.kind == "text":
            w += len(pc.text)
        elif pc.kind == "tab":
            w += 4
        elif pc.kind == "br":
            w += 999
        else:
            ext = pc.el.find(".//{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent")
            if ext is not None:
                w += int(ext.get("cx", "0")) / 360000 / CHAR_CM
            else:
                shape = pc.el.find(".//{urn:schemas-microsoft-com:vml}shape")
                if shape is not None:
                    m = re.search(r"width:([\d.]+)pt", shape.get("style", ""))
                    w += (float(m.group(1)) * 0.0353 / CHAR_CM) if m else 10
                else:
                    w += len(ooxml.element_text(pc.el)) * 0.9 + 1
    return w


# ================================================================== writer
class ExamWriter:
    def __init__(self, bank: Bank, subject: SubjectStructure, info: ExamInfo):
        self.bank = bank
        self.subject = subject
        self.info = info
        self.qmap = {q.uid: q for q in bank.questions}

    # -------------------------------------------------------------- public
    def write(self, version: Version, path_or_stream, with_solutions: bool = False):
        doc = _new_document()
        self.doc = doc
        self.body = doc.element.body
        self.imp = _Importer(self.bank.source_doc, doc)
        self.with_solutions = with_solutions
        # bỏ đoạn rỗng mặc định
        for p in list(self.body.findall(qn("w:p"))):
            self.body.remove(p)

        self._header(version)
        for qtype in (MCQ, TF, SHORT):
            items = version.parts.get(qtype, [])
            if not items:
                continue
            self._part_title(qtype, len(items))
            last_group = None
            for idx, it in enumerate(items):
                q = self.qmap[it.uid]
                if q.group is not None and q.group != last_group:
                    group_items = [x for x in items[idx:] if self.qmap[x.uid].group == q.group]
                    self._passage(q.group, [x.number for x in group_items])
                last_group = q.group
                self._question(q, it)
        self._essay()
        self._end()
        self._footer(version)
        doc.save(path_or_stream)

    # -------------------------------------------------------------- blocks
    def _append(self, el):
        sect = self.body.find(qn("w:sectPr"))
        if sect is not None:
            sect.addprevious(el)
        else:
            self.body.append(el)

    def _para(self, ppr=None, indent_cm: float | None = None, hanging_cm: float | None = None,
              tabs_cm: list[float] | None = None, keep_next=False, before=2, keep_ind=False):
        p = OxmlElement("w:p")
        ppr = _clean_ppr(ppr, keep_ind) if ppr is not None else OxmlElement("w:pPr")
        if keep_next:
            ppr.append(OxmlElement("w:keepNext"))
        if tabs_cm:
            tabs = OxmlElement("w:tabs")
            for pos in tabs_cm:
                t = OxmlElement("w:tab"); t.set(qn("w:val"), "left"); t.set(qn("w:pos"), str(int(pos * 567)))
                tabs.append(t)
            ppr.append(tabs)
        sp = ppr.find(qn("w:spacing"))
        if sp is None:
            sp = OxmlElement("w:spacing"); ppr.append(sp)
        sp.set(qn("w:before"), str(before * 20)); sp.set(qn("w:after"), "0")
        if indent_cm is not None or hanging_cm is not None:
            ind = OxmlElement("w:ind")
            ind.set(qn("w:left"), str(int((indent_cm or 0) * 567)))
            if hanging_cm:
                ind.set(qn("w:hanging"), str(int(hanging_cm * 567)))
            ppr.append(ind)
        # sắp xếp lại thứ tự con của pPr theo schema (keepNext, tabs, spacing, ind, jc)
        order = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "widowControl", "numPr",
                 "pBdr", "shd", "tabs", "suppressAutoHyphens", "spacing", "ind", "contextualSpacing",
                 "jc", "textAlignment", "outlineLvl"]
        kids = list(ppr)
        kids.sort(key=lambda e: order.index(ooxml.local(e.tag)) if ooxml.local(e.tag) in order else 99)
        for k in kids:
            ppr.remove(k)
        for k in kids:
            ppr.append(k)
        p.append(ppr)
        self._append(p)
        return p

    def _add_pieces(self, p, pieces: list[Piece], subst: dict[str, str] | None = None):
        for pc in pieces:
            el = self.imp.el(pc.el)
            if subst and pc.kind == "text":
                t = el.find(qn("w:t"))
                txt = t.text or ""
                for k, v in subst.items():
                    txt = txt.replace(k, v)
                t.text = txt
            p.append(el)

    def _block(self, b: Block, indent_cm=None, subst=None):
        if b.kind == "raw":
            self._append(self.imp.el(b.el))
            return
        p = self._para(b.ppr, indent_cm=indent_cm)
        self._add_pieces(p, b.pieces, subst)

    # -------------------------------------------------------------- sections
    def _header(self, version: Version):
        info = self.info
        doc = self.doc
        tbl = doc.add_table(rows=1, cols=2)
        _set_cell_border_none(tbl)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        widths = (Cm(7.3), Cm(10.2))
        for i, w in enumerate(widths):
            tbl.columns[i].width = w
            tbl.rows[0].cells[i].width = w
        left, right = tbl.rows[0].cells
        lp = left.paragraphs[0]
        lp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        lp.add_run(info.department.upper())
        p = left.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(info.school.upper()).bold = True
        p = left.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run("―――――――").bold = False
        p = left.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run("ĐỀ CHÍNH THỨC" if info.official else "ĐỀ THI THỬ"); r.bold = True
        p = left.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run("(Đề thi có "); r.italic = True
        _add_field(p, "NUMPAGES").italic = True
        r = p.add_run(" trang)"); r.italic = True

        rp = right.paragraphs[0]; rp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rp.add_run(info.exam_title.upper()).bold = True
        if info.school_year:
            p = right.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run(info.school_year.upper()).bold = True
        p = right.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run("Môn thi: ").bold = True
        p.add_run((info.subject_name or self.subject.exam_name).upper()).bold = True
        p = right.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(f"Thời gian làm bài: {info.minutes} phút, không kể thời gian phát đề"); r.italic = True
        p = right.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run("―――――――")
        for cell in (left, right):
            for para in cell.paragraphs:
                _para_fmt(para)

        # Họ tên – SBD – Mã đề
        t2 = doc.add_table(rows=1, cols=2)
        _set_cell_border_none(t2)
        w2 = (Cm(13.5), Cm(4.0))
        for i, w in enumerate(w2):
            t2.columns[i].width = w
            t2.rows[0].cells[i].width = w
        c1, c2 = t2.rows[0].cells
        p = c1.paragraphs[0]
        p.add_run("Họ, tên thí sinh: ").bold = True
        p.add_run("." * 60)
        p = c1.add_paragraph()
        p.add_run("Số báo danh: ").bold = True
        p.add_run("." * 69)
        for para in c1.paragraphs:
            _para_fmt(para, before=3)
        p = c2.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(f"Mã đề thi {version.code}"); r.bold = True
        _para_fmt(p, before=8)
        # viền ô mã đề
        tcPr = c2._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        for b in ("top", "left", "bottom", "right"):
            e = OxmlElement(f"w:{b}"); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "8")
            borders.append(e)
        tcPr.append(borders)
        vAlign = OxmlElement("w:vAlign"); vAlign.set(qn("w:val"), "center"); tcPr.append(vAlign)
        # di chuyển 2 bảng vào trước sectPr (doc.add_table đã làm điều đó)
        sp = doc.add_paragraph(); _para_fmt(sp, after=2)

    def _part_title(self, qtype: str, n: int):
        p = self._para(keep_next=True, before=6)
        text = PART_TITLES[qtype].format(n=n)
        head, rest = text.split(". ", 1)
        p.append(_make_run(head + ". ", bold=True))
        p.append(_make_run(rest))
        jc = OxmlElement("w:jc"); jc.set(qn("w:val"), "both"); p.find(qn("w:pPr")).append(jc)

    def _essay(self):
        """Phần tự luận: chép nguyên văn, mọi mã đề như nhau."""
        if not self.bank.essay:
            return
        for i, (b, is_solution) in enumerate(self.bank.essay.blocks):
            if is_solution and not self.with_solutions:
                continue
            if b.kind == "raw":
                self._append(self.imp.el(b.el))
                continue
            p = self._para(b.ppr, keep_next=i == 0, before=8 if i == 0 else 2, keep_ind=True)
            self._add_pieces(p, b.pieces)

    def _passage(self, gid: int, numbers: list[int]):
        g = self.bank.groups.get(gid)
        if not g:
            return
        subst = {"{start}": str(numbers[0]), "{end}": str(numbers[-1]),
                 "{tu}": str(numbers[0]), "{den}": str(numbers[-1])}
        for i, n in enumerate(numbers, 1):
            subst[f"{{q{i}}}"] = str(n)
        for b in g.passage:
            self._block(b, subst=subst)

    def _question(self, q: Question, it: VItem):
        label = f"Câu {it.number}. "
        stem = q.stem or [Block("para", [])]
        first = stem[0]
        if first.kind == "para":
            p = self._para(first.ppr, keep_next=True, before=3)
            p.append(_make_run(label, bold=True))
            self._add_pieces(p, first.pieces)
            rest = stem[1:]
        else:
            p = self._para(keep_next=True, before=3)
            p.append(_make_run(label, bold=True))
            rest = stem
        for b in rest:
            self._block(b)

        if q.qtype == MCQ:
            self._choices(q, it)
        elif q.qtype == TF:
            self._statements(q, it)
        if self.with_solutions:
            self._solution(q, it)

    def _choices(self, q: Question, it: VItem):
        choices = [q.choices[i] for i in it.perm]
        labels = "ABCD"
        widths = [_pieces_width_chars(c.pieces) for c in choices]
        has_extra = any(c.extra for c in choices)
        maxw = max(widths) if widths else 0
        col_chars = TEXT_WIDTH_CM / CHAR_CM
        if has_extra or maxw > col_chars / 2 - 5:
            per_line = 1
        elif maxw > col_chars / 4 - 4:
            per_line = 2
        else:
            per_line = 4
        step = TEXT_WIDTH_CM / per_line
        tabs = [0.5 + k * step for k in range(per_line)]
        mark = self.with_solutions
        for start in range(0, len(choices), per_line):
            p = self._para(tabs_cm=tabs, before=0, keep_next=start + per_line < len(choices))
            for k, c in enumerate(choices[start:start + per_line]):
                idx = start + k
                is_ans = mark and it.answer == idx
                p.append(_tab_run())
                p.append(_make_run(f"{labels[idx]}.", bold=True,
                                   color="FF0000" if is_ans else None, underline=is_ans))
                p.append(_make_run(" "))
                self._add_pieces(p, c.pieces)
            if per_line == 1:
                for b in choices[start].extra:
                    self._block(b, indent_cm=1.0)

    def _statements(self, q: Question, it: VItem):
        sts = [q.statements[i] for i in it.perm]
        for k, s in enumerate(sts):
            p = self._para(indent_cm=0.5, before=0, keep_next=k < len(sts) - 1)
            is_true = self.with_solutions and it.answer[k]
            p.append(_make_run(f"{'abcd'[k]})", bold=True,
                               color="FF0000" if is_true else None, underline=bool(is_true)))
            p.append(_make_run(" "))
            self._add_pieces(p, s.pieces)
            for b in s.extra:
                self._block(b, indent_cm=1.0)

    def _solution(self, q: Question, it: VItem):
        if q.qtype == MCQ:
            ans = "ABCD"[it.answer] if it.answer is not None else "?"
        elif q.qtype == TF:
            ans = "  ".join(f"{'abcd'[k]}) {'Đúng' if v else 'Sai'}" for k, v in enumerate(it.answer))
        else:
            ans = it.answer or "?"
        p = self._para(before=2)
        p.append(_make_run("Đáp án: ", bold=True, color="C00000"))
        p.append(_make_run(ans, bold=True, color="C00000"))
        for b in q.solution:
            self._block(b)

    def _end(self):
        p = self._para(before=12)
        jc = OxmlElement("w:jc"); jc.set(qn("w:val"), "center"); p.find(qn("w:pPr")).append(jc)
        p.append(_make_run("------ HẾT ------", bold=True))
        for line in ("- Thí sinh không được sử dụng tài liệu;", "- Giám thị không giải thích gì thêm."):
            p = self._para(before=0)
            p.append(_make_run(line, italic=True))

    def _footer(self, version: Version):
        sec = self.doc.sections[0]
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = fp.add_run(f"Mã đề {version.code} - Trang "); r.italic = True; r.font.size = Pt(10)
        for part in ("PAGE", "/", "NUMPAGES"):
            r = fp.add_run(part) if part == "/" else _add_field(fp, part)
            r.italic = True
            r.font.size = Pt(10)


# ================================================================== đáp án
def write_answer_key(versions: list[Version], subject: SubjectStructure, info: ExamInfo, path_or_stream):
    doc = _new_document()
    body = doc.element.body
    for p in list(body.findall(qn("w:p"))):
        body.remove(p)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(info.school.upper()).bold = True
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"ĐÁP ÁN – {info.exam_title.upper()}"); r.bold = True
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(f"Môn: {(info.subject_name or subject.exam_name).upper()}").bold = True

    for v in versions:
        key = v.key()
        h = doc.add_paragraph(); _para_fmt(h, before=10, after=4)
        r = h.add_run(f"MÃ ĐỀ {v.code}"); r.bold = True; r.font.color.rgb = RGBColor(0xC0, 0, 0)
        if key[MCQ]:
            doc.add_paragraph().add_run(
                f"PHẦN I ({subject.mcq_point:g} điểm/câu)".replace(".", ",")).bold = True
            n = len(key[MCQ])
            cols = min(10, n)
            rows = (n + cols - 1) // cols
            t = doc.add_table(rows=rows * 2, cols=cols + 1)
            t.style = "Table Grid"
            for rr in range(rows):
                t.cell(rr * 2, 0).text = "Câu"
                t.cell(rr * 2 + 1, 0).text = "ĐA"
                for cc in range(cols):
                    i = rr * cols + cc
                    if i < n:
                        t.cell(rr * 2, cc + 1).text = str(i + 1)
                        t.cell(rr * 2 + 1, cc + 1).text = key[MCQ][i]
            _center_table(t)
        if key[TF]:
            doc.add_paragraph().add_run("PHẦN II (tối đa 1 điểm/câu)").bold = True
            t = doc.add_table(rows=len(key[TF]) + 1, cols=5)
            t.style = "Table Grid"
            for j, h_ in enumerate(["Câu", "a)", "b)", "c)", "d)"]):
                t.cell(0, j).text = h_
            for i, s in enumerate(key[TF]):
                t.cell(i + 1, 0).text = str(i + 1)
                for k, ch in enumerate(s):
                    t.cell(i + 1, k + 1).text = "Đúng" if ch == "Đ" else "Sai"
            _center_table(t)
        if key[SHORT]:
            doc.add_paragraph().add_run(
                f"PHẦN III ({subject.short_point:g} điểm/câu)".replace(".", ",")).bold = True
            n = len(key[SHORT])
            t = doc.add_table(rows=2, cols=n + 1)
            t.style = "Table Grid"
            t.cell(0, 0).text = "Câu"; t.cell(1, 0).text = "Đáp án"
            for i, a in enumerate(key[SHORT]):
                t.cell(0, i + 1).text = str(i + 1)
                t.cell(1, i + 1).text = a
            _center_table(t)
    doc.save(path_or_stream)


def _center_table(t):
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _para_fmt(p, before=1, after=1)

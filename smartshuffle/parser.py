"""Đọc ngân hàng câu hỏi từ file Word (.docx).

Quy ước soạn đề (xem README):
  PHẦN I / PHẦN II / PHẦN III        – tiêu đề phần (không bắt buộc, hệ thống tự nhận dạng)
  Câu 1. <nội dung>                  – bắt đầu câu hỏi
  A. ...  B. ...  C. ...  D. ...     – phương án (Phần I); có thể nằm cùng dòng
  a) ...  b) ...  c) ...  d) ...     – các ý Đúng/Sai (Phần II)
  Đáp án: B | ĐSĐS | 2,5             – đáp án (hoặc gạch chân / tô đỏ / thêm * trước phương án đúng)
  Lời giải: ...                      – lời giải (không in vào đề)
  PHẦN IV. TỰ LUẬN                   – phần tự luận: in y nguyên, giống nhau ở mọi mã đề (không xáo)
  #NHÓM ... #HẾT NHÓM                – nhóm câu dùng chung đoạn văn (giữ nguyên thứ tự trong nhóm)
"""
from __future__ import annotations

import copy
import re
import unicodedata
from dataclasses import dataclass, field

from docx import Document
from docx.oxml.ns import qn

from . import ooxml
from .ooxml import Piece
from .structure import MCQ, TF, SHORT, TYPE_OF_PART


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


@dataclass
class Block:
    """Một khối nội dung: đoạn văn (đã tách mảnh) hoặc phần tử thô (bảng...)."""
    kind: str                      # 'para' | 'raw'
    pieces: list[Piece] = field(default_factory=list)
    ppr: object = None             # w:pPr của đoạn gốc
    el: object = None              # phần tử thô

    def text(self) -> str:
        if self.kind == "para":
            return ooxml.pieces_text(self.pieces)
        return ooxml.element_text(self.el)

    def has_object(self) -> bool:
        if self.kind == "raw":
            return True
        return any(p.kind == "obj" for p in self.pieces)


@dataclass
class Choice:
    label: str
    pieces: list[Piece]
    extra: list[Block] = field(default_factory=list)
    marked: bool = False

    def text(self) -> str:
        return ooxml.pieces_text(self.pieces) + "".join(b.text() for b in self.extra)


@dataclass
class Question:
    src_part: int | None
    src_number: int
    stem: list[Block] = field(default_factory=list)
    choices: list[Choice] = field(default_factory=list)      # A-D
    statements: list[Choice] = field(default_factory=list)   # a-d
    solution: list[Block] = field(default_factory=list)
    answer_text: str | None = None
    group: int | None = None
    qtype: str = MCQ
    answer: object = None          # int (MCQ) | list[bool] (TF) | str (SHORT)
    fixed_choices: bool = False
    uid: str = ""

    def stem_text(self) -> str:
        return " ".join(b.text() for b in self.stem).strip()


@dataclass
class Group:
    gid: int
    passage: list[Block] = field(default_factory=list)


@dataclass
class Essay:
    """Phần tự luận: giữ nguyên văn, in giống nhau ở mọi mã đề."""
    # (khối, là lời giải) – lời giải/hướng dẫn chấm chỉ in ở bản dành cho giáo viên
    blocks: list[tuple[Block, bool]] = field(default_factory=list)
    numbers: list[int] = field(default_factory=list)

    def summary(self) -> dict:
        return {"n": len(self.numbers),
                "lines": [_short(b.text().strip(), 160) or "[▣]" for b, sol in self.blocks if not sol],
                "has_solution": any(sol for _, sol in self.blocks)}


@dataclass
class Bank:
    questions: list[Question]
    groups: dict[int, Group]
    warnings: list[str]
    source_doc: object = None   # docx.Document nguồn (để sao chép ảnh/đối tượng)
    essay: Essay | None = None

    def by_type(self, qtype: str) -> list[Question]:
        return [q for q in self.questions if q.qtype == qtype]

    def summary(self) -> dict:
        return {
            "n_mcq": len(self.by_type(MCQ)),
            "n_tf": len(self.by_type(TF)),
            "n_short": len(self.by_type(SHORT)),
            "n_groups": len(self.groups),
            "essay": self.essay.summary() if self.essay else None,
            "warnings": self.warnings,
            "questions": [
                {
                    "uid": q.uid, "type": q.qtype, "src_number": q.src_number,
                    "stem": _short(q.stem_text(), 120),
                    "answer": _answer_display(q),
                    "fixed_choices": q.fixed_choices,
                    "group": q.group,
                }
                for q in self.questions
            ],
        }


def _short(s: str, n: int) -> str:
    s = re.sub(r"\s+", " ", s.replace(ooxml.OBJ, "[▣]"))
    return s if len(s) <= n else s[: n - 1] + "…"


def _answer_display(q: Question) -> str:
    if q.qtype == MCQ:
        return "ABCD"[q.answer] if isinstance(q.answer, int) else "?"
    if q.qtype == TF:
        return "".join("Đ" if x else "S" for x in q.answer) if q.answer else "?"
    return q.answer or "?"


# ---------------------------------------------------------------- regex
RE_PART = re.compile(r"^\s*PH[ẦA]N\s+(III|II|I|3|2|1)\b", re.I)
RE_QUESTION = re.compile(r"^\s*C(?:â|a\u0302|Â|A\u0302)u\s*(\d+)\s*[.:)]?\s*", re.I)
RE_ANSWER = re.compile(r"^\s*(?:đáp\s*án|đ/a|ĐA|answer)\s*[:.]\s*(.*)$", re.I)
RE_SOLUTION = re.compile(r"^\s*(?:lời\s*giải|hướng\s*dẫn(?:\s*giải)?|hdg|giải\s*(?:chi\s*tiết)?\s*[:.])", re.I)
RE_GROUP_BEGIN = re.compile(r"^\s*[\[#]\s*(?:nhóm|nhom|group)\b", re.I)
RE_GROUP_END = re.compile(r"^\s*(?:[\[#]\s*/\s*(?:nhóm|nhom|group)|#\s*(?:hết|het)\s*(?:nhóm|nhom)|#\s*end\s*group)", re.I)

# "PHẦN IV", "PHẦN II. TỰ LUẬN (3 điểm)", "B. TỰ LUẬN", "II. Tự luận", "TỰ LUẬN"
RE_ESSAY = re.compile(
    r"^\s*(?:"
    r"PH[ẦA]N\s+(?:IV|4)\b"
    r"|(?:PH[ẦA]N\s+(?:(?:IV|III|II|I|[1-4]|[A-D])\b\s*[.:)–-]*\s*)?|(?:IV|III|II|I)\s*[.:)–-]+\s*(?:PH[ẦA]N\s+)?)"
    r"(?:(?:câu hỏi|bài tập)\s+)?tự\s+luận\s*(?:$|[.:(\d–-])"
    r"|(?-i:(?:[A-D]\s*[.:)–-]+\s*)?(?:PHẦN\s+)?(?:(?:CÂU HỎI|BÀI TẬP)\s+)?TỰ\s+LUẬN)\s*(?:$|[.:(\d–-])"
    r")", re.I)
# Tiêu đề phần trắc nghiệm đứng sau phần tự luận
RE_OBJECTIVE = re.compile(r"trắc\s*nghiệm|đúng\s*[/–-]?\s*sai|trả\s*lời\s*ngắn|lựa\s*chọn", re.I)
RE_OBJECTIVE_HEAD = re.compile(r"^\s*(?:(?:[A-D]|I{1,3})\s*[.:)–-]+\s*)?(?:PHẦN\s+)?TRẮC\s+NGHIỆM\b")
RE_ESSAY_Q = re.compile(r"^\s*(?:câu|bài)\s*(\d+)\b", re.I)
RE_ESSAY_SOL = re.compile(
    r"^\s*(?:đáp\s*án|đ/a\b|lời\s*giải|hướng\s*dẫn\s*(?:chấm|giải|trả\s*lời|[:.]|$)|hdg\b|hdc\b|biểu\s*điểm"
    r"|gợi\s*ý\s*(?:chấm|giải|trả\s*lời|đáp\s*án)|giải\s*(?:chi\s*tiết)?\s*[:.])", re.I)
RE_END = re.compile(r"^[\s\-–—_.*=]*H[ẾE]T[\s\-–—_.*=]*$")

RE_FIXED = re.compile(
    r"(cả|tất cả)\s+(?:\w+\s+){0,3}(đều|đúng|sai|trên)|"
    r"(cả|tất cả)\s+(?:các\s+)?(phương án|đáp án|ý)|"
    r"(cả|tất cả)\s+(a|b|c|d|hai|ba|bốn)\b|"
    r"^\s*[abcd]\s*(?:,|và|hoặc)\s*[bcd]\b|"
    r"\b(phương án|đáp án)\s+[abcd]\b|"
    r"không\s+(?:có\s+)?(?:phương án|đáp án|ý)\s+nào|"
    r"\b(all|none|both|neither) of (the above|them)\b",
    re.I,
)


def _label_positions(text: str, letters: str, sep: str) -> list[tuple[str, int, int, bool]]:
    """Tìm các nhãn liên tiếp (vd A. B. C. D.) trong một dòng.
    Trả về [(nhãn, vị trí bắt đầu nhãn, vị trí bắt đầu nội dung, có dấu *)]."""
    out = []
    m = re.match(rf"\s*(\*?)\s*([{letters}])\s*([{sep}])\s*", text)
    if not m:
        return out
    first = m.group(2)
    out.append((first, m.start(2) if not m.group(1) else m.start(1), m.end(), bool(m.group(1))))
    start_idx = letters.index(first) + 1
    pos = m.end()
    for L in letters[start_idx:]:
        mm = re.compile(rf"(?<=\s)(\*?)\s*{L}\s*[{sep}](?=\s|$|{re.escape(ooxml.OBJ)})").search(text, pos)
        if not mm:
            break
        label_start = mm.start(1) if mm.group(1) else text.index(L, mm.start())
        content = mm.end()
        while content < len(text) and text[content] in " \u00a0":
            content += 1
        out.append((L, label_start, content, bool(mm.group(1))))
        pos = content
    return out


class _Parser:
    def __init__(self, doc):
        self.doc = doc
        self.questions: list[Question] = []
        self.groups: dict[int, Group] = {}
        self.warnings: list[str] = []
        self.q: Question | None = None
        self.mode = "none"  # stem | choices | statements | solution
        self.section: int | None = None
        self.group: Group | None = None
        self.group_has_q = False
        self.essay: Essay | None = None
        self.essay_mode = ""        # '' | 'on' (đang đọc) | 'end' (đã gặp HẾT)
        self.essay_sol = False

    # -------------------------------------------------------------
    def run(self) -> Bank:
        body = self.doc.element.body
        for el in body:
            tag = ooxml.local(el.tag)
            if tag == "p":
                self.paragraph(el)
            elif tag == "tbl":
                self.add_block(Block("raw", el=copy.deepcopy(el)))
            elif tag == "sdt":
                content = el.find(qn("w:sdtContent"))
                if content is not None:
                    for sub in content:
                        if ooxml.local(sub.tag) == "p":
                            self.paragraph(sub)
                        elif ooxml.local(sub.tag) == "tbl":
                            self.add_block(Block("raw", el=copy.deepcopy(sub)))
        self.finish_question()
        self.finalize()
        return Bank(self.questions, self.groups, self.warnings, self.doc, self.essay)

    def add_block(self, block: Block):
        if self.essay_mode:
            if self.essay_mode == "on":
                self.essay.blocks.append((block, self.essay_sol))
            return
        if self.q is None:
            if self.group is not None and not self.group_has_q:
                self.group.passage.append(block)
            return
        if self.mode == "solution":
            self.q.solution.append(block)
        elif self.mode == "choices" and self.q.choices:
            self.q.choices[-1].extra.append(block)
        elif self.mode == "statements" and self.q.statements:
            self.q.statements[-1].extra.append(block)
        else:
            self.q.stem.append(block)

    def finish_question(self):
        if self.q is not None:
            self.questions.append(self.q)
        self.q = None
        self.mode = "none"

    # -------------------------------------------------------------
    def paragraph(self, p):
        raw = ooxml.element_text(p)
        text = nfc(raw).strip()
        pieces = ooxml.paragraph_pieces(p)
        has_obj = any(pc.kind == "obj" for pc in pieces)
        ppr = p.find(qn("w:pPr"))
        if not text and not has_obj:
            return

        if RE_ESSAY.match(text) and len(text) < 400 and not (
                self.mode == "choices" and len(self.q.choices) < 4
                and text.startswith("ABCD"[len(self.q.choices)])):
            self.finish_question()
            self.group = None
            self.essay = self.essay or Essay()
            self.essay_mode, self.essay_sol = "on", False
            self.essay.blocks.append((Block("para", pieces, ppr=ppr), False))
            return
        if self.essay_mode:
            if (RE_PART.match(text) and RE_OBJECTIVE.search(text)) or RE_OBJECTIVE_HEAD.match(text):
                self.essay_mode = ""        # phần trắc nghiệm đặt sau phần tự luận
            else:
                self.essay_paragraph(text, pieces, ppr)
                return
        if RE_END.match(text):
            self.finish_question()
            self.group = None
            return

        if RE_GROUP_END.match(text):
            self.finish_question()
            self.group = None
            return
        if RE_GROUP_BEGIN.match(text):
            self.finish_question()
            gid = len(self.groups) + 1
            self.group = Group(gid)
            self.groups[gid] = self.group
            self.group_has_q = False
            return
        if RE_PART.match(text) and len(text) < 400:
            self.finish_question()
            roman = RE_PART.match(text).group(1).upper()
            self.section = {"I": 1, "II": 2, "III": 3, "1": 1, "2": 2, "3": 3}[roman]
            self.group = None
            return

        mq = RE_QUESTION.match(raw)
        if mq:
            self.finish_question()
            self.q = Question(self.section, int(mq.group(1)))
            if self.group is not None:
                self.q.group = self.group.gid
                self.group_has_q = True
            self.mode = "stem"
            rest = ooxml.split_at(pieces, [mq.end()])[1]
            rest_text = nfc(ooxml.pieces_text(rest))
            # Câu hỏi có thể kèm phương án ngay trên cùng dòng? (hiếm) – xử lý như thân câu
            if rest_text.strip() or any(pc.kind == "obj" for pc in rest):
                self.q.stem.append(Block("para", ooxml.strip_pieces(rest), ppr=ppr))
            return

        if self.q is None:
            self.add_block(Block("para", pieces, ppr=ppr))
            return

        ma = RE_ANSWER.match(text)
        if ma and self.mode != "solution":
            self.q.answer_text = ma.group(1).strip()
            return
        if RE_SOLUTION.match(text):
            self.mode = "solution"
            self.q.solution.append(Block("para", pieces, ppr=ppr))
            return
        if self.mode == "solution":
            self.q.solution.append(Block("para", pieces, ppr=ppr))
            return

        # Phương án A-D
        if self.mode in ("stem", "choices") and not self.q.statements:
            expected = "ABCD"[len(self.q.choices)] if len(self.q.choices) < 4 else None
            labels = _label_positions(raw, "ABCD", ".)")
            if labels and expected and labels[0][0] == expected:
                self._add_choices(pieces, labels, self.q.choices)
                self.mode = "choices"
                return
        # Ý a-d
        if self.mode in ("stem", "statements") and not self.q.choices:
            expected = "abcd"[len(self.q.statements)] if len(self.q.statements) < 4 else None
            labels = _label_positions(raw, "abcd", ")") or (
                _label_positions(raw, "abcd", ".") if expected else [])
            if labels and expected and labels[0][0] == expected:
                self._add_choices(pieces, labels, self.q.statements)
                self.mode = "statements"
                return

        self.add_block(Block("para", pieces, ppr=ppr))

    def essay_paragraph(self, text: str, pieces, ppr):
        mq = RE_ESSAY_Q.match(text)
        if self.essay_mode == "end":
            if mq:
                self._warn_once("Tự luận: nội dung sau chữ HẾT không được đưa vào đề.")
            return
        if RE_END.match(text):
            self.essay_mode = "end"
            return
        if RE_ESSAY_SOL.match(text):
            self.essay_sol = True
        elif mq:
            n = int(mq.group(1))
            # Trong hướng dẫn chấm, "Câu 1" lặp lại số câu đã có -> vẫn là lời giải, không in vào đề
            if not (self.essay_sol and self.essay.numbers and n <= max(self.essay.numbers)):
                self.essay_sol = False
                self.essay.numbers.append(n)
        if ppr is not None and ppr.find(qn("w:numPr")) is not None and not self.essay_sol:
            self._warn_once("Tự luận: có dòng đánh số tự động của Word, số này không được giữ. "
                            "Hãy gõ trực tiếp số câu, a), b)…")
        self.essay.blocks.append((Block("para", pieces, ppr=ppr), self.essay_sol))

    def _warn_once(self, msg: str):
        if msg not in self.warnings:
            self.warnings.append(msg)

    def _add_choices(self, pieces, labels, target: list[Choice]):
        offsets = []
        for _, lstart, cstart, _ in labels:
            offsets += [lstart, cstart]
        groups = ooxml.split_at(pieces, offsets)
        # groups: [trước A] [nhãn A] [nội dung A] [nhãn B] [nội dung B] ...
        for i, (L, lstart, cstart, star) in enumerate(labels):
            label_pieces = groups[1 + 2 * i]
            content = groups[2 + 2 * i]
            letter_piece = next((pc for pc in label_pieces
                                 if pc.kind == "text" and L in pc.text), None)
            marked = star or ooxml.is_marked(letter_piece)
            target.append(Choice(L, ooxml.strip_pieces(content), marked=marked))

    # -------------------------------------------------------------
    def finalize(self):
        for i, q in enumerate(self.questions):
            q.uid = f"q{i + 1}"
            where = f"Câu {q.src_number}" + (f" (Phần {q.src_part})" if q.src_part else "")
            if q.choices:
                q.qtype = MCQ
            elif q.statements:
                q.qtype = TF
            elif q.src_part in (1, 2) and not q.answer_text:
                q.qtype = TYPE_OF_PART[q.src_part]
            else:
                q.qtype = SHORT
            if q.src_part and TYPE_OF_PART[q.src_part] != q.qtype:
                self.warnings.append(f"{where}: dạng câu hỏi nhận dạng được không khớp với Phần {q.src_part}.")

            if q.qtype == MCQ:
                if len(q.choices) != 4:
                    self.warnings.append(f"{where}: có {len(q.choices)} phương án (cần đủ A, B, C, D).")
                ans = None
                if q.answer_text:
                    m = re.search(r"[ABCD]", q.answer_text.upper())
                    if m:
                        ans = "ABCD".index(m.group(0))
                if ans is None:
                    marked = [i for i, c in enumerate(q.choices) if c.marked]
                    if len(marked) == 1:
                        ans = marked[0]
                    elif len(marked) > 1:
                        self.warnings.append(f"{where}: có nhiều phương án được đánh dấu đúng.")
                if ans is None:
                    self.warnings.append(f"{where}: chưa có đáp án.")
                q.answer = ans
                q.fixed_choices = any(RE_FIXED.search(nfc(c.text())) for c in q.choices)
            elif q.qtype == TF:
                if len(q.statements) != 4:
                    self.warnings.append(f"{where}: có {len(q.statements)} ý (cần đủ a, b, c, d).")
                ans = None
                if q.answer_text:
                    letters = re.findall(r"[ĐSTF]", nfc(q.answer_text).upper().replace("D", "Đ"))
                    if len(letters) >= len(q.statements):
                        ans = [x in ("Đ", "T") for x in letters[: len(q.statements)]]
                if ans is None:
                    ans = [c.marked for c in q.statements]
                    if not any(ans) and not q.answer_text:
                        self.warnings.append(f"{where}: chưa đánh dấu ý đúng (tất cả sẽ được coi là Sai).")
                q.answer = ans
            else:
                if not q.answer_text:
                    self.warnings.append(f"{where}: câu trả lời ngắn chưa có dòng 'Đáp án: ...'.")
                q.answer = normalize_short(q.answer_text or "")
                if q.answer and len(q.answer) > 4:
                    self.warnings.append(f"{where}: đáp án '{q.answer}' dài hơn 4 ký tự, không tô được trên phiếu.")
        if not self.questions:
            self.warnings.append("Không tìm thấy câu hỏi nào. Mỗi câu cần bắt đầu bằng 'Câu 1.', 'Câu 2.' ...")


def normalize_short(s: str) -> str:
    s = nfc(s).strip().replace(" ", "").replace(".", ",")
    s = s.replace("−", "-").replace("–", "-")
    return s


def parse_docx(path_or_stream) -> Bank:
    doc = Document(path_or_stream)
    return _Parser(doc).run()

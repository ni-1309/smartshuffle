"""Tiện ích thao tác XML của Word (WordprocessingML) ở mức 'mảnh' (piece).

Một đoạn văn (w:p) được chuẩn hóa thành danh sách các mảnh nguyên tử:
mỗi w:r chỉ chứa đúng một phần tử nội dung (w:t / w:tab / w:br / w:drawing ...).
Nhờ vậy có thể cắt đoạn văn tại vị trí ký tự bất kỳ (để tách "A." "B." ...)
mà vẫn giữ nguyên định dạng, công thức (OMML), hình ảnh.
"""
from __future__ import annotations

import copy
import re

from docx.oxml.ns import qn

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

OBJ = "\uFFFC"  # ký tự đại diện cho đối tượng (ảnh, công thức...)

_SKIP_TAGS = {qn("w:pPr"), qn("w:proofErr"), qn("w:bookmarkStart"), qn("w:bookmarkEnd"),
              qn("w:lastRenderedPageBreak"), qn("w:permStart"), qn("w:permEnd")}


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def element_text(el) -> str:
    """Văn bản thô của phần tử (gồm cả chữ trong công thức)."""
    parts = []
    for node in el.iter():
        t = node.tag
        if t == qn("w:t") or t == f"{{{M_NS}}}t":
            parts.append(node.text or "")
        elif t == qn("w:tab"):
            parts.append("\t")
        elif t in (qn("w:br"), qn("w:cr")):
            parts.append("\n")
    return "".join(parts)


class Piece:
    """Một mảnh nội dung nội dòng."""
    __slots__ = ("el", "kind")

    def __init__(self, el, kind: str):
        self.el = el      # phần tử XML (w:r, m:oMath, w:hyperlink ...)
        self.kind = kind  # 'text' | 'tab' | 'br' | 'obj'

    @property
    def text(self) -> str:
        if self.kind == "text":
            t = self.el.find(qn("w:t"))
            return (t.text or "") if t is not None else ""
        if self.kind == "tab":
            return "\t"
        if self.kind == "br":
            return "\n"
        return OBJ

    def set_text(self, s: str):
        t = self.el.find(qn("w:t"))
        t.text = s
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")

    def rpr(self):
        if local(self.el.tag) == "r":
            return self.el.find(qn("w:rPr"))
        return None

    def clone(self) -> "Piece":
        return Piece(copy.deepcopy(self.el), self.kind)


def _split_run(r) -> list[Piece]:
    rpr = r.find(qn("w:rPr"))
    out = []
    for child in list(r):
        if child.tag == qn("w:rPr"):
            continue
        tag = local(child.tag)
        if tag in ("lastRenderedPageBreak",):
            continue
        new_r = copy.deepcopy(r)
        for c in list(new_r):
            new_r.remove(c)
        if rpr is not None:
            new_r.append(copy.deepcopy(rpr))
        new_r.append(copy.deepcopy(child))
        if tag == "t":
            kind = "text"
        elif tag == "tab":
            kind = "tab"
        elif tag in ("br", "cr"):
            kind = "br"
        else:
            kind = "obj"
        out.append(Piece(new_r, kind))
    return out


def paragraph_pieces(p) -> list[Piece]:
    pieces: list[Piece] = []
    for child in p:
        if child.tag in _SKIP_TAGS:
            continue
        tag = local(child.tag)
        if tag == "r":
            pieces.extend(_split_run(child))
        elif tag in ("ins", "smartTag", "customXml", "fldSimple"):
            # nội dung bọc ngoài: lấy các run bên trong
            for sub in child:
                if local(sub.tag) == "r":
                    pieces.extend(_split_run(sub))
                elif sub.tag not in _SKIP_TAGS and local(sub.tag) != "rPr":
                    pieces.append(Piece(copy.deepcopy(sub), "obj"))
        elif tag == "del":
            continue
        else:  # m:oMath, m:oMathPara, w:hyperlink, w:sdt...
            pieces.append(Piece(copy.deepcopy(child), "obj"))
    return pieces


def pieces_text(pieces: list[Piece]) -> str:
    return "".join(p.text for p in pieces)


def split_at(pieces: list[Piece], offsets: list[int]) -> list[list[Piece]]:
    """Cắt danh sách mảnh tại các vị trí ký tự (tăng dần). Trả về len(offsets)+1 nhóm."""
    groups: list[list[Piece]] = [[]]
    pos = 0
    offs = list(offsets)
    for pc in pieces:
        txt = pc.text
        n = len(txt)
        start = pos
        cur = pc
        local_start = 0
        while offs and start + n > offs[0] >= start:
            cut = offs.pop(0) - start
            if pc.kind == "text":
                if cut > local_start:
                    left = cur.clone()
                    left.set_text(txt[local_start:cut])
                    groups[-1].append(left)
                local_start = cut
            groups.append([])
        if pc.kind == "text":
            if local_start < n:
                rest = cur.clone()
                rest.set_text(txt[local_start:])
                groups[-1].append(rest)
        else:
            groups[-1].append(pc.clone())
        pos += n
    while offs:  # offset ở cuối
        offs.pop(0)
        groups.append([])
    return groups


def strip_pieces(pieces: list[Piece]) -> list[Piece]:
    """Bỏ khoảng trắng/tab/xuống dòng ở hai đầu."""
    ps = [p.clone() for p in pieces]
    while ps:
        p = ps[0]
        if p.kind in ("tab", "br"):
            ps.pop(0); continue
        if p.kind == "text":
            s = p.text.lstrip()
            if not s:
                ps.pop(0); continue
            p.set_text(s)
        break
    while ps:
        p = ps[-1]
        if p.kind in ("tab", "br"):
            ps.pop(); continue
        if p.kind == "text":
            s = p.text.rstrip()
            if not s:
                ps.pop(); continue
            p.set_text(s)
        break
    return ps


def piece_at(pieces: list[Piece], offset: int) -> Piece | None:
    pos = 0
    for p in pieces:
        n = len(p.text)
        if pos <= offset < pos + n:
            return p
        pos += n
    return None


def is_marked(piece: Piece | None) -> bool:
    """Phương án/ý đúng được đánh dấu bằng gạch chân, chữ đỏ hoặc tô nền."""
    if piece is None:
        return False
    rpr = piece.rpr()
    if rpr is None:
        return False
    u = rpr.find(qn("w:u"))
    if u is not None and u.get(qn("w:val"), "single") not in ("none", "0", "false"):
        return True
    color = rpr.find(qn("w:color"))
    if color is not None:
        val = (color.get(qn("w:val")) or "").upper()
        if _is_red(val):
            return True
    hl = rpr.find(qn("w:highlight"))
    if hl is not None and hl.get(qn("w:val"), "none") not in ("none",):
        return True
    return False


def _is_red(hexval: str) -> bool:
    if not re.fullmatch(r"[0-9A-F]{6}", hexval):
        return False
    r, g, b = int(hexval[:2], 16), int(hexval[2:4], 16), int(hexval[4:], 16)
    return r >= 0xB0 and g <= 0x60 and b <= 0x60


def rel_ids(el) -> list[tuple[object, str]]:
    """Mọi thuộc tính r:id / r:embed / r:link trong phần tử."""
    out = []
    for node in el.iter():
        for k, v in node.attrib.items():
            if k.startswith(f"{{{R_NS}}}"):
                out.append((node, k))
    return out

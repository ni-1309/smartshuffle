"""Phần tự luận: giữ nguyên ở mọi mã đề, không lộ hướng dẫn chấm."""
import io
import os
import sys

import pytest
from docx import Document
from docx.shared import Cm
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app as appmod  # noqa: E402
from smartshuffle.parser import RE_ESSAY, parse_docx  # noqa: E402

MCQ = [x for i in range(1, 9) for x in (f"Câu {i}. Hỏi {i}", f"A. a{i}\tB. b{i}\tC. c{i}\tD. d{i}", "Đáp án: B")]


def docx(lines, image=False):
    d = Document()
    for ln in lines:
        d.add_paragraph(ln)
        if image and ln.startswith("Câu 2 ("):
            t = d.add_table(rows=1, cols=2)
            t.cell(0, 0).text = "x"
            t.cell(0, 1).text = "BANG-SO-LIEU"
            from PIL import Image
            b = io.BytesIO()
            Image.new("RGB", (40, 30), "red").save(b, "PNG")
            b.seek(0)
            d.add_picture(b, width=Cm(2))
    out = io.BytesIO()
    d.save(out)
    out.seek(0)
    return out


def flat(data):
    d = Document(io.BytesIO(data))
    return ["".join(t.text or "" for t in el.iter() if t.tag.endswith("}t")) for el in d.element.body], d


@pytest.mark.parametrize("s", ["PHẦN IV", "PHẦN IV. Tự luận", "Phần II. Tự luận (3,0 điểm)", "PHẦN II: TỰ LUẬN", "B. TỰ LUẬN",
                               "II. Tự luận", "II. PHẦN TỰ LUẬN (4 điểm)", "PHẦN TỰ LUẬN", "TỰ LUẬN (3 điểm)", "PHẦN B. TỰ LUẬN",
                               "B. PHẦN TỰ LUẬN"])
def test_heading(s):
    assert RE_ESSAY.match(s)


@pytest.mark.parametrize("s", ["B. Tự luận", "Tự luận là hình thức kiểm tra", "PHẦN I. Câu trắc nghiệm", "PHẦN III. Trả lời ngắn",
                               "Phần tự luận của đề gồm mấy câu?", "Câu 1. Tự luận"])
def test_not_heading(s):
    assert not RE_ESSAY.match(s)


def test_same_in_every_version(monkeypatch):
    monkeypatch.setenv("SMARTSHUFFLE_MODE", "desktop")
    essay = ["PHẦN II. TỰ LUẬN (3 điểm)", "Câu 1 (1 điểm). Giải phương trình", "a) x + 1 = 2", "A. dòng giống phương án",
             "Đáp án: MAT-1", "MAT-1b", "Câu 2 (2 điểm). Cho bảng sau", "Bài 3. Câu cuối",
             "HƯỚNG DẪN CHẤM", "Câu 1: MAT-2", "Câu 2: MAT-3", "------ HẾT ------", "Câu 1. MAT-4"]
    c = TestClient(appmod.app)
    p = c.post("/api/parse", files={"file": ("d.docx", docx(["PHẦN I. TRẮC NGHIỆM"] + MCQ + essay, True))},
               data={"subject": "custom"}).json()
    assert (p["n_mcq"], p["n_tf"], p["n_short"], p["essay"]["n"]) == (8, 0, 0, 3)
    assert p["essay"]["has_solution"] and not any("MAT" in x for x in p["essay"]["lines"])
    m = c.post("/api/generate", data={"token": p["token"], "subject": "custom", "n_versions": 4, "seed": "5"}).json()
    tails, mcqs = [], []
    for v in m["versions"]:
        lines, d = flat(c.get(f"/api/exams/{m['id']}/files/De_{v['code']}.docx").content)
        i = lines.index(essay[0])
        tails.append(lines[i:])
        mcqs.append(lines[:i])
        assert not any("MAT" in x for x in lines) and len(d.inline_shapes) == 1
        assert sum("HẾT" in x for x in lines) == 1
    assert all(t == tails[0] for t in tails) and "xBANG-SO-LIEU" in tails[0]
    assert tails[0][1:4] == essay[1:4] and "Bài 3. Câu cuối" in tails[0]
    assert len({tuple(x[5:]) for x in mcqs}) == 4
    sol, _ = flat(c.get(f"/api/exams/{m['id']}/files/De_{m['versions'][0]['code']}_DapAn_LoiGiai.docx").content)
    assert all(any(k in x for x in sol) for k in ("MAT-1b", "MAT-2", "MAT-3")) and not any("MAT-4" in x for x in sol)
    assert len(m["versions"][0]["key"]["mcq"]) == 8


def test_essay_before_objective():
    b = parse_docx(docx(["A. TỰ LUẬN", "Câu 1. Viết bài", "Phần 1. Đọc hiểu", "B. TRẮC NGHIỆM"] + MCQ))
    assert len(b.questions) == 8 and b.essay.numbers == [1] and len(b.essay.blocks) == 3


def test_choice_named_tu_luan():
    b = parse_docx(docx(["Câu 1. Hình thức nào?", "A. TRẮC NGHIỆM", "B. TỰ LUẬN", "C. VẤN ĐÁP", "D. THỰC HÀNH", "Đáp án: B", "------ HẾT ------"]))
    assert b.essay is None and [c.text() for c in b.questions[0].choices] == ["TRẮC NGHIỆM", "TỰ LUẬN", "VẤN ĐÁP", "THỰC HÀNH"]


def test_template_roundtrip():
    c = TestClient(appmod.app)
    r = c.get("/api/template.docx", params={"subject": "toan", "n1": 12, "n2": 2, "n3": 4, "n4": 2, "essay_point": 1.5})
    b = parse_docx(io.BytesIO(r.content))
    assert len(b.questions) == 18 and b.essay.numbers == [1, 2] and b.essay.summary()["has_solution"]
    assert not any("HẾT" in q.stem_text() for q in b.questions)
    assert c.get("/api/template.docx", params={"n4": 99}).status_code == 400

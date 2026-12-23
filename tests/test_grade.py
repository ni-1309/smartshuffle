"""Chọn khối: phiếu tô ghi "Toán 12"."""
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app as appmod  # noqa: E402
from smartshuffle.sheet import subject_with_grade  # noqa: E402

pymupdf = pytest.importorskip("pymupdf")
ROOT = os.path.join(os.path.dirname(__file__), "..")


def pdf_text(data):
    return " ".join(pymupdf.open(stream=data, filetype="pdf")[0].get_text().split())


def test_name():
    assert subject_with_grade("Toán", "12") == "Toán 12"
    assert subject_with_grade("TOÁN 12", "12") == "TOÁN 12"
    assert subject_with_grade("Toán", "") == subject_with_grade("Toán", "99") == "Toán"
    assert subject_with_grade("", "12") == ""


@pytest.mark.parametrize("form", ["tx", "gk", "ck", "tn"])
def test_sheet(form):
    c = TestClient(appmod.app)
    q = {"subject": "Toán", "n1": 12, "n2": 4, "n3": 6, "form": form}
    assert "Toán 12" in pdf_text(c.get("/api/sheet.pdf", params=q | {"grade": "12"}).content)
    assert "Toán 12" not in pdf_text(c.get("/api/sheet.pdf", params=q).content)


def test_exam_sheet(monkeypatch):
    monkeypatch.setenv("SMARTSHUFFLE_MODE", "desktop")
    c = TestClient(appmod.app)
    with open(os.path.join(ROOT, "samples", "de_goc_toan.docx"), "rb") as f:
        t = c.post("/api/parse", files={"file": ("d.docx", f.read())}, data={"subject": "toan"}).json()["token"]
    m = c.post("/api/generate", data={"token": t, "subject": "toan", "n_versions": 1, "grade": "11"}).json()
    s = pdf_text(c.get(f"/api/exams/{m['id']}/files/Phieu_tra_loi.pdf").content)
    assert s.count("TOÁN 11") == 2 and m["info"]["subject_name"] == "TOÁN"

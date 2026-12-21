"""Tầng nghiệp vụ: lưu bộ đề, sinh file, chấm bài, xuất Excel."""
from __future__ import annotations

import io
import json
import os
import re
import secrets
import shutil
import time
import uuid
import zipfile
from dataclasses import asdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from . import omr
from .grading import score
from .parser import Bank, parse_docx
from .sheet import render_pdf
from .shuffler import ShuffleOptions, Version, shuffle
from .structure import MCQ, TF, SHORT, SHEET_MAX, get_subject
from .writer import ExamInfo, ExamWriter, write_answer_key

from .paths import data_dir

DATA_DIR = data_dir()
UPLOADS = os.path.join(DATA_DIR, "uploads")
EXAMS = os.path.join(DATA_DIR, "exams")
for d in (UPLOADS, EXAMS):
    os.makedirs(d, exist_ok=True)

_SAFE = re.compile(r"^[A-Za-z0-9_-]+$")


def _check_id(x: str) -> str:
    if not _SAFE.match(x or ""):
        raise ValueError("Mã không hợp lệ")
    return x


# ------------------------------------------------------------------ upload / parse
def save_upload(data: bytes) -> str:
    token = uuid.uuid4().hex[:12]
    with open(os.path.join(UPLOADS, token + ".docx"), "wb") as f:
        f.write(data)
    return token


def upload_exists(token: str) -> bool:
    try:
        return os.path.exists(os.path.join(UPLOADS, _check_id(token) + ".docx"))
    except ValueError:
        return False


def load_bank(token: str) -> Bank:
    return parse_docx(os.path.join(UPLOADS, _check_id(token) + ".docx"))


def check_structure(bank: Bank, subject_code: str) -> list[str]:
    s = get_subject(subject_code)
    notes = []
    have = {MCQ: len(bank.by_type(MCQ)), TF: len(bank.by_type(TF)), SHORT: len(bank.by_type(SHORT))}
    names = {MCQ: "Phần I", TF: "Phần II", SHORT: "Phần III"}
    if s.code != "custom":
        need = {MCQ: s.n_mcq, TF: s.n_tf, SHORT: s.n_short}
        for t in (MCQ, TF, SHORT):
            if have[t] < need[t]:
                notes.append(f"{names[t]}: có {have[t]} câu, cấu trúc {s.name} cần {need[t]} câu.")
            elif have[t] > need[t]:
                notes.append(f"{names[t]}: có {have[t]} câu (> {need[t]}). Bật 'Rút ngẫu nhiên từ ngân hàng' "
                             f"để lấy đúng {need[t]} câu, hoặc giữ nguyên để xáo toàn bộ.")
    for t in (MCQ, TF, SHORT):
        if have[t] > SHEET_MAX[t]:
            notes.append(f"{names[t]}: {have[t]} câu vượt quá sức chứa phiếu trả lời ({SHEET_MAX[t]}).")
    return notes


# ------------------------------------------------------------------ generate
def generate(token: str, subject_code: str, opts: ShuffleOptions, info: ExamInfo,
             with_solutions: bool = True, title: str = "") -> dict:
    bank = load_bank(token)
    subject = get_subject(subject_code)
    if subject.code == "custom":
        from .structure import SubjectStructure
        subject = SubjectStructure("custom", info.subject_name or "Tùy chỉnh",
                                   (info.subject_name or "").upper(), info.minutes,
                                   len(bank.by_type(MCQ)), len(bank.by_type(TF)), len(bank.by_type(SHORT)),
                                   0.25, 0.25)
    if not info.subject_name:
        info.subject_name = subject.exam_name
    versions = shuffle(bank, subject, opts)

    exam_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
    folder = os.path.join(EXAMS, exam_id)
    os.makedirs(folder)
    shutil.copy(os.path.join(UPLOADS, token + ".docx"), os.path.join(folder, "de_goc.docx"))

    writer = ExamWriter(bank, subject, info)
    files = []
    for v in versions:
        name = f"De_{v.code}.docx"
        writer.write(v, os.path.join(folder, name))
        files.append(name)
        if with_solutions:
            name = f"De_{v.code}_DapAn_LoiGiai.docx"
            writer.write(v, os.path.join(folder, name), with_solutions=True)
            files.append(name)
    write_answer_key(versions, subject, info, os.path.join(folder, "Bang_dap_an.docx"))
    files.append("Bang_dap_an.docx")
    _keys_xlsx(versions, bank, os.path.join(folder, "Bang_dap_an.xlsx"))
    files.append("Bang_dap_an.xlsx")
    render_pdf(os.path.join(folder, "Phieu_tra_loi.pdf"), copies=1,
               subtitle=f"{info.exam_title} – Môn {info.subject_name}", school=info.school)
    files.append("Phieu_tra_loi.pdf")

    meta = {
        "id": exam_id, "title": title or f"{info.subject_name} – {info.exam_title}",
        "created": time.strftime("%Y-%m-%d %H:%M"),
        "subject": subject.to_dict(), "info": asdict(info), "options": asdict(opts),
        "versions": [v.to_dict() for v in versions], "files": files,
        "summary": {k: v for k, v in bank.summary().items() if k != "questions"},
    }
    with open(os.path.join(folder, "exam.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    with zipfile.ZipFile(os.path.join(folder, "TronDe.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for name in files:
            z.write(os.path.join(folder, name), name)
    meta["files"].append("TronDe.zip")
    with open(os.path.join(folder, "exam.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    return meta


def _keys_xlsx(versions: list[Version], bank: Bank, path: str):
    wb = Workbook()
    ws = wb.active
    ws.title = "Dap an"
    head = Font(bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="1F5FAD")
    keys = [v.key() for v in versions]
    n1 = max((len(k[MCQ]) for k in keys), default=0)
    n2 = max((len(k[TF]) for k in keys), default=0)
    n3 = max((len(k[SHORT]) for k in keys), default=0)
    header = ["Mã đề"] + [f"I.{i}" for i in range(1, n1 + 1)] + [f"II.{i}" for i in range(1, n2 + 1)] \
        + [f"III.{i}" for i in range(1, n3 + 1)]
    ws.append(header)
    for v, k in zip(versions, keys):
        ws.append([v.code] + k[MCQ] + [""] * (n1 - len(k[MCQ])) + k[TF] + [""] * (n2 - len(k[TF]))
                  + k[SHORT])
    for c in ws[1]:
        c.font, c.fill = head, fill
    for row in ws.iter_rows():
        for c in row:
            c.alignment = Alignment(horizontal="center")
    ws.freeze_panes = "B2"

    ws2 = wb.create_sheet("Doi chieu cau goc")
    ws2.append(["Mã đề", "Phần", "Câu trong đề", "Câu gốc", "Thứ tự phương án (gốc)"])
    qmap = {q.uid: q for q in bank.questions}
    roman = {MCQ: "I", TF: "II", SHORT: "III"}
    for v in versions:
        for t in (MCQ, TF, SHORT):
            for it in v.parts.get(t, []):
                q = qmap[it.uid]
                lab = "ABCD" if t == MCQ else "abcd"
                ws2.append([v.code, roman[t], it.number, q.src_number,
                            " ".join(lab[i] for i in it.perm) if it.perm else ""])
    for c in ws2[1]:
        c.font, c.fill = head, fill
    wb.save(path)


# ------------------------------------------------------------------ exams
def list_exams() -> list[dict]:
    out = []
    for d in sorted(os.listdir(EXAMS), reverse=True):
        p = os.path.join(EXAMS, d, "exam.json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                m = json.load(f)
            out.append({"id": m["id"], "title": m["title"], "created": m["created"],
                        "subject": m["subject"]["name"], "codes": [v["code"] for v in m["versions"]],
                        "n_results": len(load_results(m["id"]))})
    return out


def load_exam(exam_id: str) -> dict:
    with open(os.path.join(EXAMS, _check_id(exam_id), "exam.json"), encoding="utf-8") as f:
        return json.load(f)


def exam_file(exam_id: str, name: str) -> str:
    meta = load_exam(exam_id)
    if name not in meta["files"]:
        raise FileNotFoundError(name)
    return os.path.join(EXAMS, exam_id, name)


def delete_exam(exam_id: str):
    shutil.rmtree(os.path.join(EXAMS, _check_id(exam_id)))


def load_results(exam_id: str) -> list[dict]:
    p = os.path.join(EXAMS, _check_id(exam_id), "results.json")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _save_results(exam_id: str, results: list[dict]):
    with open(os.path.join(EXAMS, exam_id, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)


def _subject_of(meta):
    from .structure import SubjectStructure
    d = dict(meta["subject"]); d.pop("max_score", None)
    return SubjectStructure(**d)


def grade_image(exam_id: str, data: bytes, filename: str = "", forced_code: str | None = None) -> dict:
    meta = load_exam(exam_id)
    subject = _subject_of(meta)
    try:
        res = omr.read_sheet(omr.load_image(data))
    except omr.OMRError as e:
        return {"ok": False, "file": filename, "error": str(e)}
    code = forced_code or res.made
    version = next((v for v in meta["versions"] if v["code"] == code), None)
    out = {"ok": True, "file": filename, "sbd": res.sbd, "made": res.made, "answers": res.to_dict()}
    if version is None:
        out["warning"] = (f"Mã đề đọc được '{res.made}' không có trong bộ đề "
                          f"({', '.join(v['code'] for v in meta['versions'])}). Hãy chọn mã đề thủ công.")
        out["image"] = omr.annotate(res, None, None)
        out["total"] = None
        return out
    detail = score(res.to_dict(), version["key"], subject)
    out.update(detail)
    out["code_used"] = code
    out["key"] = version["key"]
    out["image"] = omr.annotate(res, version["key"], detail)
    # lưu kết quả (ghi đè nếu trùng SBD)
    results = [r for r in load_results(exam_id) if r.get("sbd") != res.sbd or "?" in res.sbd]
    results.append({k: v for k, v in out.items() if k not in ("image", "key")}
                   | {"time": time.strftime("%Y-%m-%d %H:%M:%S")})
    _save_results(exam_id, results)
    return out


def delete_result(exam_id: str, sbd: str):
    _save_results(exam_id, [r for r in load_results(exam_id) if r.get("sbd") != sbd])


def results_xlsx(exam_id: str) -> bytes:
    meta = load_exam(exam_id)
    results = sorted(load_results(exam_id), key=lambda r: r.get("sbd", ""))
    wb = Workbook()
    ws = wb.active
    ws.title = "Ket qua"
    ws.append([meta["title"]])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    header = ["STT", "Số báo danh", "Mã đề", "Điểm P.I", "Điểm P.II", "Điểm P.III", "TỔNG",
              "Số câu đúng P.I", "Phần I (bài làm)", "Phần II (bài làm)", "Phần III (bài làm)", "Thời gian"]
    ws.append(header)
    for c in ws[3]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F5FAD")
    for i, r in enumerate(results, 1):
        a = r.get("answers", {})
        ws.append([i, r.get("sbd"), r.get("code_used") or r.get("made"), r.get("score_p1"), r.get("score_p2"),
                   r.get("score_p3"), r.get("total"), r.get("n_p1_correct"),
                   " ".join(x or "_" for x in a.get("p1", [])[: meta["subject"]["n_mcq"] or 40]),
                   " | ".join("".join(x or "_" for x in row) for row in a.get("p2", [])[: meta["subject"]["n_tf"]]),
                   " | ".join(x or "_" for x in a.get("p3", [])[: meta["subject"]["n_short"]]),
                   r.get("time")])
    for col, w in zip("ABCDEFGHIJKL", (5, 13, 8, 9, 9, 9, 9, 10, 60, 30, 30, 18)):
        ws.column_dimensions[col].width = w
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ------------------------------------------------------------------ điện thoại
CONFIG = os.path.join(DATA_DIR, "config.json")


def _config() -> dict:
    if os.path.exists(CONFIG):
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_config(cfg: dict):
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f)


def get_pin() -> str:
    cfg = _config()
    if not cfg.get("pin"):
        cfg["pin"] = f"{secrets.randbelow(10**6):06d}"
        _save_config(cfg)
    return cfg["pin"]


def reset_pin() -> str:
    cfg = _config()
    cfg["pin"] = f"{secrets.randbelow(10**6):06d}"
    _save_config(cfg)
    return cfg["pin"]


def mobile_exam(meta: dict) -> dict:
    """Gói đáp án gọn nhẹ cho ứng dụng điện thoại (không chứa nội dung đề)."""
    s = meta["subject"]
    return {
        "format": "smartshuffle-key/1",
        "id": meta["id"], "title": meta["title"], "created": meta["created"],
        "subject": {k: s[k] for k in ("code", "name", "n_mcq", "n_tf", "n_short", "mcq_point", "short_point")},
        "versions": [{"code": v["code"], "key": v["key"]} for v in meta["versions"]],
    }


_RESULT_KEYS = {"sbd", "made", "code_used", "answers", "p1_ok", "p2_counts", "p3_ok", "score_p1", "score_p2",
                "score_p3", "total", "n_p1_correct", "n_p3_correct", "time", "file", "device", "ok"}


def merge_results(exam_id: str, items: list[dict]) -> int:
    results = load_results(exam_id)
    n = 0
    for it in items:
        if not isinstance(it, dict) or "sbd" not in it:
            continue
        it = {k: v for k, v in it.items() if k in _RESULT_KEYS}
        it.setdefault("device", "điện thoại")
        results = [r for r in results if r.get("sbd") != it["sbd"] or "?" in str(it["sbd"])]
        results.append(it)
        n += 1
    _save_results(exam_id, results)
    return n

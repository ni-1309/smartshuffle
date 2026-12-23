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
from .sheet import render_pdf, subject_with_grade
from .shuffler import ShuffleOptions, Version, shuffle
from .structure import MCQ, TF, SHORT, SHEET_MAX, get_subject
from .writer import ExamInfo, ExamWriter, write_answer_key

from .paths import data_dir

DATA_DIR = data_dir()
USERS_DIR = os.path.join(DATA_DIR, "users")
LOCAL_UID = "local"          # người dùng duy nhất của bản cài trên máy tính
MAX_UPLOAD = 30 * 1024 * 1024

_SAFE = re.compile(r"^[A-Za-z0-9_-]+$")


def _check_id(x: str) -> str:
    if not _SAFE.match(x or ""):
        raise ValueError("Mã không hợp lệ")
    return x


# ------------------------------------------------------------------ không gian dữ liệu của từng giáo viên
class Workspace:
    """Thư mục dữ liệu riêng của một giáo viên: users/<uid>/{uploads,exams}."""

    def __init__(self, uid: str):
        self.uid = _check_id(uid)
        self.root = os.path.join(USERS_DIR, self.uid)
        self.uploads = os.path.join(self.root, "uploads")
        self.exams = os.path.join(self.root, "exams")
        for d in (self.uploads, self.exams):
            os.makedirs(d, exist_ok=True)

    # ---- upload
    def save_upload(self, data: bytes) -> str:
        if len(data) > MAX_UPLOAD:
            raise ValueError("File quá lớn (tối đa 30 MB).")
        token = uuid.uuid4().hex[:12]
        with open(os.path.join(self.uploads, token + ".docx"), "wb") as f:
            f.write(data)
        self._clean_uploads()
        return token

    def _clean_uploads(self, max_age=86400):
        now = time.time()
        for n in os.listdir(self.uploads):
            p = os.path.join(self.uploads, n)
            if now - os.path.getmtime(p) > max_age:
                try:
                    os.remove(p)
                except OSError:
                    pass

    def upload_path(self, token: str) -> str:
        return os.path.join(self.uploads, _check_id(token) + ".docx")

    def upload_exists(self, token: str) -> bool:
        try:
            return os.path.exists(self.upload_path(token))
        except ValueError:
            return False

    def load_bank(self, token: str) -> Bank:
        return parse_docx(self.upload_path(token))

    def exam_dir(self, exam_id: str) -> str:
        return os.path.join(self.exams, _check_id(exam_id))



def _migrate_v11():
    """Bản 1.1 lưu đề ở data/exams – chuyển sang users/local/exams."""
    old = os.path.join(DATA_DIR, "exams")
    if os.path.isdir(old) and os.listdir(old):
        dst = Workspace(LOCAL_UID).exams
        for d in os.listdir(old):
            if not os.path.exists(os.path.join(dst, d)):
                shutil.move(os.path.join(old, d), os.path.join(dst, d))


_migrate_v11()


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
def generate(ws: Workspace, token: str, subject_code: str, opts: ShuffleOptions, info: ExamInfo,
             with_solutions: bool = True, title: str = "", grade: str = "") -> dict:
    bank = ws.load_bank(token)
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
    folder = ws.exam_dir(exam_id)
    os.makedirs(folder)
    shutil.copy(ws.upload_path(token), os.path.join(folder, "de_goc.docx"))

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
    k0 = versions[0].key()
    dims = sheet_dims(len(k0[MCQ]), len(k0[TF]), len(k0[SHORT]))
    form = "tn" if "TỐT NGHIỆP" in info.exam_title.upper() else ("gk" if "GIỮA" in info.exam_title.upper() else "ck")
    if form == "tn":   # thi tốt nghiệp: phiếu chung mọi môn theo mẫu của Bộ (40-8-6)
        dims = (40, 8, 6)
    sheet_subject = subject_with_grade(info.subject_name, grade)
    render_pdf(os.path.join(folder, "Phieu_tra_loi.pdf"), copies=1, dims=dims, subject=sheet_subject, form=form,
               subtitle=f"{info.exam_title} – Môn {sheet_subject}", school=info.school)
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
def list_exams(ws: Workspace) -> list[dict]:
    out = []
    for d in sorted(os.listdir(ws.exams), reverse=True):
        p = os.path.join(ws.exams, d, "exam.json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                m = json.load(f)
            out.append({"id": m["id"], "title": m["title"], "created": m["created"],
                        "subject": m["subject"]["name"], "codes": [v["code"] for v in m["versions"]],
                        "n_results": len(load_results(ws, m["id"]))})
    return out


def load_exam(ws: Workspace, exam_id: str) -> dict:
    with open(os.path.join(ws.exam_dir(exam_id), "exam.json"), encoding="utf-8") as f:
        return json.load(f)


def exam_file(ws: Workspace, exam_id: str, name: str) -> str:
    meta = load_exam(ws, exam_id)
    if name not in meta["files"]:
        raise FileNotFoundError(name)
    return os.path.join(ws.exam_dir(exam_id), name)


def delete_exam(ws: Workspace, exam_id: str):
    shutil.rmtree(ws.exam_dir(exam_id))


def load_results(ws: Workspace, exam_id: str) -> list[dict]:
    p = os.path.join(ws.exam_dir(exam_id), "results.json")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _save_results(ws: Workspace, exam_id: str, results: list[dict]):
    with open(os.path.join(ws.exam_dir(exam_id), "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)


def _subject_of(meta):
    from .structure import SubjectStructure
    d = dict(meta["subject"]); d.pop("max_score", None)
    return SubjectStructure(**d)


def grade_image(ws: Workspace, exam_id: str, data: bytes, filename: str = "", forced_code: str | None = None) -> dict:
    meta = load_exam(ws, exam_id)
    subject = _subject_of(meta)
    try:
        res = omr.read_sheet(omr.load_image(data))
    except omr.OMRError as e:
        return {"ok": False, "file": filename, "error": str(e)}
    code = forced_code or res.made
    version = find_version(meta["versions"], code)
    if version:
        code = version["code"]
    out = {"ok": True, "file": filename, "sbd": res.sbd, "made": res.made, "answers": res.to_dict()}
    if version is None:
        out["warning"] = (f"Mã đề đọc được '{res.made}' không có trong bộ đề "
                          f"({', '.join(v['code'] for v in meta['versions'])}). Hãy chọn mã đề thủ công.")
        out["image"] = omr.annotate(res, None, None)
        out["total"] = None
        return out
    detail = score(res.to_dict(), version["key"], subject)
    out.update(detail)
    short = sheet_shortage(res.dims, version["key"])
    if short:
        out["warning"] = short
    out["code_used"] = code
    out["key"] = version["key"]
    out["image"] = omr.annotate(res, version["key"], detail)
    # lưu kết quả (ghi đè nếu trùng SBD)
    results = [r for r in load_results(ws, exam_id) if r.get("sbd") != res.sbd or "?" in res.sbd]
    results.append({k: v for k, v in out.items() if k not in ("image", "key")}
                   | {"time": time.strftime("%Y-%m-%d %H:%M:%S")})
    _save_results(ws, exam_id, results)
    return out


def same_code(a: str, b: str) -> bool:
    """Mã đề trên phiếu có thể 3 hoặc 4 chữ số: '0101' trùng '101'."""
    a, b = str(a or "").strip(), str(b or "").strip()
    if a == b:
        return True
    return a.isdigit() and b.isdigit() and int(a) == int(b)


def find_version(versions: list[dict], code: str):
    return next((v for v in versions if same_code(v["code"], code)), None)


def sheet_dims(n1: int, n2: int, n3: int) -> tuple:
    """Mẫu phiếu vừa đủ cho đề (không vượt giới hạn của phiếu)."""
    from .sheet import MAX_N
    d = tuple(min(n, m) for n, m in zip((n1, n2, n3), MAX_N))
    return d if any(d) else (40, 8, 6)


def sheet_shortage(dims, key: dict) -> str:
    need = (len(key.get(MCQ, [])), len(key.get(TF, [])), len(key.get(SHORT, [])))
    if any(n > d for n, d in zip(need, dims)):
        return (f"Phiếu là mẫu {'-'.join(map(str, dims))} nhưng đề cần {'-'.join(map(str, need))} câu: "
                "các câu không có trên phiếu được tính sai. Hãy dùng đúng mẫu phiếu của đề.")
    return ""


def delete_result(ws: Workspace, exam_id: str, sbd: str):
    _save_results(ws, exam_id, [r for r in load_results(ws, exam_id) if r.get("sbd") != sbd])


def results_xlsx(ws: Workspace, exam_id: str) -> bytes:
    meta = load_exam(ws, exam_id)
    results = sorted(load_results(ws, exam_id), key=lambda r: r.get("sbd", ""))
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


_INFO_ROWS = (("id", "Mã bài thi"), ("title", "Tên bài thi"), ("created", "Ngày tạo"))
_SUBJECT_ROWS = (("code", "Mã môn"), ("name", "Môn học"), ("n_mcq", "Số câu Phần I"), ("n_tf", "Số câu Phần II"),
                 ("n_short", "Số câu Phần III"), ("mcq_point", "Điểm mỗi câu Phần I"),
                 ("short_point", "Điểm mỗi câu Phần III"))


def mobile_xlsx(meta: dict) -> bytes:
    """Tệp Excel đáp án để nạp vào điện thoại khi không kết nối được.

    Trang 1 "Dap an": bảng "Mã đề | I.1 … | II.1 … | III.1 …" (cùng dạng Bang_dap_an.xlsx, giáo viên xem/sửa được).
    Trang 2 "Thong tin": tên bài, môn, cấu trúc, thang điểm – cột C là tên trường để ứng dụng đọc.
    """
    e = mobile_exam(meta)
    s = e["subject"]
    head, fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F5FAD")
    wb = Workbook()
    sh = wb.active
    sh.title = "Dap an"
    sh.append(["Mã đề"] + [f"{r}.{i}" for r, n in (("I", s["n_mcq"]), ("II", s["n_tf"]), ("III", s["n_short"]))
                           for i in range(1, n + 1)])
    for v in e["versions"]:
        k = v["key"]
        row = [str(v["code"])]
        for part, n in (("mcq", s["n_mcq"]), ("tf", s["n_tf"]), ("short", s["n_short"])):
            vals = [str(x) for x in k[part][:n]]
            row += vals + [""] * (n - len(vals))
        sh.append(row)
    for row in sh.iter_rows():
        for c in row:
            c.alignment = Alignment(horizontal="center")
            c.number_format = "@"          # dạng văn bản: giữ mã đề 001, đáp án 0,50
    sh.freeze_panes = "B2"

    info = wb.create_sheet("Thong tin")
    info.append(["Thông tin", "Giá trị", "Tên trường (không sửa)"])
    info.append(["Định dạng", e["format"], "format"])
    for name, label in _INFO_ROWS:
        info.append([label, e[name], name])
    for name, label in _SUBJECT_ROWS:
        info.append([label, s[name], f"subject.{name}"])
    for c in info["B"]:
        if isinstance(c.value, str):
            c.data_type = "s"              # tên bài bắt đầu bằng "=" không bị hiểu là công thức
    for col, w in zip("ABC", (24, 48, 24)):
        info.column_dimensions[col].width = w
    for c in list(sh[1]) + list(info[1]):
        c.font, c.fill = head, fill
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


_RESULT_KEYS = {"sbd", "made", "code_used", "answers", "p1_ok", "p2_counts", "p3_ok", "score_p1", "score_p2",
                "score_p3", "total", "n_p1_correct", "n_p3_correct", "time", "file", "device", "ok"}


def merge_results(ws: Workspace, exam_id: str, items: list[dict]) -> int:
    results = load_results(ws, exam_id)
    n = 0
    for it in items:
        if not isinstance(it, dict) or "sbd" not in it:
            continue
        it = {k: v for k, v in it.items() if k in _RESULT_KEYS}
        it.setdefault("device", "điện thoại")
        results = [r for r in results if r.get("sbd") != it["sbd"] or "?" in str(it["sbd"])]
        results.append(it)
        n += 1
    _save_results(ws, exam_id, results)
    return n


# ------------------------------------------------------------------ in đề (PDF qua LibreOffice)
def find_soffice() -> str | None:
    env = os.environ.get("SS_SOFFICE")
    if env and os.path.exists(env):
        return env
    for name in ("soffice", "libreoffice"):
        p = shutil.which(name)
        if p:
            return p
    for p in (r"C:\Program Files\LibreOffice\program\soffice.exe",
              r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
              "/Applications/LibreOffice.app/Contents/MacOS/soffice"):
        if os.path.exists(p):
            return p
    return None


_pdf_lock = __import__("threading").Lock()


def print_pdf(ws: Workspace, exam_id: str, name: str) -> str:
    """Chuyển một file .docx của bộ đề sang PDF để in (có bộ nhớ đệm)."""
    import subprocess
    import tempfile
    src = exam_file(ws, exam_id, name)
    if not name.endswith(".docx"):
        raise ValueError("Chỉ in được file Word")
    out = os.path.join(ws.exam_dir(exam_id), "pdf", name[:-5] + ".pdf")
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(src):
        return out
    soffice = find_soffice()
    if not soffice:
        raise RuntimeError("Máy chủ chưa cài LibreOffice nên chưa xuất PDF được. Hãy tải file Word để in.")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with _pdf_lock, tempfile.TemporaryDirectory() as profile:
        subprocess.run([soffice, f"-env:UserInstallation=file:///{profile.replace(os.sep, '/')}", "--headless",
                        "--convert-to", "pdf", "--outdir", os.path.dirname(out), src],
                       check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not os.path.exists(out):
        raise RuntimeError("Không chuyển được sang PDF.")
    return out


# ------------------------------------------------------------------ đăng bộ đề lên eCamLe (bài kiểm tra trực tuyến)
_OBJ_TXT = "[hình/công thức]"


def _plain(s: str) -> str:
    from . import ooxml
    s = s.replace(ooxml.OBJ, " " + _OBJ_TXT + " ").replace("\t", " ")
    return re.sub(r"[ \u00a0]+", " ", re.sub(r"\s*\n\s*", "\n", s)).strip()


def ecamle_quiz(ws: Workspace, exam_id: str, code: str) -> dict:
    """Một mã đề → bài kiểm tra dạng của eCamLe: {title, subject, questions[], n_objects}.
    Câu hỏi: single {q, options, answer}, tf {q, options, answers}, short {q, key, points}. Nội dung chỉ là chữ:
    hình ảnh / công thức được thay bằng “[hình/công thức]” (n_objects cho biết số chỗ cần giáo viên xem lại)."""
    meta = load_exam(ws, exam_id)
    v = next((x for x in meta["versions"] if same_code(x["code"], code)), None)
    if v is None:
        raise ValueError("Không có mã đề này trong bộ đề.")
    bank = parse_docx(os.path.join(ws.exam_dir(exam_id), "de_goc.docx"))
    qmap = {q.uid: q for q in bank.questions}
    short_point = float(meta["subject"].get("short_point") or 0.25)
    out, seen_groups, n_obj = [], set(), 0
    for t in (MCQ, TF, SHORT):
        for it in v["parts"].get(t, []):
            q = qmap.get(it["uid"])
            if q is None:
                raise ValueError("Đề gốc đã thay đổi, không khớp với bộ đề. Hãy xáo lại.")
            stem = "\n".join(b.text() for b in q.stem)
            if q.group and q.group not in seen_groups and q.group in bank.groups:
                seen_groups.add(q.group)
                stem = "\n".join(b.text() for b in bank.groups[q.group].passage) + "\n\n" + stem
            explain = _plain("\n".join(b.text() for b in q.solution))
            text = _plain(stem)
            if t == SHORT:
                item = {"type": "short", "q": text, "options": [], "key": str(it["answer"] or ""),
                        "points": 0.5 if short_point >= 0.5 else 0.25, "explain": explain}
            else:
                src = q.choices if t == MCQ else q.statements
                opts = [_plain(src[i].text()) for i in it["perm"]] if it["perm"] else [_plain(c.text()) for c in src]
                item = {"type": "single", "q": text, "options": opts, "answer": int(it["answer"] or 0), "explain": explain} \
                    if t == MCQ else {"type": "tf", "q": text, "options": opts,
                                      "answers": [bool(x) for x in it["answer"]], "explain": explain}
            n_obj += sum(s.count(_OBJ_TXT) for s in [item["q"], *item.get("options", [])])
            out.append(item)
    return {"title": f"{meta['title']} – Mã đề {v['code']}", "subject": meta["subject"]["name"],
            "questions": out, "n_objects": n_obj}

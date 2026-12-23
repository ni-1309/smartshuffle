"""SmartShuffle – Hệ thống xáo đề thông minh & chấm trắc nghiệm.

Hai chế độ chạy (biến môi trường SMARTSHUFFLE_MODE):
  web      (mặc định) – website nhiều giáo viên: đăng ký/đăng nhập, mỗi người một kho đề riêng.
                        uvicorn app:app --host 0.0.0.0 --port 8000 --proxy-headers
  desktop  – bản cài trên máy tính (desktop.py / SmartShuffle.exe): một người dùng, không cần đăng nhập;
             giao diện quản trị chỉ mở được trên chính máy đó, điện thoại ghép nối qua Wi-Fi bằng mã PIN.

Ứng dụng chấm bài trên điện thoại: /m/ (PWA) hoặc APK; đồng bộ qua /api/m/* bằng "mã kết nối".
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import ipaddress
import json
import os
import socket
import time
import urllib.error
import urllib.request

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from smartshuffle import accounts, service
from smartshuffle.paths import resource_dir
from smartshuffle.service import Workspace
from smartshuffle.sheet import render_pdf
from smartshuffle.shuffler import ShuffleOptions
from smartshuffle.structure import SUBJECTS
from smartshuffle.writer import ExamInfo

BASE = resource_dir()
VERSION = "1.3.1"


def _mode() -> str:
    return os.environ.get("SMARTSHUFFLE_MODE", "web").lower()


def _desktop() -> bool:
    return _mode() == "desktop"

REPO = os.environ.get("SS_REPO", "ni-1309/smartshuffle")
DOWNLOADS = {
    "apk": os.environ.get("SS_APK_URL", f"https://github.com/{REPO}/releases/latest/download/SmartShuffle-ChamBai.apk"),
    "exe": os.environ.get("SS_EXE_URL", f"https://github.com/{REPO}/releases/latest/download/SmartShuffle-Setup.exe"),
    "sums": os.environ.get("SS_SUMS_URL", f"https://github.com/{REPO}/releases/latest/download/SHA256SUMS.txt"),
    "portable": os.environ.get("SS_PORTABLE_URL",
                               f"https://github.com/{REPO}/releases/latest/download/SmartShuffle-Portable.zip"),
}
REGISTRATION = os.environ.get("SS_REGISTRATION", "open")      # open | invite | closed
INVITE_CODE = os.environ.get("SS_INVITE_CODE", "")
COOKIE = "ss_session"
# Liên kết với hồ sơ điện tử eCamLe: đăng nhập một lần (chỉ bật khi có khóa bí mật chung, ≥ 32 ký tự)
ECAMLE_URL = os.environ.get("SS_ECAMLE_URL", "").rstrip("/")
ECAMLE_SECRET = os.environ.get("SS_ECAMLE_SECRET", "")
# Địa chỉ máy chủ gọi sang eCamLe (khi cùng máy chủ có thể dùng http://127.0.0.1:<cổng>); mặc định = SS_ECAMLE_URL
ECAMLE_API = os.environ.get("SS_ECAMLE_API_URL", "").rstrip("/") or ECAMLE_URL

app = FastAPI(title="SmartShuffle", version=VERSION,
              description="Xáo đề thông minh – chấm trắc nghiệm bằng điện thoại")
app.state.port = None          # cổng thật (desktop.py gán)
app.state.shutdown = None      # hàm tắt máy chủ (desktop.py gán)

LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}
PUBLIC_API = {"/api/info", "/api/subjects", "/api/sheet.pdf", "/api/template.docx", "/api/qr", "/api/downloads",
              "/api/auth/login", "/api/auth/register", "/api/auth/logout", "/api/me"}


def _is_local(request: Request) -> bool:
    host = request.client.host if request.client else ""
    return host in LOCAL_HOSTS


@app.middleware("http")
async def guard(request: Request, call_next):
    """Bản máy tính: chỉ chính máy đó dùng được giao diện quản trị; điện thoại chỉ vào /m và /api/m."""
    if _desktop() and request.method != "OPTIONS" and not _is_local(request):
        path = request.url.path
        if path.startswith("/api/") and not path.startswith("/api/m/"):
            return JSONResponse({"detail": "Chức năng này chỉ dùng trên máy tính cài SmartShuffle."}, status_code=403)
        if path in ("/", "/index.html"):
            return RedirectResponse("/m/")
    response = await call_next(request)
    if not _desktop() and request.url.path.startswith("/api/") and not request.url.path.startswith("/api/m/"):
        response.headers["Cache-Control"] = "no-store"
    return response


# Ứng dụng điện thoại dạng APK chạy ở origin khác (http://localhost) -> cho phép CORS cho /api/m/*
# (không gửi cookie; xác thực bằng header X-SS-Token)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"],
                   allow_headers=["X-SS-Token", "Content-Type"])


# ------------------------------------------------------------------ xác thực
class Local:
    id = service.LOCAL_UID
    email = ""
    name = "Giáo viên"
    school = ""
    token = ""


def current_user(request: Request):
    if _desktop():
        return Local()
    u = accounts.read_session(request.cookies.get(COOKIE))
    if not u:
        raise HTTPException(401, "Vui lòng đăng nhập.")
    return u


def workspace(user=Depends(current_user)) -> Workspace:
    return Workspace(user.id)


def mobile_workspace(request: Request) -> Workspace:
    tok = request.headers.get("X-SS-Token", "")
    if _desktop():
        if tok != service.get_pin():
            raise HTTPException(401, "Sai mã PIN ghép nối. Hãy nhập lại mã PIN hiển thị trên máy tính.")
        return Workspace(service.LOCAL_UID)
    u = accounts.user_by_token(tok)
    if not u:
        raise HTTPException(401, "Sai mã kết nối. Xem mã ở mục “📱 Điện thoại” trên trang web SmartShuffle.")
    return Workspace(u.id)


def _bool(v) -> bool:
    return str(v).lower() in ("1", "true", "on", "yes")


def _public_base(request: Request) -> str:
    env = os.environ.get("SS_PUBLIC_URL")
    return (env or str(request.base_url)).rstrip("/")


def _user_dict(u) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "school": u.school}


# ------------------------------------------------------------------ trang & thông tin chung
@app.get("/")
def index():
    return FileResponse(os.path.join(BASE, "static", "index.html"))


@app.get("/api/info")
def info():
    return {"version": VERSION, "mode": _mode(), "desktop": app.state.shutdown is not None,
            "registration": REGISTRATION, "needs_invite": REGISTRATION == "invite",
            "school": os.environ.get("SS_SCHOOL_NAME", ""),
            "ecamle": ECAMLE_URL if ECAMLE_SECRET and not _desktop() else ""}


@app.get("/api/downloads")
def downloads(request: Request):
    base = _public_base(request)
    if _desktop() and not os.environ.get("SS_PUBLIC_URL"):
        # Bản cài máy tính: điện thoại mở ứng dụng qua địa chỉ Wi-Fi của máy này
        ips = lan_ips()
        if ips:
            base = f"http://{ips[0]}:{request.url.port or 8765}"
    return {**DOWNLOADS, "webapp": f"{base}/m/", "repo": f"https://github.com/{REPO}/releases/latest"}


@app.get("/api/qr")
def qr(text: str):
    """Ảnh mã QR (PNG) cho một đường dẫn."""
    import qrcode
    if not text or len(text) > 600:
        raise HTTPException(400, "Nội dung QR không hợp lệ")
    img = qrcode.make(text, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/subjects")
def subjects():
    return [s.to_dict() for s in SUBJECTS.values()]


def _dims(n1, n2, n3) -> tuple:
    from smartshuffle.sheet import clamp_dims
    try:
        return clamp_dims(n1, n2, n3)
    except ValueError as e:
        raise HTTPException(400, str(e))


def _ascii(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", s.replace("Đ", "D").replace("đ", "d"))
    return "".join(ch for ch in s if ch.isalnum() and ord(ch) < 128) or "Mon"


@app.get("/api/sheet.pdf")
def sheet_pdf(copies: int = 1, school: str = "", subtitle: str = "", subject: str = "",
              n1: int = 40, n2: int = 8, n3: int = 6, form: str = "ck", sbd: int = 0, made: int = 0,
              download: bool = False, grade: str = ""):
    """Phiếu tô trắc nghiệm: loại kiểm tra (tn|ck|gk|tx), số câu từng phần, số chữ số SBD/mã đề."""
    from smartshuffle.sheet import FORMS, subject_with_grade
    subject = subject_with_grade(subject[:56], grade)
    d = _dims(n1, n2, n3)
    form = form if form in FORMS else "ck"
    ids = (sbd or FORMS[form]["sbd"], made or FORMS[form]["made"])
    buf = io.BytesIO()
    render_pdf(buf, copies=max(1, min(copies, 200)), school=school[:120], subtitle=subtitle[:160],
               dims=d, subject=subject[:60], form=form, ids=ids)
    name = f"Phieu_{_ascii(subject) + '_' if subject else ''}{'-'.join(map(str, d))}.pdf"
    return Response(buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'{"attachment" if download else "inline"}; filename="{name}"'})


@app.get("/api/template.docx")
def template_docx(subject: str = "toan", n1: int = 12, n2: int = 4, n3: int = 6,
                  mcq_point: float | None = None, short_point: float | None = None,
                  n4: int = 0, essay_point: float = 1.0):
    """Khung đề gốc (Word) đúng cấu trúc để giáo viên soạn rồi tải lên xáo đề."""
    from smartshuffle.templates import make_template_docx
    if subject not in SUBJECTS:
        raise HTTPException(400, "Môn học không hợp lệ")
    if not 0 <= n4 <= 10:
        raise HTTPException(400, "Số câu tự luận phải từ 0 đến 10")
    d = _dims(n1, n2, n3)
    buf = io.BytesIO()
    make_template_docx(buf, SUBJECTS[subject], *d, mcq_point=mcq_point, short_point=short_point,
                       n4=n4, essay_point=essay_point)
    name = f"Khung_de_{_ascii(SUBJECTS[subject].name)}_{'-'.join(map(str, d))}{f'-TL{n4}' if n4 else ''}.docx"
    return Response(buf.getvalue(), headers={"Content-Disposition": f'attachment; filename="{name}"'},
                    media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


@app.post("/api/shutdown")
def shutdown(request: Request):
    if app.state.shutdown is None or not _is_local(request):
        raise HTTPException(400, "Máy chủ không chạy ở chế độ ứng dụng máy tính.")
    app.state.shutdown()
    return {"ok": True}


# ------------------------------------------------------------------ tài khoản
def _set_session(resp: Response, request: Request, uid: str):
    resp.set_cookie(COOKIE, accounts.make_session(uid), max_age=accounts.SESSION_DAYS * 86400, httponly=True,
                    samesite="lax", secure=request.url.scheme == "https")


@app.get("/api/me")
def me(request: Request):
    if _desktop():
        return {"user": _user_dict(Local()), "mode": _mode()}
    u = accounts.read_session(request.cookies.get(COOKIE))
    return {"user": _user_dict(u) if u else None, "mode": _mode()}


@app.post("/api/auth/register")
def register(request: Request, response: Response, email: str = Form(...), password: str = Form(...),
             name: str = Form(""), school: str = Form(""), invite: str = Form("")):
    if _desktop() or REGISTRATION == "closed":
        raise HTTPException(403, "Đăng ký tài khoản mới đang tắt. Liên hệ quản trị viên.")
    if REGISTRATION == "invite" and invite.strip() != INVITE_CODE:
        raise HTTPException(403, "Mã mời không đúng.")
    try:
        u = accounts.register(email, password, name, school)
    except accounts.AuthError as e:
        raise HTTPException(400, str(e))
    _set_session(response, request, u.id)
    return {"user": _user_dict(u)}


@app.post("/api/auth/login")
def login(request: Request, response: Response, email: str = Form(...), password: str = Form(...)):
    try:
        u = accounts.login(email, password)
    except accounts.AuthError as e:
        raise HTTPException(400, str(e))
    _set_session(response, request, u.id)
    return {"user": _user_dict(u)}


@app.get("/sso/ecamle")
def sso_ecamle(request: Request, t: str = ""):
    """eCamLe mở  /sso/ecamle?t=<mã ký>  → tạo/đăng nhập tài khoản gắn với giáo viên đó rồi vào trang chủ."""
    if _desktop() or not ECAMLE_SECRET:
        raise HTTPException(404, "Chưa bật liên kết eCamLe.")
    try:
        data = accounts.verify_sso_token(t, ECAMLE_SECRET)
    except accounts.AuthError as e:
        back = f'<p><a href="{ECAMLE_URL}">Quay lại eCamLe</a></p>' if ECAMLE_URL else ""
        return Response(f"<!doctype html><meta charset=utf-8><title>SmartShuffle</title>"
                        f"<body style='font-family:system-ui;padding:40px'><h2>{e}</h2>{back}</body>",
                        media_type="text/html", status_code=401)
    u = accounts.sso_user("ecamle", str(data["uid"]), str(data.get("name", "")),
                          str(data.get("school", "")) or os.environ.get("SS_SCHOOL_NAME", ""))
    resp = RedirectResponse("/", status_code=303)
    _set_session(resp, request, u.id)
    return resp


def _ecamle_uid(user) -> str:
    email = getattr(user, "email", "") or ""
    return email[:-len("@ecamle.sso")] if email.endswith("@ecamle.sso") else ""


@app.post("/api/exams/{exam_id}/ecamle")
def publish_ecamle(exam_id: str, code: str = Form(...), user=Depends(current_user)):
    """Gửi một mã đề sang eCamLe thành bài kiểm tra trực tuyến (bản nháp, giáo viên tự chia sẻ cho học sinh)."""
    uid = _ecamle_uid(user)
    if not (ECAMLE_SECRET and ECAMLE_URL) or _desktop():
        raise HTTPException(404, "Chưa bật liên kết eCamLe.")
    if not uid:
        raise HTTPException(400, "Hãy mở SmartShuffle từ eCamLe (mục Xáo đề – Chấm bài) để đăng bài lên eCamLe.")
    ws = Workspace(user.id)
    _exam_or_404(ws, exam_id)
    try:
        quiz = service.ecamle_quiz(ws, exam_id, code)
    except ValueError as e:
        raise HTTPException(400, str(e))
    body = json.dumps({"uid": uid, **quiz}, ensure_ascii=False).encode()
    ts = str(int(time.time()))
    sig = hmac.new(ECAMLE_SECRET.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(ECAMLE_API + "/api/smartshuffle/quiz", data=body, method="POST", headers={
        "Content-Type": "application/json", "X-EduFlow": "1", "X-SS-Timestamp": ts, "X-SS-Signature": sig})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            res = json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("error", {}).get("message") or ""
        except Exception:
            msg = ""
        raise HTTPException(502, msg or f"eCamLe từ chối (lỗi {e.code}).")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise HTTPException(502, "Không kết nối được eCamLe. Thử lại sau.")
    return {"ok": True, "n_questions": len(quiz["questions"]), "n_objects": quiz["n_objects"],
            "url": ECAMLE_URL + "/hoc-lieu#bai-tap", "id": res.get("id", "")}


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE)
    return {"ok": True}


@app.post("/api/account/profile")
def profile(name: str = Form(""), school: str = Form(""), user=Depends(current_user)):
    if _desktop():
        return {"user": _user_dict(user)}
    return {"user": _user_dict(accounts.update_profile(user.id, name, school))}


@app.post("/api/account/password")
def password(old: str = Form(...), new: str = Form(...), user=Depends(current_user)):
    if _desktop():
        raise HTTPException(400, "Bản máy tính không dùng mật khẩu.")
    try:
        accounts.change_password(user.id, old, new)
    except accounts.AuthError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


# ------------------------------------------------------------------ xáo đề
@app.post("/api/parse")
async def parse(file: UploadFile = File(...), subject: str = Form("toan"), ws: Workspace = Depends(workspace)):
    if not (file.filename or "").lower().endswith(".docx"):
        raise HTTPException(400, "Chỉ hỗ trợ file Word .docx")
    try:
        token = ws.save_upload(await file.read())
        bank = ws.load_bank(token)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Không đọc được file Word: {e}")
    summary = bank.summary()
    summary["structure_notes"] = service.check_structure(bank, subject)
    summary["token"] = token
    return summary


@app.post("/api/generate")
async def generate(
    token: str = Form(...), subject: str = Form(...), title: str = Form(""),
    n_versions: int = Form(4), start_code: int = Form(101), random_codes: str = Form("false"),
    shuffle_questions: str = Form("true"), shuffle_choices: str = Form("true"),
    shuffle_statements: str = Form("false"), balance_answers: str = Form("true"),
    pick_from_bank: str = Form("false"), include_original: str = Form("false"),
    with_solutions: str = Form("true"), seed: str = Form(""),
    department: str = Form("SỞ GIÁO DỤC VÀ ĐÀO TẠO"), school: str = Form("TRƯỜNG THPT"),
    exam_title: str = Form("KỲ THI THỬ TỐT NGHIỆP THPT"), school_year: str = Form(""),
    subject_name: str = Form(""), minutes: int = Form(0), official: str = Form("false"),
    grade: str = Form(""),
    ws: Workspace = Depends(workspace),
):
    if not 1 <= n_versions <= 50:
        raise HTTPException(400, "Số mã đề phải từ 1 đến 50")
    subj = SUBJECTS.get(subject)
    if subj is None:
        raise HTTPException(400, "Môn học không hợp lệ")
    opts = ShuffleOptions(
        n_versions=n_versions, start_code=start_code, random_codes=_bool(random_codes),
        shuffle_questions=_bool(shuffle_questions), shuffle_choices=_bool(shuffle_choices),
        shuffle_statements=_bool(shuffle_statements), balance_answers=_bool(balance_answers),
        pick_from_bank=_bool(pick_from_bank), include_original=_bool(include_original),
        seed=int(seed) if seed.strip().isdigit() else None,
    )
    info_ = ExamInfo(department=department, school=school, exam_title=exam_title, school_year=school_year,
                     subject_name=subject_name or subj.exam_name, minutes=minutes or subj.minutes,
                     official=_bool(official))
    if not ws.upload_exists(token):
        raise HTTPException(400, "File đã hết hạn, hãy tải lên lại")
    try:
        return service.generate(ws, token, subject, opts, info_, _bool(with_solutions), title, grade)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi khi xuất đề: {e}")


@app.get("/api/exams")
def exams(ws: Workspace = Depends(workspace)):
    return service.list_exams(ws)


def _exam_or_404(ws, exam_id):
    try:
        return service.load_exam(ws, exam_id)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Không tìm thấy bộ đề")


@app.get("/api/exams/{exam_id}")
def exam(exam_id: str, ws: Workspace = Depends(workspace)):
    return _exam_or_404(ws, exam_id)


@app.delete("/api/exams/{exam_id}")
def delete_exam(exam_id: str, ws: Workspace = Depends(workspace)):
    _exam_or_404(ws, exam_id)
    service.delete_exam(ws, exam_id)
    return {"ok": True}


@app.get("/api/exams/{exam_id}/files/{name}")
def exam_file(exam_id: str, name: str, ws: Workspace = Depends(workspace)):
    try:
        path = service.exam_file(ws, exam_id, name)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Không tìm thấy file")
    return FileResponse(path, filename=name)


@app.get("/api/exams/{exam_id}/print/{name}")
def exam_print(exam_id: str, name: str, ws: Workspace = Depends(workspace)):
    """Bản PDF để in trực tiếp từ trình duyệt."""
    if name == "Phieu_tra_loi.pdf":
        return FileResponse(service.exam_file(ws, exam_id, name), media_type="application/pdf")
    try:
        path = service.print_pdf(ws, exam_id, name)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Không tìm thấy file")
    except RuntimeError as e:
        raise HTTPException(501, str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"Không xuất được PDF: {e}")
    return FileResponse(path, media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{os.path.basename(path)}"'})


@app.get("/api/exams/{exam_id}/mobile.xlsx")
def exam_mobile_file(exam_id: str, ws: Workspace = Depends(workspace)):
    """Đáp án dạng Excel để nạp vào điện thoại (Cấu hình bài thi → Nhập tệp đáp án)."""
    return Response(service.mobile_xlsx(_exam_or_404(ws, exam_id)),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="DapAn_{exam_id}.xlsx"'})


# ------------------------------------------------------------------ chấm trên web
@app.post("/api/exams/{exam_id}/grade")
async def grade(exam_id: str, files: list[UploadFile] = File(...), code: str = Form(""),
                ws: Workspace = Depends(workspace)):
    _exam_or_404(ws, exam_id)
    out = []
    for f in files[:100]:
        data = await f.read()
        out.append(service.grade_image(ws, exam_id, data, f.filename or "", code.strip() or None))
    return JSONResponse(out)


@app.get("/api/exams/{exam_id}/results")
def results(exam_id: str, ws: Workspace = Depends(workspace)):
    _exam_or_404(ws, exam_id)
    return service.load_results(ws, exam_id)


@app.delete("/api/exams/{exam_id}/results/{sbd}")
def delete_result(exam_id: str, sbd: str, ws: Workspace = Depends(workspace)):
    _exam_or_404(ws, exam_id)
    service.delete_result(ws, exam_id, sbd)
    return {"ok": True}


@app.get("/api/exams/{exam_id}/results.xlsx")
def results_xlsx(exam_id: str, ws: Workspace = Depends(workspace)):
    _exam_or_404(ws, exam_id)
    return Response(service.results_xlsx(ws, exam_id),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="KetQua_{exam_id}.xlsx"'})


# ------------------------------------------------------------------ ghép nối điện thoại
def lan_ips() -> list[str]:
    ips: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))   # không gửi gói tin, chỉ để chọn card mạng
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    good = [ip for ip in ips if ipaddress.ip_address(ip).is_private and not ip.startswith("127.")]
    return good or ips or ["127.0.0.1"]


@app.get("/api/pair")
def pair(request: Request, user=Depends(current_user)):
    if _desktop():
        port = app.state.port or request.url.port or 80
        servers = [f"http://{ip}:{port}" for ip in lan_ips()]
        code = service.get_pin()
    else:
        servers = [_public_base(request)]
        code = user.token
    url = f"{servers[0]}/m/#pair={code}"
    return {"url": url, "servers": servers, "pin": code, "mode": _mode(),
            "qr": base64.b64encode(qr(url).body).decode()}


@app.post("/api/pair/reset")
def pair_reset(user=Depends(current_user)):
    return {"pin": service.reset_pin() if _desktop() else accounts.reset_token(user.id)}


@app.get("/api/m/ping")
def m_ping():
    return {"ok": True, "app": "SmartShuffle", "version": VERSION, "mode": _mode()}


@app.get("/api/m/exams")
def m_exams(ws: Workspace = Depends(mobile_workspace)):
    return [service.mobile_exam(service.load_exam(ws, e["id"])) for e in service.list_exams(ws)]


@app.post("/api/m/results/{exam_id}")
async def m_results(exam_id: str, request: Request, ws: Workspace = Depends(mobile_workspace)):
    items = await request.json()
    if not isinstance(items, list):
        raise HTTPException(400, "Dữ liệu không hợp lệ")
    try:
        service.load_exam(ws, exam_id)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Tài khoản không có bộ đề này")
    return {"ok": True, "saved": service.merge_results(ws, exam_id, items[:500])}


# ------------------------------------------------------------------ tệp tĩnh
app.mount("/m", StaticFiles(directory=os.path.join(BASE, "mobile"), html=True), name="mobile")
app.mount("/static", StaticFiles(directory=os.path.join(BASE, "static")), name="static")

"""SmartShuffle – Hệ thống xáo đề thông minh & chấm trắc nghiệm.

Chạy từ mã nguồn:  python desktop.py      (mở trình duyệt tự động)
            hoặc:  uvicorn app:app --host 0.0.0.0 --port 8765

Bảo mật: giao diện quản trị và mọi API /api/* chỉ dùng được trên chính máy tính (127.0.0.1).
Điện thoại chỉ truy cập được ứng dụng chấm bài (/m/) và API /api/m/* sau khi ghép nối bằng mã PIN.
"""
from __future__ import annotations

import base64
import io
import ipaddress
import json
import os
import secrets
import socket

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from smartshuffle import service
from smartshuffle.paths import resource_dir
from smartshuffle.sheet import render_pdf
from smartshuffle.shuffler import ShuffleOptions
from smartshuffle.structure import SUBJECTS
from smartshuffle.writer import ExamInfo

BASE = resource_dir()
VERSION = "1.1.0"
app = FastAPI(title="SmartShuffle", version=VERSION,
              description="Xáo đề thông minh – chấm trắc nghiệm bằng điện thoại")
app.state.port = None          # cổng thật (desktop.py gán)
app.state.shutdown = None      # hàm tắt máy chủ (desktop.py gán)


LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}


def _is_local(request: Request) -> bool:
    host = request.client.host if request.client else ""
    return host in LOCAL_HOSTS


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    if request.method == "OPTIONS":
        return await call_next(request)
    if path.startswith("/api/m/"):
        if path != "/api/m/ping" and request.headers.get("X-SS-Token") != service.get_pin():
            return JSONResponse({"detail": "Sai mã PIN ghép nối. Hãy nhập lại mã PIN hiển thị trên máy tính."},
                                status_code=401)
    elif path.startswith("/api/") and not _is_local(request):
        return JSONResponse({"detail": "Chức năng này chỉ dùng trên máy tính cài SmartShuffle."}, status_code=403)
    elif path in ("/", "/index.html") and not _is_local(request):
        return RedirectResponse("/m/")
    return await call_next(request)


# (đăng ký sau guard để là lớp ngoài cùng)
# Ứng dụng điện thoại dạng APK chạy ở origin khác (http://localhost) -> cho phép CORS cho /api/m/*
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"],
                   allow_headers=["X-SS-Token", "Content-Type"])


def _bool(v) -> bool:
    return str(v).lower() in ("1", "true", "on", "yes")


@app.get("/")
def index():
    return FileResponse(os.path.join(BASE, "static", "index.html"))


@app.get("/api/subjects")
def subjects():
    return [s.to_dict() for s in SUBJECTS.values()]


@app.get("/api/info")
def info():
    return {"version": VERSION, "data_dir": service.DATA_DIR, "desktop": app.state.shutdown is not None}


@app.post("/api/shutdown")
def shutdown():
    if app.state.shutdown is None:
        raise HTTPException(400, "Máy chủ không chạy ở chế độ ứng dụng máy tính.")
    app.state.shutdown()
    return {"ok": True}


# ------------------------------------------------------------------ xáo đề
@app.post("/api/parse")
async def parse(file: UploadFile = File(...), subject: str = Form("toan")):
    if not (file.filename or "").lower().endswith(".docx"):
        raise HTTPException(400, "Chỉ hỗ trợ file Word .docx")
    token = service.save_upload(await file.read())
    try:
        bank = service.load_bank(token)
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
    if not service.upload_exists(token):
        raise HTTPException(400, "File đã hết hạn, hãy tải lên lại")
    try:
        return service.generate(token, subject, opts, info_, _bool(with_solutions), title)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi khi xuất đề: {e}")


@app.get("/api/exams")
def exams():
    return service.list_exams()


@app.get("/api/exams/{exam_id}")
def exam(exam_id: str):
    try:
        return service.load_exam(exam_id)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Không tìm thấy bộ đề")


@app.delete("/api/exams/{exam_id}")
def delete_exam(exam_id: str):
    service.delete_exam(exam_id)
    return {"ok": True}


@app.get("/api/exams/{exam_id}/files/{name}")
def exam_file(exam_id: str, name: str):
    try:
        path = service.exam_file(exam_id, name)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Không tìm thấy file")
    return FileResponse(path, filename=name)


@app.get("/api/exams/{exam_id}/mobile.json")
def exam_mobile_file(exam_id: str):
    data = service.mobile_exam(service.load_exam(exam_id))
    return Response(json.dumps(data, ensure_ascii=False), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="DapAn_{exam_id}.json"'})


@app.get("/api/sheet.pdf")
def sheet_pdf(copies: int = 1, school: str = "", subtitle: str = ""):
    buf = io.BytesIO()
    render_pdf(buf, copies=max(1, min(copies, 200)), school=school, subtitle=subtitle)
    return Response(buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="Phieu_tra_loi.pdf"'})


# ------------------------------------------------------------------ chấm trên máy tính
@app.post("/api/exams/{exam_id}/grade")
async def grade(exam_id: str, files: list[UploadFile] = File(...), code: str = Form("")):
    out = []
    for f in files:
        data = await f.read()
        out.append(service.grade_image(exam_id, data, f.filename or "", code.strip() or None))
    return JSONResponse(out)


@app.get("/api/exams/{exam_id}/results")
def results(exam_id: str):
    return service.load_results(exam_id)


@app.delete("/api/exams/{exam_id}/results/{sbd}")
def delete_result(exam_id: str, sbd: str):
    service.delete_result(exam_id, sbd)
    return {"ok": True}


@app.get("/api/exams/{exam_id}/results.xlsx")
def results_xlsx(exam_id: str):
    return Response(service.results_xlsx(exam_id),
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
def pair(request: Request):
    import qrcode
    port = app.state.port or request.url.port or 80
    ips = lan_ips()
    pin = service.get_pin()
    servers = [f"http://{ip}:{port}" for ip in ips]
    url = f"{servers[0]}/m/#pair={pin}"
    img = qrcode.make(url, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return {"url": url, "servers": servers, "pin": pin,
            "qr": base64.b64encode(buf.getvalue()).decode()}


@app.post("/api/pair/reset")
def pair_reset():
    return {"pin": service.reset_pin()}


@app.get("/api/m/ping")
def m_ping():
    return {"ok": True, "app": "SmartShuffle", "version": VERSION}


@app.get("/api/m/exams")
def m_exams():
    out = []
    for e in service.list_exams():
        out.append(service.mobile_exam(service.load_exam(e["id"])))
    return out


@app.post("/api/m/results/{exam_id}")
async def m_results(exam_id: str, request: Request):
    items = await request.json()
    if not isinstance(items, list):
        raise HTTPException(400, "Dữ liệu không hợp lệ")
    try:
        service.load_exam(exam_id)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Máy tính không có bộ đề này")
    n = service.merge_results(exam_id, items)
    return {"ok": True, "saved": n}


# ------------------------------------------------------------------ tệp tĩnh
app.mount("/m", StaticFiles(directory=os.path.join(BASE, "mobile"), html=True), name="mobile")
app.mount("/static", StaticFiles(directory=os.path.join(BASE, "static")), name="static")

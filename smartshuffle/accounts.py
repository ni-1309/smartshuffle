"""Tài khoản giáo viên (chế độ web nhiều người dùng).

- Lưu trong SQLite: data/smartshuffle.db
- Mật khẩu băm bằng scrypt; phiên đăng nhập là cookie ký HMAC.
- Mỗi giáo viên có một "mã kết nối" để ứng dụng chấm bài trên điện thoại đồng bộ đáp án/kết quả.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass

from .paths import data_dir

SESSION_DAYS = 30
_lock = threading.Lock()
_RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# mã kết nối: chữ in hoa + số, bỏ ký tự dễ nhầm (0/O, 1/I)
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


@dataclass
class User:
    id: str
    email: str
    name: str
    school: str
    token: str


def _db_path() -> str:
    os.makedirs(data_dir(), exist_ok=True)
    return os.path.join(data_dir(), "smartshuffle.db")


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(_db_path(), timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT, school TEXT,
        pw_hash TEXT NOT NULL, token TEXT UNIQUE NOT NULL, created REAL)""")
    return c


def _secret() -> bytes:
    p = os.path.join(data_dir(), "secret.key")
    env = os.environ.get("SS_SECRET_KEY")
    if env:
        return env.encode()
    with _lock:
        if not os.path.exists(p):
            os.makedirs(data_dir(), exist_ok=True)
            with open(p, "wb") as f:
                f.write(secrets.token_bytes(32))
        with open(p, "rb") as f:
            return f.read()


def _hash_pw(pw: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return salt.hex() + "$" + h.hex()


def _check_pw(pw: str, stored: str) -> bool:
    salt_hex, _ = stored.split("$", 1)
    if salt_hex == "sso":          # tài khoản đăng nhập qua eCamLe: không có mật khẩu
        return False
    return hmac.compare_digest(_hash_pw(pw, bytes.fromhex(salt_hex)), stored)


def new_token() -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(8))


def _user(row) -> User | None:
    return User(row["id"], row["email"], row["name"] or "", row["school"] or "", row["token"]) if row else None


# ------------------------------------------------------------------ đăng ký / đăng nhập
class AuthError(Exception):
    pass


def register(email: str, password: str, name: str = "", school: str = "") -> User:
    email = (email or "").strip().lower()
    if not _RE_EMAIL.match(email):
        raise AuthError("Email không hợp lệ.")
    if len(password or "") < 8:
        raise AuthError("Mật khẩu cần ít nhất 8 ký tự.")
    uid = "u" + secrets.token_hex(6)
    with _lock, _conn() as c:
        if c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            raise AuthError("Email này đã được đăng ký.")
        c.execute("INSERT INTO users VALUES (?,?,?,?,?,?,?)",
                  (uid, email, name.strip()[:100], school.strip()[:150], _hash_pw(password), new_token(), time.time()))
    return get_user(uid)


_fails: dict[str, list[float]] = {}


def login(email: str, password: str) -> User:
    email = (email or "").strip().lower()
    now = time.time()
    recent = [t for t in _fails.get(email, []) if now - t < 900]
    if len(recent) >= 8:
        raise AuthError("Sai mật khẩu quá nhiều lần. Hãy thử lại sau 15 phút.")
    with _conn() as c:
        row = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not row or not _check_pw(password or "", row["pw_hash"]):
        _fails[email] = recent + [now]
        raise AuthError("Email hoặc mật khẩu không đúng.")
    _fails.pop(email, None)
    return _user(row)


def change_password(uid: str, old: str, new: str):
    with _conn() as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not row or not _check_pw(old or "", row["pw_hash"]):
            raise AuthError("Mật khẩu hiện tại không đúng.")
        if len(new or "") < 8:
            raise AuthError("Mật khẩu mới cần ít nhất 8 ký tự.")
        c.execute("UPDATE users SET pw_hash=? WHERE id=?", (_hash_pw(new), uid))


def update_profile(uid: str, name: str, school: str) -> User:
    with _conn() as c:
        c.execute("UPDATE users SET name=?, school=? WHERE id=?", (name.strip()[:100], school.strip()[:150], uid))
    return get_user(uid)


def get_user(uid: str) -> User | None:
    with _conn() as c:
        return _user(c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())


def user_by_token(token: str) -> User | None:
    token = (token or "").strip().upper()
    if len(token) != 8:
        return None
    with _conn() as c:
        return _user(c.execute("SELECT * FROM users WHERE token=?", (token,)).fetchone())


def reset_token(uid: str) -> str:
    tok = new_token()
    with _conn() as c:
        c.execute("UPDATE users SET token=? WHERE id=?", (tok, uid))
    return tok


def count_users() -> int:
    with _conn() as c:
        return c.execute("SELECT COUNT(*) FROM users").fetchone()[0]


# ------------------------------------------------------------------ phiên (cookie)
def make_session(uid: str) -> str:
    exp = int(time.time()) + SESSION_DAYS * 86400
    msg = f"{uid}.{exp}"
    sig = hmac.new(_secret(), msg.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{msg}.{sig}"


def read_session(cookie: str | None) -> User | None:
    try:
        uid, exp, sig = (cookie or "").split(".")
    except ValueError:
        return None
    good = hmac.new(_secret(), f"{uid}.{exp}".encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(sig, good) or int(exp) < time.time():
        return None
    return get_user(uid)


# ------------------------------------------------------------------ đăng nhập một lần từ hệ thống của trường (eCamLe)
_RE_EXT_UID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_used_jti: dict[str, float] = {}


def verify_sso_token(token: str, secret: str, issuer: str = "ecamle", max_age: int = 300) -> dict:
    """Mã đăng nhập dạng  base64url(JSON).hex(HMAC-SHA256(secret, phần JSON đã mã hóa)).
    JSON gồm: iss, uid, name, school (tùy chọn), iat, exp, jti. Mỗi mã chỉ dùng được một lần, sống tối đa max_age giây."""
    if not secret or len(secret) < 32:
        raise AuthError("Chưa cấu hình khóa liên kết.")
    try:
        body, sig = (token or "").split(".")
        good = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig.lower(), good):
            raise ValueError
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (ValueError, TypeError, binascii.Error, json.JSONDecodeError):
        raise AuthError("Liên kết đăng nhập không hợp lệ.")
    now = time.time()
    if data.get("iss") != issuer or not _RE_EXT_UID.match(str(data.get("uid", ""))):
        raise AuthError("Liên kết đăng nhập không hợp lệ.")
    exp, iat = float(data.get("exp", 0)), float(data.get("iat", 0))
    if exp < now or iat > now + 60 or exp - iat > max_age:
        raise AuthError("Liên kết đăng nhập đã hết hạn. Hãy mở lại từ eCamLe.")
    jti = str(data.get("jti", ""))
    with _lock:
        for k in [k for k, t in _used_jti.items() if t < now]:
            del _used_jti[k]
        if not jti or jti in _used_jti:
            raise AuthError("Liên kết đăng nhập đã được dùng. Hãy mở lại từ eCamLe.")
        _used_jti[jti] = exp
    return data


def sso_user(issuer: str, ext_uid: str, name: str = "", school: str = "") -> User:
    """Tài khoản gắn với người dùng của hệ thống ngoài (không đăng nhập được bằng mật khẩu)."""
    email = f"{ext_uid}@{issuer}.sso"          # giữ nguyên hoa/thường: mã người dùng eCamLe phân biệt
    with _lock, _conn() as c:
        row = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if row:
            c.execute("UPDATE users SET name=?, school=? WHERE id=?",
                      ((name or row["name"] or "").strip()[:100], (school or row["school"] or "").strip()[:150], row["id"]))
            uid = row["id"]
        else:
            uid = "u" + secrets.token_hex(6)
            c.execute("INSERT INTO users VALUES (?,?,?,?,?,?,?)", (uid, email, name.strip()[:100], school.strip()[:150],
                      "sso$" + secrets.token_hex(16), new_token(), time.time()))
    return get_user(uid)

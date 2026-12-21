"""Đường dẫn tài nguyên & dữ liệu – dùng chung cho bản chạy mã nguồn và bản đóng gói (.exe)."""
from __future__ import annotations

import os
import sys

FROZEN = getattr(sys, "frozen", False)


def resource_dir() -> str:
    """Thư mục chứa static/, mobile/ (bên trong gói PyInstaller hoặc thư mục dự án)."""
    if FROZEN:
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def data_dir() -> str:
    env = os.environ.get("SMARTSHUFFLE_DATA")
    if env:
        return env
    if FROZEN:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "SmartShuffle", "data")
    return os.path.join(resource_dir(), "data")

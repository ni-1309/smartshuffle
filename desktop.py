"""SmartShuffle – ứng dụng máy tính (điểm vào của file .exe).

Khởi động máy chủ cục bộ rồi mở giao diện trong trình duyệt mặc định.
Nếu SmartShuffle đã chạy sẵn, chỉ mở lại giao diện.
"""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

DEFAULT_PORT = 8765
os.environ.setdefault("SMARTSHUFFLE_MODE", "desktop")


def _log_to_file():
    """Bản .exe không có cửa sổ console: ghi log ra file trong thư mục dữ liệu."""
    from smartshuffle.paths import data_dir
    os.makedirs(data_dir(), exist_ok=True)
    if sys.stdout is None or sys.stderr is None:
        f = open(os.path.join(data_dir(), "smartshuffle.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or f
        sys.stderr = sys.stderr or f


def _running_instance(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/m/ping", timeout=1.5) as r:
            return json.load(r).get("app") == "SmartShuffle"
    except Exception:
        return False


def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if sys.platform != "win32":   # tránh báo bận do TIME_WAIT sau khi vừa thoát
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("0.0.0.0", port))
            return True
        except OSError:
            return False


def main():
    _log_to_file()
    port = int(os.environ.get("SMARTSHUFFLE_PORT", DEFAULT_PORT))
    if _running_instance(port):
        webbrowser.open(f"http://127.0.0.1:{port}/")
        return
    while not _port_free(port):
        port += 1

    import uvicorn
    import app as appmod

    config = uvicorn.Config(appmod.app, host="0.0.0.0", port=port, log_config=None,
                            access_log=False, log_level="warning")
    server = uvicorn.Server(config)
    appmod.app.state.port = port
    appmod.app.state.shutdown = lambda: setattr(server, "should_exit", True)

    def open_browser():
        for _ in range(50):
            if server.started:
                break
            time.sleep(0.1)
        if "--no-browser" not in sys.argv:
            webbrowser.open(f"http://127.0.0.1:{port}/")

    threading.Thread(target=open_browser, daemon=True).start()
    print(f"SmartShuffle chạy tại http://127.0.0.1:{port}/", flush=True)
    server.run()


if __name__ == "__main__":
    main()

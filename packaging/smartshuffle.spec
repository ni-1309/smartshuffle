# -*- mode: python ; coding: utf-8 -*-
# Đóng gói ứng dụng máy tính SmartShuffle bằng PyInstaller.
#   pyinstaller --noconfirm packaging/smartshuffle.spec
# Kết quả: dist/SmartShuffle/SmartShuffle(.exe)
import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
ICON = os.path.join(ROOT, "packaging", "smartshuffle.ico")

datas = [
    (os.path.join(ROOT, "static"), "static"),
    (os.path.join(ROOT, "mobile"), "mobile"),
    (os.path.join(ROOT, "smartshuffle", "fonts"), os.path.join("smartshuffle", "fonts")),
]
datas += collect_data_files("docx")          # mẫu default.docx của python-docx
datas += collect_data_files("reportlab")

hiddenimports = ["app"] + collect_submodules("uvicorn") + collect_submodules("smartshuffle")

a = Analysis(
    [os.path.join(ROOT, "desktop.py")],
    pathex=[ROOT],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "pymupdf", "fitz", "pytest", "IPython", "scipy", "pandas"],
    noarchive=False,
    # python-docx đọc mẫu header/footer theo đường dẫn "docx/parts/../templates" -> cần thư mục thật
    module_collection_mode={"docx": "pyz+py"},
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="SmartShuffle",
    console=False,
    icon=ICON if sys.platform == "win32" else None,
    version=os.path.join(ROOT, "packaging", "version_info.txt") if sys.platform == "win32" else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="SmartShuffle")

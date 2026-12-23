# -*- mode: python ; coding: utf-8 -*-
"""Especificación PyInstaller reproducible para compilar LocalPDF en un único ejecutable."""

import os
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

block_cipher = None
project_root = Path(SPECPATH).resolve()

icon_file = str(project_root / "assets" / "icons" / "localpdf.ico")
exe_icon = icon_file if sys.platform == "win32" and os.path.exists(icon_file) else None

hiddenimports = [
    "PySide6.QtSvg",
    "PySide6.QtXml",
    "fitz",
    "pymupdf",
    "PIL.Image",
    "PIL.ImageDraw",
    "PIL.ImageOps",
    *collect_submodules("app"),
]

excludes = [
    "tkinter",
    "matplotlib",
    "scipy",
    "pandas",
    "numpy",
    "onnxruntime",
    "networkx",
    "pymupdf_layout",
    "pymupdf4llm",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtQuick",
    "PySide6.QtQml",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtSql",
    "PySide6.QtNetworkAuth",
    "PySide6.QtBluetooth",
    "PySide6.QtPositioning",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "pytest",
]

a = Analysis(
    [str(project_root / "app" / "main.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=[
        (str(project_root / "assets"), "assets"),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="LocalPDF",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=exe_icon,
)

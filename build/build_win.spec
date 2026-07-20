# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Windows x64 — run on a Windows machine

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files

block_cipher = None
root = Path(SPEC).resolve().parent.parent

datas = []
binaries = []
hiddenimports = [
    "customtkinter",
    "faster_whisper",
    "paddleocr",
    "openpyxl",
    "cv2",
    "imageio_ffmpeg",
    "av",
    "opencc",
]

ffmpeg_dir = root / "vendor" / "ffmpeg"
if ffmpeg_dir.is_dir():
    for name in ("ffmpeg.exe", "ffprobe.exe", "ffmpeg"):
        p = ffmpeg_dir / name
        if p.is_file():
            binaries.append((str(p), "ffmpeg"))

for pkg in ("imageio_ffmpeg", "customtkinter", "paddleocr", "faster_whisper"):
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
        datas += pkg_datas
        binaries += pkg_binaries
        hiddenimports += pkg_hidden
    except Exception:
        pass

try:
    datas += collect_data_files("opencc")
except Exception:
    pass

a = Analysis(
    [str(root / "run_app.py")],
    pathex=[str(root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports + [
        "extract_copy",
        "extract_copy.gui",
        "extract_copy.pipeline",
        "extract_copy.asr",
        "extract_copy.ocr",
        "extract_copy.media",
        "extract_copy.export",
        "extract_copy.checks",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="视频文案提取",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="视频文案提取",
)

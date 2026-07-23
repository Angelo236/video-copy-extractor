# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for macOS Apple Silicon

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
    "paddle",
    "openpyxl",
    "cv2",
    "imageio_ffmpeg",
    "av",
    "opencc",
]

# Portable ffmpeg copied by package_mac.sh
ffmpeg_dir = root / "vendor" / "ffmpeg"
if ffmpeg_dir.is_dir():
    for name in ("ffmpeg", "ffprobe"):
        p = ffmpeg_dir / name
        if p.is_file():
            binaries.append((str(p), "ffmpeg"))

# Collect packages that ship data/binaries.
# UPX is disabled below: it often corrupts native libs used by paddle/OCR.
# Cython Utility/*.cpp is required when paddle pulls setuptools.build_ext.
for pkg in ("imageio_ffmpeg", "customtkinter", "paddleocr", "faster_whisper", "Cython"):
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
try:
    datas += collect_data_files("Cython")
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
    runtime_hooks=[str(root / "build" / "rthook_paddle_site.py")],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    # Keep modules as loose files instead of PYZ zlib archive.
    # Avoids "Error -3 while decompressing data: incorrect header check"
    # seen when importing paddleocr from a corrupted PYZ in the .app bundle.
    noarchive=True,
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
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="视频文案提取",
)

app = BUNDLE(
    coll,
    name="视频文案提取.app",
    icon=None,
    bundle_identifier="com.longya.video-copy-extractor",
)

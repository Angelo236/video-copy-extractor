@echo off
REM Build Windows package — run on Windows x64 with venv activated
set ROOT=%~dp0..
cd /d "%ROOT%"

if not exist .venv (
  echo Please create .venv and install requirements + paddlepaddle first
  exit /b 1
)
call .venv\Scripts\activate.bat

mkdir vendor\ffmpeg 2>nul
python -c "from pathlib import Path; import shutil, imageio_ffmpeg; s=Path(imageio_ffmpeg.get_ffmpeg_exe()); d=Path('vendor/ffmpeg/ffmpeg.exe'); shutil.copy2(s,d); print('bundled', d, d.stat().st_size)"

pyinstaller --noconfirm --clean build\build_win.spec
echo Done: dist\视频文案提取\

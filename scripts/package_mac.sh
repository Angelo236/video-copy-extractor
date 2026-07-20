#!/usr/bin/env bash
# Build macOS app (run on Apple Silicon Mac with venv activated)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -d .venv ]]; then
  echo "请先创建并激活 .venv，安装 requirements + paddlepaddle"
  exit 1
fi
# shellcheck disable=SC1091
source .venv/bin/activate

# 用 imageio-ffmpeg 的独立二进制（约 50MB），不要拷 Homebrew 版（缺 dylib 到别人机器会挂）
mkdir -p vendor/ffmpeg
python - <<'PY'
from pathlib import Path
import shutil
import imageio_ffmpeg
src = Path(imageio_ffmpeg.get_ffmpeg_exe())
dst = Path("vendor/ffmpeg/ffmpeg")
shutil.copy2(src, dst)
dst.chmod(0o755)
print(f"已放入独立 ffmpeg: {dst} ({dst.stat().st_size // (1024*1024)} MB)")
PY

pyinstaller --noconfirm --clean build/build_mac.spec
echo "完成: dist/视频文案提取.app"
echo ""
echo "安装到「应用程序」后若打不开，在终端执行："
echo "  xattr -cr /Applications/视频文案提取.app"
echo "  open /Applications/视频文案提取.app"

"""Locate and run ffmpeg (bundled / imageio-ffmpeg / system)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}


def _bundle_dir() -> Path | None:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return None


def find_ffmpeg() -> str:
    """Prefer app-bundled binary, then imageio-ffmpeg's portable build, then PATH.

    Homebrew ffmpeg 依赖本机动态库，不能直接拷给同事；
    imageio-ffmpeg 自带约 50MB 的独立 ffmpeg，适合打包分发。
    """
    bundle = _bundle_dir()
    if bundle is not None:
        for c in (
            bundle / "ffmpeg" / "ffmpeg",
            bundle / "ffmpeg" / "ffmpeg.exe",
            bundle / "ffmpeg",
            bundle / "ffmpeg.exe",
        ):
            if c.is_file():
                return str(c)
        for p in bundle.rglob("ffmpeg*"):
            if p.is_file() and os.access(p, os.X_OK):
                name = p.name.lower()
                if name.startswith("ffmpeg") and "ffprobe" not in name:
                    return str(p)

    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass

    here = Path(__file__).resolve().parent.parent / "vendor" / "ffmpeg"
    for name in ("ffmpeg", "ffmpeg.exe"):
        p = here / name
        if p.is_file():
            return str(p)

    found = shutil.which("ffmpeg")
    if found:
        return found

    raise FileNotFoundError(
        "未找到 ffmpeg。\n"
        "打包版应已内置；若仍报错请联系发放方重新打包。\n"
        "开发环境可：pip install imageio-ffmpeg  或  brew install ffmpeg"
    )


def find_binary(name: str) -> str:
    """Backward-compatible helper. 时长不再依赖 ffprobe。"""
    if name in ("ffmpeg", "ffmpeg.exe"):
        return find_ffmpeg()
    if name in ("ffprobe", "ffprobe.exe"):
        bundle = _bundle_dir()
        if bundle is not None:
            for c in (
                bundle / "ffmpeg" / "ffprobe",
                bundle / "ffmpeg" / "ffprobe.exe",
                bundle / "ffprobe",
                bundle / "ffprobe.exe",
            ):
                if c.is_file():
                    return str(c)
        found = shutil.which(name)
        if found:
            return found
        return find_ffmpeg()
    raise FileNotFoundError(f"未找到 {name}")


def run_cmd(args: list[str], *, timeout: float | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def probe_duration(video_path: Path) -> float:
    """Get duration without requiring ffprobe."""
    try:
        import av

        with av.open(str(video_path)) as container:
            if container.duration is not None:
                return float(container.duration) / 1_000_000.0
            best = 0.0
            for stream in container.streams:
                if stream.duration is not None and stream.time_base is not None:
                    best = max(best, float(stream.duration * stream.time_base))
            return best
    except Exception:
        pass

    ffmpeg = find_ffmpeg()
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(video_path)],
        capture_output=True,
        text=True,
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
    if not m:
        return 0.0
    h, mi, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return h * 3600 + mi * 60 + s


def extract_audio(video_path: Path, wav_path: Path) -> Path:
    ffmpeg = find_ffmpeg()
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    run_cmd(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(wav_path),
        ]
    )
    return wav_path


def extract_frames(
    video_path: Path,
    frames_dir: Path,
    *,
    fps: float = 1.0,
) -> list[Path]:
    """Extract frames at given fps. Returns sorted frame paths."""
    ffmpeg = find_ffmpeg()
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("frame_*.jpg"):
        old.unlink(missing_ok=True)

    pattern = str(frames_dir / "frame_%04d.jpg")
    run_cmd(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-vf",
            f"fps={fps}",
            "-q:v",
            "3",
            pattern,
        ]
    )
    return sorted(frames_dir.glob("frame_*.jpg"))


def iter_videos(path: Path) -> list[Path]:
    path = path.expanduser().resolve()
    if path.is_file():
        if path.suffix.lower() in VIDEO_EXTENSIONS:
            return [path]
        return []
    if not path.is_dir():
        return []
    videos: list[Path] = []
    for root, _dirs, files in os.walk(path):
        for name in files:
            p = Path(root) / name
            if p.suffix.lower() in VIDEO_EXTENSIONS and not name.startswith("."):
                videos.append(p)
    return sorted(videos)


def default_output_dir() -> Path:
    desktop = Path.home() / "Desktop"
    if desktop.is_dir():
        return desktop / "文案提取结果"
    return Path.home() / "文案提取结果"

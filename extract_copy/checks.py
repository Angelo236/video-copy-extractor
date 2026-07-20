"""Runtime dependency checks with user-facing messages.

打包版已内置 Python 依赖，同事一般不用再装环境。
仍需检查：ffmpeg、首次模型下载（需联网）。
"""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CheckItem:
    ok: bool
    title: str
    detail: str
    blocking: bool = False  # True = 无法继续，必须先处理


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def whisper_cache_ready(model_size: str = "small") -> bool:
    """faster-whisper / huggingface hub 常见缓存位置。"""
    home = Path.home()
    candidates = [
        home / ".cache" / "huggingface" / "hub",
        home / ".cache" / "huggingface",
        home / ".cache" / "whisper",
    ]
    needle = f"faster-whisper-{model_size}".lower()
    for base in candidates:
        if not base.exists():
            continue
        try:
            for p in base.rglob("*"):
                if needle in p.name.lower():
                    return True
        except OSError:
            continue
    return False


def paddleocr_cache_ready() -> bool:
    root = Path.home() / ".paddleocr"
    if not root.exists():
        return False
    # 有 det/rec 目录即视为已下载过
    return any(root.rglob("*det*")) and any(root.rglob("*rec*"))


def check_whisper_vad_asset() -> CheckItem:
    """打包版需内置 silero VAD；口播识别 vad_filter=True 依赖此文件。"""
    if not is_frozen():
        return CheckItem(
            ok=True,
            title="VAD 模型",
            detail="开发环境",
            blocking=False,
        )
    try:
        from faster_whisper.utils import get_assets_path

        vad = Path(get_assets_path()) / "silero_vad_v6.onnx"
        if vad.is_file():
            return CheckItem(
                ok=True,
                title="VAD 模型",
                detail="已就绪",
                blocking=False,
            )
        return CheckItem(
            ok=False,
            title="VAD 模型缺失",
            detail=(
                f"未找到 {vad}\n"
                "口播识别无法启动。请重新安装/更新应用（当前安装包不完整）。"
            ),
            blocking=True,
        )
    except Exception as e:
        return CheckItem(
            ok=False,
            title="VAD 模型检查失败",
            detail=str(e),
            blocking=True,
        )


def check_ffmpeg() -> CheckItem:
    from .media import find_ffmpeg

    try:
        exe = find_ffmpeg()
        return CheckItem(
            ok=True,
            title="ffmpeg",
            detail=f"已就绪（{exe}）",
            blocking=False,
        )
    except FileNotFoundError as e:
        return CheckItem(
            ok=False,
            title="缺少 ffmpeg",
            detail=str(e),
            blocking=True,
        )


def check_models(model_size: str = "small") -> CheckItem:
    whisper_ok = whisper_cache_ready(model_size)
    ocr_ok = paddleocr_cache_ready()
    if whisper_ok and ocr_ok:
        return CheckItem(
            ok=True,
            title="识别模型",
            detail="本地模型已就绪，可离线使用",
            blocking=False,
        )
    missing = []
    if not whisper_ok:
        missing.append("口播模型 Whisper small（约 480MB）")
    if not ocr_ok:
        missing.append("花字 OCR 模型（约 20MB）")
    return CheckItem(
        ok=False,
        title="识别模型尚未下载",
        detail=(
            "首次使用需要联网自动下载：\n"
            + "\n".join(f"· {m}" for m in missing)
            + "\n\n合计约 0.5GB，下载一次后可离线使用。\n"
            "本软件会自动下载，无需你手动安装 Python 环境。\n"
            "请保持网络畅通后点击「开始提取」。"
        ),
        blocking=False,
    )


def run_startup_checks(model_size: str = "small") -> list[CheckItem]:
    return [
        check_ffmpeg(),
        check_whisper_vad_asset(),
        check_models(model_size=model_size),
    ]


def format_blocking_summary(items: list[CheckItem]) -> str | None:
    blocked = [i for i in items if not i.ok and i.blocking]
    if not blocked:
        return None
    parts = [f"【{i.title}】\n{i.detail}" for i in blocked]
    return "\n\n".join(parts)


def first_run_model_notice(items: list[CheckItem]) -> str | None:
    for i in items:
        if i.title.startswith("识别模型") and not i.ok:
            return i.detail
    return None

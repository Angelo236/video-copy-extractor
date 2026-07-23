"""Runtime dependency checks with user-facing messages.

打包版已内置 Python 依赖，一般不用再装环境。
仍需检查：ffmpeg、首次模型下载（需联网）。
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

# 口播模型可选项；体积为 Hugging Face 权重量级（约值，用于提示）
WHISPER_MODEL_CHOICES = ("small", "medium", "large-v3")
DEFAULT_WHISPER_MODEL = "medium"
WHISPER_MODEL_SIZE_HINT = {
    "small": "约 0.5GB",
    "medium": "约 1.5GB",
    "large-v3": "约 3GB",
}
WHISPER_MODEL_TIPS = {
    "small": "速度快，准确一般 · 适合机器内存紧或大批量试跑",
    "medium": "推荐 · 准确与速度较均衡（默认）",
    "large-v3": "最准但最慢 · 建议内存 16GB 及以上",
}


def whisper_model_tip(model_size: str) -> str:
    tip = WHISPER_MODEL_TIPS.get(model_size)
    if tip:
        return tip
    return "越大越准越慢 · 首次选用会联网下载"


@dataclass
class CheckItem:
    ok: bool
    title: str
    detail: str
    blocking: bool = False  # True = 无法继续，必须先处理


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def whisper_size_label(model_size: str) -> str:
    hint = WHISPER_MODEL_SIZE_HINT.get(model_size, "体积视模型而定")
    return f"口播模型 Whisper {model_size}（{hint}）"


def estimate_download_total_gb(model_size: str, *, need_whisper: bool, need_ocr: bool) -> str:
    """Rough user-facing total for confirm dialogs."""
    mb = 0.0
    if need_whisper:
        mb += {"small": 500.0, "medium": 1500.0, "large-v3": 3000.0}.get(model_size, 1500.0)
    if need_ocr:
        mb += 20.0
    if mb >= 1000:
        return f"约 {mb / 1000:.1f}GB"
    return f"约 {int(mb)}MB"


def whisper_cache_ready(model_size: str = DEFAULT_WHISPER_MODEL) -> bool:
    """Require a real model.bin (not just an empty/incomplete hub folder)."""
    home = Path.home()
    hub = home / ".cache" / "huggingface" / "hub"
    # Hugging Face hub layout: models--Org--name
    repo_dirs = [
        hub / f"models--Systran--faster-whisper-{model_size}",
    ]
    # Accept any matching repo folder that contains a usable weight file.
    if hub.is_dir():
        needle = f"faster-whisper-{model_size}".lower()
        try:
            for child in hub.iterdir():
                if child.is_dir() and needle in child.name.lower() and child not in repo_dirs:
                    repo_dirs.append(child)
        except OSError:
            pass

    min_bytes = {
        "small": 200 * 1024 * 1024,
        "medium": 800 * 1024 * 1024,
        "large-v3": 1500 * 1024 * 1024,
    }.get(model_size, 100 * 1024 * 1024)

    for repo in repo_dirs:
        if not repo.is_dir():
            continue
        try:
            for model_bin in repo.rglob("model.bin"):
                try:
                    target = model_bin.resolve()
                    if target.is_file() and target.stat().st_size >= min_bytes:
                        return True
                except OSError:
                    continue
        except OSError:
            continue
    return False


def clear_incomplete_whisper_cache(model_size: str = DEFAULT_WHISPER_MODEL) -> int:
    """Remove leftover *.incomplete blobs so a re-download can finish cleanly."""
    hub = Path.home() / ".cache" / "huggingface" / "hub"
    if not hub.is_dir():
        return 0
    needle = f"faster-whisper-{model_size}".lower()
    removed = 0
    try:
        for child in hub.iterdir():
            if not (child.is_dir() and needle in child.name.lower()):
                continue
            for p in child.rglob("*.incomplete"):
                try:
                    p.unlink(missing_ok=True)
                    removed += 1
                except OSError:
                    continue
    except OSError:
        return removed
    return removed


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


def check_models(model_size: str = DEFAULT_WHISPER_MODEL) -> CheckItem:
    whisper_ok = whisper_cache_ready(model_size)
    ocr_ok = paddleocr_cache_ready()
    if whisper_ok and ocr_ok:
        return CheckItem(
            ok=True,
            title="识别模型",
            detail=f"本地模型已就绪（Whisper {model_size} + OCR），可离线使用",
            blocking=False,
        )
    missing = []
    if not whisper_ok:
        missing.append(whisper_size_label(model_size))
    if not ocr_ok:
        missing.append("花字 OCR 模型（约 20MB）")
    total = estimate_download_total_gb(
        model_size, need_whisper=not whisper_ok, need_ocr=not ocr_ok
    )
    return CheckItem(
        ok=False,
        title="识别模型尚未下载",
        detail=(
            "当前所选模型尚未下载，首次使用需要联网自动下载：\n"
            + "\n".join(f"· {m}" for m in missing)
            + f"\n\n合计 {total}，下载一次后可离线使用。\n"
            "换用其他口播模型时，会再下载对应体积的模型。\n"
            "本软件会自动下载，无需你手动安装 Python 环境。\n"
            "请保持网络畅通后点击「开始提取」。"
        ),
        blocking=False,
    )


def run_startup_checks(model_size: str = DEFAULT_WHISPER_MODEL) -> list[CheckItem]:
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

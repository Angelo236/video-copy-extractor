"""Speech transcription via faster-whisper."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

_model = None
_model_size: str | None = None
_opencc = None

DownloadProgressCallback = Callable[[float, str], None]

_ALLOW_PATTERNS = [
    "config.json",
    "preprocessor_config.json",
    "model.bin",
    "tokenizer.json",
    "vocabulary.*",
]


@dataclass
class SpeechSegment:
    start: float
    end: float
    text: str


@dataclass
class SpeechResult:
    text: str
    segments: list[SpeechSegment]
    language: str | None = None


def _to_simplified(text: str) -> str:
    """Whisper zh 常出繁体，统一转简体。"""
    global _opencc
    if not text:
        return text
    if _opencc is None:
        from opencc import OpenCC

        _opencc = OpenCC("t2s")
    return _opencc.convert(text)


def _repo_id_for(model_size: str) -> str:
    from faster_whisper.utils import _MODELS

    repo_id = _MODELS.get(model_size)
    if not repo_id:
        known = ", ".join(_MODELS.keys())
        raise ValueError(f"无效模型大小 '{model_size}'，可选：{known}")
    return repo_id


def download_model(
    model_size: str,
    *,
    on_progress: DownloadProgressCallback | None = None,
) -> str:
    """Download Whisper weights from Hugging Face with optional progress callback.

    Returns local model directory path.
    """
    import huggingface_hub
    from tqdm.auto import tqdm as tqdm_auto

    from .checks import clear_incomplete_whisper_cache

    # Resume after interrupted downloads: drop stale .incomplete blobs first.
    clear_incomplete_whisper_cache(model_size)

    repo_id = _repo_id_for(model_size)

    class _ProgressTqdm(tqdm_auto):
        def __init__(self, *args, **kwargs):
            kwargs["disable"] = False
            super().__init__(*args, **kwargs)

        def update(self, n=1):
            result = super().update(n)
            if on_progress and self.total:
                frac = min(1.0, float(self.n) / float(self.total))
                done_mb = self.n / (1024 * 1024)
                total_mb = self.total / (1024 * 1024)
                label = (self.desc or "model").strip()
                # Keep short for status bar
                if "/" in label:
                    label = label.rsplit("/", 1)[-1]
                on_progress(
                    frac,
                    f"下载口播模型 {model_size}：{done_mb:.0f}/{total_mb:.0f} MB（{label}）",
                )
            return result

        def close(self):
            if on_progress and self.total and self.n >= self.total:
                on_progress(1.0, f"下载口播模型 {model_size}：完成")
            return super().close()

    if on_progress:
        on_progress(0.0, f"开始下载口播模型 {model_size}…")

    path = huggingface_hub.snapshot_download(
        repo_id,
        allow_patterns=_ALLOW_PATTERNS,
        tqdm_class=_ProgressTqdm,
    )

    from .checks import whisper_cache_ready

    if not whisper_cache_ready(model_size):
        raise RuntimeError(
            f"口播模型 {model_size} 下载不完整（缺少 model.bin）。"
            "请检查网络后重试。"
        )
    return path


def get_model(
    model_size: str = "medium",
    *,
    on_download_progress: DownloadProgressCallback | None = None,
):
    global _model, _model_size
    if _model is not None and _model_size == model_size:
        return _model

    from faster_whisper import WhisperModel

    from .checks import whisper_cache_ready

    if not whisper_cache_ready(model_size):
        download_model(model_size, on_progress=on_download_progress)
    elif on_download_progress:
        on_download_progress(1.0, f"口播模型 {model_size} 已在本地")

    if on_download_progress:
        on_download_progress(1.0, f"加载口播模型 {model_size}…")

    try:
        # Prefer local cache so loading does not require network round-trips.
        _model = WhisperModel(
            model_size,
            device="cpu",
            compute_type="int8",
            local_files_only=True,
        )
    except Exception as e:
        msg = str(e).lower()
        incomplete = "incomplete" in msg or "missing" in msg or "local_files_only" in msg
        if not incomplete:
            raise
        # Cache looked ready / became corrupt: re-download then load.
        if on_download_progress:
            on_download_progress(0.0, f"本地缓存不完整，重新下载 {model_size}…")
        download_model(model_size, on_progress=on_download_progress)
        if on_download_progress:
            on_download_progress(1.0, f"加载口播模型 {model_size}…")
        _model = WhisperModel(
            model_size,
            device="cpu",
            compute_type="int8",
            local_files_only=True,
        )

    _model_size = model_size
    return _model


def preload(
    model_size: str = "medium",
    *,
    on_download_progress: DownloadProgressCallback | None = None,
) -> None:
    get_model(model_size, on_download_progress=on_download_progress)


def transcribe(
    audio_path: Path,
    *,
    model_size: str = "medium",
    on_download_progress: DownloadProgressCallback | None = None,
) -> SpeechResult:
    model = get_model(model_size, on_download_progress=on_download_progress)
    # initial_prompt 引导简体；再加 OpenCC 兜底，避免偶发繁体
    segments_iter, info = model.transcribe(
        str(audio_path),
        language="zh",
        beam_size=5,
        vad_filter=True,
        initial_prompt="以下是简体中文普通话口播。",
    )
    segments: list[SpeechSegment] = []
    parts: list[str] = []
    for seg in segments_iter:
        text = _to_simplified((seg.text or "").strip())
        if not text:
            continue
        segments.append(SpeechSegment(start=seg.start, end=seg.end, text=text))
        parts.append(text)
    return SpeechResult(
        text="".join(parts) if parts else "",
        segments=segments,
        language=getattr(info, "language", None),
    )

"""Speech transcription via faster-whisper."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

_model = None
_model_size: str | None = None
_opencc = None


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


def get_model(model_size: str = "small"):
    global _model, _model_size
    if _model is not None and _model_size == model_size:
        return _model

    from faster_whisper import WhisperModel

    _model = WhisperModel(model_size, device="cpu", compute_type="int8")
    _model_size = model_size
    return _model


def preload(model_size: str = "small") -> None:
    get_model(model_size)


def transcribe(audio_path: Path, *, model_size: str = "small") -> SpeechResult:
    model = get_model(model_size)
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

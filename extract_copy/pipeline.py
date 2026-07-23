"""Single-video and batch extraction pipeline."""

from __future__ import annotations

import shutil
import tempfile
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import asr, ocr
from .asr import SpeechSegment
from .media import (
    default_output_dir,
    extract_audio,
    extract_frames,
    iter_videos,
    probe_duration,
)
from .ocr import OverlayItem


ProgressCallback = Callable[[str], None]
DownloadProgressCallback = Callable[[float, str], None]


@dataclass
class VideoResult:
    path: Path
    filename: str
    rel_path: str
    duration_sec: float = 0.0
    speech: str = ""
    speech_segments: list[SpeechSegment] = field(default_factory=list)
    overlays: list[OverlayItem] = field(default_factory=list)
    status: str = "ok"
    error: str = ""


def ensure_models(
    model_size: str = "medium",
    *,
    on_progress: ProgressCallback | None = None,
    on_download_progress: DownloadProgressCallback | None = None,
) -> None:
    """Download/load Whisper + OCR once before batch processing."""

    def _dl(frac: float, msg: str) -> None:
        if on_download_progress:
            on_download_progress(frac, msg)
        elif on_progress:
            on_progress(msg)

    if on_progress:
        on_progress(f"准备口播模型 {model_size}…")
    asr.preload(model_size, on_download_progress=_dl)

    if on_progress:
        on_progress("准备花字 OCR 模型…")
    if on_download_progress:
        # OCR has no byte-level progress; park bar near complete while loading.
        on_download_progress(0.95, "准备花字 OCR 模型…")
    try:
        ocr.preload(on_progress=on_progress)
    except Exception as e:
        # Don't block speech extraction if OCR fails to init in a bad pack.
        if on_progress:
            on_progress(f"花字 OCR 暂不可用：{e}")
    if on_download_progress:
        on_download_progress(1.0, "识别模型已就绪")


def process_video(
    video_path: Path,
    *,
    root: Path | None = None,
    work_dir: Path | None = None,
    model_size: str = "medium",
    frame_fps: float = 1.0,
    do_speech: bool = True,
    do_ocr: bool = True,
    on_progress: ProgressCallback | None = None,
) -> VideoResult:
    video_path = video_path.resolve()
    root = (root or video_path.parent).resolve()
    try:
        rel = str(video_path.relative_to(root))
    except ValueError:
        rel = video_path.name

    result = VideoResult(path=video_path, filename=video_path.name, rel_path=rel)
    own_tmp = work_dir is None
    work = Path(work_dir) if work_dir else Path(tempfile.mkdtemp(prefix="vce_"))
    try:
        if on_progress:
            on_progress("读取时长…")
        result.duration_sec = probe_duration(video_path)

        audio_path = work / "audio.wav"
        frames_dir = work / "frames"

        if do_speech:
            if on_progress:
                on_progress("提取音频…")
            extract_audio(video_path, audio_path)
            if on_progress:
                on_progress("口播识别中…")
            speech = asr.transcribe(audio_path, model_size=model_size)
            result.speech = speech.text
            result.speech_segments = speech.segments

        if do_ocr:
            if on_progress:
                on_progress("抽取关键帧…")
            frames = extract_frames(video_path, frames_dir, fps=frame_fps)
            if on_progress:
                on_progress(f"花字识别中（{len(frames)} 帧）…")
            result.overlays = ocr.extract_overlays(frames, fps=frame_fps)

        if on_progress:
            on_progress("完成")
        return result
    except Exception as e:
        result.status = "error"
        result.error = f"{e}"
        if on_progress:
            on_progress(f"失败: {e}")
        # keep traceback in error for debugging via optional detail
        result.error = f"{e}\n{traceback.format_exc()}"
        return result
    finally:
        if own_tmp and work.exists():
            shutil.rmtree(work, ignore_errors=True)


def make_batch_dir(base: Path | None = None, source_name: str = "batch") -> Path:
    base = base or default_output_dir()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in source_name)[:40]
    out = base / f"{safe}_{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    return out


def process_batch(
    input_path: Path,
    *,
    output_dir: Path | None = None,
    formats: list[str] | None = None,
    model_size: str = "medium",
    frame_fps: float = 1.0,
    on_item_start: Callable[[int, int, Path], None] | None = None,
    on_item_done: Callable[[int, int, VideoResult], None] | None = None,
    on_progress: ProgressCallback | None = None,
    on_download_progress: DownloadProgressCallback | None = None,
) -> tuple[list[VideoResult], Path, list[Path]]:
    """Process all videos under input_path; export selected formats.

    Returns (results, batch_dir, written_files).
    """
    from .export import export_selected

    input_path = input_path.expanduser().resolve()
    videos = iter_videos(input_path)
    root = input_path if input_path.is_dir() else input_path.parent
    source_name = input_path.name if input_path.exists() else "batch"
    batch_dir = make_batch_dir(output_dir, source_name=source_name)
    formats = formats or ["xlsx"]

    ensure_models(
        model_size,
        on_progress=on_progress,
        on_download_progress=on_download_progress,
    )

    results: list[VideoResult] = []
    total = len(videos)
    for i, video in enumerate(videos, start=1):
        if on_item_start:
            on_item_start(i, total, video)

        def _prog(msg: str, _i=i, _t=total, _v=video) -> None:
            if on_progress:
                on_progress(f"[{_i}/{_t}] {_v.name}: {msg}")

        item = process_video(
            video,
            root=root,
            model_size=model_size,
            frame_fps=frame_fps,
            on_progress=_prog,
        )
        # shorten error for UI/export display
        if item.status != "ok" and "\n" in item.error:
            item.error = item.error.split("\n", 1)[0]
        results.append(item)
        if on_item_done:
            on_item_done(i, total, item)

    written = export_selected(results, batch_dir, formats)
    return results, batch_dir, written

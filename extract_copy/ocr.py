"""On-screen text (花字) via PaddleOCR with simple dedupe."""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Callable

_ocr = None

ProgressMessageCallback = Callable[[str], None]


@dataclass
class OverlayItem:
    text: str
    first_seen_sec: float
    confidence: float = 0.0


def get_ocr(*, on_progress: ProgressMessageCallback | None = None):
    global _ocr
    if _ocr is not None:
        return _ocr

    from .checks import paddleocr_cache_ready

    if on_progress:
        if paddleocr_cache_ready():
            on_progress("加载花字 OCR 模型…")
        else:
            on_progress("首次下载花字 OCR 模型（约 20MB）…")

    # Frozen apps: paddle joins site.USER_SITE which is often None.
    _ensure_paddle_site()

    from paddleocr import PaddleOCR

    kwargs = dict(use_angle_cls=True, lang="ch", show_log=False)
    try:
        _ocr = PaddleOCR(**kwargs)
    except TypeError:
        _ocr = PaddleOCR(use_angle_cls=True, lang="ch")
    if on_progress:
        on_progress("花字 OCR 模型已就绪")
    return _ocr


def _ensure_paddle_site() -> None:
    """Avoid paddle crash when site.USER_SITE is None under PyInstaller."""
    import site
    import sys
    from pathlib import Path

    if not getattr(sys, "frozen", False):
        return

    bases: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bases.append(Path(meipass))
    exe = Path(sys.executable).resolve()
    bases.append(exe.parent)
    if exe.parent.name == "MacOS":
        contents = exe.parent.parent
        bases.extend(
            [contents / "Frameworks", contents / "Resources", contents / "MacOS"]
        )

    for base in bases:
        try:
            if (base / "paddle" / "libs").is_dir():
                site.USER_SITE = str(base)
                return
        except OSError:
            continue

    if not getattr(site, "USER_SITE", None):
        site.USER_SITE = str(meipass or Path(sys.executable).resolve().parent)


def preload(*, on_progress: ProgressMessageCallback | None = None) -> None:
    get_ocr(on_progress=on_progress)


def _similar(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def _parse_ocr_result(result) -> list[tuple[str, float]]:
    """Normalize PaddleOCR output across versions."""
    lines: list[tuple[str, float]] = []
    if not result:
        return lines

    page = result[0] if isinstance(result, list) and result else result
    if page is None:
        return lines

    if isinstance(page, dict):
        texts = page.get("rec_texts") or page.get("texts") or []
        scores = page.get("rec_scores") or page.get("scores") or []
        for i, t in enumerate(texts):
            conf = float(scores[i]) if i < len(scores) else 0.0
            t = str(t).strip()
            if t:
                lines.append((t, conf))
        return lines

    for item in page:
        try:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                info = item[1]
                if isinstance(info, (list, tuple)) and len(info) >= 2:
                    text, conf = str(info[0]).strip(), float(info[1])
                else:
                    text, conf = str(info).strip(), 0.0
                if text:
                    lines.append((text, conf))
        except Exception:
            continue
    return lines


def ocr_frame(image_path: Path, *, min_confidence: float = 0.5) -> list[tuple[str, float]]:
    ocr = get_ocr()
    try:
        raw = ocr.ocr(str(image_path), cls=True)
    except TypeError:
        raw = ocr.ocr(str(image_path))
    return [(t, c) for t, c in _parse_ocr_result(raw) if c >= min_confidence]


def extract_overlays(
    frames: list[Path],
    *,
    fps: float = 1.0,
    min_confidence: float = 0.5,
    similarity_threshold: float = 0.85,
) -> list[OverlayItem]:
    """OCR frames and merge near-duplicate consecutive texts."""
    items: list[OverlayItem] = []
    for idx, frame in enumerate(frames):
        t_sec = idx / fps if fps > 0 else float(idx)
        try:
            lines = ocr_frame(frame, min_confidence=min_confidence)
        except Exception:
            continue
        if not lines:
            continue
        lines.sort(key=lambda x: (len(x[0]), x[1]), reverse=True)
        text, conf = lines[0]
        text = text.replace("\n", "").strip()
        if len(text) < 2:
            continue
        if items and _similar(items[-1].text, text) >= similarity_threshold:
            if conf > items[-1].confidence:
                items[-1] = OverlayItem(
                    text=text if len(text) >= len(items[-1].text) else items[-1].text,
                    first_seen_sec=items[-1].first_seen_sec,
                    confidence=max(conf, items[-1].confidence),
                )
            continue
        if any(_similar(it.text, text) >= similarity_threshold for it in items[-3:]):
            continue
        items.append(OverlayItem(text=text, first_seen_sec=t_sec, confidence=conf))
    return items

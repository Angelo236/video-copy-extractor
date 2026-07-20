"""Export aggregated results to user-selected formats."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path
from typing import Iterable, Sequence

from .pipeline import VideoResult


def overlays_joined(result: VideoResult, sep: str = "；") -> str:
    return sep.join(o.text for o in result.overlays)


def write_txt(results: Sequence[VideoResult], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    total = len(results)
    lines: list[str] = []
    for i, r in enumerate(results, start=1):
        lines.append(f"======== {i} / {total} | {r.filename} ========")
        lines.append("【口播】")
        lines.append(r.speech.strip() or "（无）")
        lines.append("")
        lines.append("【花字】")
        if r.overlays:
            for j, o in enumerate(r.overlays, start=1):
                lines.append(f"{j}. {o.text}")
        else:
            lines.append("（无）")
        if r.status != "ok":
            lines.append("")
            lines.append(f"【状态】{r.status}: {r.error}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_json(results: Sequence[VideoResult], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = []
    for r in results:
        payload.append(
            {
                "video": r.filename,
                "path": r.rel_path,
                "duration_sec": r.duration_sec,
                "speech": r.speech,
                "speech_segments": [asdict(s) for s in r.speech_segments],
                "overlays": [asdict(o) for o in r.overlays],
                "status": r.status,
                "error": r.error,
            }
        )
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _rows(results: Sequence[VideoResult]) -> list[dict[str, object]]:
    rows = []
    for i, r in enumerate(results, start=1):
        rows.append(
            {
                "序号": i,
                "文件名": r.filename,
                "相对路径": r.rel_path,
                "时长秒": round(r.duration_sec, 2) if r.duration_sec else "",
                "口播": r.speech,
                "花字": overlays_joined(r),
                "状态": r.status if r.status == "ok" else f"{r.status}: {r.error}",
            }
        )
    return rows


def write_csv(results: Sequence[VideoResult], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = _rows(results)
    fieldnames = ["序号", "文件名", "相对路径", "时长秒", "口播", "花字", "状态"]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path


def write_xlsx(results: Sequence[VideoResult], path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter

    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "全部文案"
    headers = ["序号", "文件名", "相对路径", "时长秒", "口播", "花字", "状态"]
    ws.append(headers)
    for row in _rows(results):
        ws.append([row[h] for h in headers])
    widths = [6, 40, 40, 10, 60, 40, 16]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    wb.save(path)
    return path


EXPORT_WRITERS = {
    "xlsx": ("全部文案.xlsx", write_xlsx),
    "txt": ("全部文案.txt", write_txt),
    "json": ("全部文案.json", write_json),
    "csv": ("全部文案.csv", write_csv),
}


def export_selected(
    results: Sequence[VideoResult],
    output_dir: Path,
    formats: Iterable[str],
) -> list[Path]:
    """Write only user-selected formats. formats: xlsx/txt/json/csv."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    seen = set()
    for fmt in formats:
        key = fmt.lower().strip()
        if key in seen or key not in EXPORT_WRITERS:
            continue
        seen.add(key)
        filename, writer = EXPORT_WRITERS[key]
        written.append(writer(results, output_dir / filename))
    return written

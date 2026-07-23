"""Entry: python -m extract_copy"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="视频文案提取：口播 + 花字")
    parser.add_argument(
        "input",
        nargs="?",
        help="视频文件或文件夹；省略则打开图形界面",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="输出根目录（其下会再建带时间戳的批次目录）",
    )
    parser.add_argument(
        "--format",
        dest="formats",
        action="append",
        choices=["xlsx", "txt", "json", "csv"],
        help="导出格式，可多次指定；默认 xlsx",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="强制打开图形界面",
    )
    parser.add_argument(
        "--model",
        default="medium",
        choices=["small", "medium", "large-v3"],
        help="Whisper 模型大小：small / medium / large-v3，默认 medium",
    )
    args = parser.parse_args(argv)

    if args.gui or not args.input:
        from extract_copy.gui import run

        run()
        return 0

    from extract_copy.pipeline import process_batch

    formats = args.formats or ["xlsx"]
    input_path = Path(args.input)
    output = Path(args.output) if args.output else None

    def on_progress(msg: str) -> None:
        print(msg, flush=True)

    def on_download(frac: float, msg: str) -> None:
        pct = int(max(0.0, min(1.0, frac)) * 100)
        print(f"[下载 {pct:3d}%] {msg}", flush=True)

    results, batch_dir, written = process_batch(
        input_path,
        output_dir=output,
        formats=formats,
        model_size=args.model,
        on_progress=on_progress,
        on_download_progress=on_download,
    )
    ok = sum(1 for r in results if r.status == "ok")
    print(f"完成：{ok}/{len(results)} 成功")
    print(f"结果目录：{batch_dir}")
    for p in written:
        print(f"  - {p}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())

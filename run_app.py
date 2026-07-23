"""PyInstaller / desktop entry point (absolute imports)."""

from __future__ import annotations

import sys


def _smoke_ocr() -> int:
    """Frozen-app diagnostic: verify paddleocr imports without opening GUI."""
    log_path = None
    try:
        from pathlib import Path

        log_path = Path.home() / "Library" / "Logs" / "video-copy-extractor-smoke-ocr.txt"
        log_path.parent.mkdir(parents=True, exist_ok=True)

        def _log(msg: str) -> None:
            print(msg, flush=True)
            if log_path is not None:
                with log_path.open("a", encoding="utf-8") as f:
                    f.write(msg + "\n")

        if log_path.exists():
            log_path.unlink()
        _log("smoke start")
        from extract_copy.ocr import get_ocr

        get_ocr(on_progress=_log)
        _log("SMOKE_OCR_OK")
        return 0
    except Exception as e:
        import traceback

        msg = f"SMOKE_OCR_FAIL: {e}\n{traceback.format_exc()}"
        print(msg, flush=True)
        if log_path is not None:
            try:
                with log_path.open("a", encoding="utf-8") as f:
                    f.write(msg + "\n")
            except OSError:
                pass
        return 1


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--smoke-ocr":
        return _smoke_ocr()

    # When launched as a frozen app with no args, open GUI.
    # CLI args still forwarded to the package entry.
    from extract_copy.__main__ import main as package_main

    return package_main()


if __name__ == "__main__":
    sys.exit(main())

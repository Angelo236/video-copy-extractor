"""PyInstaller / desktop entry point (absolute imports)."""

from __future__ import annotations

import sys


def main() -> int:
    # When launched as a frozen app with no args, open GUI.
    # CLI args still forwarded to the package entry.
    from extract_copy.__main__ import main as package_main

    return package_main()


if __name__ == "__main__":
    sys.exit(main())

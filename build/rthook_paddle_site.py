# PyInstaller runtime hook: paddle's set_paddle_lib_path() joins site.USER_SITE
# which is None in frozen apps, causing:
#   TypeError: sequence item 0: expected str instance, NoneType found

from __future__ import annotations

import site
import sys
from pathlib import Path


def _fix_paddle_user_site() -> None:
    if not getattr(sys, "frozen", False):
        return
    if getattr(site, "USER_SITE", None):
        # Still prefer a path that actually contains paddle/libs when possible.
        pass

    bases: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bases.append(Path(meipass))

    exe = Path(sys.executable).resolve()
    bases.append(exe.parent)
    # macOS .app layout: Contents/{MacOS,Frameworks,Resources}
    if exe.parent.name == "MacOS":
        contents = exe.parent.parent
        bases.extend(
            [
                contents / "Frameworks",
                contents / "Resources",
                contents / "MacOS",
            ]
        )

    for base in bases:
        try:
            if (base / "paddle" / "libs").is_dir():
                site.USER_SITE = str(base)
                return
        except OSError:
            continue

    # Last resort: non-None string so paddle's join() does not crash.
    if not getattr(site, "USER_SITE", None):
        site.USER_SITE = str(meipass or exe.parent)


_fix_paddle_user_site()

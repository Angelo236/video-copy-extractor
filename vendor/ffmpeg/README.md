# Place portable ffmpeg here for packaging (optional).

Prefer: `scripts/package_*.` copies imageio-ffmpeg's standalone binary (~50MB).

Do NOT copy Homebrew ffmpeg — it depends on local dylibs and breaks on other Macs.

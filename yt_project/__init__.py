from __future__ import annotations

from pathlib import Path

# Local bootstrap so `python -m yt_project` works from repo root without install.
__path__ = [str(Path(__file__).resolve().parent.parent / "src" / "yt_project")]

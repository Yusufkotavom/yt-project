from __future__ import annotations

import shutil
from pathlib import Path

from .config import ProjectPaths, ensure_project_dirs

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


def discover_footage(paths: ProjectPaths) -> list[Path]:
    ensure_project_dirs(paths)
    return sorted([p for p in paths.footage.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS])


def _expand_sources(raw: str) -> list[Path]:
    if any(ch in raw for ch in "*?["):
        return [p for p in Path().glob(raw)]
    path = Path(raw)
    if path.is_dir():
        return [p for p in sorted(path.rglob("*")) if p.is_file() and p.suffix.lower() in VIDEO_EXTS]
    return [path]


def add_footage(paths: ProjectPaths, inputs: list[str], move: bool = False) -> list[Path]:
    ensure_project_dirs(paths)
    copied: list[Path] = []
    for raw in inputs:
        for src in _expand_sources(raw):
            if not src.exists() or not src.is_file() or src.suffix.lower() not in VIDEO_EXTS:
                continue
            dest = paths.footage / src.name
            if move:
                shutil.move(str(src), str(dest))
            else:
                shutil.copy2(src, dest)
            copied.append(dest)
    return copied

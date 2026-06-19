from __future__ import annotations

from pathlib import Path
from typing import Iterable


COMMENT_PREFIXES = ("#", "//", ";")


def is_url(text: str) -> bool:
    text = text.strip().lower()
    return text.startswith("http://") or text.startswith("https://")


def is_comment_or_empty(text: str) -> bool:
    stripped = text.strip()
    return not stripped or stripped.startswith(COMMENT_PREFIXES)


def sanitize_filename(name: str) -> str:
    keep = []
    for ch in name.strip():
        if ch.isalnum() or ch in {" ", "-", "_", ".", "(" , ")"}:
            keep.append(ch)
        else:
            keep.append("_")
    cleaned = "".join(keep).strip()
    return cleaned or "unnamed"


def numbered_name(index: int, title: str, ext: str) -> str:
    return f"{index:02d} - {sanitize_filename(title)}.{ext.lstrip('.')}"


def read_nonempty_lines(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if not is_comment_or_empty(line)]

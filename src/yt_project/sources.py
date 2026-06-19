from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .utils import is_comment_or_empty, is_url


@dataclass(frozen=True)
class SourceItem:
    raw: str
    kind: str


def classify_source(text: str) -> str:
    stripped = text.strip()
    if is_comment_or_empty(stripped):
        return "skip"
    if is_url(stripped):
        return "url"
    return "keyword"


def parse_bulk_text(text: str) -> list[SourceItem]:
    items: list[SourceItem] = []
    for line in text.splitlines():
        kind = classify_source(line)
        if kind == "skip":
            continue
        items.append(SourceItem(raw=line.strip(), kind=kind))
    return items


def parse_bulk_file(path: Path) -> list[SourceItem]:
    return parse_bulk_text(path.read_text(encoding="utf-8"))

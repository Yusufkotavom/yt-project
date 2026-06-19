from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse, parse_qs

YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "music.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}

@dataclass(frozen=True)
class SourceItem:
    raw: str
    kind: str  # url | keyword
    subtype: str | None = None  # video | playlist | channel | unknown
    query: str | None = None

def _clean_text(value: str) -> str:
    return value.strip()

def is_youtube_url(value: str) -> bool:
    text = _clean_text(value)
    try:
        parsed = urlparse(text)
    except Exception:
        return False
    return parsed.scheme in {"http", "https"} and parsed.netloc.lower() in YT_HOSTS

def youtube_subtype(value: str) -> str:
    text = _clean_text(value)
    parsed = urlparse(text)
    host = parsed.netloc.lower()
    path = parsed.path.lower()
    query = parse_qs(parsed.query)
    if host == "youtu.be":
        return "video"
    if "playlist" in query or path == "/playlist":
        return "playlist"
    if "/channel/" in path or "/@" in path:
        return "channel"
    if "/shorts/" in path:
        return "shorts"
    if "/watch" in path:
        return "video"
    return "unknown"

def classify_source(value: str) -> SourceItem | None:
    text = _clean_text(value)
    if not text or text.startswith("#"):
        return None
    if is_youtube_url(text):
        return SourceItem(raw=text, kind="url", subtype=youtube_subtype(text))
    return SourceItem(raw=text, kind="keyword", subtype=None, query=text)

def parse_input_lines(lines: Iterable[str]) -> list[SourceItem]:
    items: list[SourceItem] = []
    for line in lines:
        item = classify_source(line)
        if item is not None:
            items.append(item)
    return items

def load_sources_from_file(path: str | Path) -> list[SourceItem]:
    p = Path(path)
    return parse_input_lines(p.read_text(encoding="utf-8").splitlines())

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

_SPLIT_RE = re.compile(r"\s*[-–—]\s*")
_BRACKET_RE = re.compile(r"\s*[\[(].*?[\])]\s*$")
_SUFFIX_WORDS = {
    "official",
    "lyric",
    "video",
    "audio",
    "clip",
    "mv",
    "performance",
    "visualizer",
    "version",
    "remastered",
    "topic",
}


def normalize_music_part(text: str) -> str:
    cleaned = text.strip()
    cleaned = _BRACKET_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _clean_segment(segment: str) -> str:
    segment = normalize_music_part(segment)
    segment = segment.strip("-_. ")
    return segment


def split_artist_title(title: str) -> tuple[str, str]:
    parts = [_clean_segment(part) for part in _SPLIT_RE.split(title) if _clean_segment(part)]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], parts[1]


def _normalize_lookup(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def _strip_common_suffixes(text: str) -> str:
    tokens = text.split()
    while tokens and tokens[-1].casefold() in _SUFFIX_WORDS:
        tokens.pop()
    return " ".join(tokens).strip()


def _matches_artist(candidate: str, artist: str) -> bool:
    candidate_norm = _normalize_lookup(candidate)
    artist_norm = _normalize_lookup(artist)
    return bool(candidate_norm and artist_norm and (candidate_norm == artist_norm or candidate_norm in artist_norm or artist_norm in candidate_norm))


def derive_music_stem(meta: Mapping[str, Any]) -> str:
    artist = _clean_segment(
        str(meta.get("artist") or meta.get("creator") or meta.get("uploader") or meta.get("channel") or "")
    )
    raw_title = str(meta.get("track") or meta.get("title") or "").strip()
    if not raw_title and artist:
        return artist
    if not raw_title:
        return "unnamed"

    segments = [_clean_segment(part) for part in _SPLIT_RE.split(raw_title) if _clean_segment(part)]
    if artist and segments:
        first = segments[0]
        last = segments[-1]

        if _matches_artist(first, artist) and len(segments) >= 2:
            title = _strip_common_suffixes(segments[1])
            return f"{artist} - {title or segments[1]}"

        if _matches_artist(last, artist) and len(segments) >= 2:
            title = _strip_common_suffixes(segments[0])
            return f"{artist} - {title or segments[0]}"

    if len(segments) >= 2:
        left = _strip_common_suffixes(segments[0])
        right = _strip_common_suffixes(segments[1])
        if artist:
            return f"{artist} - {right or left}"
        return f"{left} - {right}"

    if artist:
        return f"{artist} - {normalize_music_part(raw_title)}"

    return normalize_music_part(raw_title)

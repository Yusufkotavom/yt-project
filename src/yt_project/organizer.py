from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .config import ProjectPaths, ensure_project_dirs

_unsafe = re.compile(r"[^a-zA-Z0-9._-]+")
_prefix = re.compile(r"^\d{1,3}[-_.\s]+")
MEDIA_EXTS = {".mp3", ".m4a", ".aac", ".wav", ".flac", ".mp4", ".mkv", ".mov", ".webm", ".m4v"}
JUNK_SUFFIXES = [
    "official lyric video",
    "official video",
    "official audio",
    "official",
    "lyric video",
    "lyric version",
    "lyrics",
    "video clip",
    "video",
    "audio",
    "visualizer",
    "mv",
    "topic",
]


@dataclass(frozen=True)
class BatchLayout:
    batch_name: str
    target_dir: Path
    files_dir: Path


@dataclass(frozen=True)
class NormalizedTrackName:
    artist: str | None
    title: str


def sanitize_filename(name: str, fallback: str = "item") -> str:
    cleaned = _unsafe.sub("-", name).strip("-._")
    cleaned = re.sub(r"[-_.]{2,}", "-", cleaned)
    return cleaned or fallback


def clean_display_text(text: str, fallback: str = "item") -> str:
    cleaned = re.sub(r"\s+", " ", text.replace("_", " ").replace(".", " ")).strip()
    cleaned = re.sub(r"\s*\[\s*\d+\s*\]\s*$", "", cleaned)
    cleaned = re.sub(r"\s*\([^()]*\b(?:official|lyric|video|audio|clip|topic|mv|visualizer)\b[^()]*\)\s*$", "", cleaned, flags=re.I)
    for suffix in JUNK_SUFFIXES:
        for sep in (" - ", " — ", " – "):
            marker = f"{sep}{suffix}"
            if cleaned.lower().endswith(marker):
                cleaned = cleaned[: -len(marker)].rstrip(" -—–")
    cleaned = re.sub(r"\s+[-—–]\s*$", "", cleaned).strip()
    return cleaned or fallback


def _stem_to_display(text: str) -> str:
    text = _prefix.sub("", text)
    text = text.replace("_", " ").replace(".", " ")
    text = re.sub(r"-{2,}", " <<SEP>> ", text)
    text = text.replace("-", " ")
    text = text.replace("<<SEP>>", " - ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def split_artist_title(text: str) -> tuple[str | None, str]:
    cleaned = clean_display_text(text)
    for sep in (" - ", " — ", " – ", " | "):
        if sep in cleaned:
            left, right = [part.strip() for part in cleaned.split(sep, 1)]
            if left and right:
                return left, right
    return None, cleaned


def extract_track_metadata(data: dict | None, fallback_title: str | None = None) -> NormalizedTrackName:
    data = data or {}
    title_raw = data.get("track") or data.get("title") or fallback_title or "item"
    title_clean = clean_display_text(str(title_raw), fallback="item")

    split_artist, split_title = split_artist_title(title_clean)
    if not (split_artist and split_title):
        split_artist, split_title = split_artist_title(_stem_to_display(title_clean))

    if split_artist and split_title:
        artist = clean_display_text(split_artist)
        title = clean_display_text(split_title)
    else:
        artist = (
            data.get("artist")
            or data.get("track_artist")
            or data.get("creator")
            or data.get("uploader")
            or data.get("channel")
            or data.get("album_artist")
        )
        artist = clean_display_text(str(artist)) if artist else None
        title = title_clean

    if artist:
        title = clean_display_text(title)
    return NormalizedTrackName(artist=artist, title=title)


def numbered_name(index: int, title: str, ext: str) -> str:
    base = _prefix.sub("", sanitize_filename(title))
    return f"{index:02d}-{base}.{ext.lstrip('.')}"


def numbered_artist_title_name(index: int, artist: str | None, title: str, ext: str) -> str:
    artist_text = clean_display_text(artist) if artist else None
    title_text = clean_display_text(title)
    if artist_text:
        return f"{index:02d} - {artist_text} - {title_text}.{ext.lstrip('.')}"
    return f"{index:02d} - {title_text}.{ext.lstrip('.')}"


def make_batch_name(prefix: str = "batch") -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"{prefix}-{stamp}"


def build_mp3_batch(paths: ProjectPaths, batch_name: str | None = None, family: str = "youtube") -> BatchLayout:
    ensure_project_dirs(paths)
    name = batch_name or make_batch_name("mp3")
    if family == "epidemic":
        target = paths.assets_epidemic_audio_dir / name
    else:
        target = paths.assets_youtube_audio_dir / name
    target.mkdir(parents=True, exist_ok=True)
    return BatchLayout(batch_name=name, target_dir=target, files_dir=target)


def build_mp4_batch(paths: ProjectPaths, batch_name: str | None = None, source_type: str = "mixed") -> BatchLayout:
    ensure_project_dirs(paths)
    name = batch_name or make_batch_name(f"mp4-{source_type}")
    target = paths.imports_youtube_video_dir / name
    files = target / "videos"
    files.mkdir(parents=True, exist_ok=True)
    return BatchLayout(batch_name=name, target_dir=target, files_dir=files)


def build_merged_output(paths: ProjectPaths, output_name: str | None = None) -> Path:
    ensure_project_dirs(paths)
    name = output_name or make_batch_name("merged")
    return paths.result_merged / f"{sanitize_filename(name)}.mp4"


def _iter_media_files(directory: Path) -> list[Path]:
    return sorted([p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in MEDIA_EXTS])


def _infojson_for_media(media_file: Path) -> Path:
    return media_file.with_suffix(".info.json")


def _load_infojson(media_file: Path) -> dict | None:
    info_file = _infojson_for_media(media_file)
    if not info_file.exists():
        return None
    try:
        return json.loads(info_file.read_text(encoding="utf-8"))
    except Exception:
        return None


def _safe_unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    parent = path.parent
    for index in range(2, 1000):
        candidate = parent / f"{stem} ({index}){suffix}"
        if not candidate.exists():
            return candidate
    raise FileExistsError(f"cannot find free filename for {path}")


def renumber_media_files(directory: str | Path, start: int = 1) -> list[Path]:
    directory = Path(directory)
    files = _iter_media_files(directory)
    if not files:
        return []

    temp_map: list[tuple[Path, Path, Path, dict | None, str]] = []
    for file in files:
        info_src = _infojson_for_media(file)
        metadata = _load_infojson(file)
        temp = directory / f".renaming-{uuid.uuid4().hex}{file.suffix}"
        file.rename(temp)
        temp_map.append((file, temp, info_src, metadata, file.suffix))

    final_paths: list[Path] = []
    for index, (original, temp, info_src, metadata, suffix) in enumerate(temp_map, start=start):
        normalized = extract_track_metadata(metadata, fallback_title=original.stem)
        final = directory / numbered_artist_title_name(index, normalized.artist, normalized.title, suffix)
        final = _safe_unique_path(final)
        temp.rename(final)

        if info_src.exists():
            info_dst = final.with_suffix(".info.json")
            if info_dst.exists():
                info_dst = _safe_unique_path(info_dst)
            info_src.rename(info_dst)

        final_paths.append(final)
    return final_paths

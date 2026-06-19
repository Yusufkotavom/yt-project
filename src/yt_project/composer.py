from __future__ import annotations

import hashlib
import math
import re
import random
import shlex
import shutil
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import json
import os

from .config import DEFAULT_PRESET, DEFAULT_VIDEO_HEIGHT, DEFAULT_VIDEO_WIDTH, ProjectPaths
from .env import load_project_env
from .ffmpeg_tools import ffmpeg_preset_value, normalized_footage_filter, probe_duration
from .organizer import extract_track_metadata


@dataclass(frozen=True)
class MergePlan:
    audio_inputs: list[Path]
    footage_input: Path
    duration: float
    output: Path
    metadata_title: str | None = None
    metadata_path: Path | None = None
    render_dir: Path | None = None
    thumbnail_path: Path | None = None


@dataclass(frozen=True)
class MergeBatchPlan:
    batch_name: str
    output_dir: Path
    runs: list[MergePlan]
    log_path: Path


def _merge_pct(current: int, total: int) -> int:
    if total <= 0:
        return 0
    return int(round((current / total) * 100))


def _merge_lines(label: str, percent: int, text: str) -> str:
    timestamp = datetime.now().strftime("%H:%M:%S")
    return f"[{timestamp}] {label} | {percent:>3}% | {text}"


def _merge_emit(log_path: Path | None, line: str) -> None:
    print(line, flush=True)
    if log_path is None:
        return
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(line.rstrip() + "\n")


def _safe_unlink(path: Path | None) -> bool:
    if path is None:
        return False
    try:
        path.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _cleanup_merged_history(
    runs: list[MergePlan],
    index: int,
    job_count: int,
    output_dir: Path,
    log_path: Path | None,
    label: str,
) -> None:
    if job_count < 3:
        return
    cleanup_start = max(2, math.ceil((2 * job_count) / 3))
    if index < cleanup_start:
        return
    cleanup_index = index - cleanup_start
    if cleanup_index < 0 or cleanup_index >= len(runs):
        return
    target = runs[cleanup_index]
    try:
        is_batch_output = target.output.resolve().parent == output_dir.resolve()
    except FileNotFoundError:
        is_batch_output = target.output.parent == output_dir
    if not is_batch_output:
        return
    removed_video = _safe_unlink(target.output)
    removed_meta = _safe_unlink(target.metadata_path)
    if removed_video or removed_meta:
        removed_label = target.output.name
        if removed_meta and target.metadata_path is not None:
            removed_label = f"{removed_label} (+{target.metadata_path.name})"
        _merge_emit(log_path, _merge_lines(label, _merge_pct(index, job_count), f"cleanup -> hapus {removed_label}"))


def _discord_env() -> tuple[str | None, str | None]:
    load_project_env()
    token = os.getenv("DISCORD_BOT_TOKEN") or os.getenv("HERMES_DISCORD_BOT_TOKEN")
    channel_id = (
        os.getenv("DISCORD_CHANNEL_ID")
        or os.getenv("HERMES_DISCORD_CHANNEL_ID")
        or os.getenv("DISCORD_HOME_CHANNEL")
        or os.getenv("HERMES_DISCORD_HOME_CHANNEL")
    )
    if token and channel_id:
        return token.strip(), channel_id.strip()
    return None, None


def _send_discord_message(content: str) -> bool:
    token, channel_id = _discord_env()
    if not token or not channel_id:
        return False
    payload = json.dumps({"content": content}, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        f"https://discord.com/api/v10/channels/{channel_id}/messages",
        data=payload,
        headers={
            "Authorization": f"Bot {token}",
            "Content-Type": "application/json",
            "User-Agent": "yt-project/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15):
            return True
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
        return False

def pick_audio_tracks(
    audio_folder: str | Path,
    primary_min: int = 1,
    primary_max: int = 5,
    support_min: int = 5,
    support_max: int = 20,
    track_count: int | None = None,
) -> list[Path]:
    folder = Path(audio_folder)
    tracks = sorted(
        [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in {".mp3", ".m4a", ".aac", ".wav", ".flac"}]
    )
    if not tracks:
        raise FileNotFoundError(f"no audio files in {folder}")

    if track_count is not None:
        pick_count = min(len(tracks), max(1, track_count))
        return random.sample(tracks, pick_count)

    primary_count = min(len(tracks), random.randint(primary_min, primary_max))
    remaining = tracks[:]
    primary = random.sample(remaining, primary_count)
    for item in primary:
        remaining.remove(item)

    support_count = min(len(remaining), random.randint(support_min, support_max))
    support = random.sample(remaining, support_count) if remaining and support_count else []
    return primary + support


def pick_footage_clip(footage_folder: str | Path) -> Path:
    folder = Path(footage_folder)
    footage_files = sorted([p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm", ".m4v"}])
    if not footage_files:
        raise FileNotFoundError(f"no footage files in {folder}")
    return random.choice(footage_files)


def build_audio_concat_file(tracks: list[Path], directory: Path) -> Path:
    concat_file = directory / "audio_concat.txt"
    lines = [f"file {shlex.quote(str(track))}" for track in tracks]
    concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return concat_file


def merge_audio_tracks(tracks: list[Path], output_audio: Path, workdir: Path) -> Path:
    workdir.mkdir(parents=True, exist_ok=True)
    concat_file = build_audio_concat_file(tracks, workdir)
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostats",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_file),
        "-c:a",
        "libmp3lame",
        "-q:a",
        "2",
        str(output_audio),
    ]
    subprocess.run(cmd, check=True)
    return output_audio


def normalize_footage(
    input_file: Path,
    output_file: Path,
    width: int = DEFAULT_VIDEO_WIDTH,
    height: int = DEFAULT_VIDEO_HEIGHT,
    preset: str = DEFAULT_PRESET,
) -> Path:
    vf = normalized_footage_filter(width, height)
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostats",
        "-y",
        "-i",
        str(input_file),
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        ffmpeg_preset_value(preset),
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        str(output_file),
    ]
    subprocess.run(cmd, check=True)
    return output_file


def build_looped_video_command(
    footage: Path,
    audio: Path,
    output: Path,
    preset: str = DEFAULT_PRESET,
    duration: float | None = None,
    metadata: dict[str, object] | None = None,
) -> list[str]:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostats",
        "-y",
        "-stream_loop",
        "-1",
        "-i",
        str(footage),
        "-i",
        str(audio),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-fflags",
        "+genpts",
        "-movflags",
        "+faststart",
        "-shortest",
    ]
    if duration:
        cmd.extend(["-t", f"{duration:.3f}"])
    if metadata:
        title = str(metadata.get("title") or "").strip()
        description = str(metadata.get("description") or "").strip()
        tags = metadata.get("tags") or []
        if title:
            cmd.extend(["-metadata", f"title={title}"])
            cmd.extend(["-metadata", f"album={title}"])
        if description:
            cmd.extend(["-metadata", f"comment={description[:4000]}"])
            cmd.extend(["-metadata", f"description={description[:4000]}"])
        if isinstance(tags, list) and tags:
            keywords = ",".join(str(tag).strip() for tag in tags if str(tag).strip())
            if keywords:
                cmd.extend(["-metadata", f"keywords={keywords[:1000]}"])
    cmd.append(str(output))
    return cmd


_TRACK_PREFIX_RE = re.compile(r"^\s*\d{1,3}\s*[-_.]\s*")


def _track_artist_title(track: Path) -> tuple[str | None, str]:
    stem = _TRACK_PREFIX_RE.sub("", track.stem).strip()
    if " - " in stem:
        left, right = [part.strip() for part in stem.split(" - ", 1)]
        if left and right:
            return left, right
    parsed = extract_track_metadata(None, fallback_title=stem or track.stem)
    return parsed.artist, parsed.title


def _top_artists(tracks: list[Path], limit: int = 3) -> list[str]:
    artists: list[str] = []
    for track in tracks:
        artist, _ = _track_artist_title(track)
        if artist:
            name = artist.strip()
            if name and name not in artists:
                artists.append(name)
        if len(artists) >= limit:
            break
    return artists


def _format_timestamp(seconds: float) -> str:
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _build_tracklist_lines(tracks: list[Path], duration: float) -> list[str]:
    lines: list[str] = []
    cursor = 0.0
    for track in tracks:
        if cursor >= max(0.0, duration):
            break
        artist, title = _track_artist_title(track)
        label = f"{artist} - {title}" if artist else title
        lines.append(f"{_format_timestamp(cursor)} {label}")
        try:
            delta = probe_duration(track)
            cursor += delta if delta > 0 else 1.0
        except Exception:
            cursor += 1.0
    return lines


def _metadata_slug(name: str) -> str:
    text = name
    for ch in ["/", "\\", ":", "*", "?", "\"", "<", ">", "|"]:
        text = text.replace(ch, " ")
    text = " ".join(text.split()).strip()
    return text or f"MERGE-{datetime.now().strftime('%Y%m%d-%H%M%S')}"


def _thumbnail_assets_dir(project_root: Path) -> Path:
    return project_root / "assets" / "thumbnail"


def _list_thumbnail_backgrounds(project_root: Path) -> list[Path]:
    root = _thumbnail_assets_dir(project_root)
    if not root.exists():
        return []
    exts = {".jpg", ".jpeg", ".png", ".webp"}
    backgrounds: list[Path] = []
    for path in root.iterdir():
        if not path.is_file():
            continue
        if path.suffix.lower() not in exts:
            continue
        backgrounds.append(path)
    return sorted(backgrounds)


def _pick_thumbnail_background(project_root: Path, seed_text: str) -> Path | None:
    backgrounds = _list_thumbnail_backgrounds(project_root)
    if not backgrounds:
        return None
    digest = hashlib.sha256(seed_text.encode("utf-8", errors="ignore")).hexdigest()
    index = int(digest[:8], 16) % len(backgrounds)
    return backgrounds[index]


def _pick_font(project_root: Path, names: list[str]) -> Path | None:
    font_dir = _thumbnail_assets_dir(project_root) / "font"
    if not font_dir.exists():
        return None
    for name in names:
        candidate = font_dir / name
        if candidate.exists():
            return candidate
    all_ttf = sorted(font_dir.glob("*.ttf"))
    return all_ttf[0] if all_ttf else None


def _thumbnail_clean_text(value: str, fallback: str) -> str:
    text = value.replace("\n", " ").replace("\r", " ").strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s&,+.!?'\"()\-:/]", "", text, flags=re.UNICODE).strip()
    return text or fallback


def _thumbnail_headline(title: str) -> str:
    cleaned = _thumbnail_clean_text(title, "TOP MUSIC PLAYLIST")
    cleaned = cleaned.replace("|", "-")
    return cleaned[:120]


def _thumbnail_title_parts(title: str) -> tuple[str, str]:
    raw = _thumbnail_headline(title)
    if " - " in raw:
        prefix, artists = [part.strip() for part in raw.split(" - ", 1)]
    else:
        prefix, artists = raw, ""
    if "|" in prefix:
        prefix = prefix.replace("|", " ")
    prefix = re.sub(r"[-_]+", " ", prefix)
    prefix = re.sub(r"[^\w\s]", " ", prefix, flags=re.UNICODE)
    prefix = re.sub(r"\s+", " ", prefix).strip().upper()

    artists = re.sub(r"[-_]+", " ", artists)
    artists = re.sub(r"[^\w\s,&]", " ", artists, flags=re.UNICODE)
    artists = re.sub(r"\s+", " ", artists).strip()
    return (prefix or "TOP MUSIC PLAYLIST", artists)


def _playlist_display_items(tracks: list[Path]) -> list[str]:
    items: list[str] = []
    for track in tracks:
        artist, song = _track_artist_title(track)
        label = f"{artist} - {song}" if artist else song
        text = _thumbnail_clean_text(label, track.stem)
        items.append(text)
    return items


def _thumbnail_trim_line(text: str, max_len: int = 44) -> str:
    cleaned = _thumbnail_clean_text(text, "Track")
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


def _thumbnail_playlist_columns(metadata: dict[str, object]) -> tuple[list[str], list[str]]:
    playlist = metadata.get("playlist_items")
    items: list[str] = []
    if isinstance(playlist, list):
        for value in playlist:
            if isinstance(value, str) and value.strip():
                items.append(value.strip())
    if not items:
        return [], []

    base = items[:20]
    left = [f"{index:02d}. {_thumbnail_trim_line(name)}" for index, name in enumerate(base, start=1)]

    right_source = list(base)
    seed_text = str(metadata.get("title") or "yt-project-thumb")
    seed = int(hashlib.sha256(seed_text.encode("utf-8", errors="ignore")).hexdigest()[:8], 16)
    rnd = random.Random(seed)
    rnd.shuffle(right_source)
    right = [f"{index:02d}. {_thumbnail_trim_line(name)}" for index, name in enumerate(right_source, start=21)]
    return left, right


def generate_thumbnail_image(
    paths: ProjectPaths,
    render_dir: Path,
    metadata: dict[str, object],
    output_stem: str | None = None,
) -> Path | None:
    title = str(metadata.get("title") or render_dir.name)
    background = _pick_thumbnail_background(paths.root, title)
    if background is None:
        return None

    title_prefix, title_artists = _thumbnail_title_parts(title)
    stem = _metadata_slug(output_stem or str(metadata.get("title") or render_dir.name))
    output_path = render_dir / f"{stem}.jpg"
    title_prefix_textfile = render_dir / ".thumb_title_prefix.txt"
    title_artists_textfile = render_dir / ".thumb_title_artists.txt"
    left_textfile = render_dir / ".thumb_left.txt"
    right_textfile = render_dir / ".thumb_right.txt"
    title_prefix_textfile.write_text(title_prefix + "\n", encoding="utf-8")
    title_artists_textfile.write_text((title_artists + "\n") if title_artists else "", encoding="utf-8")
    left_lines, right_lines = _thumbnail_playlist_columns(metadata)
    left_textfile.write_text(("\n".join(left_lines) + "\n") if left_lines else "", encoding="utf-8")
    right_textfile.write_text(("\n".join(right_lines) + "\n") if right_lines else "", encoding="utf-8")

    headline_font = _pick_font(paths.root, ["Oswald-Bold.ttf", "BebasNeue-Regular.ttf", "Oswald-SemiBold.ttf"])
    if headline_font is None:
        return None

    fc = (
        "[0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080[tmp0];"
        f"[tmp0]drawtext=fontfile='{headline_font.as_posix()}':textfile='{left_textfile.as_posix()}':"
        "fontcolor=white:fontsize=34:line_spacing=8:borderw=4:bordercolor=black@0.85:shadowx=2:shadowy=2:"
        "x=70:y=170,"
        f"drawtext=fontfile='{headline_font.as_posix()}':textfile='{right_textfile.as_posix()}':"
        "fontcolor=white:fontsize=34:line_spacing=8:borderw=4:bordercolor=black@0.85:shadowx=2:shadowy=2:"
        "x=w-70-text_w:y=170,"
        f"drawtext=fontfile='{headline_font.as_posix()}':textfile='{title_prefix_textfile.as_posix()}':"
        "fontcolor=white:fontsize=78:borderw=7:bordercolor=black@0.9:shadowx=3:shadowy=3:"
        "x=(w-text_w)/2:y=36,"
        f"drawtext=fontfile='{headline_font.as_posix()}':textfile='{title_artists_textfile.as_posix()}':"
        "fontcolor=white:fontsize=54:borderw=6:bordercolor=black@0.9:shadowx=3:shadowy=3:"
        "x=(w-text_w)/2:y=118"
    )
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(background),
        "-filter_complex",
        fc,
        "-frames:v",
        "1",
        str(output_path),
    ]
    try:
        subprocess.run(cmd, check=True)
    except Exception:
        return None
    finally:
        for tmp in [title_prefix_textfile, title_artists_textfile, left_textfile, right_textfile]:
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass
    return output_path if output_path.exists() else None


def build_merge_metadata(label: str, tracks: list[Path], duration: float) -> dict[str, object]:
    artists = _top_artists(tracks, limit=3)
    artist_line = ", ".join(artists) if artists else "Various Artists"
    visual_title = f"🔥 {label.upper()} - {artist_line}"
    track_lines = _build_tracklist_lines(tracks, duration)
    tags: list[str] = []
    seen: set[str] = set()
    for track in tracks:
        artist, title = _track_artist_title(track)
        for candidate in (artist, title):
            value = (candidate or "").strip().lower()
            if value and value not in seen:
                seen.add(value)
                tags.append(value)
        if len(tags) >= 30:
            break

    description = (
        f"Playlist hasil merge otomatis dari yt-project.\n"
        f"Durasi total: {_format_timestamp(duration)}.\n"
        f"Artis utama: {artist_line}.\n\n"
        f"🎵 Tracklist / Chapter:\n" + "\n".join(track_lines) + "\n\n"
        f"#Playlist #Music #ytproject"
    )
    alternatives = [
        f"🎧 {label.upper()} - Playlist Full {artist_line}",
        f"🔥 {label.upper()} - Lagu Pilihan {artist_line}",
        f"🎵 {label.upper()} - Full Mix {artist_line}",
    ]
    return {
        "title": visual_title,
        "alternatives": alternatives,
        "description": description,
        "tags": tags,
        "playlist_items": _playlist_display_items(tracks),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "track_count": len(tracks),
        "duration_seconds": round(duration, 3),
    }


def write_metadata_sidecar(video_path: Path, metadata: dict[str, object]) -> Path:
    meta_path = video_path.with_suffix(".json")
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta_path


def export_render_package(paths: ProjectPaths, video_path: Path, metadata: dict[str, object]) -> tuple[Path, Path | None]:
    title = _metadata_slug(str(metadata.get("title") or video_path.stem))
    render_dir = paths.result_render_dir / title
    render_dir.mkdir(parents=True, exist_ok=True)
    target_video = render_dir / f"{title}{video_path.suffix}"
    target_json = render_dir / f"{title}.json"
    if video_path.resolve() != target_video.resolve():
        shutil.copy2(video_path, target_video)
    target_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    thumb = generate_thumbnail_image(paths, render_dir, metadata, output_stem=title)
    return render_dir, thumb


def _compose_one(
    audio_folder: Path,
    footage_folder: Path,
    output: Path,
    workdir: Path,
    preset: str,
    track_count: int | None,
    label: str,
    log_path: Path | None,
    paths: ProjectPaths | None = None,
    metadata_label: str | None = None,
) -> MergePlan:
    workdir.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)

    selected_tracks = pick_audio_tracks(audio_folder, track_count=track_count)
    _merge_emit(log_path, _merge_lines(label, 25, f"lagu terpilih: {len(selected_tracks)} file"))

    merged_audio = workdir / "merged_audio.mp3"
    merge_audio_tracks(selected_tracks, merged_audio, workdir / "audio_work")
    _merge_emit(log_path, _merge_lines(label, 45, "audio sudah jadi"))

    base_footage = pick_footage_clip(footage_folder)
    normalized = workdir / "normalized_footage.mp4"
    _merge_emit(log_path, _merge_lines(label, 70, f"footage dipilih: {base_footage.name} | upscale ke 1080p"))
    normalize_footage(base_footage, normalized, preset=preset)

    duration = probe_duration(merged_audio)
    _merge_emit(log_path, _merge_lines(label, 85, f"render cepat sampai {duration:.1f} detik"))
    metadata = build_merge_metadata(metadata_label or label, selected_tracks, duration)
    cmd = build_looped_video_command(normalized, merged_audio, output, preset=preset, duration=duration, metadata=metadata)
    subprocess.run(cmd, check=True)
    metadata_path: Path | None = None
    render_dir: Path | None = None
    thumbnail_path: Path | None = None
    if output.exists():
        metadata_path = write_metadata_sidecar(output, metadata)
        if paths is not None:
            render_dir, thumbnail_path = export_render_package(paths, output, metadata)

    plan = MergePlan(
        audio_inputs=selected_tracks,
        footage_input=base_footage,
        duration=duration,
        output=output,
        metadata_title=str(metadata.get("title") or ""),
        metadata_path=metadata_path,
        render_dir=render_dir,
        thumbnail_path=thumbnail_path,
    )
    shutil.rmtree(workdir, ignore_errors=True)
    _merge_emit(log_path, _merge_lines(label, 100, f"selesai -> {plan.output.name}"))
    return plan


def compose_video(
    audio_folder: str | Path,
    footage_folder: str | Path,
    output: str | Path,
    workdir: str | Path,
    preset: str = DEFAULT_PRESET,
    paths: ProjectPaths | None = None,
    batch_name: str | None = None,
    track_count: int | None = None,
) -> MergePlan:
    audio_folder = Path(audio_folder)
    footage_folder = Path(footage_folder)
    output = Path(output)
    workdir = Path(workdir)
    label = batch_name or output.stem or f"merge-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    log_path = paths.result_logs_dir / f"{label}.log" if paths is not None else None

    _merge_emit(log_path, _merge_lines(label, 0, f"mulai | 1 video | lagu {track_count or 'otomatis'} | footage acak"))
    _send_discord_message(f"🎬 Merge mulai: {label} | 1 video | lagu {track_count or 'acak'}")
    plan = _compose_one(
        audio_folder,
        footage_folder,
        output,
        workdir,
        preset,
        track_count,
        label,
        log_path,
        paths,
        metadata_label=label,
    )
    if log_path is not None:
        _merge_emit(log_path, f"# === ringkas {label} | {len(plan.audio_inputs)} lagu | footage {plan.footage_input.name}")
    duration_str = f"{plan.duration:.1f} detik"
    _send_discord_message(f"✅ Merge selesai: {label} | output {plan.output.name} | {len(plan.audio_inputs)} lagu | durasi {duration_str}")
    return plan


def compose_video_batch(
    audio_folder: str | Path,
    footage_folder: str | Path,
    output_dir: str | Path,
    workdir: str | Path,
    preset: str = DEFAULT_PRESET,
    paths: ProjectPaths | None = None,
    batch_name: str | None = None,
    job_count: int = 10,
    track_count: int | None = None,
) -> MergeBatchPlan:
    audio_folder = Path(audio_folder)
    footage_folder = Path(footage_folder)
    output_dir = Path(output_dir)
    workdir = Path(workdir)
    batch = batch_name or output_dir.name or f"merged-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    log_path = paths.result_logs_dir / f"{batch}.log" if paths is not None else None
    output_dir.mkdir(parents=True, exist_ok=True)
    workdir.mkdir(parents=True, exist_ok=True)

    _merge_emit(log_path, _merge_lines(batch, 0, f"mulai batch render {job_count} video | lagu tiap video: {track_count or 'otomatis'} | footage acak"))
    _send_discord_message(f"🎬 Merge batch mulai: {batch} | {job_count} video | lagu {track_count or 'acak'}")
    runs: list[MergePlan] = []
    for index in range(1, job_count + 1):
        job_label = f"{batch} | video {index}/{job_count}"
        _merge_emit(log_path, _merge_lines(job_label, _merge_pct(index - 1, job_count), "mulai"))
        job_output = output_dir / f"{index:02d}.mp4"
        job_workdir = workdir / f"job-{index:02d}"
        plan = _compose_one(
            audio_folder,
            footage_folder,
            job_output,
            job_workdir,
            preset,
            track_count,
            job_label,
            log_path,
            paths,
            metadata_label=f"{batch} VOL {index}",
        )
        runs.append(plan)
        _cleanup_merged_history(runs, index, job_count, output_dir, log_path, job_label)
        batch_pct = _merge_pct(index, job_count)
        _merge_emit(log_path, _merge_lines(job_label, 100, f"jadi -> {plan.output.name} | batch {batch_pct}%"))
        duration_str = f"{plan.duration:.1f} detik"
        _send_discord_message(f"✅ Merge selesai: {batch} | {index}/{job_count} video | {plan.output.name} | durasi {duration_str}")

    if log_path is not None:
        _merge_emit(log_path, f"# === selesai batch {batch} | total video {len(runs)} | output {output_dir}")
    total_duration_seconds = sum(run.duration for run in runs)
    total_duration_minutes = total_duration_seconds / 60
    duration_str = f"{total_duration_minutes:.1f} menit"
    _send_discord_message(
        f"✅ Merge batch selesai: {batch} | total {len(runs)} video | output {output_dir.name} | total durasi {duration_str}"
    )
    return MergeBatchPlan(batch_name=batch, output_dir=output_dir, runs=runs, log_path=log_path or output_dir / "noop.log")

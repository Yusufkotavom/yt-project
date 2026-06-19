
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable

from rich.console import Console
from rich.prompt import Confirm, IntPrompt, Prompt

from .config import DEFAULT_FORMAT, DEFAULT_PRESET, get_project_paths
from .footage import VIDEO_EXTS
from .input_parser import parse_input_lines

console = Console()
AUDIO_EXTS = {".mp3", ".m4a", ".aac", ".wav", ".flac"}


def _timestamp(prefix: str) -> str:
    return f"{prefix}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"


def ask_choice(message: str, choices: Iterable[str], default: str | None = None) -> str:
    choices_list = list(choices)
    prompt = f"{message} ({'/'.join(choices_list)})"
    answer = Prompt.ask(prompt, default=default or choices_list[0])
    normalized = answer.strip().lower()
    if normalized not in choices_list:
        console.print(f"[yellow]Pilihan tidak valid:[/] {answer!r}. Pakai default {choices_list[0]!r}")
        return choices_list[0]
    return normalized


def ask_path(message: str, default: str | Path | None = None, must_exist: bool = False) -> Path:
    default_text = str(default) if default is not None else None
    raw = Prompt.ask(message, default=default_text)
    path = Path(raw).expanduser()
    if must_exist and not path.exists():
        raise FileNotFoundError(f"Path tidak ditemukan: {path}")
    return path


def ask_text(message: str, default: str | None = None) -> str:
    return Prompt.ask(message, default=default or "")


def ask_yes_no(message: str, default: bool = True) -> bool:
    return Confirm.ask(message, default=default)


def read_multiline_sources() -> list[str]:
    console.print("Masukkan source per baris. Kosongkan satu baris untuk selesai.")
    items: list[str] = []
    while True:
        value = input("> ").strip()
        if not value:
            break
        items.append(value)
    return items


def _discover_media_folders(root: Path, exts: set[str]) -> list[Path]:
    if not root.exists():
        return []
    candidates: list[Path] = []
    if root.is_dir() and any(p.is_file() and p.suffix.lower() in exts for p in root.iterdir()):
        candidates.append(root)
    for path in sorted({p.parent for p in root.rglob("*") if p.is_file() and p.suffix.lower() in exts}):
        if path not in candidates:
            candidates.append(path)

    def sort_key(p: Path) -> tuple[float, str]:
        try:
            mtime = p.stat().st_mtime
        except OSError:
            mtime = 0.0
        return (-mtime, p.as_posix())

    return sorted(candidates, key=sort_key)


def _pick_numbered_path(message: str, candidates: list[Path], default_index: int = 1) -> Path:
    if not candidates:
        raise FileNotFoundError(f"Tidak ada folder yang cocok untuk {message}")
    if len(candidates) == 1:
        console.print(f"{message}: [cyan]1[/cyan] {candidates[0]}")
        return candidates[0]
    console.print(message)
    for index, path in enumerate(candidates, start=1):
        console.print(f"  {index}) {path}")
    raw = ask_text("Pilih nomor folder", default=str(default_index))
    try:
        selected = int(raw)
    except ValueError:
        selected = default_index
    selected = max(1, min(len(candidates), selected))
    return candidates[selected - 1]


def prompt_main_action() -> str:
    paths = get_project_paths()
    console.print("\n[bold cyan]yt-project interactive mode[/bold cyan]")
    console.print(f"Root: [white]{paths.root}[/white]")
    console.print(f"Assets: [white]{paths.assets}[/white]")
    console.print(f"Result: [white]{paths.result}[/white]")
    console.print("")
    console.print("1) Download single")
    console.print("2) Bulk download (MP3 satu folder)")
    console.print("3) Add footage")
    console.print("4) List footage")
    console.print("5) Merge audio + footage")
    console.print("6) Show config")
    console.print("7) Scrape chart list to txt")
    console.print("8) Scrape chart lalu bulk download")
    console.print("9) Start accounts UI server")
    console.print("10) Stop accounts UI server")
    console.print("0) Exit")
    return ask_choice("Pilih menu", ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"], default="1")

def prompt_download_job() -> dict:
    source_mode = ask_choice("Source input", ["single", "file", "paste"], default="single")
    output_format = ask_choice("Format output", ["mp3", "mp4"], default=DEFAULT_FORMAT)
    batch_name = ask_text("Nama folder job", default=_timestamp("download"))
    quality = ask_text("Quality / preset yt-dlp", default="best")

    if source_mode == "single":
        source = ask_text("URL atau keyword YouTube")
        return {
            "source_mode": source_mode,
            "source": source,
            "format": output_format,
            "quality": quality,
            "batch_name": batch_name,
        }

    if source_mode == "file":
        file_path = ask_path("Path file input", default="input/link-yt.txt", must_exist=True)
        return {
            "source_mode": source_mode,
            "file_path": file_path,
            "format": output_format,
            "quality": quality,
            "batch_name": batch_name,
        }

    sources = parse_input_lines(read_multiline_sources())
    return {
        "source_mode": source_mode,
        "sources": [item.raw for item in sources],
        "format": output_format,
        "quality": quality,
        "batch_name": batch_name,
    }


def prompt_bulk_job() -> dict:
    file_path = ask_path("Path file bulk", default="input/link-yt.txt", must_exist=True)
    output_format = ask_choice("Format output", ["mp3", "mp4"], default=DEFAULT_FORMAT)
    batch_name = ask_text("Nama folder bulk", default=_timestamp("bulk"))
    quality = ask_text("Quality / preset yt-dlp", default="best")
    return {
        "file_path": file_path,
        "format": output_format,
        "quality": quality,
        "batch_name": batch_name,
    }


def prompt_footage_job() -> dict:
    paths = get_project_paths()
    candidates = _discover_media_folders(paths.footage_dir, VIDEO_EXTS)
    if candidates:
        console.print("Pilih folder footage:")
        footage_folder = _pick_numbered_path("Folder footage", candidates)
        return {"paths": [str(footage_folder)], "move": False}
    source_mode = ask_choice("Footage source", ["paste", "list"], default="paste")
    if source_mode == "list":
        source_text = ask_text("Daftar footage (pisahkan koma)")
        paths = [part.strip() for part in source_text.split(",") if part.strip()]
    else:
        paths = read_multiline_sources()
    move = ask_yes_no("Pindahkan file sumber?", default=False)
    return {"paths": paths, "move": move}
def prompt_merge_job() -> dict:
    paths = get_project_paths()
    audio_candidates = _discover_media_folders(paths.audio_dir, AUDIO_EXTS)
    if not audio_candidates:
        audio_candidates = [paths.audio_dir]
    footage_candidates = _discover_media_folders(paths.footage_dir, VIDEO_EXTS)
    if not footage_candidates:
        footage_candidates = [paths.footage_dir]

    console.print("Pilih folder audio / footage via nomor. Kalau cuma satu, auto dipakai.")
    audio_folder = _pick_numbered_path("Folder lagu", audio_candidates)
    footage_folder = _pick_numbered_path("Folder footage", footage_candidates)
    batch_name = ask_text("Nama job/batch", default=_timestamp("merge"))
    track_count = IntPrompt.ask("Jumlah lagu per video", default=20, show_default=True)
    jobs = IntPrompt.ask("Jumlah video/job", default=1, show_default=True)
    preset = ask_choice("Preset ffmpeg", ["ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow"], default=DEFAULT_PRESET)
    return {
        "audio_folder": audio_folder,
        "footage_folder": footage_folder,
        "batch_name": batch_name,
        "track_count": track_count,
        "jobs": jobs,
        "output": None,
        "preset": preset,
    }


def prompt_show_config() -> None:
    paths = get_project_paths()
    console.print(paths)


def prompt_scrape_job() -> dict:
    console.print("Masukkan URL chart per baris. Kosongkan satu baris untuk selesai.")
    urls = read_multiline_sources()
    output = ask_path("Path txt output", default="input/link-yt-scraped.txt")
    return {"urls": urls, "output": output}


def prompt_chart_bulk_job() -> dict:
    console.print("Masukkan URL chart per baris. Kosongkan satu baris untuk selesai.")
    urls = read_multiline_sources()
    output = ask_path("Path txt output", default="input/link-yt-scraped.txt")
    download_format = ask_choice("Format output download", ["mp3", "mp4"], default=DEFAULT_FORMAT)
    batch_name = ask_text("Nama folder bulk", default=_timestamp("chart-bulk"))
    quality = ask_text("Quality / preset yt-dlp", default="best")
    limit_text = ask_text("Limit item chart (kosongkan untuk semua)", default="")
    limit = int(limit_text) if limit_text.strip() else None
    return {
        "urls": urls,
        "output": output,
        "download_format": download_format,
        "batch_name": batch_name,
        "quality": quality,
        "limit": limit,
    }

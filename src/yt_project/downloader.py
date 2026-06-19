from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import json
import os
import shlex
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime
from typing import Iterable

from .account_manager import AccountStore
from .config import ProjectPaths, ensure_project_dirs
from .discord_notify import DiscordNotifier
from .env import load_project_env
from .input_parser import SourceItem, classify_source, load_sources_from_file
from .organizer import build_mp3_batch, build_mp4_batch, renumber_media_files
from .progress import job_line, section, step_line, total_line

MEDIA_EXTS = {".mp3", ".m4a", ".aac", ".wav", ".flac", ".mp4", ".mkv", ".mov", ".webm", ".m4v"}


@dataclass(frozen=True)
class DownloadResult:
    source: SourceItem
    output_path: Path
    success: bool
    stderr: str = ""


@lru_cache(maxsize=1)
def resolve_yt_dlp_runner() -> list[str]:
    executable = shutil.which("yt-dlp")
    if executable:
        return [executable]

    local_venv_python = Path(__file__).resolve().parents[2] / ".venv" / "bin" / "python"
    if local_venv_python.exists():
        return [str(local_venv_python), "-m", "yt_dlp"]

    return [sys.executable, "-m", "yt_dlp"]


@lru_cache(maxsize=1)
def _resolve_node_path() -> str | None:
    """Find the Node.js binary for yt-dlp-ejs JS challenge solving."""
    for candidate in ["node", "nodejs"]:
        found = shutil.which(candidate)
        if found:
            return found
    return None


def _ytsearch_query(query: str) -> str:
    return f"ytsearch1:{query}"


def _write_run_log(paths: ProjectPaths, batch_name: str, lines: list[str]) -> Path:
    log_dir = paths.result_logs_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{batch_name}.log"
    stamp = datetime.now().isoformat(timespec="seconds")
    existing = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    body = [f"[{stamp}] {line}" for line in lines]
    text = existing + ("\n" if existing and not existing.endswith("\n") else "") + "\n".join(body) + "\n"
    log_path.write_text(text, encoding="utf-8")
    return log_path


def _cmd_text(cmd: list[str]) -> str:
    try:
        return shlex.join(cmd)
    except Exception:
        return " ".join(cmd)


def _probe_command(source: SourceItem) -> list[str]:
    cmd = resolve_yt_dlp_runner() + ["--dump-single-json", "--no-playlist"]
    if source.kind == "keyword":
        cmd.append(_ytsearch_query(source.query or source.raw))
    else:
        cmd.append(source.raw)
    return cmd


def _load_probe_metadata(source: SourceItem, *, project_root: str | Path | None = None, cookies_path: str | Path | None = None) -> dict | None:
    try:
        probe_cookies = cookies_path
        if probe_cookies is None and project_root is not None:
            probe_cookies = AccountStore(project_root=project_root).resolve_cookies_path()
        proc = subprocess.run(
            build_yt_dlp_command(
                source,
                "%(id)s.%(ext)s",
                output_format="mp4",
                quality="best",
                cookies_path=probe_cookies,
                probe_only=True,
            ) + ["--dump-single-json", "--no-playlist"],
            capture_output=True,
            text=True,
        )
    except Exception:
        return None
    if proc.returncode != 0:
        return None
    payload = getattr(proc, "stdout", "").strip()
    if not payload:
        return None
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        return None


def build_yt_dlp_command(
    source: SourceItem,
    output_path_template: str,
    output_format: str,
    quality: str = "best",
    *,
    cookies_path: str | Path | None = None,
    project_root: str | Path | None = None,
    probe_only: bool = False,
) -> list[str]:
    node_path = _resolve_node_path()
    cmd = resolve_yt_dlp_runner() + [
        "--no-progress", "--newline", "--write-info-json",
        "-o", output_path_template,
    ]
    if node_path:
        cmd += ["--js-runtimes", f"node:{node_path}"]
    configured_cookies = cookies_path
    if configured_cookies is None and project_root is not None:
        configured_cookies = AccountStore(project_root=project_root).resolve_cookies_path()
    if configured_cookies:
        cookie_file = Path(configured_cookies).expanduser().resolve()
        if cookie_file.exists():
            cmd += ["--cookies", str(cookie_file)]
    if not probe_only:
        if output_format == "mp3":
            cmd += ["-x", "--audio-format", "mp3", "--audio-quality", quality]
        elif output_format == "mp4":
            cmd += ["-f", quality]
        else:
            raise ValueError("output_format must be mp3 or mp4")

    if source.kind == "keyword":
        cmd.append(_ytsearch_query(source.query or source.raw))
    else:
        cmd.append(source.raw)
    return cmd


def _new_media_files(directory: Path, before: set[Path]) -> list[Path]:
    return sorted(
        [p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in MEDIA_EXTS and p not in before]
    )


def download_one(
    source_text: str,
    paths: ProjectPaths,
    output_format: str = "mp3",
    quality: str = "best",
    batch_name: str | None = None,
    renumber_output: bool = True,
    notifier: DiscordNotifier | None = None,
) -> DownloadResult:
    ensure_project_dirs(paths)
    source = classify_source(source_text)
    if source is None:
        raise ValueError("empty or comment source")

    if notifier is not None:
        notifier.send(f"▶️ Mulai download {source.kind}: {source.raw}")
    if output_format == "mp3":
        batch = build_mp3_batch(paths, batch_name=batch_name)
    else:
        batch = build_mp4_batch(paths, batch_name=batch_name, source_type=source.subtype or "mixed")

    existing_files = {p for p in batch.files_dir.iterdir()} if batch.files_dir.exists() else set()
    template = str(batch.files_dir / "%(id)s.%(ext)s")
    cmd = build_yt_dlp_command(
        source,
        template,
        output_format=output_format,
        quality=quality,
        project_root=paths.root,
    )
    print(_bulk_line(f"download {source.kind}", 0, f"mulai: {source.raw}"))
    print(_bulk_line(f"download {source.kind}", 10, f"jalankan yt-dlp untuk {output_format.upper()}"))

    proc = subprocess.run(cmd, capture_output=True, text=True)

    if proc.returncode == 0:
        metadata = _load_probe_metadata(source, project_root=paths.root)
        if metadata:
            for media_file in _new_media_files(batch.files_dir, existing_files):
                info_path = media_file.with_suffix(".info.json")
                info_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        if renumber_output:
            renumber_media_files(batch.files_dir)
        if notifier is not None:
            notifier.send(f"✅ Selesai: {source.raw}")
        print(_bulk_line(f"download {source.kind}", 100, f"selesai: {source.raw}"))
        _write_run_log(
            paths,
            batch.batch_name,
            [
                section("Download single"),
                f"Source: {source.raw}",
                f"Format: {output_format}",
                f"Quality: {quality}",
                f"Status: selesai",
                f"Folder hasil: {batch.files_dir}",
            ],
        )
    else:
        if notifier is not None:
            notifier.send(f"❌ Gagal: {source.raw}\n{proc.stderr[:1200]}")
        print(_bulk_line(f"download {source.kind}", 100, f"gagal: {source.raw}"))
        if proc.stderr:
            print(proc.stderr[:1200])
        _write_run_log(
            paths,
            batch.batch_name,
            [
                section("Download single"),
                f"Source: {source.raw}",
                f"Format: {output_format}",
                f"Quality: {quality}",
                f"Status: gagal",
                f"Folder hasil: {batch.files_dir}",
                f"Error: {proc.stderr[:2000]}",
            ],
        )

    return DownloadResult(source=source, output_path=batch.files_dir, success=proc.returncode == 0, stderr=proc.stderr)


def _resolve_bulk_batch_name(batch_name: str | None, file_path: str | Path | None = None) -> str:
    if batch_name:
        return batch_name
    if file_path is not None:
        stem = Path(file_path).stem.strip()
        if stem:
            return stem
    return "bulk-job"


def _bulk_log_path(paths: ProjectPaths, batch_name: str) -> Path:
    return paths.result_logs_dir / f"{batch_name}.log"


def _append_bulk_log(paths: ProjectPaths, batch_name: str, line: str) -> Path:
    log_path = _bulk_log_path(paths, batch_name)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(line.rstrip() + "\n")
    return log_path


def _bulk_emit(paths: ProjectPaths, batch_name: str, line: str) -> Path:
    print(line, flush=True)
    return _append_bulk_log(paths, batch_name, line)


def _bulk_line(label: str, percent: int, text: str) -> str:
    return f"# === {label} | {percent:>3}% | {text}"


def _bulk_pct(current: int, total: int) -> int:
    if total <= 0:
        return 0
    return int((current / total) * 100)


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


def download_batch(
    sources: Iterable[str],
    paths: ProjectPaths,
    output_format: str = "mp3",
    quality: str = "best",
    batch_name: str | None = None,
) -> list[DownloadResult]:
    results: list[DownloadResult] = []
    touched_dirs: set[Path] = set()
    shared_batch_name = _resolve_bulk_batch_name(batch_name)
    source_list = [raw for raw in sources if classify_source(raw) is not None]
    total = len(source_list)
    completed = 0
    log_path = _bulk_emit(paths, shared_batch_name, _bulk_line(f"bulk {shared_batch_name}", 0, f"mulai {total} item | format {output_format.upper()} | quality {quality}"))
    _send_discord_message(f"yt-project bulk start: {shared_batch_name} | {total} item(s) | format={output_format}")

    for index, raw in enumerate(source_list, start=1):
        _bulk_emit(paths, shared_batch_name, _bulk_line(f"bulk {shared_batch_name}", _bulk_pct(index - 1, total), f"mulai item {index}/{total}: {raw}"))
        result = download_one(
            raw,
            paths,
            output_format=output_format,
            quality=quality,
            batch_name=shared_batch_name,
            renumber_output=False,
        )
        results.append(result)
        completed += 1
        pct = _bulk_pct(completed, total)
        if result.success:
            touched_dirs.add(result.output_path)
            _bulk_emit(paths, shared_batch_name, _bulk_line(f"bulk {shared_batch_name}", pct, f"jadi item {index}/{total}: {result.source.raw}"))
        else:
            err = (result.stderr or "").strip()
            _bulk_emit(paths, shared_batch_name, _bulk_line(f"bulk {shared_batch_name}", pct, f"gagal item {index}/{total}: {result.source.raw}"))
            if err:
                _bulk_emit(paths, shared_batch_name, _bulk_line(f"bulk {shared_batch_name}", pct, f"catatan: {err[:1200].replace(chr(10), ' | ')}"))
        _bulk_emit(paths, shared_batch_name, _bulk_line(f"bulk {shared_batch_name}", pct, f"progres {completed}/{total}"))
        _send_discord_message(f"yt-project bulk progress: {completed}/{total} | last={'ok' if result.success else 'fail'} | {result.source.raw}")

    for directory in touched_dirs:
        renumber_media_files(directory)
        _bulk_emit(paths, shared_batch_name, _bulk_line(f"bulk {shared_batch_name}", 95, f"rapikan nama file di {directory.name}"))

    failed = [r for r in results if not r.success]
    summary_lines = [
        f"batch={shared_batch_name}",
        f"format={output_format}",
        f"quality={quality}",
        f"total={total}",
        f"failed={len(failed)}",
    ]
    for idx, item in enumerate(results, start=1):
        summary_lines.append(
            f"[{idx}/{total}] {'OK' if item.success else 'FAIL'} {item.source.raw}"
        )
        if not item.success and item.stderr:
            summary_lines.append(item.stderr[:2000])
    log_dir = paths.result_logs_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write("\n".join(summary_lines) + "\n")
    _bulk_emit(paths, shared_batch_name, _bulk_line(f"bulk {shared_batch_name}", 100, f"selesai {len(results)} item | gagal {len(failed)} | log {log_path}"))
    _send_discord_message(f"yt-project bulk done: {shared_batch_name} | total={total} | failed={len(failed)}")
    return results

def download_from_file(
    file_path: str | Path,
    paths: ProjectPaths,
    output_format: str = "mp3",
    quality: str = "best",
    batch_name: str | None = None,
) -> list[DownloadResult]:
    sources = load_sources_from_file(file_path)
    resolved_batch_name = _resolve_bulk_batch_name(batch_name, file_path=file_path)
    return download_batch(
        [s.raw for s in sources],
        paths,
        output_format=output_format,
        quality=quality,
        batch_name=resolved_batch_name,
    )

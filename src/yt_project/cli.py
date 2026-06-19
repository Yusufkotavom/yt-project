
from __future__ import annotations

import argparse
import os
import signal
import subprocess
from pathlib import Path

from .chart_scraper import write_chart_txt
from .composer import compose_video, compose_video_batch
from .config import DEFAULT_PRESET, ensure_project_dirs, get_project_paths
from .downloader import download_batch, download_from_file, download_one
from .env import load_project_env
from .footage import add_footage, discover_footage
from .input_parser import load_sources_from_file
from .interactive import (
    prompt_bulk_job,
    prompt_chart_bulk_job,
    prompt_download_job,
    prompt_footage_job,
    prompt_main_action,
    prompt_merge_job,
    prompt_scrape_job,
    prompt_show_config,
)



def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="yt", description="yt-project CLI")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("interactive", help="Interactive main menu")

    p_download = sub.add_parser("download", help="Download single URL/keyword or file/paste input")
    p_download.add_argument("source", nargs="?", help="URL atau keyword YouTube")
    p_download.add_argument("--format", "-f", choices=["mp3", "mp4"], default=None)
    p_download.add_argument("--quality", default=None)
    p_download.add_argument("--batch-name", default=None)
    p_download.add_argument("--file", type=Path, default=None, help="File input bila source_mode=file")
    p_download.add_argument("--paste", action="store_true", help="Baca source dari input multiline via prompt")

    p_bulk = sub.add_parser("bulk", help="Download many sources from file into one MP3 folder")
    p_bulk.add_argument("--file", type=Path, default=None)
    p_bulk.add_argument("--format", "-f", choices=["mp3", "mp4"], default=None)
    p_bulk.add_argument("--quality", default=None)
    p_bulk.add_argument("--batch-name", default=None)

    p_scrape = sub.add_parser("scrape", help="Scrape chart pages into a txt source list")
    p_scrape.add_argument("urls", nargs="*", help="Chart URLs to scrape")
    p_scrape.add_argument("--file", type=Path, default=None, help="File berisi daftar URL chart")
    p_scrape.add_argument("--output", type=Path, default=None, help="Path txt output")

    p_chart_bulk = sub.add_parser("chart-bulk", help="Scrape chart pages lalu bulk download hasilnya")
    p_chart_bulk.add_argument("urls", nargs="*", help="Chart URLs to scrape")
    p_chart_bulk.add_argument("--file", type=Path, default=None, help="File berisi daftar URL chart")
    p_chart_bulk.add_argument("--output", type=Path, default=None, help="Path txt output")
    p_chart_bulk.add_argument("--mode", choices=["auto", "url", "keyword"], default="auto")
    p_chart_bulk.add_argument("--download-format", choices=["mp3", "mp4"], default="mp3")
    p_chart_bulk.add_argument("--quality", default="best")
    p_chart_bulk.add_argument("--batch-name", default=None)
    p_chart_bulk.add_argument("--limit", type=int, default=None)

    p_footage = sub.add_parser("footage", help="Footage management")
    fsub = p_footage.add_subparsers(dest="footage_command")
    p_footage_add = fsub.add_parser("add", help="Add footage files")
    p_footage_add.add_argument("paths", nargs="*")
    p_footage_add.add_argument("--move", action="store_true")
    fsub.add_parser("list", help="List footage files")

    p_video = sub.add_parser("video", help="Video composition")
    vsub = p_video.add_subparsers(dest="video_command")
    p_merge = vsub.add_parser("merge", help="Merge audio + footage")
    p_merge.add_argument("--audio-folder", type=Path, default=None)
    p_merge.add_argument("--footage-folder", type=Path, default=None)
    p_merge.add_argument("--output", type=Path, default=None)
    p_merge.add_argument("--batch-name", default=None)
    p_merge.add_argument("--track-count", type=int, default=20)
    p_merge.add_argument("--jobs", type=int, default=1)
    p_merge.add_argument("--preset", default=None)

    p_config = sub.add_parser("config", help="Show config")
    csub = p_config.add_subparsers(dest="config_command")
    csub.add_parser("show", help="Show current project paths")

    p_accounts_ui = sub.add_parser("accounts-ui", help="Run local web UI for YouTube direct account management")
    p_accounts_ui.add_argument("--host", default="0.0.0.0")
    p_accounts_ui.add_argument("--port", type=int, default=8787)
    p_accounts_ui.add_argument("--public-base-url", default=None, help="Public HTTPS base URL for the UI, e.g. https://yt.webidn.eu.org")
    p_accounts_ui.add_argument("--oauth-redirect-uri", default="http://localhost", help="Exact OAuth redirect URI sent to Google. Default keeps installed-app login compatible.")

    return parser


def _run_download_from_args(args, paths) -> int:
    if args.source is None and not args.file and not args.paste:
        payload = prompt_download_job()
        if payload["source_mode"] == "single":
            result = download_one(
                payload["source"],
                paths,
                output_format=payload["format"],
                quality=payload["quality"],
                batch_name=payload["batch_name"],
            )
            print(f"OK {result.source.kind}: {result.source.raw}")
            return 0 if result.success else 1
        if payload["source_mode"] == "file":
            results = download_from_file(
                payload["file_path"],
                paths,
                output_format=payload["format"],
                quality=payload["quality"],
                batch_name=payload["batch_name"],
            )
        else:
            results = download_batch(
                payload["sources"],
                paths,
                output_format=payload["format"],
                quality=payload["quality"],
                batch_name=payload["batch_name"],
            )
        failed = [r for r in results if not r.success]
        print(f"Processed {len(results)} item(s); failed={len(failed)}")
        return 1 if failed else 0

    if args.file is not None:
        results = download_from_file(
            args.file,
            paths,
            output_format=args.format or "mp3",
            quality=args.quality or "best",
            batch_name=args.batch_name,
        )
        failed = [r for r in results if not r.success]
        print(f"Processed {len(results)} item(s); failed={len(failed)}")
        return 1 if failed else 0

    if args.paste:
        payload = prompt_download_job()
        results = download_batch(
            payload.get("sources", []),
            paths,
            output_format=payload["format"],
            quality=payload["quality"],
            batch_name=payload["batch_name"],
        )
        failed = [r for r in results if not r.success]
        print(f"Processed {len(results)} item(s); failed={len(failed)}")
        return 1 if failed else 0

    if args.source is None:
        raise SystemExit("download: source is required unless using --file or --paste")

    result = download_one(
        args.source,
        paths,
        output_format=args.format or "mp3",
        quality=args.quality or "best",
        batch_name=args.batch_name,
    )
    if result.success:
        print(f"OK {result.source.kind}: {result.source.raw}")
        return 0
    print(f"FAIL {result.source.raw}\n{result.stderr}")
    return 1

def _run_bulk_from_args(args, paths) -> int:
    if args.file is None:
        payload = prompt_bulk_job()
    else:
        payload = {
            "file_path": args.file,
            "format": args.format or "mp3",
            "quality": args.quality or "best",
            "batch_name": args.batch_name or "bulk-job",
        }
    results = download_from_file(
        payload["file_path"],
        paths,
        output_format=payload["format"],
        quality=payload["quality"],
        batch_name=payload["batch_name"],
    )
    failed = [r for r in results if not r.success]
    print(f"Processed {len(results)} item(s); failed={len(failed)}")
    return 1 if failed else 0


def _collect_chart_urls(args) -> list[str]:
    urls = list(getattr(args, "urls", []) or [])
    chart_file = getattr(args, "file", None)
    if chart_file is not None:
        urls.extend(
            [line.strip() for line in chart_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        )
    return urls


def _run_scrape_from_args(args, paths) -> int:
    if args.file is None and not args.urls:
        payload = prompt_scrape_job()
        urls = payload["urls"]
        output = payload["output"]
    else:
        urls = list(args.urls)
        if args.file is not None:
            urls.extend(
                [line.strip() for line in args.file.read_text(encoding="utf-8").splitlines() if line.strip()]
            )
        output = args.output or (paths.input / "link-yt-scraped.txt")

    if not urls:
        raise SystemExit("scrape: provide at least one URL")

    written = write_chart_txt(urls, output, mode="auto")
    count = sum(1 for line in written.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))
    print(f"Scraped {count} item(s) -> {written}")
    return 0


def _run_chart_bulk_from_args(args, paths) -> int:
    urls = _collect_chart_urls(args)
    if not urls:
        raise SystemExit("chart-bulk: provide at least one chart URL")

    output = args.output or (paths.input / "link-yt-scraped.txt")
    written = write_chart_txt(urls, output, mode=args.mode, limit=args.limit)
    count = sum(1 for line in written.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))
    print(f"Scraped {count} item(s) -> {written}")

    results = download_from_file(
        written,
        paths,
        output_format=args.download_format,
        quality=args.quality,
        batch_name=args.batch_name,
    )
    failed = [r for r in results if not r.success]
    print(f"Downloaded {len(results)} item(s); failed={len(failed)}")
    return 1 if failed else 0


def _run_footage_from_args(args, paths) -> int:
    if args.footage_command == "add":
        if not args.paths:
            payload = prompt_footage_job()
            paths_to_add = payload["paths"]
            move = payload["move"]
        else:
            paths_to_add = args.paths
            move = args.move
        copied = add_footage(paths, paths_to_add, move=move)
        print(f"Added {len(copied)} footage file(s)")
        return 0

    if args.footage_command == "list":
        items = discover_footage(paths)
        for item in items:
            print(item.name)
        print(f"Total: {len(items)}")
        return 0

    return 0


def _run_video_from_args(args, paths) -> int:
    if args.video_command != "merge":
        return 0

    if args.audio_folder is None or args.footage_folder is None or args.preset is None:
        payload = prompt_merge_job()
        audio_folder = payload["audio_folder"]
        footage_folder = payload["footage_folder"]
        output = payload["output"]
        preset = payload["preset"]
        batch_name = payload["batch_name"]
        track_count = payload["track_count"]
        jobs = payload["jobs"]
    else:
        audio_folder = args.audio_folder
        footage_folder = args.footage_folder
        output = args.output
        preset = args.preset or DEFAULT_PRESET
        batch_name = args.batch_name or "merge-job"
        track_count = max(1, args.track_count or 20)
        jobs = max(1, args.jobs or 1)

    total = max(1, jobs)
    if total > 1:
        if output is None:
            output_dir = paths.result_merged / batch_name
        else:
            output_dir = output.with_suffix("") if output.suffix else output
        result = compose_video_batch(
            audio_folder,
            footage_folder,
            output_dir,
            workdir=paths.temp / "render-work",
            preset=preset,
            track_count=track_count,
            batch_name=batch_name,
            job_count=total,
            paths=paths,
        )
        print(f"Ringkasan: {len(result.runs)}/{total} video selesai")
        print(f"Log: {result.log_path}")
        return 0 if len(result.runs) == total else 1

    target = output or (paths.result_merged / f"{batch_name}.mp4")
    plan = compose_video(
        audio_folder,
        footage_folder,
        target,
        workdir=paths.temp / "render-work",
        preset=preset,
        track_count=track_count,
        batch_name=batch_name,
        paths=paths,
    )
    print(f"Selesai: {plan.output}")
    print(f"Ringkas: {len(plan.audio_inputs)} lagu | footage {plan.footage_input.name} | durasi {plan.duration:.2f} detik")
    if plan.render_dir is not None:
        print(f"Render package: {plan.render_dir}")
    if plan.thumbnail_path is not None:
        print(f"Thumbnail: {plan.thumbnail_path}")
    print(f"Log: {paths.result_logs_dir / f'{batch_name}.log'}")
    return 0


def _run_accounts_ui(args, paths) -> int:
    import uvicorn

    from .accounts_ui import create_app

    app = create_app(
        project_root=paths.root,
        public_base_url=args.public_base_url,
        oauth_redirect_uri=args.oauth_redirect_uri,
    )
    print(f"Accounts UI running at http://{args.host}:{args.port}")
    if args.public_base_url:
        print(f"Public UI base URL: {args.public_base_url}")
    if args.oauth_redirect_uri:
        print(f"OAuth redirect URI: {args.oauth_redirect_uri}")
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def _accounts_ui_pid_file(paths) -> Path:
    return paths.root / "env" / "accounts-ui.pid"


def _start_accounts_ui_server(paths) -> int:
    pid_file = _accounts_ui_pid_file(paths)
    if pid_file.exists():
        try:
            pid = int(pid_file.read_text(encoding="utf-8").strip())
            os.kill(pid, 0)
            print(f"Accounts UI sudah berjalan (pid={pid}).")
            return 0
        except Exception:
            pid_file.unlink(missing_ok=True)
    cmd = [
        str(paths.root / ".venv" / "bin" / "python"),
        "-m",
        "yt_project",
        "accounts-ui",
        "--host",
        "0.0.0.0",
        "--port",
        "8787",
        "--oauth-redirect-uri",
        "http://localhost",
    ]
    public_base = os.getenv("YT_PUBLIC_BASE_URL", "https://yt.webidn.eu.org").strip()
    if public_base:
        cmd.extend(["--public-base-url", public_base])
    proc = subprocess.Popen(
        cmd,
        cwd=str(paths.root),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    pid_file.parent.mkdir(parents=True, exist_ok=True)
    pid_file.write_text(f"{proc.pid}\n", encoding="utf-8")
    print(f"Accounts UI started (pid={proc.pid}) di 0.0.0.0:8787")
    return 0


def _stop_accounts_ui_server(paths) -> int:
    pid_file = _accounts_ui_pid_file(paths)
    if not pid_file.exists():
        print("Accounts UI belum berjalan.")
        return 0
    try:
        pid = int(pid_file.read_text(encoding="utf-8").strip())
        os.kill(pid, signal.SIGTERM)
        print(f"Accounts UI dihentikan (pid={pid}).")
    except ProcessLookupError:
        print("Accounts UI tidak ditemukan, membersihkan pid file lama.")
    finally:
        pid_file.unlink(missing_ok=True)
    return 0


def _run_interactive(paths) -> int:
    while True:
        choice = prompt_main_action()
        if choice == "1":
            code = _run_download_from_args(argparse.Namespace(source=None, file=None, paste=False, format=None, quality=None, batch_name=None), paths)
            print(f"Job selesai (code={code}).")
            continue
        if choice == "2":
            code = _run_bulk_from_args(argparse.Namespace(file=None, format=None, quality=None, batch_name=None), paths)
            print(f"Job selesai (code={code}).")
            continue
        if choice == "3":
            code = _run_footage_from_args(argparse.Namespace(footage_command="add", paths=[], move=False), paths)
            print(f"Job selesai (code={code}).")
            continue
        if choice == "4":
            code = _run_footage_from_args(argparse.Namespace(footage_command="list"), paths)
            print(f"Job selesai (code={code}).")
            continue
        if choice == "5":
            code = _run_video_from_args(argparse.Namespace(video_command="merge", audio_folder=None, footage_folder=None, output=None, preset=None), paths)
            print(f"Job selesai (code={code}).")
            continue
        if choice == "6":
            prompt_show_config()
            continue
        if choice == "7":
            payload = prompt_scrape_job()
            written = write_chart_txt(payload["urls"], payload["output"], mode="auto")
            count = sum(1 for line in written.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))
            print(f"Scraped {count} item(s) -> {written}")
            continue
        if choice == "8":
            payload = prompt_chart_bulk_job()
            written = write_chart_txt(payload["urls"], payload["output"], mode="auto", limit=payload["limit"])
            count = sum(1 for line in written.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))
            print(f"Scraped {count} item(s) -> {written}")
            results = download_from_file(
                written,
                paths,
                output_format=payload["download_format"],
                quality=payload["quality"],
                batch_name=payload["batch_name"],
            )
            failed = [r for r in results if not r.success]
            print(f"Downloaded {len(results)} item(s); failed={len(failed)}")
            continue
        if choice == "9":
            code = _start_accounts_ui_server(paths)
            print(f"Job selesai (code={code}).")
            continue
        if choice == "10":
            code = _stop_accounts_ui_server(paths)
            print(f"Job selesai (code={code}).")
            continue
        if choice == "0":
            return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    load_project_env()
    paths = get_project_paths()
    ensure_project_dirs(paths)

    if args.command is None or args.command == "interactive":
        return _run_interactive(paths)

    if args.command == "download":
        return _run_download_from_args(args, paths)

    if args.command == "bulk":
        return _run_bulk_from_args(args, paths)

    if args.command == "chart-bulk":
        return _run_chart_bulk_from_args(args, paths)

    if args.command == "footage":
        return _run_footage_from_args(args, paths)

    if args.command == "video":
        return _run_video_from_args(args, paths)

    if args.command == "scrape":
        return _run_scrape_from_args(args, paths)

    if args.command == "config" and args.config_command == "show":
        prompt_show_config()
        return 0

    if args.command == "accounts-ui":
        return _run_accounts_ui(args, paths)

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

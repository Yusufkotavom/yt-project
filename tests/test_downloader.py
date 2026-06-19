from pathlib import Path
import sys

from yt_project.downloader import build_yt_dlp_command, download_batch, download_from_file, download_one, resolve_yt_dlp_runner, DownloadResult
from yt_project.input_parser import SourceItem
from yt_project.config import get_project_paths, ensure_project_dirs


def test_resolve_yt_dlp_runner_prefers_executable(monkeypatch):
    resolve_yt_dlp_runner.cache_clear()
    monkeypatch.setattr("yt_project.downloader.shutil.which", lambda name: "/usr/bin/yt-dlp" if name == "yt-dlp" else None)
    assert resolve_yt_dlp_runner() == ["/usr/bin/yt-dlp"]


def test_resolve_yt_dlp_runner_falls_back_to_module(monkeypatch):
    resolve_yt_dlp_runner.cache_clear()
    monkeypatch.setattr("yt_project.downloader.shutil.which", lambda name: None)
    expected = [str(Path(__file__).resolve().parents[1] / ".venv" / "bin" / "python"), "-m", "yt_dlp"]
    assert resolve_yt_dlp_runner() == expected


def test_build_yt_dlp_command_uses_keyword_search(monkeypatch):
    resolve_yt_dlp_runner.cache_clear()
    monkeypatch.setattr("yt_project.downloader.shutil.which", lambda name: None)
    source = SourceItem(raw="Gigi 11 Januari", kind="keyword", subtype=None, query="Gigi 11 Januari")
    cmd = build_yt_dlp_command(source, "out/%(title)s.%(ext)s", output_format="mp3", quality="best")
    assert cmd[:3] == [str(Path(__file__).resolve().parents[1] / ".venv" / "bin" / "python"), "-m", "yt_dlp"]
    assert "ytsearch1:Gigi 11 Januari" in cmd


def test_build_yt_dlp_command_uses_explicit_cookies_file(monkeypatch, tmp_path: Path):
    resolve_yt_dlp_runner.cache_clear()
    monkeypatch.setattr("yt_project.downloader.shutil.which", lambda name: None)
    source = SourceItem(raw="https://www.youtube.com/watch?v=abc123", kind="url", subtype="video", query=None)
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")

    cmd = build_yt_dlp_command(
        source,
        "out/%(title)s.%(ext)s",
        output_format="mp3",
        quality="best",
        cookies_path=cookies,
    )

    assert "--cookies" in cmd
    assert str(cookies) in cmd


def test_build_yt_dlp_command_uses_default_cookies_from_account_store(monkeypatch, tmp_path: Path):
    from yt_project.account_manager import AccountStore

    resolve_yt_dlp_runner.cache_clear()
    monkeypatch.setattr("yt_project.downloader.shutil.which", lambda name: None)
    monkeypatch.delenv("YT_COOKIES_PATH", raising=False)
    source = SourceItem(raw="https://www.youtube.com/watch?v=abc123", kind="url", subtype="video", query=None)
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    AccountStore(project_root=tmp_path).set_default_cookies_path(cookies)

    cmd = build_yt_dlp_command(
        source,
        "out/%(title)s.%(ext)s",
        output_format="mp3",
        quality="best",
        project_root=tmp_path,
    )

    assert "--cookies" in cmd
    assert str(cookies) in cmd


def test_build_yt_dlp_command_uses_cookies_path_from_env(monkeypatch, tmp_path: Path):
    resolve_yt_dlp_runner.cache_clear()
    monkeypatch.setattr("yt_project.downloader.shutil.which", lambda name: None)
    source = SourceItem(raw="https://www.youtube.com/watch?v=abc123", kind="url", subtype="video", query=None)
    cookies = tmp_path / "cookies-env.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    monkeypatch.setenv("YT_COOKIES_PATH", str(cookies))

    cmd = build_yt_dlp_command(
        source,
        "out/%(title)s.%(ext)s",
        output_format="mp3",
        quality="best",
        project_root=tmp_path,
    )

    assert "--cookies" in cmd
    assert str(cookies) in cmd




def test_download_one_normalizes_music_filename(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("yt_project.downloader.shutil.which", lambda name: None)

    class DummyProc:
        def __init__(self, returncode=0, stdout="", stderr=""):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = stderr

    calls = []

    def fake_run(cmd, capture_output=False, text=False, check=False):
        calls.append(cmd)
        if "--dump-single-json" in cmd:
            return DummyProc(stdout='{"artist": "Gigi", "title": "Gigi - 11 Januari - Official Lyric Video"}')
        if "-o" in cmd:
            return DummyProc()
        raise AssertionError(f"unexpected command: {cmd}")

    monkeypatch.setattr("yt_project.downloader.subprocess.run", fake_run)

    paths = get_project_paths(tmp_path)
    ensure_project_dirs(paths)
    result = download_one("https://www.youtube.com/watch?v=g4J1OM2UjQc", paths, output_format="mp3", batch_name="bulk-a")

    assert result.success is True
    assert result.output_path == paths.assets_youtube_audio_dir / "bulk-a"
    assert any("bulk-a" in str(cmd) for cmd in calls)


def test_download_batch_emits_progress_and_writes_log(monkeypatch, tmp_path: Path, capsys):
    paths = get_project_paths(tmp_path)
    ensure_project_dirs(paths)
    monkeypatch.setattr("yt_project.downloader._send_discord_message", lambda *args, **kwargs: False)
    monkeypatch.setattr("yt_project.downloader.renumber_media_files", lambda directory: None)

    def fake_download_one(raw, paths, output_format="mp3", quality="best", batch_name=None, renumber_output=True):
        success = raw != "bad"
        return DownloadResult(
            source=SourceItem(raw=raw, kind="keyword", subtype=None, query=raw),
            output_path=paths.assets_youtube_audio_dir / (batch_name or "bulk-job"),
            success=success,
            stderr="boom" if not success else "",
        )

    monkeypatch.setattr("yt_project.downloader.download_one", fake_download_one)

    results = download_batch(["alpha", "bad"], paths, output_format="mp3", batch_name="log-demo")
    out = capsys.readouterr().out

    assert len(results) == 2
    assert "# === bulk log-demo |   0% | mulai 2 item | format MP3 | quality best" in out
    assert "# === bulk log-demo |   0% | mulai item 1/2: alpha" in out
    assert "gagal item 2/2: bad" in out
    assert "progres 2/2" in out
    assert "# === bulk log-demo | 100% | selesai 2 item | gagal 1" in out

    log_path = paths.result_logs_dir / "log-demo.log"
    assert log_path.exists()
    log_text = log_path.read_text(encoding="utf-8")
    assert "mulai item 1/2: alpha" in log_text
    assert "gagal item 2/2: bad" in log_text
    assert "catatan: boom" in log_text
    assert "failed=1" in log_text


def test_download_from_file_uses_one_shared_mp3_folder(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("yt_project.downloader.shutil.which", lambda name: None)

    calls = {}

    def fake_download_batch(sources, paths, output_format="mp3", quality="best", batch_name=None):
        calls["sources"] = list(sources)
        calls["paths"] = paths
        calls["output_format"] = output_format
        calls["quality"] = quality
        calls["batch_name"] = batch_name
        return ["ok"] * len(calls["sources"])

    monkeypatch.setattr("yt_project.downloader.download_batch", fake_download_batch)

    paths = get_project_paths(tmp_path)
    ensure_project_dirs(paths)
    bulk_file = tmp_path / "songs.txt"
    bulk_file.write_text(
        "https://www.youtube.com/watch?v=111\nhttps://www.youtube.com/watch?v=222\n",
        encoding="utf-8",
    )

    result = download_from_file(bulk_file, paths, output_format="mp3")

    assert result == ["ok", "ok"]
    assert calls["sources"] == ["https://www.youtube.com/watch?v=111", "https://www.youtube.com/watch?v=222"]
    assert calls["batch_name"] == "songs"

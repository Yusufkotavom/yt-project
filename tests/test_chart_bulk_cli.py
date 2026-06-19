from pathlib import Path
from types import SimpleNamespace

from yt_project.cli import _run_chart_bulk_from_args
from yt_project.env import load_project_env


def test_load_project_env_reads_project_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("DISCORD_BOT_TOKEN=abc123\nDISCORD_CHANNEL_ID=999\n", encoding="utf-8")
    monkeypatch.delenv("DISCORD_BOT_TOKEN", raising=False)
    monkeypatch.delenv("DISCORD_CHANNEL_ID", raising=False)

    loaded = load_project_env([env_file])

    assert loaded == [env_file]
    assert __import__("os").environ["DISCORD_BOT_TOKEN"] == "abc123"
    assert __import__("os").environ["DISCORD_CHANNEL_ID"] == "999"


def test_chart_bulk_runs_scrape_then_download(monkeypatch, tmp_path: Path):
    calls = {}

    def fake_write_chart_txt(urls, output, mode="auto", timeout=45, limit=None):
        calls["write"] = {
            "urls": list(urls),
            "output": output,
            "mode": mode,
            "limit": limit,
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("Song A\nSong B\n", encoding="utf-8")
        return output

    def fake_download_from_file(file_path, paths, output_format="mp3", quality="best", batch_name=None):
        calls["download"] = {
            "file_path": file_path,
            "paths": paths,
            "output_format": output_format,
            "quality": quality,
            "batch_name": batch_name,
        }
        return [SimpleNamespace(success=True), SimpleNamespace(success=False)]

    monkeypatch.setattr("yt_project.cli.write_chart_txt", fake_write_chart_txt)
    monkeypatch.setattr("yt_project.cli.download_from_file", fake_download_from_file)

    paths = SimpleNamespace(input=tmp_path / "input", root=tmp_path)
    paths.input.mkdir(parents=True, exist_ok=True)
    args = SimpleNamespace(
        urls=["https://tophit.com/chart/top/radio/hits/global/decade"],
        file=None,
        output=None,
        mode="auto",
        download_format="mp3",
        quality="best",
        batch_name="chart-bulk-test",
        limit=5,
    )

    code = _run_chart_bulk_from_args(args, paths)

    assert code == 1
    assert calls["write"]["urls"] == ["https://tophit.com/chart/top/radio/hits/global/decade"]
    assert calls["write"]["mode"] == "auto"
    assert calls["write"]["limit"] == 5
    assert calls["download"]["output_format"] == "mp3"
    assert calls["download"]["batch_name"] == "chart-bulk-test"

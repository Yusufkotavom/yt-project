from __future__ import annotations

from pathlib import Path
import os

from yt_project.env import _candidate_env_paths, load_project_env


def test_load_project_env_applies_values(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("DISCORD_BOT_TOKEN", raising=False)
    monkeypatch.delenv("DISCORD_CHANNEL_ID", raising=False)
    env_file = tmp_path / "yt-project.env"
    env_file.write_text(
        "DISCORD_BOT_TOKEN=test-token\nDISCORD_CHANNEL_ID=1234567890\n",
        encoding="utf-8",
    )

    loaded = load_project_env([env_file])

    assert loaded == [env_file]
    assert Path(env_file).exists()
    assert os.environ["DISCORD_BOT_TOKEN"] == "test-token"
    assert os.environ["DISCORD_CHANNEL_ID"] == "1234567890"


def test_load_project_env_later_files_override_earlier_ones(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("DISCORD_BOT_TOKEN", raising=False)
    first = tmp_path / "first.env"
    second = tmp_path / "second.env"
    first.write_text("DISCORD_BOT_TOKEN=first-token\n", encoding="utf-8")
    second.write_text("DISCORD_BOT_TOKEN=second-token\n", encoding="utf-8")

    loaded = load_project_env([first, second])

    assert loaded == [first, second]
    assert os.environ["DISCORD_BOT_TOKEN"] == "second-token"


def test_candidate_env_paths_include_hermes_env(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("yt_project.env.Path.home", lambda: tmp_path)
    paths = _candidate_env_paths(tmp_path)
    assert tmp_path / ".hermes" / ".env" in paths


def test_candidate_env_paths_include_parent_hermes_env(monkeypatch):
    hermes_home = Path("/home/kotacom/.hermes/profiles/agentcode/home")
    monkeypatch.setattr("yt_project.env.Path.home", lambda: hermes_home)
    paths = _candidate_env_paths(Path("/tmp/project"))
    assert Path("/home/kotacom/.hermes/.env") in paths

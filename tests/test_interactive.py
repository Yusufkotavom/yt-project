from __future__ import annotations

from pathlib import Path

from yt_project.config import get_project_paths
from yt_project.interactive import _pick_numbered_path, prompt_merge_job


def test_pick_numbered_path_auto_selects_single_candidate(tmp_path: Path):
    only = tmp_path / "only-folder"
    only.mkdir()

    selected = _pick_numbered_path("Folder lagu", [only])

    assert selected == only


def test_prompt_merge_job_uses_numbered_selection_and_defaults(monkeypatch, tmp_path: Path):
    paths = get_project_paths(tmp_path)

    audio_a = paths.audio_dir / "01-bulk"
    audio_b = paths.audio_dir / "02-bulk"
    footage_a = paths.footage_dir / "clip-set-a"
    footage_b = paths.footage_dir / "clip-set-b"

    monkeypatch.setattr("yt_project.interactive.get_project_paths", lambda: paths)
    monkeypatch.setattr(
        "yt_project.interactive._discover_media_folders",
        lambda root, exts: [audio_a, audio_b] if root == paths.audio_dir else [footage_a, footage_b],
    )
    monkeypatch.setattr(
        "yt_project.interactive._pick_numbered_path",
        lambda message, candidates, default_index=1: candidates[1] if "lagu" in message else candidates[0],
    )
    monkeypatch.setattr(
        "yt_project.interactive.ask_text",
        lambda message, default=None: "merge-demo" if "Nama job/batch" in message else (default or ""),
    )
    monkeypatch.setattr(
        "yt_project.interactive.ask_choice",
        lambda message, choices, default=None: default or choices[0],
    )
    monkeypatch.setattr("yt_project.interactive.IntPrompt.ask", lambda *args, **kwargs: 20 if "lagu" in args[0] else 1)

    result = prompt_merge_job()

    assert result["audio_folder"] == audio_b
    assert result["footage_folder"] == footage_a
    assert result["batch_name"] == "merge-demo"
    assert result["track_count"] == 20
    assert result["jobs"] == 1
    assert result["output"] is None
    assert result["preset"] == "veryfast"


def test_prompt_merge_job_accepts_arbitrary_numeric_counts(monkeypatch, tmp_path: Path):
    paths = get_project_paths(tmp_path)
    audio = paths.audio_dir / "pack-a"
    footage = paths.footage_dir / "clip-a"

    monkeypatch.setattr("yt_project.interactive.get_project_paths", lambda: paths)
    monkeypatch.setattr(
        "yt_project.interactive._discover_media_folders",
        lambda root, exts: [audio] if root == paths.audio_dir else [footage],
    )
    monkeypatch.setattr("yt_project.interactive._pick_numbered_path", lambda message, candidates, default_index=1: candidates[0])
    monkeypatch.setattr(
        "yt_project.interactive.ask_text",
        lambda message, default=None: {
            "Nama job/batch": "merge-user-choice",
        }.get(message, default or ""),
    )
    monkeypatch.setattr("yt_project.interactive.IntPrompt.ask", lambda *args, **kwargs: 21 if "lagu" in args[0] else 7)
    monkeypatch.setattr("yt_project.interactive.ask_choice", lambda message, choices, default=None: default or choices[0])

    result = prompt_merge_job()

    assert result["track_count"] == 21
    assert result["jobs"] == 7

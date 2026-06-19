from __future__ import annotations

from pathlib import Path

from .config import ProjectConfig


REQUIRED_DIRS = [
    "assets_dir",
    "audio_dir",
    "assets_youtube_audio_dir",
    "assets_epidemic_audio_dir",
    "footage_dir",
    "imports_dir",
    "imports_youtube_video_dir",
    "temp_dir",
    "input_dir",
    "result_dir",
    "result_render_dir",
    "result_merged_dir",
    "result_logs_dir",
]


def ensure_project_dirs(config: ProjectConfig) -> list[Path]:
    created: list[Path] = []
    for attr in REQUIRED_DIRS:
        path = getattr(config, attr)
        path.mkdir(parents=True, exist_ok=True)
        created.append(path)
    return created


def job_dir(base: Path, job_name: str) -> Path:
    safe = "-".join(part for part in job_name.strip().split()) or "job"
    path = base / safe
    path.mkdir(parents=True, exist_ok=True)
    return path

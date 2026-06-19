from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PROJECT_NAME = "yt-project"
DEFAULT_FORMAT = "mp3"
DEFAULT_PRESET = "veryfast"
DEFAULT_VIDEO_HEIGHT = 1080
DEFAULT_VIDEO_WIDTH = 1920
DEFAULT_AUDIO_SAMPLE_RATE = 48000


@dataclass(frozen=True)
class ProjectConfig:
    root: Path

    @property
    def assets_dir(self) -> Path:
        return self.root / "assets"

    @property
    def audio_dir(self) -> Path:
        return self.assets_dir / "audio"

    @property
    def assets_youtube_audio_dir(self) -> Path:
        return self.audio_dir / "youtube"

    @property
    def assets_epidemic_audio_dir(self) -> Path:
        return self.audio_dir / "epidemic"

    @property
    def footage_dir(self) -> Path:
        return self.assets_dir / "footage"

    @property
    def imports_dir(self) -> Path:
        return self.assets_dir / "imports"

    @property
    def imports_youtube_video_dir(self) -> Path:
        return self.imports_dir / "youtube-video"

    @property
    def temp_dir(self) -> Path:
        return self.assets_dir / "temp"

    @property
    def input_dir(self) -> Path:
        return self.root / "input"

    @property
    def result_dir(self) -> Path:
        return self.root / "result"

    @property
    def result_audio_dir(self) -> Path:
        return self.result_dir / "audio"

    @property
    def result_video_dir(self) -> Path:
        return self.result_dir / "video"

    @property
    def result_render_dir(self) -> Path:
        return self.result_dir / "render"

    @property
    def result_merged_dir(self) -> Path:
        return self.result_dir / "merged"

    @property
    def result_logs_dir(self) -> Path:
        return self.result_dir / "logs"

    # Backwards-compatible aliases used by existing modules.
    @property
    def assets(self) -> Path:
        return self.assets_dir

    @property
    def input(self) -> Path:
        return self.input_dir

    @property
    def result(self) -> Path:
        return self.result_dir

    @property
    def mp3(self) -> Path:
        return self.audio_dir

    @property
    def mp4(self) -> Path:
        return self.video_dir

    @property
    def video_dir(self) -> Path:
        return self.result_video_dir

    @property
    def footage(self) -> Path:
        return self.footage_dir

    @property
    def temp(self) -> Path:
        return self.temp_dir

    @property
    def result_audio(self) -> Path:
        return self.result_audio_dir

    @property
    def result_video(self) -> Path:
        return self.result_video_dir

    @property
    def result_merged(self) -> Path:
        return self.result_merged_dir

    def __str__(self) -> str:
        return (
            f"ProjectConfig(root={self.root}, assets={self.assets_dir}, input={self.input_dir}, "
            f"result={self.result_dir})"
        )


ProjectPaths = ProjectConfig


def load_config(root: str | Path | None = None) -> ProjectConfig:
    base = Path(root) if root is not None else Path.cwd()
    return ProjectConfig(root=base.resolve())


def get_project_paths(root: str | Path | None = None) -> ProjectConfig:
    return load_config(root)


def ensure_project_dirs(config: ProjectConfig) -> list[Path]:
    paths = [
        config.assets_dir,
        config.audio_dir,
        config.assets_youtube_audio_dir,
        config.assets_epidemic_audio_dir,
        config.footage_dir,
        config.imports_dir,
        config.imports_youtube_video_dir,
        config.temp_dir,
        config.input_dir,
        config.result_dir,
        config.result_audio_dir,
        config.result_video_dir,
        config.result_render_dir,
        config.result_merged_dir,
        config.result_logs_dir,
    ]
    created: list[Path] = []
    seen: set[Path] = set()
    for path in paths:
        if path in seen:
            continue
        seen.add(path)
        path.mkdir(parents=True, exist_ok=True)
        created.append(path)
    return created

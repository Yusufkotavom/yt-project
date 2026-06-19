from pathlib import Path

from yt_project.config import load_config
from yt_project.paths import ensure_project_dirs, job_dir


def test_load_config_defaults(tmp_path: Path):
    cfg = load_config(tmp_path)
    assert cfg.root == tmp_path.resolve()
    assert cfg.assets_dir == tmp_path / "assets"
    assert cfg.assets_youtube_audio_dir == tmp_path / "assets" / "audio" / "youtube"
    assert cfg.assets_epidemic_audio_dir == tmp_path / "assets" / "audio" / "epidemic"
    assert cfg.result_render_dir == tmp_path / "result" / "render"


def test_ensure_project_dirs(tmp_path: Path):
    cfg = load_config(tmp_path)
    created = ensure_project_dirs(cfg)
    assert (tmp_path / "assets").exists()
    assert (tmp_path / "assets" / "audio" / "youtube").exists()
    assert (tmp_path / "assets" / "audio" / "epidemic").exists()
    assert (tmp_path / "result" / "render").exists()
    assert len(created) >= 5


def test_job_dir_sanitizes_name(tmp_path: Path):
    path = job_dir(tmp_path, "My Job Name")
    assert path.name == "My-Job-Name"
    assert path.exists()

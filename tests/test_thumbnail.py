from __future__ import annotations

from pathlib import Path

from yt_project.composer import (
    _pick_thumbnail_background,
    _thumbnail_playlist_columns,
    generate_thumbnail_image,
)
from yt_project.config import ensure_project_dirs, get_project_paths


def test_pick_thumbnail_background_is_deterministic(tmp_path: Path):
    root = tmp_path
    thumb = root / "assets" / "thumbnail"
    thumb.mkdir(parents=True, exist_ok=True)
    for name in ("a.jpeg", "b.jpeg", "c.jpeg"):
        (thumb / name).write_text("img", encoding="utf-8")

    first = _pick_thumbnail_background(root, "TOP SPOTIFY VOL 1")
    second = _pick_thumbnail_background(root, "TOP SPOTIFY VOL 1")
    assert first is not None
    assert second is not None
    assert first.name == second.name


def test_generate_thumbnail_image_creates_output(monkeypatch, tmp_path: Path):
    paths = get_project_paths(tmp_path)
    ensure_project_dirs(paths)

    thumb = tmp_path / "assets" / "thumbnail"
    font_dir = thumb / "font"
    thumb.mkdir(parents=True, exist_ok=True)
    font_dir.mkdir(parents=True, exist_ok=True)
    (thumb / "bg.jpeg").write_text("img", encoding="utf-8")
    (font_dir / "Oswald-Bold.ttf").write_text("font", encoding="utf-8")
    (font_dir / "Montserrat-Black.ttf").write_text("font", encoding="utf-8")

    render_dir = paths.result_render_dir / "demo"
    render_dir.mkdir(parents=True, exist_ok=True)

    called: dict[str, list[str]] = {}

    def _fake_run(cmd, check=True):
        called["cmd"] = cmd
        Path(cmd[-1]).write_text("thumb", encoding="utf-8")
        return None

    monkeypatch.setattr("yt_project.composer.subprocess.run", _fake_run)

    out = generate_thumbnail_image(
        paths,
        render_dir,
        {
            "title": "🔥 TOP SPOTIFY INDONESIA 2026 VOL 3 - Hindia, Tulus, The Script",
            "playlist_items": [f"Artist {i} - Song {i}" for i in range(1, 21)],
        },
    )

    assert out is not None
    assert out.parent == render_dir
    assert out.suffix == ".jpg"
    assert "TOP SPOTIFY INDONESIA 2026 VOL 3" in out.stem
    assert out.exists()
    assert "-filter_complex" in called["cmd"]
    assert "drawtext" in called["cmd"][called["cmd"].index("-filter_complex") + 1]
    assert not (render_dir / ".thumb_left.txt").exists()
    assert not (render_dir / ".thumb_right.txt").exists()


def test_thumbnail_playlist_columns_numbering_and_shuffle():
    metadata = {"title": "demo", "playlist_items": [f"Artist {i} - Song {i}" for i in range(1, 21)]}
    left, right = _thumbnail_playlist_columns(metadata)
    assert len(left) == 20
    assert len(right) == 20
    assert left[0].startswith("01.")
    assert left[-1].startswith("20.")
    assert right[0].startswith("21.")
    assert right[-1].startswith("40.")

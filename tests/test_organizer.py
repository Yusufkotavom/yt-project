from pathlib import Path

from yt_project.organizer import renumber_media_files, numbered_name


def test_numbered_name_keeps_plain_title():
    assert numbered_name(1, "Gigi - 11 Januari", ".mp3") == "01-Gigi-11-Januari.mp3"


def test_renumber_media_files_strips_existing_prefix(tmp_path: Path):
    a = tmp_path / "01-Gigi---11-Januari.mp3"
    b = tmp_path / "02-Gigi---12-Januari.mp3"
    a.write_bytes(b"a")
    b.write_bytes(b"b")

    result = renumber_media_files(tmp_path)

    assert [p.name for p in result] == ["01 - Gigi - 11 Januari.mp3", "02 - Gigi - 12 Januari.mp3"]

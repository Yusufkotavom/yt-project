from yt_project.metadata import derive_music_stem, normalize_music_part, split_artist_title


def test_split_artist_title_prefers_first_two_segments():
    artist, title = split_artist_title("Gigi - 11 Januari - Official Lyric Video")
    assert artist == "Gigi"
    assert title == "11 Januari"


def test_derive_music_stem_uses_artist_and_title():
    meta = {"artist": "Gigi", "title": "Gigi - 11 Januari - Official Lyric Video"}
    assert derive_music_stem(meta) == "Gigi - 11 Januari"


def test_derive_music_stem_falls_back_to_uploader_and_reverse_title():
    meta = {"uploader": "Gigi Official", "title": "11 Januari - Gigi"}
    assert derive_music_stem(meta) == "Gigi Official - 11 Januari"

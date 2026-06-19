from yt_project.input_parser import classify_source, parse_input_lines, is_youtube_url, youtube_subtype

def test_classify_url_video():
    item = classify_source("https://www.youtube.com/watch?v=abc123")
    assert item.kind == "url"
    assert item.subtype == "video"

def test_classify_playlist():
    assert youtube_subtype("https://www.youtube.com/playlist?list=PL123") == "playlist"

def test_classify_keyword():
    item = classify_source("lofi study")
    assert item.kind == "keyword"
    assert item.query == "lofi study"

def test_skip_blank_and_comment():
    items = parse_input_lines(["", "# comment", "lofi"])
    assert len(items) == 1
    assert items[0].kind == "keyword"

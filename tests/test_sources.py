from yt_project.sources import classify_source, parse_bulk_text


def test_classify_source():
    assert classify_source("https://youtube.com/watch?v=abc") == "url"
    assert classify_source("lofi beats") == "keyword"
    assert classify_source("# comment") == "skip"


def test_parse_bulk_text():
    items = parse_bulk_text("""
# ignore
https://youtube.com/watch?v=1
keyword search

""")
    assert len(items) == 2
    assert items[0].kind == "url"
    assert items[1].kind == "keyword"

from pathlib import Path

from yt_project.chart_scraper import scrape_chart, write_chart_txt


def test_scrape_kworb_youtube_url_mode(monkeypatch):
    html = '''<html><body><table><tr><td>1</td><td>NEW</td><td><a href="/youtube/trending/video/qWDNVP1pb48.html">BTS 'Hooligan' Dance Practice</a></td></tr></table></body></html>'''
    monkeypatch.setattr("yt_project.chart_scraper._fetch_html", lambda url, timeout=45: html)
    result = scrape_chart("https://kworb.net/youtube/trending.html")
    assert result.items[0].kind == "url"
    assert result.items[0].text == "https://www.youtube.com/watch?v=qWDNVP1pb48"


def test_scrape_kworb_youtube_keyword_mode(monkeypatch):
    html = '''<html><body><table><tr><td>1</td><td>NEW</td><td><a href="/youtube/trending/video/qWDNVP1pb48.html">BTS 'Hooligan' Dance Practice</a></td></tr></table></body></html>'''
    monkeypatch.setattr("yt_project.chart_scraper._fetch_html", lambda url, timeout=45: html)
    result = scrape_chart("https://kworb.net/youtube/trending.html", mode="keyword")
    assert result.items[0].kind == "keyword"
    assert result.items[0].text == "BTS 'Hooligan' Dance Practice"


def test_scrape_kworb_spotify_daily(monkeypatch):
    html = '''<html><body><table><tr><th>Pos</th><th>P+</th><th>Artist and Title</th></tr><tr><td>1</td><td>=</td><td>BTS - SWIM</td><td>25</td></tr></table></body></html>'''
    monkeypatch.setattr("yt_project.chart_scraper._fetch_html", lambda url, timeout=45: html)
    result = scrape_chart("https://kworb.net/spotify/country/global_daily.html")
    assert result.items[0].text == "BTS - SWIM"


def test_scrape_tophit(monkeypatch):
    html = '''<html><body><div role="cell" class="TrackName_container__iqNus"><div class="Name_container__KE6O6"><a class="Name_name__1sQZg" href="/tracks/209565"><span>Birds Of A Feather</span></a></div><div class="Artists_container__G6Hdn"><a class="Artist_name-with-link___KYeS" href="/artist/16907-billie%20eilish">Billie Eilish</a></div></div></body></html>'''
    monkeypatch.setattr("yt_project.chart_scraper._fetch_html", lambda url, timeout=45: html)
    result = scrape_chart("https://tophit.com/chart/top/spotify/hits/global/decade")
    assert result.items[0].text == "Billie Eilish - Birds Of A Feather"


def test_write_chart_txt(tmp_path: Path, monkeypatch):
    html = '''<html><body><table><tr><td>1</td><td>NEW</td><td><a href="/youtube/trending/video/qWDNVP1pb48.html">BTS 'Hooligan' Dance Practice</a></td></tr></table></body></html>'''
    monkeypatch.setattr("yt_project.chart_scraper._fetch_html", lambda url, timeout=45: html)
    out = write_chart_txt(["https://kworb.net/youtube/trending.html"], tmp_path / "link-yt.txt")
    text = out.read_text(encoding="utf-8")
    assert "https://www.youtube.com/watch?v=qWDNVP1pb48" in text

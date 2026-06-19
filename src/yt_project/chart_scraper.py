from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from html import unescape
from pathlib import Path
import re
from typing import Iterable
from urllib.parse import urlparse
from urllib.request import Request, urlopen


_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
_CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I)
_TOPY_MATCH_RE = re.compile(
    r'<a class="Name_name__[^\"]+" href="[^"]+"><span>(.*?)</span></a>.*?'
    r'<div class="Artists_container__[^\"]+">(.*?)</div>\s*<div class="flex',
    re.S,
)
_YT_VIDEO_RE = re.compile(r'/youtube/trending/video/([A-Za-z0-9_-]{11})\.html"[^>]*>(.*?)</a>', re.S | re.I)
_BILLBOARD_TITLE_RE = re.compile(
    r'<h3[^>]*id="title-of-a-story"[^>]*class="c-title[^"]*"[^>]*>(.*?)</h3>',
    re.S | re.I,
)
_BILLBOARD_ARTIST_RE = re.compile(
    r'<span[^>]*class="[^"]*c-label[^"]*a-no-trucate[^"]*"[^>]*>(.*?)</span>',
    re.S | re.I,
)


@dataclass(frozen=True)
class ChartItem:
    text: str
    kind: str  # url | keyword
    source_url: str


@dataclass(frozen=True)
class ChartScrapeResult:
    source_url: str
    items: list[ChartItem]


class ChartScrapeError(RuntimeError):
    pass


def _clean_text(fragment: str) -> str:
    text = unescape(_TAG_RE.sub(" ", fragment))
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+([)\],;:])", r"\1", text)
    return _WS_RE.sub(" ", text).strip()


def _fetch_html(url: str, timeout: int = 45) -> str:
    request = Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
        },
    )
    with urlopen(request, timeout=timeout) as response:
        raw = response.read()
        head = raw[:4096].decode("latin-1", errors="ignore")
        match = re.search(r'charset=["\']?([A-Za-z0-9._-]+)', head, re.I)
        encoding = match.group(1) if match else response.headers.get_content_charset() or "utf-8"
        return raw.decode(encoding, errors="replace")


def _dedupe(items: Iterable[ChartItem]) -> list[ChartItem]:
    seen: set[tuple[str, str]] = set()
    result: list[ChartItem] = []
    for item in items:
        key = (item.kind, item.text.casefold())
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _extract_kworb_youtube(html_text: str, source_url: str, mode: str = "auto") -> list[ChartItem]:
    items: list[ChartItem] = []
    for row in _ROW_RE.findall(html_text):
        if "/youtube/trending/video/" not in row:
            continue
        match = _YT_VIDEO_RE.search(row)
        if not match:
            continue
        video_id, title_html = match.groups()
        title = _clean_text(title_html)
        if not title:
            continue
        if mode == "keyword":
            items.append(ChartItem(text=title, kind="keyword", source_url=source_url))
        else:
            items.append(ChartItem(text=f"https://www.youtube.com/watch?v={video_id}", kind="url", source_url=source_url))
    return _dedupe(items)


def _extract_kworb_spotify(html_text: str, source_url: str) -> list[ChartItem]:
    items: list[ChartItem] = []
    for row in _ROW_RE.findall(html_text):
        cells = [_clean_text(cell) for cell in _CELL_RE.findall(row)]
        if not cells:
            continue
        first = cells[0]
        if not first or not first[0].isdigit():
            continue
        if len(cells) >= 3:
            title = cells[2]
        elif len(cells) >= 2:
            title = cells[1]
        else:
            continue
        if not title:
            continue
        items.append(ChartItem(text=title, kind="keyword", source_url=source_url))
    return _dedupe(items)


def _extract_billboard(html_text: str, source_url: str) -> list[ChartItem]:
    """Extract artist or song names from Billboard chart pages."""
    items: list[ChartItem] = []
    titles = _BILLBOARD_TITLE_RE.findall(html_text)
    artists = _BILLBOARD_ARTIST_RE.findall(html_text)

    # For 'greatest-of-all-time-artists' pages the title IS the artist name
    # For song charts it's "Song Title" and artist is in the following span
    is_artist_chart = "greatest-of-all-time-artists" in source_url or "top-artists" in source_url

    if is_artist_chart:
        for title_html in titles:
            name = _clean_text(title_html)
            if not name or name[0].isdigit():
                continue
            items.append(ChartItem(text=name, kind="keyword", source_url=source_url))
    else:
        artist_list = [_clean_text(a) for a in artists]
        for i, title_html in enumerate(titles):
            title = _clean_text(title_html)
            if not title:
                continue
            artist = artist_list[i] if i < len(artist_list) else ""
            text = f"{artist} - {title}" if artist else title
            items.append(ChartItem(text=text, kind="keyword", source_url=source_url))

    return _dedupe(items)


def _extract_tophit(html_text: str, source_url: str) -> list[ChartItem]:
    items: list[ChartItem] = []
    title_re = re.compile(r'<a class="Name_name__[^\"]+" href="[^"]+"><span>(.*?)</span></a>', re.S)
    artist_re = re.compile(r'<div class="Artists_container__[^\"]+">(.*?)</div>', re.S)

    for title_match in title_re.finditer(html_text):
        title = _clean_text(title_match.group(1))
        if not title:
            continue
        window = html_text[title_match.end() : title_match.end() + 1200]
        artist_match = artist_re.search(window)
        artist = _clean_text(artist_match.group(1)) if artist_match else ""
        text = f"{artist} - {title}" if artist else title
        items.append(ChartItem(text=text, kind="keyword", source_url=source_url))
    return _dedupe(items)


def scrape_chart(url: str, mode: str = "auto", timeout: int = 45, limit: int | None = None) -> ChartScrapeResult:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    html_text = _fetch_html(url, timeout=timeout)

    if "kworb.net" in host:
        if parsed.path.startswith("/youtube/"):
            items = _extract_kworb_youtube(html_text, url, mode=mode)
        elif parsed.path.startswith("/spotify/"):
            items = _extract_kworb_spotify(html_text, url)
        else:
            raise ChartScrapeError(f"Unsupported kworb chart path: {parsed.path}")
    elif "tophit.com" in host:
        items = _extract_tophit(html_text, url)
    elif "billboard.com" in host:
        items = _extract_billboard(html_text, url)
    else:
        raise ChartScrapeError(f"Unsupported chart host: {host or url}")

    if limit is not None:
        items = items[:limit]
    return ChartScrapeResult(source_url=url, items=items)


def scrape_chart_lines(urls: Iterable[str], mode: str = "auto", timeout: int = 45, limit: int | None = None) -> list[str]:
    lines: list[str] = []
    seen: set[str] = set()

    for url in urls:
        result = scrape_chart(url, mode=mode, timeout=timeout, limit=limit)
        if not result.items:
            continue
        lines.append(f"# source: {result.source_url}")
        for item in result.items:
            key = item.text.casefold()
            if key in seen:
                continue
            seen.add(key)
            lines.append(item.text)
        lines.append("")

    while lines and not lines[-1]:
        lines.pop()
    return lines


def extract_chart_lines(html_text: str, source_url: str, mode: str = "auto", limit: int | None = None) -> list[str]:
    parsed = urlparse(source_url)
    host = parsed.netloc.lower()

    if "kworb.net" in host:
        if parsed.path.startswith("/youtube/"):
            items = _extract_kworb_youtube(html_text, source_url, mode=mode)
        elif parsed.path.startswith("/spotify/"):
            items = _extract_kworb_spotify(html_text, source_url)
        else:
            raise ChartScrapeError(f"Unsupported kworb chart path: {parsed.path}")
    elif "tophit.com" in host:
        items = _extract_tophit(html_text, source_url)
    elif "billboard.com" in host:
        items = _extract_billboard(html_text, source_url)
    else:
        raise ChartScrapeError(f"Unsupported chart host: {host or source_url}")

    if limit is not None:
        items = items[:limit]
    return [item.text for item in items]


def scrape_chart_urls(urls: Iterable[str], output_path: str | Path | None = None, mode: str = "auto", timeout: int = 45, limit: int | None = None) -> list[str]:
    lines: list[str] = []
    seen: set[str] = set()
    for url in urls:
        html_text = fetch_html(url)
        for line in extract_chart_lines(html_text, url, mode=mode, limit=limit):
            key = line.casefold()
            if key in seen:
                continue
            seen.add(key)
            lines.append(line)
    if output_path is not None:
        write_lines_file(output_path, lines)
    return lines


def write_lines_file(path: str | Path, lines: Iterable[str]) -> Path:
    output = Path(path).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    cleaned = [line.strip() for line in lines if line and line.strip()]
    output.write_text("\n".join(cleaned) + ("\n" if cleaned else ""), encoding="utf-8")
    return output


def write_chart_txt(urls: Iterable[str], output_path: str | Path, mode: str = "auto", timeout: int = 45, limit: int | None = None) -> Path:
    return write_lines_file(output_path, scrape_chart_urls(urls, mode=mode, timeout=timeout, limit=limit))


def fetch_html(url: str, timeout: int = 45) -> str:
    return _fetch_html(url, timeout=timeout)

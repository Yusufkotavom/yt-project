from yt_project.input_parser import classify_source
from yt_project.downloader import build_yt_dlp_command

def test_build_keyword_command_mp3():
    source = classify_source("lofi study")
    cmd = build_yt_dlp_command(source, "out/%(title)s.%(ext)s", "mp3")
    assert "ytsearch1:lofi study" in cmd
    assert "--audio-format" in cmd

def test_build_url_command_mp4():
    source = classify_source("https://www.youtube.com/watch?v=abc123")
    cmd = build_yt_dlp_command(source, "out/%(title)s.%(ext)s", "mp4")
    assert "https://www.youtube.com/watch?v=abc123" in cmd
    assert "-f" in cmd

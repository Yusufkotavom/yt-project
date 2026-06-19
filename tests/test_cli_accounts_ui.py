from pathlib import Path

from yt_project.cli import _run_interactive, build_parser
from yt_project.config import get_project_paths


def test_build_parser_supports_accounts_ui_command():
    parser = build_parser()
    args = parser.parse_args([
        "accounts-ui",
        "--host", "0.0.0.0",
        "--port", "9001",
        "--public-base-url", "https://yt.webidn.eu.org",
        "--oauth-redirect-uri", "http://localhost",
    ])

    assert args.command == "accounts-ui"
    assert args.host == "0.0.0.0"
    assert args.port == 9001
    assert args.public_base_url == "https://yt.webidn.eu.org"
    assert args.oauth_redirect_uri == "http://localhost"


def test_build_parser_accounts_ui_defaults_to_all_interfaces():
    parser = build_parser()
    args = parser.parse_args(["accounts-ui"])

    assert args.command == "accounts-ui"
    assert args.host == "0.0.0.0"
    assert args.port == 8787
    assert args.public_base_url is None
    assert args.oauth_redirect_uri == "http://localhost"


def test_run_interactive_starts_and_stops_accounts_ui(monkeypatch, tmp_path: Path):
    started = {}
    stopped = {}
    choices = iter(["9", "10", "0"])
    paths = get_project_paths(tmp_path)

    monkeypatch.setattr("yt_project.cli.prompt_main_action", lambda: next(choices))
    monkeypatch.setattr("yt_project.cli._start_accounts_ui_server", lambda p: started.setdefault("root", p.root) or 0)
    monkeypatch.setattr("yt_project.cli._stop_accounts_ui_server", lambda p: stopped.setdefault("root", p.root) or 0)

    code = _run_interactive(paths)

    assert code == 0
    assert started["root"] == paths.root
    assert stopped["root"] == paths.root

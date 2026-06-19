from __future__ import annotations

from pathlib import Path
import os
import re
import shlex
from typing import Iterable

_ENV_KEY_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$")


def _candidate_env_paths(root: str | Path | None = None) -> list[Path]:
    base = Path(root).expanduser().resolve() if root is not None else Path.cwd().resolve()
    home = Path.home()
    paths = [
        base / ".env",
        base / ".env.local",
        base / "env" / "yt-project.env",
        home / ".config" / "hermes" / "env.d" / "yt-project.env",
        home / ".config" / "hermes" / "env.d" / "yt-project.sh",
        home / ".hermes" / ".env",
    ]
    hermes_root = next((parent for parent in home.parents if parent.name == ".hermes"), None)
    if hermes_root is not None:
        paths.append(hermes_root / ".env")
    return paths


def _parse_env_line(line: str) -> tuple[str, str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None

    match = _ENV_KEY_RE.match(stripped)
    if not match:
        return None

    key, raw_value = match.groups()
    value = raw_value.strip()
    if not value:
        return key, ""

    try:
        parts = shlex.split(value, comments=True, posix=True)
    except ValueError:
        parts = [value]

    if not parts:
        parsed = ""
    elif len(parts) == 1:
        parsed = parts[0]
    else:
        parsed = " ".join(parts)

    return key, parsed


def load_project_env(paths: Iterable[str | Path] | None = None) -> list[Path]:
    loaded: list[Path] = []
    for raw_path in paths or _candidate_env_paths():
        path = Path(raw_path).expanduser()
        if not path.exists() or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue

        applied = False
        for line in text.splitlines():
            parsed = _parse_env_line(line)
            if parsed is None:
                continue
            key, value = parsed
            if not value:
                continue
            os.environ[key] = value
            applied = True
        if applied:
            loaded.append(path)

    return loaded

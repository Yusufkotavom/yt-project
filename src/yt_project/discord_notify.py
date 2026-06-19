from __future__ import annotations

from dataclasses import dataclass
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .env import load_project_env


DISCORD_API_BASE = "https://discord.com/api/v10"
MAX_CONTENT = 1900


@dataclass(frozen=True)
class DiscordConfig:
    token: str
    channel_id: str


class DiscordNotifier:
    def __init__(self, config: DiscordConfig, timeout: int = 20) -> None:
        self.config = config
        self.timeout = timeout

    def _truncate(self, content: str) -> str:
        text = content.strip()
        if len(text) <= MAX_CONTENT:
            return text
        return text[: MAX_CONTENT - 3] + "..."

    def send(self, content: str) -> bool:
        payload = json.dumps({"content": self._truncate(content)}).encode("utf-8")
        request = Request(
            f"{DISCORD_API_BASE}/channels/{self.config.channel_id}/messages",
            data=payload,
            headers={
                "Authorization": f"Bot {self.config.token}",
                "Content-Type": "application/json",
                "User-Agent": "yt-project/0.1.0",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                response.read()
            return True
        except (HTTPError, URLError, TimeoutError, OSError):
            return False

    def status(self, title: str, lines: list[str]) -> bool:
        body = "\n".join([title, *lines]).strip()
        return self.send(body)


def load_discord_notifier_from_env() -> DiscordNotifier | None:
    load_project_env()
    token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
    channel_id = (
        os.getenv("DISCORD_CHANNEL_ID", "").strip()
        or os.getenv("HERMES_DISCORD_CHANNEL_ID", "").strip()
        or os.getenv("DISCORD_HOME_CHANNEL", "").strip()
        or os.getenv("HERMES_DISCORD_HOME_CHANNEL", "").strip()
    )
    if not token or not channel_id:
        return None
    return DiscordNotifier(DiscordConfig(token=token, channel_id=channel_id))

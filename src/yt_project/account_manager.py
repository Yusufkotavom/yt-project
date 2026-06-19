from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
import json
import os
import pickle
import re
from urllib.parse import parse_qs, urlparse

DEFAULT_SKILL_ROOT = Path(os.getenv("YT_DIRECT_SKILL_ROOT", "/home/kotacom/.agents/skills/aitoearn-ultimate-poster"))
DEFAULT_TOKEN_DIR = DEFAULT_SKILL_ROOT / "tokens"
DEFAULT_CLIENT_SECRET_FILE = DEFAULT_SKILL_ROOT / "secrets" / "client_secret1.json"
DEFAULT_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
_ALIAS_RE = re.compile(r"[^A-Za-z0-9._-]+")
_YT_LOG_RE = re.compile(
    r"^\[(?P<timestamp>[^\]]+)\]\s+\[(?P<status>[A-Z]+)\]\s+Acc:\s+(?P<alias>[^|]+)\|\s+File:\s+(?P<file>[^|]+?)(?:\s+\|\s+YT_ID:\s+(?P<yt_id>[^|]+))?(?:\s+\|\s+Err:\s+(?P<error>.+))?$"
)


@dataclass(slots=True)
class AccountRecord:
    alias: str
    note: str = ""
    channel_title: str = ""
    channel_id: str = ""
    long_uploads_status: str = ""
    token_file: str = ""
    created_at: str = ""
    updated_at: str = ""
    last_login_at: str = ""
    last_checked_at: str = ""
    last_error: str = ""


class AccountStore:
    def __init__(
        self,
        project_root: str | Path | None = None,
        token_dir: str | Path | None = None,
        state_path: str | Path | None = None,
    ) -> None:
        self.project_root = Path(project_root or Path.cwd()).resolve()
        self.token_dir = Path(token_dir or DEFAULT_TOKEN_DIR).expanduser().resolve()
        self.state_path = Path(state_path or (self.project_root / "env" / "account-manager.json")).expanduser().resolve()
        self.token_dir.mkdir(parents=True, exist_ok=True)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)

    def _now(self) -> str:
        return datetime.now().isoformat(timespec="seconds")

    def _default_state(self) -> dict[str, Any]:
        return {
            "settings": {"default_cookies_path": ""},
            "accounts": {},
        }

    def _load(self) -> dict[str, Any]:
        if not self.state_path.exists():
            return self._default_state()
        try:
            payload = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return self._default_state()
        state = self._default_state()
        state["settings"].update(payload.get("settings") or {})
        state["accounts"].update(payload.get("accounts") or {})
        return state

    def _save(self, payload: dict[str, Any]) -> None:
        self.state_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def _sanitize_alias(self, alias: str) -> str:
        cleaned = _ALIAS_RE.sub("_", alias.strip())
        cleaned = cleaned.strip("._-")
        if not cleaned:
            raise ValueError("alias tidak boleh kosong")
        return cleaned

    def token_path_for_alias(self, alias: str) -> Path:
        return self.token_dir / f"{self._sanitize_alias(alias)}.pickle"

    def list_accounts(self) -> list[AccountRecord]:
        state = self._load()
        items = [AccountRecord(**payload) for payload in state["accounts"].values()]
        return sorted(items, key=lambda item: item.alias.lower())

    def get_account(self, alias: str) -> AccountRecord | None:
        state = self._load()
        payload = state["accounts"].get(self._sanitize_alias(alias))
        return AccountRecord(**payload) if payload else None

    def upsert_account(
        self,
        alias: str,
        *,
        note: str | None = None,
        channel_title: str | None = None,
        channel_id: str | None = None,
        long_uploads_status: str | None = None,
        token_file: str | Path | None = None,
        last_error: str | None = None,
        login_now: bool = False,
        checked_now: bool = False,
    ) -> AccountRecord:
        safe_alias = self._sanitize_alias(alias)
        state = self._load()
        existing = state["accounts"].get(safe_alias) or {}
        now = self._now()
        record = AccountRecord(
            alias=safe_alias,
            note=existing.get("note", ""),
            channel_title=existing.get("channel_title", ""),
            channel_id=existing.get("channel_id", ""),
            long_uploads_status=existing.get("long_uploads_status", ""),
            token_file=existing.get("token_file", ""),
            created_at=existing.get("created_at", now),
            updated_at=now,
            last_login_at=existing.get("last_login_at", ""),
            last_checked_at=existing.get("last_checked_at", ""),
            last_error=existing.get("last_error", ""),
        )
        if note is not None:
            record.note = note.strip()
        if channel_title is not None:
            record.channel_title = channel_title.strip()
        if channel_id is not None:
            record.channel_id = channel_id.strip()
        if long_uploads_status is not None:
            record.long_uploads_status = long_uploads_status.strip()
        if token_file is not None:
            record.token_file = str(Path(token_file).expanduser().resolve())
        if last_error is not None:
            record.last_error = last_error.strip()
        if login_now:
            record.last_login_at = now
        if checked_now:
            record.last_checked_at = now
        state["accounts"][safe_alias] = asdict(record)
        self._save(state)
        return record

    def set_note(self, alias: str, note: str) -> AccountRecord:
        return self.upsert_account(alias, note=note)

    def delete_account(self, alias: str, *, remove_token: bool = True) -> bool:
        safe_alias = self._sanitize_alias(alias)
        state = self._load()
        payload = state["accounts"].pop(safe_alias, None)
        self._save(state)
        if remove_token:
            token_path = Path((payload or {}).get("token_file") or self.token_path_for_alias(safe_alias))
            try:
                if token_path.exists():
                    token_path.unlink()
            except OSError:
                pass
        return payload is not None

    def get_default_cookies_path(self) -> Path | None:
        env_path = os.getenv("YT_COOKIES_PATH", "").strip()
        if env_path:
            resolved_env = Path(env_path).expanduser().resolve()
            if resolved_env.exists():
                return resolved_env
        path = str(self._load()["settings"].get("default_cookies_path") or "").strip()
        return Path(path).expanduser().resolve() if path else None

    def set_default_cookies_path(self, path: str | Path | None) -> Path | None:
        state = self._load()
        cleaned = str(path).strip() if path is not None else ""
        state["settings"]["default_cookies_path"] = str(Path(cleaned).expanduser().resolve()) if cleaned else ""
        self._save(state)
        return self.get_default_cookies_path()

    def resolve_cookies_path(self, explicit_path: str | Path | None = None) -> Path | None:
        if explicit_path:
            path = Path(explicit_path).expanduser().resolve()
            return path if path.exists() else None
        configured = self.get_default_cookies_path()
        return configured if configured and configured.exists() else None


def parse_youtube_upload_history(log_path: str | Path) -> list[dict[str, str]]:
    path = Path(log_path).expanduser().resolve()
    if not path.exists() or not path.is_file():
        return []
    rows: list[dict[str, str]] = []
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line:
            continue
        match = _YT_LOG_RE.match(line)
        if not match:
            rows.append({
                "timestamp": "",
                "status": "RAW",
                "alias": "",
                "file": line,
                "yt_id": "",
                "error": "",
            })
            continue
        payload = {key: (value or "").strip() for key, value in match.groupdict().items()}
        rows.append(payload)
    return rows


def inspect_cookies_file(path: str | Path) -> dict[str, Any]:
    cookie_path = Path(path).expanduser().resolve()
    if not cookie_path.exists() or not cookie_path.is_file():
        raise FileNotFoundError(f"cookies file tidak ditemukan: {cookie_path}")
    text = cookie_path.read_text(encoding="utf-8", errors="ignore")
    lines = [line for line in text.splitlines() if line.strip()]
    data_lines = [line for line in lines if not line.startswith("#")]
    if not data_lines:
        raise ValueError("cookies file kosong atau tidak berisi cookie aktif")
    first = data_lines[0].split("\t")
    cookie_name = first[5] if len(first) >= 6 else "unknown"
    return {
        "path": cookie_path,
        "line_count": len(data_lines),
        "cookie_name": cookie_name,
        "preview": data_lines[0][:160],
    }


def describe_credentials(alias: str, *, token_dir: str | Path | None = None) -> dict[str, Any]:
    store = AccountStore(project_root=Path.cwd(), token_dir=token_dir or DEFAULT_TOKEN_DIR)
    token_path = store.token_path_for_alias(alias)
    if not token_path.exists():
        return {
            "token_exists": False,
            "valid": False,
            "expired": None,
            "has_refresh_token": False,
            "expiry": "",
            "token_path": token_path,
        }
    creds = load_credentials(alias, token_dir=token_dir)
    expiry = getattr(creds, "expiry", None)
    return {
        "token_exists": True,
        "valid": bool(getattr(creds, "valid", False)),
        "expired": bool(getattr(creds, "expired", False)),
        "has_refresh_token": bool(getattr(creds, "refresh_token", None)),
        "expiry": expiry.isoformat() if getattr(expiry, "isoformat", None) else str(expiry or ""),
        "token_path": token_path,
    }


def resolve_account_alias(
    preferred_alias: str | None,
    *,
    channel_title: str = "",
    channel_id: str = "",
    store: AccountStore | None = None,
) -> str:
    candidate = (preferred_alias or "").strip()
    if not candidate:
        candidate = channel_title.strip() or channel_id.strip() or "yt_account"
    base_alias = AccountStore()._sanitize_alias(candidate).lower()
    if store is None:
        return base_alias
    existing = store.get_account(base_alias)
    if existing is None or (channel_id and existing.channel_id == channel_id):
        return base_alias
    if channel_id:
        return AccountStore()._sanitize_alias(f"{base_alias}_{channel_id}").lower()
    index = 2
    while store.get_account(f"{base_alias}_{index}") is not None:
        index += 1
    return f"{base_alias}_{index}"


def describe_long_upload_risk(duration_seconds: float | None, long_uploads_status: str | None) -> tuple[bool, str]:
    status = (long_uploads_status or "").strip().lower() or "unknown"
    seconds = float(duration_seconds or 0)
    if seconds <= 15 * 60:
        return False, f"Durasi <=15 menit. Status channel: {status}."
    if status == "allowed":
        return False, f"Aman upload >15 menit. longUploadsStatus={status}."
    if status == "eligible":
        return True, f"Channel masih {status}; upload >15 menit berisiko gagal sampai verifikasi long upload diaktifkan."
    if status == "disallowed":
        return True, f"Channel {status}; upload >15 menit akan ditolak."
    return True, f"Status long upload tidak diketahui ({status}); hindari upload >15 menit sebelum verifikasi manual."


def should_block_long_upload(duration_seconds: float | None, long_uploads_status: str | None) -> bool:
    blocked, _ = describe_long_upload_risk(duration_seconds=duration_seconds, long_uploads_status=long_uploads_status)
    return blocked


def create_flow(*, redirect_uri: str, state: str | None = None, client_secret_file: str | Path | None = None):
    from google_auth_oauthlib.flow import Flow

    return Flow.from_client_secrets_file(
        str(Path(client_secret_file or DEFAULT_CLIENT_SECRET_FILE)),
        scopes=DEFAULT_SCOPES,
        redirect_uri=redirect_uri,
        state=state,
    )


def build_authorization_url(*, redirect_uri: str, client_secret_file: str | Path | None = None) -> tuple[str, str, str | None]:
    flow = create_flow(redirect_uri=redirect_uri, client_secret_file=client_secret_file)
    auth_url, state = flow.authorization_url(access_type="offline", include_granted_scopes="true", prompt="consent")
    return auth_url, state, getattr(flow, "code_verifier", None)


def parse_callback_url(callback_url: str) -> tuple[str, str]:
    parsed = urlparse(callback_url.strip())
    query = parse_qs(parsed.query)
    state = (query.get("state") or [""])[0]
    code = (query.get("code") or [""])[0]
    if not state or not code:
        raise ValueError("callback URL tidak mengandung state/code yang valid")
    return state, code


def exchange_code_for_credentials(
    *,
    code: str,
    state: str,
    redirect_uri: str,
    code_verifier: str | None = None,
    client_secret_file: str | Path | None = None,
):
    flow = create_flow(redirect_uri=redirect_uri, state=state, client_secret_file=client_secret_file)
    if code_verifier:
        flow.code_verifier = code_verifier
    flow.fetch_token(code=code)
    return flow.credentials


def save_credentials(alias: str, credentials: Any, *, token_dir: str | Path | None = None) -> Path:
    store = AccountStore(project_root=Path.cwd(), token_dir=token_dir or DEFAULT_TOKEN_DIR)
    target = store.token_path_for_alias(alias)
    with target.open("wb") as handle:
        pickle.dump(credentials, handle)
    return target


def load_credentials(alias: str, *, token_dir: str | Path | None = None):
    store = AccountStore(project_root=Path.cwd(), token_dir=token_dir or DEFAULT_TOKEN_DIR)
    token_path = store.token_path_for_alias(alias)
    if not token_path.exists():
        raise FileNotFoundError(f"token tidak ditemukan untuk alias '{alias}'")
    with token_path.open("rb") as handle:
        return pickle.load(handle)


def refresh_credentials(alias: str, *, token_dir: str | Path | None = None):
    from google.auth.transport.requests import Request

    creds = load_credentials(alias, token_dir=token_dir)
    if getattr(creds, "expired", False) and getattr(creds, "refresh_token", None):
        creds.refresh(Request())
        save_credentials(alias, creds, token_dir=token_dir)
    return creds


def fetch_channel_info(credentials: Any) -> tuple[str, str]:
    profile = fetch_channel_profile(credentials)
    return profile.get("channel_title", ""), profile.get("channel_id", "")


def fetch_channel_profile(credentials: Any) -> dict[str, str]:
    from googleapiclient.discovery import build

    youtube = build("youtube", "v3", credentials=credentials)
    response = youtube.channels().list(part="snippet,status", mine=True).execute()
    items = response.get("items") or []
    if not items:
        return {"channel_title": "", "channel_id": "", "long_uploads_status": ""}
    channel = items[0]
    snippet = channel.get("snippet", {})
    status = channel.get("status", {})
    return {
        "channel_title": str(snippet.get("title") or ""),
        "channel_id": str(channel.get("id") or ""),
        "long_uploads_status": str(status.get("longUploadsStatus") or ""),
    }

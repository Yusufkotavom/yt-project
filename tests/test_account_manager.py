from pathlib import Path

from fastapi.testclient import TestClient

from yt_project.account_manager import AccountStore, DEFAULT_SCOPES, parse_youtube_upload_history, resolve_account_alias
from yt_project.accounts_ui import create_app


def test_account_store_persists_accounts_and_settings(tmp_path: Path):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    token_file = token_dir / "alpha.pickle"
    token_file.write_bytes(b"token")

    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    record = store.upsert_account(
        "alpha",
        note="channel utama",
        channel_title="Alpha Channel",
        channel_id="UC123",
        token_file=token_file,
        long_uploads_status="allowed",
    )
    store.set_default_cookies_path(tmp_path / "cookies.txt")

    reloaded = AccountStore(project_root=tmp_path, token_dir=token_dir)
    loaded = reloaded.get_account("alpha")

    assert record.alias == "alpha"
    assert loaded is not None
    assert loaded.note == "channel utama"
    assert loaded.channel_title == "Alpha Channel"
    assert loaded.channel_id == "UC123"
    assert loaded.long_uploads_status == "allowed"
    assert reloaded.get_default_cookies_path() == tmp_path / "cookies.txt"


def test_account_store_delete_removes_token_file(tmp_path: Path):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    token_file = token_dir / "beta.pickle"
    token_file.write_bytes(b"token")

    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    store.upsert_account("beta", token_file=token_file)

    deleted = store.delete_account("beta", remove_token=True)

    assert deleted is True
    assert store.get_account("beta") is None
    assert not token_file.exists()


def test_resolve_account_alias_autodetects_from_channel():
    alias = resolve_account_alias("", channel_title="My Music Channel", channel_id="UC123")

    assert alias == "my_music_channel"


def test_default_scopes_include_google_identity_scopes():
    assert "openid" in DEFAULT_SCOPES
    assert "https://www.googleapis.com/auth/userinfo.email" in DEFAULT_SCOPES
    assert "https://www.googleapis.com/auth/userinfo.profile" in DEFAULT_SCOPES


def test_parse_youtube_upload_history_extracts_fields(tmp_path: Path):
    log_file = tmp_path / "yt_upload_history.log"
    log_file.write_text(
        "[2026-04-21 06:20:40] [STARTED] Acc: t | File: video.mp4\n"
        "[2026-04-21 06:20:50] [SUCCESS] Acc: t | File: video.mp4 | YT_ID: abc123\n"
        "[2026-04-21 06:21:00] [FAILED] Acc: x | File: other.mp4 | Err: upload blocked\n",
        encoding="utf-8",
    )

    rows = parse_youtube_upload_history(log_file)

    assert len(rows) == 3
    assert rows[0]["status"] == "STARTED"
    assert rows[1]["yt_id"] == "abc123"
    assert rows[2]["error"] == "upload blocked"


def test_resolve_account_alias_avoids_collision_for_multiple_channels_same_email(tmp_path: Path):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    store.upsert_account("my_music_channel", channel_title="My Music Channel", channel_id="UC111")

    alias = resolve_account_alias("", channel_title="My Music Channel", channel_id="UC222", store=store)

    assert alias == "my_music_channel_uc222"


def test_accounts_ui_lists_accounts_and_updates_cookies_setting(tmp_path: Path):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    logs_dir = tmp_path / "uploader-logs"
    logs_dir.mkdir()
    (logs_dir / "yt_upload_history.log").write_text(
        "[2026-04-21 06:20:50] [SUCCESS] Acc: gamma | File: sample.mp4 | YT_ID: abc123\n",
        encoding="utf-8",
    )
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    store.upsert_account(
        "gamma",
        note="cadangan",
        channel_title="Gamma TV",
        channel_id="UC999",
        long_uploads_status="allowed",
    )

    client = TestClient(create_app(project_root=tmp_path, store=store, logs_dir=logs_dir))

    response = client.get("/")
    assert response.status_code == 200
    assert "gamma" in response.text
    assert "Gamma TV" in response.text
    assert 'name="viewport"' in response.text
    assert '@media (max-width: 900px)' in response.text
    assert 'data-label="Alias"' in response.text
    assert 'Long upload: allowed' in response.text
    assert 'Gunakan untuk &gt;15 menit' in response.text
    assert 'target="_blank"' in response.text
    assert '/logs/youtube?alias=gamma' in response.text

    update = client.post(
        "/settings/cookies",
        data={"default_cookies_path": str(tmp_path / "cookies.txt")},
        follow_redirects=False,
    )

    assert update.status_code == 303
    assert store.get_default_cookies_path() == tmp_path / "cookies.txt"


def test_accounts_ui_log_viewer_filters_by_alias(tmp_path: Path):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    logs_dir = tmp_path / "uploader-logs"
    logs_dir.mkdir()
    (logs_dir / "yt_upload_history.log").write_text(
        "[2026-04-21 06:20:40] [STARTED] Acc: t | File: first.mp4\n"
        "[2026-04-21 06:20:50] [SUCCESS] Acc: t | File: first.mp4 | YT_ID: abc123\n"
        "[2026-04-21 06:21:00] [FAILED] Acc: x | File: other.mp4 | Err: blocked\n",
        encoding="utf-8",
    )
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)

    client = TestClient(create_app(project_root=tmp_path, store=store, logs_dir=logs_dir))
    response = client.get("/logs/youtube?alias=t")

    assert response.status_code == 200
    assert "YouTube Upload Logs" in response.text
    assert "abc123" in response.text
    assert "first.mp4" in response.text
    assert "other.mp4" not in response.text
    assert "youtu.be/abc123" in response.text


def test_accounts_ui_can_test_cookies_file(tmp_path: Path):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tFALSE\t0\tSID\tvalue\n", encoding="utf-8")
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    store.set_default_cookies_path(cookies)

    client = TestClient(create_app(project_root=tmp_path, store=store))
    response = client.post("/settings/cookies/test", follow_redirects=False)

    assert response.status_code == 303
    follow = client.get(response.headers["location"])
    assert "Cookies OK" in follow.text
    assert "SID" in follow.text


def test_accounts_ui_can_test_account_alias(tmp_path: Path, monkeypatch):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    token_file = token_dir / "delta.pickle"
    token_file.write_bytes(b"token")
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    store.upsert_account("delta", token_file=token_file)

    class DummyCreds:
        expired = False
        refresh_token = "refresh"

    monkeypatch.setattr("yt_project.accounts_ui.refresh_credentials", lambda alias, token_dir=None: DummyCreds())
    monkeypatch.setattr(
        "yt_project.accounts_ui.fetch_channel_profile",
        lambda creds: {"channel_title": "Delta Channel", "channel_id": "UCDELTA", "long_uploads_status": "allowed"},
    )

    client = TestClient(create_app(project_root=tmp_path, store=store))
    response = client.post("/accounts/delta/test-upload", follow_redirects=False)

    assert response.status_code == 303
    follow = client.get(response.headers["location"])
    assert "Test uploader alias" in follow.text
    assert "Delta Channel" in follow.text
    refreshed = store.get_account("delta")
    assert refreshed is not None
    assert refreshed.channel_id == "UCDELTA"
    assert refreshed.long_uploads_status == "allowed"


def test_accounts_ui_login_uses_configured_public_base_url(tmp_path: Path, monkeypatch):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    captured = {}

    def fake_build_authorization_url(*, redirect_uri: str, client_secret_file=None):
        captured["redirect_uri"] = redirect_uri
        return ("https://accounts.google.test/o/oauth2/auth", "state-123")

    monkeypatch.setattr("yt_project.accounts_ui.build_authorization_url", fake_build_authorization_url)
    client = TestClient(
        create_app(
            project_root=tmp_path,
            store=store,
            public_base_url="https://yt.webidn.eu.org",
            oauth_redirect_uri="http://localhost",
        )
    )

    response = client.post("/accounts/login", data={"alias": "main", "note": "utama"})

    assert response.status_code == 200
    assert "https://accounts.google.test/o/oauth2/auth" in response.text
    assert "http://localhost" in response.text
    assert 'target="_blank"' in response.text
    assert "http-equiv='refresh'" not in response.text
    assert captured["redirect_uri"] == "http://localhost"


def test_accounts_ui_manual_login_can_autodetect_alias(tmp_path: Path, monkeypatch):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    captured = {}

    def fake_build_authorization_url(*, redirect_uri: str, client_secret_file=None):
        return ("https://accounts.google.test/o/oauth2/auth", "state-123", "verifier-abc")

    class DummyCreds:
        pass

    def fake_exchange(**kwargs):
        captured.update(kwargs)
        return DummyCreds()

    monkeypatch.setattr("yt_project.accounts_ui.build_authorization_url", fake_build_authorization_url)
    monkeypatch.setattr("yt_project.accounts_ui.exchange_code_for_credentials", fake_exchange)
    monkeypatch.setattr(
        "yt_project.accounts_ui.fetch_channel_profile",
        lambda creds: {
            "channel_title": "Auto Detected Channel",
            "channel_id": "UC777",
            "long_uploads_status": "eligible",
        },
    )
    monkeypatch.setattr("yt_project.accounts_ui.save_credentials", lambda alias, credentials, token_dir=None: token_dir / f"{alias}.pickle")

    client = TestClient(create_app(project_root=tmp_path, store=store, oauth_redirect_uri="http://localhost"))
    login = client.post("/accounts/login", data={"alias": "", "note": "auto"})
    assert login.status_code == 200

    complete = client.post(
        "/accounts/complete-manual",
        data={
            "state": "state-123",
            "callback_url": "http://localhost/?state=state-123&code=abc123",
        },
        follow_redirects=False,
    )

    assert complete.status_code == 303
    assert captured["code_verifier"] == "verifier-abc"
    record = store.get_account("auto_detected_channel")
    assert record is not None
    assert record.note == "auto"
    assert record.channel_id == "UC777"
    assert record.long_uploads_status == "eligible"

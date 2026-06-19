from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from .account_manager import (
    AccountStore,
    build_authorization_url,
    describe_credentials,
    describe_long_upload_risk,
    exchange_code_for_credentials,
    fetch_channel_profile,
    inspect_cookies_file,
    parse_callback_url,
    parse_youtube_upload_history,
    refresh_credentials,
    resolve_account_alias,
    save_credentials,
)


def _redirect_with_message(message: str, level: str = "info") -> RedirectResponse:
    query = urlencode({"message": message, "level": level})
    return RedirectResponse(url=f"/?{query}", status_code=303)


def _build_callback_url(request: Request) -> str:
    explicit = str(getattr(request.app.state, "oauth_redirect_uri", "") or "").strip()
    if explicit:
        return explicit
    configured = str(getattr(request.app.state, "public_base_url", "") or "").strip()
    if configured:
        base = configured.rstrip("/")
        return f"{base}/oauth/youtube/callback"
    return str(request.url_for("oauth_callback"))


def _public_host_label(request: Request) -> str:
    configured = str(getattr(request.app.state, "public_base_url", "") or "").strip()
    if configured:
        parsed = urlsplit(configured)
        return parsed.netloc or configured
    return request.headers.get("host", "localhost")


def _layout(
    *,
    rows: str,
    cookies_value: str,
    public_host: str,
    cookies_status: str = "",
    message: str = "",
    level: str = "info",
) -> str:
    banner = ""
    if message:
        color = "#166534" if level == "success" else "#991b1b" if level == "error" else "#1d4ed8"
        background = "#dcfce7" if level == "success" else "#fee2e2" if level == "error" else "#dbeafe"
        banner = f'<div style="padding:12px;border-radius:8px;margin-bottom:16px;background:{background};color:{color};">{escape(message)}</div>'
    return f"""<!doctype html>
<html lang='id'>
<head>
  <meta charset='utf-8'>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>yt-project account manager</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: Arial, sans-serif; margin: 0; background: #0f172a; color: #e2e8f0; }}
    .page {{ max-width: 1180px; margin: 0 auto; padding: 20px; }}
    .card {{ background: #111827; border: 1px solid #334155; border-radius: 12px; padding: 16px; margin-bottom: 16px; }}
    input, button {{ padding: 10px 12px; border-radius: 8px; border: 1px solid #475569; min-height: 42px; }}
    input {{ background: #020617; color: #e2e8f0; min-width: 220px; flex: 1 1 240px; width: 100%; }}
    button {{ background: #2563eb; color: white; cursor: pointer; width: 100%; }}
    button.secondary {{ background: #334155; }}
    button.danger {{ background: #b91c1c; }}
    .table-wrap {{ width: 100%; overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; min-width: 820px; }}
    td, th {{ border-bottom: 1px solid #334155; padding: 10px 8px; text-align: left; vertical-align: top; }}
    small {{ color: #94a3b8; }}
    a {{ color: #93c5fd; }}
    .muted {{ color: #94a3b8; }}
    .grid {{ display:flex; gap:10px; flex-wrap:wrap; align-items:center; }}
    .stack {{ display:flex; flex-direction:column; gap:10px; }}
    h1, h2 {{ overflow-wrap: anywhere; }}
    @media (max-width: 900px) {{
      .page {{ padding: 12px; }}
      .card {{ padding: 14px; border-radius: 10px; }}
      .grid {{ flex-direction: column; align-items: stretch; }}
      table, thead, tbody, tr, td {{ display: block; width: 100%; }}
      thead {{ display: none; }}
      table {{ min-width: 0; }}
      tr {{ border: 1px solid #334155; border-radius: 10px; margin-bottom: 12px; padding: 8px; background: #0b1220; }}
      td {{ border: 0; padding: 8px 4px; }}
      td::before {{ content: attr(data-label); display: block; font-size: 12px; color: #94a3b8; margin-bottom: 4px; text-transform: uppercase; letter-spacing: .04em; }}
      .table-wrap {{ overflow-x: visible; }}
    }}
  </style>
</head>
<body>
  <div class='page'>
  <h1 style='margin-top:0;'>yt-project account manager</h1>
  {banner}
  <div class='card'>
    <h2>Login akun YouTube direct</h2>
    <form method='post' action='/accounts/login' class='grid'>
      <input name='alias' placeholder='alias akun (opsional, auto-detect jika kosong)'>
      <input name='note' placeholder='catatan akun / channel'>
      <button type='submit'>Login / Relogin</button>
    </form>
    <p class='muted'>Flow utama: OAuth resmi Google/YouTube. Callback publik aktif lewat host: {escape(public_host)}. Jika callback ditolak, halaman berikutnya tetap menyediakan mode paste redirect URL manual.</p>
  </div>
  <div class='card'>
    <h2>Default cookies.txt untuk yt-dlp</h2>
    <form method='post' action='/settings/cookies' class='grid'>
      <input name='default_cookies_path' value='{escape(cookies_value)}' placeholder='/path/to/cookies.txt'>
      <button type='submit'>Simpan</button>
    </form>
    <form method='post' action='/settings/cookies/test' class='grid' style='margin-top:10px;'>
      <button class='secondary' type='submit'>Test cookies.txt</button>
      <small>{cookies_status}</small>
    </form>
    <p class='muted'>Ini hanya untuk downloader yt-dlp. Tidak dipakai untuk upload direct.</p>
  </div>
  <div class='card'>
    <h2>Akun tersimpan</h2>
    <p class='muted'><a href='/download-center'>Buka Download Center</a> untuk workflow yt download, scrape + download, dan epidemic download.</p>
    <div class='table-wrap'>
    <table>
      <thead>
        <tr>
          <th>Alias</th>
          <th>Channel</th>
          <th>Note</th>
          <th>Status</th>
          <th>Aksi</th>
        </tr>
      </thead>
      <tbody>
        {rows}
      </tbody>
    </table>
    </div>
  </div>
  </div>
</body>
</html>"""


def _row_html(alias: str, channel_title: str, channel_id: str, note: str, status: str, token_file: str) -> str:
    log_url = f"/logs/youtube?alias={escape(alias)}"
    return f"""
<tr>
  <td data-label="Alias"><strong>{escape(alias)}</strong><br><small>{escape(token_file)}</small></td>
  <td data-label="Channel">{escape(channel_title or '-')}<br><small>{escape(channel_id or '-')}</small></td>
  <td data-label="Note">
    <form method='post' action='/accounts/{escape(alias)}/note' class='grid'>
      <input name='note' value='{escape(note)}' placeholder='catatan akun'>
      <button class='secondary' type='submit'>Simpan note</button>
    </form>
  </td>
  <td data-label="Status">{status}</td>
  <td data-label="Aksi">
    <div class='grid'>
      <form method='post' action='/accounts/{escape(alias)}/check'><button class='secondary' type='submit'>Check / Refresh</button></form>
      <form method='post' action='/accounts/{escape(alias)}/test-upload'><button class='secondary' type='submit'>Test uploader alias</button></form>
      <a href='{log_url}' target="_blank" rel="noopener noreferrer"><button class='secondary' type='button'>Lihat log</button></a>
      <form method='post' action='/accounts/{escape(alias)}/delete' onsubmit="return confirm('Hapus akun {escape(alias)}?')"><button class='danger' type='submit'>Delete</button></form>
    </div>
  </td>
</tr>
"""


def _youtube_logs_page(rows_html: str, alias_filter: str = "") -> str:
    return f"""<!doctype html>
<html lang='id'>
<head>
  <meta charset='utf-8'>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>YouTube Upload Logs</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: Arial, sans-serif; margin: 0; background: #0f172a; color: #e2e8f0; }}
    .page {{ max-width: 1180px; margin: 0 auto; padding: 16px; }}
    .card {{ background: #111827; border: 1px solid #334155; border-radius: 12px; padding: 16px; margin-bottom: 16px; }}
    a {{ color: #93c5fd; }}
    input, button {{ padding: 10px 12px; border-radius: 8px; border: 1px solid #475569; min-height: 42px; }}
    input {{ background: #020617; color: #e2e8f0; width: 100%; max-width: 240px; }}
    button {{ background: #2563eb; color: white; cursor: pointer; }}
    .grid {{ display:flex; gap:10px; flex-wrap:wrap; align-items:center; }}
    .table-wrap {{ width:100%; overflow-x:auto; }}
    table {{ width:100%; border-collapse: collapse; min-width: 880px; }}
    td, th {{ border-bottom: 1px solid #334155; padding: 10px 8px; text-align:left; vertical-align: top; }}
    .success {{ color:#86efac; }} .failed {{ color:#fca5a5; }} .started {{ color:#93c5fd; }}
    @media (max-width: 900px) {{
      .page {{ padding: 12px; }}
      .grid {{ flex-direction: column; align-items: stretch; }}
      table, thead, tbody, tr, td {{ display:block; width:100%; }}
      thead {{ display:none; }}
      table {{ min-width:0; }}
      tr {{ border:1px solid #334155; border-radius:10px; margin-bottom:12px; padding:8px; background:#0b1220; }}
      td {{ border:0; padding:8px 4px; }}
      td::before {{ content: attr(data-label); display:block; font-size:12px; color:#94a3b8; margin-bottom:4px; text-transform:uppercase; }}
    }}
  </style>
</head>
<body>
  <div class='page'>
    <div class='card'>
      <div class='grid' style='justify-content:space-between;'>
        <div>
          <h1 style='margin:0;'>YouTube Upload Logs</h1>
          <p style='margin:8px 0 0 0;color:#94a3b8;'>Filter alias opsional. Buka dari dashboard akun untuk fokus per channel.</p>
        </div>
        <a href='/'>← Kembali ke dashboard</a>
      </div>
      <form method='get' action='/logs/youtube' class='grid' style='margin-top:12px;'>
        <input name='alias' value='{escape(alias_filter)}' placeholder='filter alias'>
        <button type='submit'>Filter</button>
      </form>
    </div>
    <div class='card'>
      <div class='table-wrap'>
        <table>
          <thead>
            <tr><th>Waktu</th><th>Status</th><th>Alias</th><th>File</th><th>Video</th><th>Error</th></tr>
          </thead>
          <tbody>
            {rows_html}
          </tbody>
        </table>
      </div>
    </div>
  </div>
</body>
</html>"""


def _log_row(entry: dict[str, str]) -> str:
    status = entry.get('status', '')
    css = 'success' if status == 'SUCCESS' else 'failed' if status == 'FAILED' else 'started'
    yt_id = entry.get('yt_id', '')
    video_cell = f"<a href='https://youtu.be/{escape(yt_id)}' target='_blank' rel='noopener noreferrer'>{escape(yt_id)}</a>" if yt_id else '-'
    return f"<tr><td data-label='Waktu'>{escape(entry.get('timestamp',''))}</td><td data-label='Status' class='{css}'>{escape(status)}</td><td data-label='Alias'>{escape(entry.get('alias',''))}</td><td data-label='File'>{escape(entry.get('file',''))}</td><td data-label='Video'>{video_cell}</td><td data-label='Error'>{escape(entry.get('error','')) or '-'}</td></tr>"


def _status_badge(long_uploads_status: str) -> str:
    status = (long_uploads_status or "").strip().lower() or "unknown"
    palette = {
        "allowed": ("#166534", "#dcfce7", "Gunakan untuk >15 menit"),
        "eligible": ("#92400e", "#fef3c7", "Perlu verifikasi long upload"),
        "disallowed": ("#991b1b", "#fee2e2", "Jangan pakai >15 menit"),
        "unknown": ("#1d4ed8", "#dbeafe", "Status belum dicek"),
    }
    fg, bg, note = palette.get(status, palette["unknown"])
    return f"<div style='margin-top:8px;padding:8px 10px;border-radius:8px;background:{bg};color:{fg};'><strong>Long upload: {escape(status)}</strong><br><small style='color:{fg};'>{escape(note)}</small></div>"


def _status_html(record: Any, *, token_dir: str | Path | None = None) -> str:
    pieces = []
    token_exists = bool(getattr(record, "token_file", "")) and Path(getattr(record, "token_file", "")).exists()
    pieces.append(f"<small>Token: {'ada' if token_exists else 'tidak ada'}</small>")
    long_status = str(getattr(record, "long_uploads_status", "") or "")
    try:
        if getattr(record, "alias", ""):
            details = describe_credentials(record.alias, token_dir=token_dir)
            if details.get("token_exists"):
                validity = "valid" if details.get("valid") else "perlu refresh"
                if details.get("expired") is True:
                    validity = "expired"
                pieces.append(f"<small><br>Status: {escape(validity)}</small>")
                if details.get("expiry"):
                    pieces.append(f"<small><br>Expiry: {escape(str(details['expiry']))}</small>")
    except Exception as exc:
        pieces.append(f"<small><br>Creds: {escape(str(exc))}</small>")
    blocked, warning = describe_long_upload_risk(duration_seconds=16 * 60, long_uploads_status=long_status)
    pieces.append(_status_badge(long_status))
    if blocked:
        pieces.append(f"<small><br>{escape(warning)}</small>")
    if getattr(record, "last_error", ""):
        pieces.append(f"<div style='color:#fca5a5'>{escape(record.last_error)}</div>")
    if getattr(record, "last_login_at", ""):
        pieces.append(f"<small><br>Login: {escape(record.last_login_at)}</small>")
    if getattr(record, "last_checked_at", ""):
        pieces.append(f"<small><br>Check: {escape(record.last_checked_at)}</small>")
    return "".join(pieces) or "<span class='muted'>belum dicek</span>"


def _pending_login_page(auth_url: str, state: str, alias: str, redirect_uri: str) -> str:
    return f"""<!doctype html>
<html lang='id'>
<head>
  <meta charset='utf-8'>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Login {escape(alias)}</title>
  <style>body {{ font-family: Arial, sans-serif; margin: 0; background: #0f172a; color: #e2e8f0; }} .page {{ max-width: 820px; margin: 0 auto; padding: 20px; }} input, button {{ padding:10px 12px; border-radius:8px; border:1px solid #475569; min-height:42px; box-sizing:border-box; }} input {{ width: 100%; max-width: 100%; background:#020617; color:#e2e8f0; }} button {{ background:#2563eb; color:white; width:100%; }} a {{ color:#93c5fd; }} .cta {{ display:inline-block; padding:10px 14px; background:#2563eb; color:white; border-radius:8px; text-decoration:none; width:100%; text-align:center; box-sizing:border-box; }} @media (max-width: 900px) {{ .page {{ padding: 12px; }} }}</style>
</head>
<body>
  <div class='page'>
  <h1>Login akun: {escape(alias)}</h1>
  <p>Browser akan diarahkan ke Google. Redirect OAuth aktif ke <code>{escape(redirect_uri)}</code>.</p>
  <p>Karena client OAuth saat ini bertipe installed-app, browser mungkin akan dibawa ke localhost dan gagal terbuka di mesin Anda. Itu normal: copy URL penuh dari address bar lalu paste di form bawah.</p>
  <p><a class='cta' href='{escape(auth_url)}' target="_blank" rel="noopener noreferrer">Buka Google Login di tab baru</a></p>
  <p><a href='{escape(auth_url)}' target="_blank" rel="noopener noreferrer">Atau klik link ini jika tombol utama tidak jalan</a></p>
  <form method='post' action='/accounts/complete-manual'>
    <input type='hidden' name='state' value='{escape(state)}'>
    <p><input name='callback_url' placeholder='Paste full callback URL di sini' required></p>
    <p><button type='submit'>Selesaikan login manual</button></p>
  </form>
  <p><a href='/'>Kembali</a></p>
  </div>
</body>
</html>"""


def create_app(
    project_root: str | Path | None = None,
    store: AccountStore | None = None,
    public_base_url: str | None = None,
    oauth_redirect_uri: str | None = None,
    logs_dir: str | Path | None = None,
) -> FastAPI:
    from .download_ui import register_download_routes

    app = FastAPI(title="yt-project account manager")
    app.state.store = store or AccountStore(project_root=project_root or Path.cwd())
    app.state.pending = {}
    app.state.public_base_url = (public_base_url or "").strip()
    app.state.oauth_redirect_uri = (oauth_redirect_uri or "").strip()
    app.state.logs_dir = Path(logs_dir or "/home/kotacom/.agents/skills/aitoearn-ultimate-poster/logs").expanduser().resolve()
    register_download_routes(app, project_root=project_root or Path.cwd())

    @app.get("/", response_class=HTMLResponse)
    def dashboard(request: Request, message: str = "", level: str = "info", cookies_status: str = "") -> str:
        rows = []
        for record in request.app.state.store.list_accounts():
            rows.append(
                _row_html(
                    record.alias,
                    record.channel_title,
                    record.channel_id,
                    record.note,
                    _status_html(record, token_dir=request.app.state.store.token_dir),
                    record.token_file,
                )
            )
        if not rows:
            rows.append("<tr><td colspan='5' class='muted'>Belum ada akun tersimpan.</td></tr>")
        cookies_path = request.app.state.store.get_default_cookies_path()
        long_upload_hint = "Gunakan badge Long upload untuk menentukan apakah channel aman dipakai upload >15 menit."
        return _layout(
            rows="".join(rows),
            cookies_value=str(cookies_path or ""),
            public_host=_public_host_label(request),
            cookies_status=escape(cookies_status),
            message=message,
            level=level,
        ).replace("<h2>Akun tersimpan</h2>", f"<h2>Akun tersimpan</h2><p class='muted'>{escape(long_upload_hint)}</p>")

    @app.get("/logs/youtube", response_class=HTMLResponse)
    def youtube_logs(alias: str = "") -> str:
        rows = parse_youtube_upload_history(app.state.logs_dir / "yt_upload_history.log")
        alias_filter = alias.strip()
        if alias_filter:
            rows = [row for row in rows if row.get("alias", "") == alias_filter]
        rows_html = "".join(_log_row(row) for row in reversed(rows)) or "<tr><td data-label='Status' colspan='6'>Belum ada log upload.</td></tr>"
        return _youtube_logs_page(rows_html, alias_filter=alias_filter)

    @app.post("/settings/cookies")
    def save_cookies(request: Request, default_cookies_path: str = Form("")):
        request.app.state.store.set_default_cookies_path(default_cookies_path or None)
        return _redirect_with_message("Default cookies.txt berhasil disimpan.", "success")

    @app.post("/settings/cookies/test")
    def test_cookies(request: Request):
        cookies_path = request.app.state.store.get_default_cookies_path()
        if not cookies_path:
            return _redirect_with_message("Default cookies.txt belum diisi.", "error")
        try:
            details = inspect_cookies_file(cookies_path)
            query = urlencode(
                {
                    "message": "Cookies OK.",
                    "level": "success",
                    "cookies_status": f"{details['line_count']} cookie aktif | sample key: {details['cookie_name']}",
                }
            )
            return RedirectResponse(url=f"/?{query}", status_code=303)
        except Exception as exc:
            return _redirect_with_message(f"Test cookies gagal: {exc}", "error")

    @app.post("/accounts/login", response_class=HTMLResponse)
    def login_account(request: Request, alias: str = Form(""), note: str = Form("")) -> str:
        alias = alias.strip()
        redirect_uri = _build_callback_url(request)
        auth_payload = build_authorization_url(redirect_uri=redirect_uri)
        if len(auth_payload) == 2:
            auth_url, state = auth_payload
            code_verifier = None
        else:
            auth_url, state, code_verifier = auth_payload
        request.app.state.pending[state] = {
            "alias": alias,
            "note": note,
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier,
        }
        return _pending_login_page(auth_url, state, alias or "(auto-detect)", redirect_uri)

    def _complete_login(request: Request, state: str, code: str):
        payload = request.app.state.pending.get(state)
        if not payload:
            return _redirect_with_message("State login tidak ditemukan atau sudah kedaluwarsa.", "error")
        alias = payload["alias"]
        try:
            credentials = exchange_code_for_credentials(
                code=code,
                state=state,
                redirect_uri=payload["redirect_uri"],
                code_verifier=payload.get("code_verifier"),
            )
            profile = fetch_channel_profile(credentials)
            channel_title = profile.get("channel_title", "")
            channel_id = profile.get("channel_id", "")
            long_uploads_status = profile.get("long_uploads_status", "")
            final_alias = resolve_account_alias(
                alias,
                channel_title=channel_title,
                channel_id=channel_id,
                store=request.app.state.store,
            )
            token_path = save_credentials(final_alias, credentials, token_dir=request.app.state.store.token_dir)
            request.app.state.store.upsert_account(
                final_alias,
                note=payload.get("note", ""),
                channel_title=channel_title,
                channel_id=channel_id,
                long_uploads_status=long_uploads_status,
                token_file=token_path,
                login_now=True,
                checked_now=True,
                last_error="",
            )
            request.app.state.pending.pop(state, None)
            return _redirect_with_message(f"Login akun '{final_alias}' berhasil.", "success")
        except Exception as exc:
            fallback_alias = resolve_account_alias(alias)
            request.app.state.store.upsert_account(fallback_alias, note=payload.get("note", ""), last_error=str(exc))
            return _redirect_with_message(f"Login akun '{fallback_alias}' gagal: {exc}", "error")

    @app.get("/oauth/youtube/callback", name="oauth_callback")
    def oauth_callback(request: Request, state: str = "", code: str = ""):
        if not state or not code:
            return _redirect_with_message("Callback OAuth tidak lengkap.", "error")
        return _complete_login(request, state, code)

    @app.post("/accounts/complete-manual")
    def complete_manual(request: Request, state: str = Form(...), callback_url: str = Form(...)):
        try:
            callback_state, code = parse_callback_url(callback_url)
        except ValueError as exc:
            return _redirect_with_message(str(exc), "error")
        if callback_state != state:
            return _redirect_with_message("State callback tidak cocok.", "error")
        return _complete_login(request, state, code)

    @app.post("/accounts/{alias}/check")
    def check_account(request: Request, alias: str):
        try:
            creds = refresh_credentials(alias, token_dir=request.app.state.store.token_dir)
            token_path = request.app.state.store.token_path_for_alias(alias)
            profile = fetch_channel_profile(creds)
            channel_title = profile.get("channel_title", "")
            channel_id = profile.get("channel_id", "")
            long_uploads_status = profile.get("long_uploads_status", "")
            request.app.state.store.upsert_account(
                alias,
                channel_title=channel_title,
                channel_id=channel_id,
                long_uploads_status=long_uploads_status,
                token_file=token_path,
                checked_now=True,
                last_error="",
            )
            return _redirect_with_message(f"Akun '{alias}' berhasil dicek.", "success")
        except Exception as exc:
            request.app.state.store.upsert_account(alias, last_error=str(exc))
            return _redirect_with_message(f"Check akun '{alias}' gagal: {exc}", "error")

    @app.post("/accounts/{alias}/test-upload")
    def test_upload_alias(request: Request, alias: str):
        try:
            creds = refresh_credentials(alias, token_dir=request.app.state.store.token_dir)
            token_path = request.app.state.store.token_path_for_alias(alias)
            profile = fetch_channel_profile(creds)
            channel_title = profile.get("channel_title", "")
            channel_id = profile.get("channel_id", "")
            long_uploads_status = profile.get("long_uploads_status", "")
            request.app.state.store.upsert_account(
                alias,
                channel_title=channel_title,
                channel_id=channel_id,
                long_uploads_status=long_uploads_status,
                token_file=token_path,
                checked_now=True,
                last_error="",
            )
            return _redirect_with_message(f"Test uploader alias '{alias}' berhasil.", "success")
        except Exception as exc:
            request.app.state.store.upsert_account(alias, last_error=str(exc))
            return _redirect_with_message(f"Test uploader alias '{alias}' gagal: {exc}", "error")

    @app.post("/accounts/{alias}/note")
    def update_note(request: Request, alias: str, note: str = Form("")):
        request.app.state.store.set_note(alias, note)
        return _redirect_with_message(f"Note akun '{alias}' diperbarui.", "success")

    @app.post("/accounts/{alias}/delete")
    def delete_account(request: Request, alias: str):
        deleted = request.app.state.store.delete_account(alias, remove_token=True)
        if deleted:
            return _redirect_with_message(f"Akun '{alias}' dihapus.", "success")
        return _redirect_with_message(f"Akun '{alias}' tidak ditemukan.", "error")

    return app

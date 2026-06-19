from __future__ import annotations

from html import escape
from pathlib import Path

from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from .download_jobs import create_job, launch_job, list_jobs, read_job


def _download_center_page(jobs_html: str) -> str:
    return f"""<!doctype html>
<html lang='id'>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'>
  <title>Download Center</title>
  <style>
    * {{ box-sizing:border-box; }} body {{ font-family: Arial, sans-serif; margin:0; background:#0f172a; color:#e2e8f0; }}
    .page {{ max-width:1180px; margin:0 auto; padding:16px; }} .card {{ background:#111827; border:1px solid #334155; border-radius:12px; padding:16px; margin-bottom:16px; }}
    .grid {{ display:flex; gap:10px; flex-wrap:wrap; align-items:center; }} .stack {{ display:grid; gap:10px; }}
    input, textarea, button {{ width:100%; padding:10px 12px; min-height:42px; border-radius:8px; border:1px solid #475569; }}
    input, textarea {{ background:#020617; color:#e2e8f0; }} button {{ background:#2563eb; color:#fff; cursor:pointer; }}
    a {{ color:#93c5fd; }} .muted {{ color:#94a3b8; }}
    .two {{ display:grid; grid-template-columns: 1fr 1fr; gap:16px; }}
    @media (max-width: 900px) {{ .page {{ padding:12px; }} .two {{ grid-template-columns:1fr; }} }}
  </style>
</head>
<body><div class='page'>
<div class='card'><div class='grid' style='justify-content:space-between;'><div><h1 style='margin:0;'>Download Center</h1><p class='muted'>YT download, scrape + download, dan epidemic download dalam satu tempat. Download mentah disimpan di assets/, sedangkan result/ khusus muxing/final.</p></div><a href='/'>← Kembali ke dashboard akun</a></div></div>
<div class='two'>
  <div class='card'><h2>YouTube Single Download</h2><p class='muted'>Hasil audio mentah masuk ke assets/audio/youtube/&lt;batch&gt;.</p><p class='muted'>Kolom source: URL video atau keyword pencarian YouTube. Kolom output_format: mp3/mp4. Kolom quality: preset yt-dlp. Kolom batch_name: nama folder hasil.</p><form method='post' action='/download-center/yt-single' class='stack'><input name='source' placeholder='URL atau keyword YouTube' required><div class='grid'><input name='output_format' value='mp3' placeholder='mp3/mp4'><input name='quality' value='best' placeholder='quality'><input name='batch_name' value='download-web' placeholder='batch name'></div><button type='submit'>Run YT Single</button></form></div>
  <div class='card'><h2>YouTube Bulk Download</h2><p class='muted'>Bulk audio masuk ke assets/audio/youtube/&lt;batch&gt;.</p><p class='muted'>Kolom file_path: path file txt berisi URL/keyword. Kolom output_format/quality/batch_name sama seperti single download.</p><form method='post' action='/download-center/yt-bulk' class='stack'><input name='file_path' placeholder='Path file input, mis. input/link-yt.txt' required><div class='grid'><input name='output_format' value='mp3' placeholder='mp3/mp4'><input name='quality' value='best' placeholder='quality'><input name='batch_name' value='bulk-web' placeholder='batch name'></div><button type='submit'>Run YT Bulk</button></form></div>
  <div class='card'><h2>Scrape Chart</h2><p class='muted'>Scrape hanya menulis txt ke input/ dan log job.</p><p class='muted'>Kolom urls: satu URL per baris. Kolom output: file txt tujuan hasil scrape.</p><form method='post' action='/download-center/scrape' class='stack'><textarea name='urls' rows='5' placeholder='Satu URL per baris' required></textarea><input name='output' value='input/link-yt-scraped.txt' placeholder='output txt'><button type='submit'>Run Scrape</button></form></div>
  <div class='card'><h2>Scrape + Download</h2><p class='muted'>Hasil scrape ditulis ke input/, lalu audio masuk ke assets/audio/youtube/&lt;batch&gt;.</p><p class='muted'>Kolom urls: chart URL per baris. Kolom output: txt scrape. Kolom download_format/quality/batch_name: parameter download. Kolom limit: batasi item scrape.</p><form method='post' action='/download-center/scrape-bulk' class='stack'><textarea name='urls' rows='5' placeholder='Satu URL per baris' required></textarea><div class='grid'><input name='output' value='input/link-yt-scraped.txt' placeholder='output txt'><input name='download_format' value='mp3' placeholder='mp3/mp4'><input name='quality' value='best' placeholder='quality'><input name='batch_name' value='chart-bulk-web' placeholder='batch name'><input name='limit' value='' placeholder='limit opsional'></div><button type='submit'>Run Scrape + Download</button></form></div>
  <div class='card'><h2>Epidemic Download</h2><p class='muted'>Default output masuk ke assets/audio/epidemic/default.</p><p class='muted'>Kolom source: URL track Epidemic atau path file txt berisi daftar URL.</p><form method='post' action='/download-center/epidemic' class='stack'><input name='source' placeholder='URL track atau path file daftar URL' required><button type='submit'>Run Epidemic Download</button></form></div>
  <div class='card'><h2>Epidemic Scrape + Download</h2><p class='muted'>Scrape hasil pencarian Epidemic lalu unduh batch ke assets/audio/epidemic/&lt;batch&gt;.</p><p class='muted'>Kolom term: kata kunci pencarian. Kolom limit: jumlah maksimum track. Kolom batch_name: nama batch hasil.</p><form method='post' action='/download-center/epidemic-scrape-bulk' class='stack'><div class='grid'><input name='term' value='rain' placeholder='kata kunci epidemic'><input name='limit' value='25' placeholder='limit'><input name='batch_name' value='epidemic-scrape' placeholder='batch name'></div><button type='submit'>Run Epidemic Scrape + Download</button></form></div>
</div>
<div class='card'><div class='grid' style='justify-content:space-between;'><h2 style='margin:0;'>Download Jobs</h2><a href='/logs/download' target='_blank' rel='noopener noreferrer'>Buka log viewer</a></div>{jobs_html}</div>
</div></body></html>"""


def _jobs_list_html(project_root: Path) -> str:
    jobs = list_jobs(project_root)
    if not jobs:
        return "<p class='muted'>Belum ada job download.</p>"
    items = []
    for job in jobs[:10]:
        items.append(f"<div style='padding:10px 0;border-top:1px solid #334155;'><strong>{escape(job['job_type'])}</strong> · {escape(job['status'])} · <a href='/logs/download?job_id={escape(job['job_id'])}' target='_blank' rel='noopener noreferrer'>{escape(job['job_id'])}</a></div>")
    return ''.join(items)


def _logs_page(rows_html: str) -> str:
    return f"""<!doctype html><html lang='id'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'><title>Download Job Logs</title><style>*{{box-sizing:border-box}} body{{font-family:Arial,sans-serif;margin:0;background:#0f172a;color:#e2e8f0}} .page{{max-width:1180px;margin:0 auto;padding:16px}} .card{{background:#111827;border:1px solid #334155;border-radius:12px;padding:16px;margin-bottom:16px}} pre{{white-space:pre-wrap;word-break:break-word;background:#020617;padding:12px;border-radius:8px;overflow:auto}} a{{color:#93c5fd}}</style></head><body><div class='page'><div class='card'><div style='display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap'><h1 style='margin:0;'>Download Job Logs</h1><a href='/download-center'>← Kembali ke download center</a></div></div><div class='card'>{rows_html}</div></div></body></html>"""


def register_download_routes(app: FastAPI, *, project_root: str | Path) -> None:
    root = Path(project_root).expanduser().resolve()

    def _redirect_to_job(job_id: str) -> RedirectResponse:
        return RedirectResponse(url=f'/logs/download?job_id={job_id}', status_code=303)

    @app.get('/download-center', response_class=HTMLResponse)
    def download_center() -> str:
        return _download_center_page(_jobs_list_html(root))

    @app.post('/download-center/yt-single')
    def yt_single(source: str = Form(...), output_format: str = Form('mp3'), quality: str = Form('best'), batch_name: str = Form('download-web')):
        job = create_job(root, job_type='yt-single', payload={'source': source, 'output_format': output_format, 'quality': quality, 'batch_name': batch_name})
        launch_job(root, job['job_id'])
        return _redirect_to_job(job['job_id'])

    @app.post('/download-center/yt-bulk')
    def yt_bulk(file_path: str = Form(...), output_format: str = Form('mp3'), quality: str = Form('best'), batch_name: str = Form('bulk-web')):
        job = create_job(root, job_type='yt-bulk', payload={'file_path': file_path, 'output_format': output_format, 'quality': quality, 'batch_name': batch_name})
        launch_job(root, job['job_id'])
        return _redirect_to_job(job['job_id'])

    @app.post('/download-center/scrape')
    def scrape(urls: str = Form(...), output: str = Form('input/link-yt-scraped.txt')):
        items = [line.strip() for line in urls.splitlines() if line.strip()]
        job = create_job(root, job_type='scrape', payload={'urls': items, 'output': output})
        launch_job(root, job['job_id'])
        return _redirect_to_job(job['job_id'])

    @app.post('/download-center/scrape-bulk')
    def scrape_bulk(urls: str = Form(...), output: str = Form('input/link-yt-scraped.txt'), download_format: str = Form('mp3'), quality: str = Form('best'), batch_name: str = Form('chart-bulk-web'), limit: str = Form('')):
        items = [line.strip() for line in urls.splitlines() if line.strip()]
        payload = {'urls': items, 'output': output, 'download_format': download_format, 'quality': quality, 'batch_name': batch_name, 'limit': int(limit) if limit.strip() else None}
        job = create_job(root, job_type='scrape-bulk', payload=payload)
        launch_job(root, job['job_id'])
        return _redirect_to_job(job['job_id'])

    @app.post('/download-center/epidemic')
    def epidemic(source: str = Form(...)):
        job = create_job(root, job_type='epidemic', payload={'source': source})
        launch_job(root, job['job_id'])
        return _redirect_to_job(job['job_id'])

    @app.post('/download-center/epidemic-scrape-bulk')
    def epidemic_scrape_bulk(term: str = Form('rain'), limit: str = Form('25'), batch_name: str = Form('epidemic-scrape')):
        payload = {'term': term, 'limit': int(limit) if limit.strip() else 25, 'batch_name': batch_name}
        job = create_job(root, job_type='epidemic-scrape-bulk', payload=payload)
        launch_job(root, job['job_id'])
        return _redirect_to_job(job['job_id'])

    @app.get('/logs/download', response_class=HTMLResponse)
    def download_logs(job_id: str = '') -> str:
        if job_id:
            job = read_job(root, job_id)
            log_text = Path(job['log_path']).read_text(encoding='utf-8', errors='ignore') if Path(job['log_path']).exists() else ''
            body = f"<p><strong>Job ID:</strong> {escape(job['job_id'])}</p><p><strong>Type:</strong> {escape(job['job_type'])}</p><p><strong>Status:</strong> {escape(job['status'])}</p><pre>{escape(log_text or '(log kosong)')}</pre>"
            return _logs_page(body)
        jobs = list_jobs(root)
        body = ''.join(f"<div style='padding:10px 0;border-top:1px solid #334155;'><a href='/logs/download?job_id={escape(job['job_id'])}'>{escape(job['job_id'])}</a> · {escape(job['job_type'])} · {escape(job['status'])}</div>" for job in jobs) or "<p>Belum ada job.</p>"
        return _logs_page(body)

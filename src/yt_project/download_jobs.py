from __future__ import annotations

from datetime import datetime
from pathlib import Path
import json
import subprocess
import uuid


def jobs_root(project_root: str | Path) -> Path:
    root = Path(project_root).expanduser().resolve() / 'assets' / 'temp' / 'download-jobs'
    root.mkdir(parents=True, exist_ok=True)
    return root


def _job_dir(project_root: str | Path, job_id: str) -> Path:
    path = jobs_root(project_root) / job_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def create_job(project_root: str | Path, *, job_type: str, payload: dict) -> dict:
    job_id = uuid.uuid4().hex[:12]
    job_dir = _job_dir(project_root, job_id)
    log_path = job_dir / 'job.log'
    meta = {
        'job_id': job_id,
        'job_type': job_type,
        'status': 'pending',
        'payload': payload,
        'created_at': datetime.now().isoformat(timespec='microseconds'),
        'updated_at': datetime.now().isoformat(timespec='microseconds'),
        'pid': None,
        'job_path': str(job_dir),
        'log_path': str(log_path),
    }
    log_path.touch()
    (job_dir / 'job.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return meta


def read_job(project_root: str | Path, job_id: str) -> dict:
    return json.loads((_job_dir(project_root, job_id) / 'job.json').read_text(encoding='utf-8'))


def update_job(project_root: str | Path, job_id: str, **changes) -> dict:
    job = read_job(project_root, job_id)
    job.update(changes)
    job['updated_at'] = datetime.now().isoformat(timespec='microseconds')
    (_job_dir(project_root, job_id) / 'job.json').write_text(json.dumps(job, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return job


def list_jobs(project_root: str | Path) -> list[dict]:
    root = jobs_root(project_root)
    rows = []
    for path in root.iterdir():
        meta = path / 'job.json'
        if meta.exists():
            rows.append(json.loads(meta.read_text(encoding='utf-8')))
    return sorted(rows, key=lambda row: row.get('created_at', ''), reverse=True)


def build_job_command(project_root: Path, job: dict) -> list[str]:
    py = str(project_root / '.venv' / 'bin' / 'python')
    payload = job.get('payload', {})
    job_type = job['job_type']
    if job_type == 'yt-single':
        return [py, '-m', 'yt_project', 'download', payload['source'], '--format', payload.get('output_format', 'mp3'), '--quality', payload.get('quality', 'best'), '--batch-name', payload.get('batch_name', 'download-job')]
    if job_type == 'yt-bulk':
        return [py, '-m', 'yt_project', 'bulk', '--file', payload['file_path'], '--format', payload.get('output_format', 'mp3'), '--quality', payload.get('quality', 'best'), '--batch-name', payload.get('batch_name', 'bulk-job')]
    if job_type == 'scrape':
        cmd = [py, '-m', 'yt_project', 'scrape', '--output', payload['output']]
        cmd.extend(payload.get('urls', []))
        return cmd
    if job_type == 'scrape-bulk':
        cmd = [py, '-m', 'yt_project', 'chart-bulk', '--output', payload['output'], '--download-format', payload.get('download_format', 'mp3'), '--quality', payload.get('quality', 'best'), '--batch-name', payload.get('batch_name', 'chart-bulk')]
        if payload.get('limit'):
            cmd.extend(['--limit', str(payload['limit'])])
        cmd.extend(payload.get('urls', []))
        return cmd
    if job_type == 'epidemic':
        return [py, 'brainwave-rain/download_epidemic.py', payload['source']]
    if job_type == 'epidemic-scrape-bulk':
        cmd = [py, 'brainwave-rain/scrape_playwright.py', '--term', payload.get('term', 'rain'), '--limit', str(payload.get('limit', 25)), '--batch-name', payload.get('batch_name', 'epidemic-scrape')]
        return cmd
    raise ValueError(f'unsupported job type: {job_type}')


def launch_job(project_root: str | Path, job_id: str) -> int:
    root = Path(project_root).expanduser().resolve()
    job = read_job(root, job_id)
    log_path = Path(job['log_path'])
    handle = log_path.open('a', encoding='utf-8')
    cmd = build_job_command(root, job)
    proc = subprocess.Popen(cmd, cwd=str(root), stdout=handle, stderr=subprocess.STDOUT, start_new_session=True)
    handle.close()
    update_job(root, job_id, status='running', pid=proc.pid)
    return proc.pid

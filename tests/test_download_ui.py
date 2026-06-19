from pathlib import Path

from fastapi.testclient import TestClient

from yt_project.account_manager import AccountStore
from yt_project.accounts_ui import create_app
from yt_project.download_jobs import create_job, update_job


def test_download_center_page_renders(tmp_path: Path):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)

    client = TestClient(create_app(project_root=tmp_path, store=store, logs_dir=logs_dir))
    response = client.get('/download-center')

    assert response.status_code == 200
    assert 'Download Center' in response.text
    assert 'YouTube Single Download' in response.text
    assert 'Scrape + Download' in response.text
    assert 'Epidemic Download' in response.text
    assert 'Epidemic Scrape + Download' in response.text
    assert 'Kolom source' in response.text
    assert 'Kolom term' in response.text


def test_download_center_submission_creates_job_and_redirects(tmp_path: Path, monkeypatch):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    launched = {}

    monkeypatch.setattr("yt_project.download_ui.launch_job", lambda project_root, job_id: launched.setdefault('job_id', job_id))

    client = TestClient(create_app(project_root=tmp_path, store=store, logs_dir=logs_dir))
    response = client.post('/download-center/yt-single', data={
        'source': 'https://www.youtube.com/watch?v=abc123',
        'output_format': 'mp3',
        'quality': 'best',
        'batch_name': 'demo',
    }, follow_redirects=False)

    assert response.status_code == 303
    assert '/logs/download?job_id=' in response.headers['location']
    assert launched['job_id']


def test_download_logs_viewer_shows_job_and_log(tmp_path: Path):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    job = create_job(tmp_path, job_type='yt-single', payload={'source': 'abc'})
    Path(job['log_path']).write_text('line one\nline two\n', encoding='utf-8')
    update_job(tmp_path, job['job_id'], status='running')

    client = TestClient(create_app(project_root=tmp_path, store=store, logs_dir=logs_dir))
    response = client.get(f"/logs/download?job_id={job['job_id']}")

    assert response.status_code == 200
    assert 'Download Job Logs' in response.text
    assert 'line one' in response.text
    assert job['job_id'] in response.text


def test_download_center_epidemic_scrape_submission_creates_job(tmp_path: Path, monkeypatch):
    token_dir = tmp_path / "tokens"
    token_dir.mkdir()
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    store = AccountStore(project_root=tmp_path, token_dir=token_dir)
    launched = {}

    monkeypatch.setattr("yt_project.download_ui.launch_job", lambda project_root, job_id: launched.setdefault('job_id', job_id))

    client = TestClient(create_app(project_root=tmp_path, store=store, logs_dir=logs_dir))
    response = client.post('/download-center/epidemic-scrape-bulk', data={
        'term': 'rain tent',
        'limit': '25',
        'batch_name': 'rain-pack',
    }, follow_redirects=False)

    assert response.status_code == 303
    assert '/logs/download?job_id=' in response.headers['location']
    assert launched['job_id']

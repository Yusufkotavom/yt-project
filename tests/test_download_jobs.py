from pathlib import Path

from yt_project.download_jobs import build_job_command, create_job, list_jobs, read_job, update_job


def test_create_and_update_job(tmp_path: Path):
    job = create_job(tmp_path, job_type="yt-single", payload={"source": "abc"})

    assert job["job_type"] == "yt-single"
    assert Path(job["job_path"]).exists()
    assert Path(job["log_path"]).exists()

    update_job(tmp_path, job["job_id"], status="running", pid=1234)
    loaded = read_job(tmp_path, job["job_id"])

    assert loaded["status"] == "running"
    assert loaded["pid"] == 1234


def test_list_jobs_returns_newest_first(tmp_path: Path):
    first = create_job(tmp_path, job_type="yt-single", payload={"source": "a"})
    second = create_job(tmp_path, job_type="epidemic", payload={"source": "b"})

    jobs = list_jobs(tmp_path)

    assert jobs[0]["job_id"] == second["job_id"]
    assert jobs[1]["job_id"] == first["job_id"]


def test_build_job_command_for_scrape_bulk(tmp_path: Path):
    job = create_job(tmp_path, job_type="scrape-bulk", payload={
        "urls": ["https://kworb.net/youtube/trending.html"],
        "output": str(tmp_path / "input.txt"),
        "download_format": "mp3",
        "quality": "best",
        "batch_name": "demo",
        "limit": 5,
    })

    cmd = build_job_command(Path('/home/kotacom/yt-project'), job)

    assert cmd[:3] == ["/home/kotacom/yt-project/.venv/bin/python", "-m", "yt_project"]
    assert "chart-bulk" in cmd
    assert "--limit" in cmd
    assert "5" in cmd


def test_build_job_command_for_epidemic_file(tmp_path: Path):
    urls = tmp_path / "epidemic.txt"
    urls.write_text("https://www.epidemicsound.com/track/abc\n", encoding='utf-8')
    job = create_job(tmp_path, job_type="epidemic", payload={"source": str(urls)})

    cmd = build_job_command(Path('/home/kotacom/yt-project'), job)

    assert cmd[:2] == ["/home/kotacom/yt-project/.venv/bin/python", "brainwave-rain/download_epidemic.py"]
    assert str(urls) in cmd


def test_build_job_command_for_epidemic_scrape_bulk(tmp_path: Path):
    job = create_job(tmp_path, job_type="epidemic-scrape-bulk", payload={"term": "rain tent", "limit": 25, "batch_name": "rain-pack"})

    cmd = build_job_command(Path('/home/kotacom/yt-project'), job)

    assert cmd[:2] == ["/home/kotacom/yt-project/.venv/bin/python", "brainwave-rain/scrape_playwright.py"]
    assert "rain tent" in cmd
    assert "25" in cmd

from __future__ import annotations

from pathlib import Path

from yt_project.composer import MergePlan, _build_tracklist_lines, compose_video, compose_video_batch
from yt_project.config import ensure_project_dirs, get_project_paths


def test_compose_video_batch_logs_progress_and_creates_ten_runs(monkeypatch, tmp_path: Path, capsys):
    paths = get_project_paths(tmp_path)
    ensure_project_dirs(paths)

    audio_dir = tmp_path / "assets" / "audio" / "master_lagu_nostalgia"
    footage_dir = tmp_path / "assets" / "footage"
    audio_dir.mkdir(parents=True, exist_ok=True)
    footage_dir.mkdir(parents=True, exist_ok=True)

    for index in range(1, 21):
        (audio_dir / f"{index:02d}.mp3").write_text("audio", encoding="utf-8")
    for index in range(1, 4):
        (footage_dir / f"clip-{index:02d}.mp4").write_text("video", encoding="utf-8")

    monkeypatch.setattr("yt_project.composer.random.sample", lambda seq, count: list(seq)[:count])
    monkeypatch.setattr("yt_project.composer.random.choice", lambda seq: list(seq)[0])
    monkeypatch.setattr("yt_project.composer.probe_duration", lambda path: 123.4)
    monkeypatch.setattr("yt_project.composer.subprocess.run", lambda *args, **kwargs: None)

    result = compose_video_batch(
        audio_dir,
        footage_dir,
        paths.result_merged / "run10",
        workdir=paths.temp / "render-work",
        preset="veryfast",
        paths=paths,
        batch_name="run10",
        job_count=10,
        track_count=20,
    )
    out = capsys.readouterr().out

    assert len(result.runs) == 10
    assert result.batch_name == "run10"
    assert result.output_dir == paths.result_merged / "run10"
    assert "run10 |   0% | mulai batch render 10 video | lagu tiap video: 20 | footage acak" in out
    assert "run10 | video 1/10 |   0% | mulai" in out
    assert "run10 | video 10/10 | 100% | jadi -> 10.mp4" in out
    assert "# === selesai batch run10 | total video 10 | output" in out

    log_path = paths.result_logs_dir / "run10.log"
    assert log_path.exists()
    log_text = log_path.read_text(encoding="utf-8")
    assert "mulai batch render 10 video" in log_text
    assert "jadi -> 10.mp4" in log_text
    assert "selesai batch run10" in log_text


def test_compose_video_batch_auto_cleanup_from_two_thirds_progress(monkeypatch, tmp_path: Path):
    paths = get_project_paths(tmp_path)
    ensure_project_dirs(paths)

    audio_dir = tmp_path / "assets" / "audio" / "master_lagu_nostalgia"
    footage_dir = tmp_path / "assets" / "footage"
    audio_dir.mkdir(parents=True, exist_ok=True)
    footage_dir.mkdir(parents=True, exist_ok=True)

    output_dir = paths.result_merged / "cleanup-demo"

    def _fake_compose_one(audio_folder, footage_folder, output, *_args, **_kwargs):
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("video", encoding="utf-8")
        meta_path = output.with_suffix(".json")
        meta_path.write_text("{}", encoding="utf-8")
        return MergePlan(
            audio_inputs=[Path(audio_folder) / "a.mp3"],
            footage_input=Path(footage_folder) / "clip.mp4",
            duration=120.0,
            output=output,
            metadata_path=meta_path,
        )

    monkeypatch.setattr("yt_project.composer._compose_one", _fake_compose_one)

    result = compose_video_batch(
        audio_dir,
        footage_dir,
        output_dir,
        workdir=paths.temp / "render-work",
        preset="veryfast",
        paths=paths,
        batch_name="cleanup-demo",
        job_count=6,
        track_count=20,
    )

    assert len(result.runs) == 6
    assert not (output_dir / "01.mp4").exists()
    assert not (output_dir / "02.mp4").exists()
    assert not (output_dir / "03.mp4").exists()
    assert (output_dir / "04.mp4").exists()
    assert (output_dir / "05.mp4").exists()
    assert (output_dir / "06.mp4").exists()


def test_compose_video_cleans_workdir_after_success(monkeypatch, tmp_path: Path):
    paths = get_project_paths(tmp_path)
    ensure_project_dirs(paths)
    audio_dir = tmp_path / "assets" / "audio" / "youtube" / "batch"
    footage_dir = tmp_path / "assets" / "footage"
    audio_dir.mkdir(parents=True, exist_ok=True)
    footage_dir.mkdir(parents=True, exist_ok=True)
    track = audio_dir / "01.mp3"
    track.write_text("audio", encoding="utf-8")
    clip = footage_dir / "clip.mp4"
    clip.write_text("video", encoding="utf-8")
    workdir = paths.temp / "render-work" / "single"
    output = paths.result_merged / "single.mp4"

    monkeypatch.setattr("yt_project.composer.pick_audio_tracks", lambda folder, track_count=None: [track])
    monkeypatch.setattr("yt_project.composer.pick_footage_clip", lambda folder: clip)

    def fake_merge_audio_tracks(tracks, output_audio, audio_workdir):
        audio_workdir.mkdir(parents=True, exist_ok=True)
        (audio_workdir / "audio_concat.txt").write_text("concat", encoding="utf-8")
        output_audio.write_text("merged", encoding="utf-8")
        return output_audio

    def fake_normalize_footage(input_file, output_file, preset='veryfast'):
        output_file.write_text("norm", encoding="utf-8")
        return output_file

    def fake_subprocess_run(cmd, check=True):
        output.write_text("video", encoding="utf-8")
        return None

    monkeypatch.setattr("yt_project.composer.merge_audio_tracks", fake_merge_audio_tracks)
    monkeypatch.setattr("yt_project.composer.normalize_footage", fake_normalize_footage)
    monkeypatch.setattr("yt_project.composer.probe_duration", lambda path: 61.0)
    monkeypatch.setattr("yt_project.composer.build_merge_metadata", lambda label, tracks, duration: {"title": label, "description": "ok", "tags": []})
    monkeypatch.setattr("yt_project.composer.build_looped_video_command", lambda *args, **kwargs: ["echo", "ok"])
    monkeypatch.setattr("yt_project.composer.subprocess.run", fake_subprocess_run)
    monkeypatch.setattr("yt_project.composer.export_render_package", lambda paths, video_path, metadata: (paths.result_render_dir / "single", None))

    plan = compose_video(audio_dir, footage_dir, output, workdir=workdir, preset="veryfast", paths=paths, batch_name="single")

    assert plan.output == output
    assert output.exists()
    assert not workdir.exists()


def test_build_tracklist_lines_starts_at_zero_and_clips_to_total_duration(monkeypatch):
    tracks = [
        Path("Artist A - Song A.mp3"),
        Path("Artist B - Song B.mp3"),
        Path("Artist C - Song C.mp3"),
    ]
    durations = iter([100.0, 100.0, 100.0])
    monkeypatch.setattr("yt_project.composer.probe_duration", lambda _path: next(durations))

    lines = _build_tracklist_lines(tracks, duration=150.0)

    assert lines[0].startswith("00:00 ")
    assert lines[1].startswith("01:40 ")
    assert len(lines) == 2
    assert sum(1 for line in lines if line.startswith("00:00 ")) == 1

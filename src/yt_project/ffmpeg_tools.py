from __future__ import annotations

import subprocess
from pathlib import Path

def run_command(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(args, check=check, capture_output=True, text=True)

def probe_duration(path: str | Path) -> float:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    result = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return float(result.stdout.strip())

def ffmpeg_preset_value(preset: str) -> str:
    allowed = {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow"}
    if preset not in allowed:
        raise ValueError(f"invalid preset: {preset}")
    return preset

def build_audio_concat_filter(inputs: int) -> str:
    if inputs < 1:
        raise ValueError("inputs must be >= 1")
    parts = [f"[{i}:a]" for i in range(inputs)]
    return "".join(parts) + f"concat=n={inputs}:v=0:a=1[outa]"

def normalized_footage_filter(width: int, height: int, fps: int = 30) -> str:
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
        f"fps={fps},format=yuv420p"
    )

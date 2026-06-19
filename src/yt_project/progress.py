from __future__ import annotations

from math import floor


def percent(current: int, total: int) -> int:
    if total <= 0:
        return 0
    return max(0, min(100, floor((current / total) * 100)))


def section(title: str) -> str:
    return f"# === {title} ==="


def line(message: str, current: int | None = None, total: int | None = None) -> str:
    if current is None or total is None:
        return message
    return f"[{current}/{total} | {percent(current, total)}%] {message}"


def job_line(job_index: int, total_jobs: int, message: str) -> str:
    return line(message, job_index, total_jobs)


def step_line(step_index: int, total_steps: int, message: str) -> str:
    return line(message, step_index, total_steps)


def total_line(done: int, total: int, message: str) -> str:
    return line(message, done, total)

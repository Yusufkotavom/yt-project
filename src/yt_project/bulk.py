from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .sources import SourceItem, parse_bulk_file, parse_bulk_text


@dataclass(frozen=True)
class BulkJobPlan:
    items: list[SourceItem]
    source_file: Path | None = None


def build_bulk_plan(file_path: Path | None = None, text: str | None = None) -> BulkJobPlan:
    if file_path is None and text is None:
        raise ValueError("file_path or text is required")
    if file_path is not None:
        return BulkJobPlan(items=parse_bulk_file(file_path), source_file=file_path)
    return BulkJobPlan(items=parse_bulk_text(text or ""), source_file=None)

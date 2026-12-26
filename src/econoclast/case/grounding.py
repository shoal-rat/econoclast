"""Source locations for paper quotations and local evidence files."""

from __future__ import annotations

import os
from bisect import bisect_right
from contextlib import contextmanager
from pathlib import Path

from econoclast.tesserae.models import Paper
from econoclast.tesserae.sanitize import locate_quote


@contextmanager
def _open_artifact(root: Path, path: str | Path):
    """Use case-relative names for internal files and absolute names for external files."""
    root = Path(root).resolve()
    file = (root / Path(path).expanduser()).resolve()
    if os.environ.get("ECONOCLAST_CASE_MATERIALS") == "1" and not file.is_relative_to(root):
        raise ValueError("Choose a file supplied for this case.")
    if not file.is_file():
        raise ValueError(f"Choose a readable regular file: there is none at {path}.")
    name = file.relative_to(root).as_posix() if file.is_relative_to(root) else str(file)
    try:
        with file.open("rb") as stream:
            yield name, stream
    except OSError as exc:
        raise ValueError("Evidence file unavailable.") from exc


def artifact_ref(root: Path, path: str | Path) -> dict:
    with _open_artifact(root, path) as (name, stream):
        return {"path": name, "bytes": os.fstat(stream.fileno()).st_size}


def paper_version(paper: Paper) -> dict:
    return {"source": Path(paper.path).name, "format": paper.source_format}


def check_quote(paper: Paper, quote: str, version: dict | None = None, *, root: Path | None = None) -> dict:
    """Locate a passage in the loaded text, including section and PDF page when available."""
    result = locate_quote(paper.text, quote)
    if result["found"]:
        start = result["start_char"]
        for section in reversed(paper.sections):
            if section.start_char <= start:
                result["section"] = section.name
                break
        offsets = paper.meta.get("page_starts")
        if offsets:
            result["page"] = bisect_right(offsets, start)
            result["end_page"] = bisect_right(offsets, result["end_char"] - 1)
    return {**result, "version": paper_version(paper)}


def check_source_quote(root: Path, path: str | Path, quote: str) -> dict:
    """Locate a passage in a local UTF-8 source."""
    try:
        with _open_artifact(root, path) as (name, stream):
            raw = stream.read()
            text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return {"found": False, "reason": "not_text"}
    except ValueError as exc:
        return {"found": False, "reason": "source_unavailable", "advice": str(exc)}
    return {**locate_quote(text, quote), "artifact": {"path": name, "bytes": len(raw)}}

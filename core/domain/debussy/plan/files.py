"""files: the plan's file on this machine, `plans/plan.toml` of the instance. It reads it and writes nothing."""

from __future__ import annotations

from pathlib import Path


def read(path: Path | None) -> str | None:
    """The file's text; None when there is no file (or no instance)."""
    if path is None or not path.is_file():
        return None
    return path.read_text(encoding="utf-8")

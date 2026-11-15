"""pin: the version of Debussy an installed instance runs, as its repository pins it (ADR 0015, 0064 D3): the tag of `debussy-cli` in the
instance's `pyproject.toml`, which `uv sync` reads. An update moves it, and puts it back when a step after it fails.

    read(folder)               the tag the pin names without its `v` (`0.3.0`, `0.4.0-nightly.2`), or None: no `pyproject.toml`, or it
                               pins Debussy by no tag (a path, a branch)
    rewrite(folder, version)   the pin moved to `v<version>`; a `Pin`, whose `undo()` puts `pyproject.toml` and `uv.lock` back as they were
                               (the lock `uv sync` rewrites, or made, goes with it). NOT_PINNED (refused) when `read` finds none"""

from __future__ import annotations

import re
from pathlib import Path

from debussy.kernel.errors import refused

FILES = ("pyproject.toml", "uv.lock")  # what an update moves: the pin and the lock that follows it
TAG = re.compile(r'(\bdebussy-cli\s*=\s*\{[^}\n]*?\btag\s*=\s*"v)([^"\n]*)(")')


class Pin:
    """What `rewrite` replaced, to put back."""

    def __init__(self, folder: Path):
        self._before = {folder / f: (folder / f).read_bytes() if (folder / f).is_file() else None for f in FILES}

    def undo(self) -> None:
        for path, content in self._before.items():
            if content is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(content)


def read(folder: Path) -> str | None:
    try:
        m = TAG.search((folder / FILES[0]).read_text(encoding="utf-8"))
    except OSError:
        return None
    return m.group(2) if m else None


def rewrite(folder: Path, version: str) -> Pin:
    if read(folder) is None:
        raise refused(
            "NOT_PINNED", f"{folder / FILES[0]} n'épingle pas debussy-cli par un tag : la mise à jour n'a pas de version à y écrire"
        )
    pin = Pin(folder)
    path = folder / FILES[0]
    path.write_text(TAG.sub(lambda m: f"{m.group(1)}{version}{m.group(3)}", path.read_text(encoding="utf-8"), count=1), encoding="utf-8")
    return pin

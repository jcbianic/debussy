"""context: the instructions a folder's `CLAUDE.md` files give, read by Debussy (an adapter: it reads files). A session of an agent runs
without the settings of the repository it works in, so that the skills of that repository are not its own (ADR 0066); Claude Code then reads
no `CLAUDE.md` either, and Debussy gives them back, their `@imports` resolved, as a file added to the system prompt.

    gathered(folder)    the text of the `CLAUDE.md` of `folder` and of each folder above it, the nearest last, each with the files it imports
                        (`@path`, relative to the file that says it, five levels deep at most, each file once); empty when there is none"""

from __future__ import annotations

import re
from pathlib import Path

NAMES = ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md")
DEPTH = 5
LIMIT = 200_000  # bytes read of one file
IMPORT = re.compile(r"(?<![\w`@/])@([\w][\w./-]*)")


def imports(text: str) -> list[str]:
    """The paths a text imports with `@path`: outside fenced code and inline code, relative (no `~`, no absolute path)."""
    found: list[str] = []
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced:
            continue
        for path in IMPORT.findall(re.sub(r"`[^`]*`", "", line)):
            path = path.rstrip(".")
            if "/" in path or "." in path:
                found.append(path)
    return list(dict.fromkeys(found))


def gathered(folder: Path) -> str:
    seen: set[Path] = set()
    parts: list[str] = []
    for above in reversed([folder, *folder.parents]):
        for name in NAMES:
            _read(above / name, parts, seen, 0)
    return "\n\n".join(parts)


def _read(path: Path, parts: list[str], seen: set[Path], depth: int) -> None:
    try:
        real = path.resolve()
        if real in seen or not real.is_file():
            return
        text = real.read_bytes()[:LIMIT].decode("utf-8", "replace")
    except OSError:
        return
    seen.add(real)
    parts.append(f"Contents of {path} (instructions of the repository):\n\n{text.strip()}")
    if depth < DEPTH:
        for ref in imports(text):
            _read(path.parent / ref, parts, seen, depth + 1)

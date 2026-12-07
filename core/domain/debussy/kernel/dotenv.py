"""dotenv: the one reader and writer of a `.env` file's variable, as Vibe reads it (the last line that sets it wins, quotes and `export`
dropped). The account (which writes the key) and the session (which asks whether it is there) share it, so they cannot disagree.

    read(path, name)         the value, "" when the file or the variable is missing or the last line leaves it empty
    present(path, names)     the names, among `names`, the file gives a value (never the value itself)
    write(path, name, value) the file replaced whole, mode 0600, the variable's line set (`value`) or taken out (None), other lines kept
    secure(path)             the file put back in mode 0600 (what a tool that wrote it does not guarantee)
    setting(line, name)      what one line gives to `name`, None when it gives it to nothing else"""

from __future__ import annotations

import contextlib
import os
from collections.abc import Iterable
from pathlib import Path


def setting(line: str, name: str) -> str | None:
    s = line.strip().removeprefix("export ").lstrip()
    var, eq, value = s.partition("=")
    if not eq or var.strip() != name:
        return None
    return value.strip().strip("\"'")


def read(path: Path, name: str) -> str:
    value = ""
    for line in _lines(path):
        if (m := setting(line, name)) is not None:
            value = m
    return value


def values(path: Path, names: Iterable[str]) -> dict[str, str]:
    """The names among `names` that `path` gives a value, with it."""
    return {n: v for n in names if (v := read(path, n))}


def present(path: Path, names: Iterable[str]) -> set[str]:
    return {n for n in names if read(path, n)}


def write(path: Path, name: str, value: str | None) -> None:
    lines: list[str] = []
    placed = value is None
    for line in _lines(path):
        if setting(line, name) is None:
            lines.append(line)
        elif not placed:  # the first line that set it keeps its place; a second one, shadowing it, goes
            lines.append(f"{name}={value}")
            placed = True
    if not placed:
        lines.append(f"{name}={value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if value is None and not path.exists():
        return
    tmp = path.parent / f"{path.name}.{os.getpid()}.tmp"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write("".join(f"{line}\n" for line in lines))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        with contextlib.suppress(OSError):
            tmp.unlink()


def secure(path: Path) -> None:
    with contextlib.suppress(OSError):
        path.chmod(0o600)


def _lines(path: Path) -> list[str]:
    try:
        return path.read_text().splitlines()
    except OSError, UnicodeDecodeError:
        return []

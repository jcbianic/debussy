"""catalogue: a file of the instance's root that defines things by name, read again only when its `stat` moves (an adapter: it reads a
file). `mcp.toml` (connectors) and `hooks.toml` (hooks) are two of them: the rule of the cache is written here once.

    Catalogue(path, parse).read()   (what the file defines, why it is unreadable): a file that is absent defines nothing and says nothing;
                                    `parse(path)` says both for one version of the file, and is called again only when it changed
    tables(path, file, one)         the `parse` of a TOML file of named tables, each read by `one(name, value)`"""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any


def tables[T](path: Path, file: str, one: Callable[[str, Any], T]) -> tuple[dict[str, T], str]:
    """Each table of `path` as `one` reads it, or nothing and why `file` is refused (`one` says why with a ValueError)."""
    try:
        table = tomllib.loads(path.read_text())
    except (OSError, tomllib.TOMLDecodeError) as e:
        return {}, f"{file} : {e}"
    found: dict[str, T] = {}
    for name, value in table.items():
        try:
            found[name] = one(name, value)
        except ValueError as e:
            return {}, f"{file}.{name} : {e}"
    return found, ""


class Catalogue[T]:
    """The `parse` of `path` (None: no instance, nothing defined), kept while the `stat` of the file does not move."""

    def __init__(self, path: Path | None, parse: Callable[[Path], tuple[dict[str, T], str]]):
        self._path = path
        self._parse = parse
        self._read: tuple[tuple[int, int] | None, tuple[dict[str, T], str]] = (None, ({}, ""))

    def read(self) -> tuple[dict[str, T], str]:
        if self._path is None:
            return {}, ""
        try:
            st = self._path.stat()
        except OSError:
            self._read = (None, ({}, ""))
            return self._read[1]
        seen = (st.st_mtime_ns, st.st_size)
        if self._read[0] != seen:
            self._read = (seen, self._parse(self._path))
        return self._read[1]

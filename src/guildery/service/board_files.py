"""board_files: the files that define a board, shown read only (the closed list is domain/board_files.py).

  listing(kind) -> tuple[Listed, ...]   the catalogue's files that exist in the home, with their size in bytes; an absent one is left out
  read(kind, rel)                       the raw content of one of them (see the method)

A reader builds `BoardFiles.open(home)`: the service only reads, never writes.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import NamedTuple

from guildery.domain import board_files as rules


class Listed(NamedTuple):
    path: str
    label: str
    format: str
    size: int


class BoardFiles:
    def __init__(self, home: Path | str):
        self._home = Path(home)

    @classmethod
    def open(cls, home: Path | str) -> "BoardFiles":
        return cls(home)

    def listing(self, kind: str) -> tuple[Listed, ...]:
        out = []
        for e in rules.catalogue(kind):
            try:
                st = os.stat(self._home / e.path)
            except (OSError, ValueError):
                continue
            if os.path.isfile(self._home / e.path):
                out.append(Listed(e.path, e.label, e.format, st.st_size))
        return tuple(out)

"""board_files: the files that define a board, shown read only (the closed list is domain/board_files.py).

  listing(kind) -> tuple[Listed, ...]   the catalogue's files that exist in the home, with their size in bytes; an absent one is left out
  read(kind, rel)                       the raw content of one of them (see the method)
  flow(kind)                            the board's flow, parsed from its yaml file (see the method)

A reader builds `BoardFiles.open(home)`: the service only reads, never writes.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import NamedTuple

from guildery.domain import board_files as rules
from guildery.domain.board_flow import Flow, flow_of


class Listed(NamedTuple):
    path: str
    label: str
    format: str
    size: int


class Content(NamedTuple):
    path: str
    format: str
    bytes: int
    text: str


class BoardFiles:
    def __init__(self, home: Path | str):
        self._home = Path(home)

    @classmethod
    def open(cls, home: Path | str) -> "BoardFiles":
        return cls(home)

    def listing(self, kind: str) -> tuple[Listed, ...]:
        out = []
        for e in rules.catalogue(kind):
            st = self._regular(e.path)
            if st is not None:
                out.append(Listed(e.path, e.label, e.format, st.st_size))
        return tuple(out)

    def read(self, kind: str, rel: str) -> Content | None:
        """The raw text of a catalogue file, byte for byte; None when `rel` is not in the kind's list, a link is on the way, the file is
        over rules.MAX_BYTES, is not UTF-8 or looks like a secret. Never raises, never says why."""
        e = rules.entry(kind, rel)
        if e is None or self._regular(e.path) is None:
            return None
        try:
            fd = os.open(self._home / e.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as f:
                raw = f.read(rules.MAX_BYTES + 1)   # one byte past the ceiling is enough to know it is over
            text = raw.decode("utf-8")
        except (OSError, ValueError):   # UnicodeDecodeError is a ValueError
            return None
        if len(raw) > rules.MAX_BYTES or rules.looks_secret(text):
            return None
        return Content(e.path, e.format, len(raw), text)

    def flow(self, kind: str) -> Flow | None:
        """The Flow the kind's board file declares, read through `read` (same guards); None when the kind has none, the file cannot be
        read or its YAML is not a valid flow. Never raises."""
        rel = rules.flow_path(kind)
        got = self.read(kind, rel) if rel else None
        if got is None:
            return None
        try:
            return flow_of(got.text)
        except (ValueError, RecursionError):
            return None

    def _regular(self, rel: str) -> os.stat_result | None:
        """The stat of the regular file `rel` of the home when no link is on the way (each link of the chain, from the home down, by lstat)."""
        cur = self._home
        try:
            for part in rel.split("/"):
                cur = cur / part
                st = os.lstat(cur)
                if stat.S_ISLNK(st.st_mode):
                    return None
        except (OSError, ValueError):
            return None
        return st if stat.S_ISREG(st.st_mode) else None

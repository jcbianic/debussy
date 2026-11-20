"""patch: what `git diff` says, read into files and numbered rows, pure. A line of a diff is addressable by its number: `old` for what
was removed or kept, `new` for what was added or kept, read from the `@@ -a,b +c,d @@` header of its hunk.

    parse(text)   the files of a diff as `FilePatch` (path, kind, added, removed, rows, truncated), in the order git gives them
    locate(files, path, side, line)   the place and the row a line of a file is, on one side: what a comment is made on"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

CUT = 400  # rows of one file kept; `truncated` says the rest was dropped

Kind = Literal["edit", "write"]
RowKind = Literal["hunk", "add", "del", "ctx"]
Side = Literal["new", "old"]
HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


@dataclass(frozen=True)
class Row:
    """One line of a hunk: `old` and `new` are its numbers on each side, None where it has none (a hunk header has neither, an addition
    no `old`, a removal no `new`); `text` is the line without its `+`, `-` or space, a header whole."""

    kind: RowKind
    old: int | None
    new: int | None
    text: str


@dataclass(frozen=True)
class FilePatch:
    path: str
    kind: Kind
    added: int
    removed: int
    rows: list[Row]
    truncated: bool


def parse(text: str) -> list[FilePatch]:
    files: list[FilePatch] = []
    path, rows, old, new = "", list[Row](), 0, 0
    kind: Kind = "edit"
    in_hunk = False

    def close() -> None:
        if path:
            added, removed = sum(r.kind == "add" for r in rows), sum(r.kind == "del" for r in rows)
            files.append(FilePatch(path, kind, added, removed, rows[:CUT], len(rows) > CUT))

    for line in text.splitlines():
        if line.startswith("diff --git "):
            close()
            path, kind, rows, in_hunk = line.rsplit(" b/", 1)[-1], "edit", [], False
        elif not in_hunk and line.startswith("new file mode"):
            kind = "write"
        elif m := HUNK.match(line):
            in_hunk, old, new = True, int(m[1]), int(m[2])
            rows.append(Row("hunk", None, None, line))
        elif in_hunk and not line.startswith("\\"):  # `\ No newline at end of file` belongs to no line
            if line.startswith("+"):
                rows.append(Row("add", None, new, line[1:]))
                new += 1
            elif line.startswith("-"):
                rows.append(Row("del", old, None, line[1:]))
                old += 1
            else:  # a context line; some tools strip the space of an empty one
                rows.append(Row("ctx", old, new, line[1:]))
                old, new = old + 1, new + 1
    close()
    return files


def locate(files: list[FilePatch], path: str, side: Side, line: int) -> tuple[tuple[int, int], Row] | None:
    """The row of `path` that is line `line` on `side` and its place (the file's, then the row's, in the diff's order), or None: the
    new side holds what was added or kept, the old side what was removed."""
    for i, f in enumerate(files):
        if f.path != path:
            continue
        for k, r in enumerate(f.rows):
            if (side == "new" and r.kind in ("add", "ctx") and r.new == line) or (side == "old" and r.kind == "del" and r.old == line):
                return (i, k), r
    return None

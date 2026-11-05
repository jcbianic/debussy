"""board_files: the closed catalogue of the files that define a board, shown read only by the console. Pure: no I/O, no clock.

A kind of board names a fixed list of files of the home (`catalogue`): the console never takes a path of its own. Each entry has its path
(relative to the home), a French label and the format its suffix says (`format_of`: json, yaml, md); the content is shown as raw text, never parsed.
"""
from __future__ import annotations

from typing import NamedTuple


class Entry(NamedTuple):
    path: str
    label: str
    format: str


def format_of(path: str) -> str:
    """The format a suffix says: json, yaml (.yaml, .yml) or md; anything else is plain text."""
    suffix = path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else ""
    return {"json": "json", "yaml": "yaml", "yml": "yaml", "md": "md"}.get(suffix, "text")


# The Auto-amélioration board, in the order the console shows them (not modules.json).
_SELF = (
    ("operating/improvement-themes.json", "Thèmes d'amélioration"),
    ("operating/pipeline.json", "Pipeline des cartes"),
    ("operating/workflows.json", "Flux de travail"),
    ("operating/proofs.json", "Preuves attendues"),
)
CATALOGUES = {"self": tuple(Entry(p, label, format_of(p)) for p, label in _SELF)}


def catalogue(kind) -> tuple[Entry, ...]:
    """The files that define a board of this kind, in order; none for an unknown kind."""
    return CATALOGUES.get(kind, ()) if isinstance(kind, str) else ()

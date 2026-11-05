"""board_files: the closed catalogue of the files that define a board, shown read only by the console. Pure: no I/O, no clock.

A kind of board names a fixed list of files of the home (`catalogue`): the console never takes a path of its own. Each entry has its path
(relative to the home), a French label and the format its suffix says (`format_of`: json, yaml, md); the content is shown as raw text up to MAX_BYTES and never when it looks like a secret
(`looks_secret`). One file of a kind is also read as a board flow (`flow_path`): the service parses it (domain/board_flow.py).
"""
from __future__ import annotations

import re
from typing import NamedTuple

MAX_BYTES = 256 * 1024   # a file above it is not shown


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
    ("operating/board-self.yaml", "Définition du board"),
    ("operating/improvement-themes.json", "Thèmes d'amélioration"),
    ("operating/pipeline.json", "Pipeline des cartes"),
    ("operating/workflows.json", "Flux de travail"),
    ("operating/proofs.json", "Preuves attendues"),
)
CATALOGUES = {"self": tuple(Entry(p, label, format_of(p)) for p, label in _SELF)}


FLOW_PATHS = {"self": "operating/board-self.yaml"}   # the catalogue file that declares the board's flow, per kind


def flow_path(kind) -> str | None:
    """The catalogue file that declares the flow of a board of this kind; None for a kind that has none."""
    return FLOW_PATHS.get(kind) if isinstance(kind, str) else None


def catalogue(kind) -> tuple[Entry, ...]:
    """The files that define a board of this kind, in order; none for an unknown kind."""
    return CATALOGUES.get(kind, ()) if isinstance(kind, str) else ()


def entry(kind, rel) -> Entry | None:
    """The catalogue's entry whose path is exactly `rel` (no normalising: a path of its own is not in the list), else None."""
    if not isinstance(rel, str):
        return None
    return next((e for e in catalogue(kind) if e.path == rel), None)


_SECRET = re.compile(
    r"-----BEGIN"
    r"|(?<![A-Za-z0-9])(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{8,}"
    r"|(?<![A-Za-z0-9])github_pat_[A-Za-z0-9_]{8,}"
    r"|(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{8,}"
    r"|(?<![A-Za-z0-9])xox[abeoprs]-[A-Za-z0-9-]{4,}"
    r"|(?<![A-Za-z0-9])AKIA[0-9A-Z]{16}")


def looks_secret(text: str) -> bool:
    """True when the text carries what looks like a credential (PEM block, GitHub, OpenAI/Anthropic, Slack or AWS key)."""
    return _SECRET.search(text) is not None

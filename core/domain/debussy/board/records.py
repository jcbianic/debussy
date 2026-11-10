"""records: what the ledger keeps of a board, as data (pure): the board itself (`BoardEntry`) and a line of its journal (`BoardLine`).
The store reads and writes them; the service and the views read them, without the store."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, get_args

from debussy.kernel.caller import DIRECTOR, Caller

type LineKind = Literal["created", "defined", "told", "note", "handover"]  # what the core writes in a board's journal

LINE_KINDS: tuple[LineKind, ...] = get_args(LineKind.__value__)


@dataclass(frozen=True)
class BoardEntry:
    """A board as the ledger holds it: its id, its name and its active definition (the text, checked when it was adopted)."""

    id: str
    name: str
    definition: str
    created_at: str
    updated_at: str
    requester: Caller = DIRECTOR


@dataclass(frozen=True)
class BoardLine:
    """One line of a board's journal: when, who (declared, never proven), what kind, and its text: the board's name (`created`), what
    its new definition did to its states (`defined`, `+review -qa`; empty: they stayed), what was told to its master (`told`), a note
    (`note`). `id` is its place in the journal."""

    board: str
    at: str
    actor: Caller
    kind: LineKind
    text: str = ""
    id: int | None = None

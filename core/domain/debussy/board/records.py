"""records: what the ledger keeps of a board, as data (pure): the board itself (`BoardEntry`), and the kinds of line the core writes in
its journal (`LineKind`), which the module Journal keeps as the owner `board:<id>` (ADR 0065, D7). The store reads and writes a board;
the service and the views read it, without the store."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, get_args

from debussy.kernel.caller import DIRECTOR, Caller

# What the core writes in a board's journal: the board's name (`created`), what its new definition did to its states (`defined`, `+review
# -qa`; empty: they stayed), what was told to its steward (`told`), a note (`note`), what a relief that leaves hands over (`handover`), a snag of the frame (board,
# environment, instance) that a session met (`incident`: `data.cause`, a word, and `data.card`, the card it met it on, both optional), the end of a task steward's rotation (`rotation`: `data.keeper`, its name), a gesture on a lot (`lot`: its name, and `data.act`: `created`, `goal`, `landed`, `abandoned`, `opened`, `removed` or `renamed`, its text then `<former> → <new>`).
type LineKind = Literal["created", "defined", "told", "note", "handover", "incident", "rotation", "lot"]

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

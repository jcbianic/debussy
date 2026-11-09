"""model: the words and the pure rules of the Card brick. Nothing here touches a file, a process or the ledger.

A **card** carries a piece of work that will be delivered: what is asked (`title`, `brief`), the **board** it sits on (a name, fixed
at creation), its **type** (one of its board's card types, which framing may change), its current **state** (one word the core keeps
without understanding it), and its **journal** (the ordered, append-only list of what happened to it, the only truth). The sessions that work on it are those whose owner it is (`card:<id>`); nothing about
them is stored on the card. A card is never destroyed: **archiving** takes it out of the default lists and off its board, keeps it and
its journal (whose last line says who archived it and why), and freezes its state.

The core gives a state no meaning: which states exist, which types of card go through which of them, where a card is born and what it
takes to enter a state or take a type are the board's, declared by the instance (the Board brick, which the service asks). On no board,
a card has no type and any word is a state. The form of a state and of a board's
id are the Board brick's words, a title's is the kernel's (`kernel.text`): the service applies them, the card copies none."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, get_args

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import not_found

type EntryKind = Literal["created", "type", "state", "archived"]  # what the core writes in a journal today; the rest is ticket #165's

ENTRY_KINDS: tuple[EntryKind, ...] = get_args(EntryKind.__value__)


@dataclass(frozen=True)
class CardEntry:
    """A card as the ledger holds it. `id` is the ledger's number (0 before it is added); `state` is the last word written in its
    journal (empty: none yet); `card_type` its type's id on its board (empty: none, on no board or born before types); `archived_at`
    set means it is archived (its journal says by whom and why)."""

    title: str
    created_at: str
    id: int = 0
    brief: str = ""
    board: str = ""
    state: str = ""
    card_type: str = ""
    updated_at: str = ""
    requester: Caller = DIRECTOR
    archived_at: str | None = None


@dataclass(frozen=True)
class Entry:
    """One line of a card's journal: when, who (declared, never proven), what kind, and its text (a state's word, a type's, a title)."""

    card: int
    at: str
    actor: Caller
    kind: EntryKind
    text: str = ""
    id: int | None = None


# ---------------------------------------------------------------------------------------------------------------- the rules


def key(text: str) -> int:
    """A card's id from what a caller typed (`12`). Anything else answers to no card."""
    if not text.isdigit() or text.startswith("0"):
        raise not_found("UNKNOWN", f"pas de carte {text!r} : une carte se désigne par son numéro")
    return int(text)

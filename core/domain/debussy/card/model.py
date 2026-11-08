"""model: the words and the pure rules of the Card brick. Nothing here touches a file, a process or the ledger.

A **card** carries a piece of work that will be delivered: what is asked (`title`, `brief`), the **board** it sits on (a name, fixed
at creation), its current **state** (one word the core keeps without understanding it), and its **journal** (the ordered, append-only
list of what happened to it, the only truth). The sessions that work on it are those whose owner it is (`card:<id>`); nothing about
them is stored on the card.

The core gives a state no meaning: which states exist, which one comes first and what it takes to enter one are the board's, declared
by the instance (the Board brick, which the service asks). On no board, any word is a state."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, get_args

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import invalid, not_found

type EntryKind = Literal["created", "state"]  # what the core writes in a journal today; the rest is ticket #165's

ENTRY_KINDS: tuple[EntryKind, ...] = get_args(EntryKind.__value__)
TITLE_MAX = 120  # a title is a few words on one line
BOARD = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
STATE = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")


@dataclass(frozen=True)
class CardEntry:
    """A card as the ledger holds it. `id` is the ledger's number (0 before it is added); `state` is the last word written in its
    journal (empty: none yet)."""

    title: str
    created_at: str
    id: int = 0
    brief: str = ""
    board: str = ""
    state: str = ""
    updated_at: str = ""
    requester: Caller = DIRECTOR


@dataclass(frozen=True)
class Entry:
    """One line of a card's journal: when, who (declared, never proven), what kind, and its text (a state's word, a title)."""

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


def checked(title: str, board: str, state: str) -> tuple[str, str, str]:
    """A new card's title, board and state, trimmed, or the first that is malformed refused."""
    title, board, state = title.strip(), board.strip(), state.strip()
    if not title or len(title) > TITLE_MAX or "\n" in title or "\r" in title:
        raise invalid("TITLE", f"titre invalide : une ligne, de 1 à {TITLE_MAX} caractères")
    if board and not BOARD.fullmatch(board):
        raise invalid("BOARD", f"board invalide {board!r} : minuscules, chiffres, . _ - (64 au plus)")
    return title, board, word(state) if state else ""


def word(state: str) -> str:
    """A state: one word, lowercase. The core checks its form, never its meaning."""
    state = state.strip()
    if not STATE.fullmatch(state):
        raise invalid("STATE", f"état invalide {state!r} : un mot, minuscules, chiffres, _ - (40 au plus)")
    return state


def label(actor: Caller) -> str:
    """How an actor is shown: `director`, `session:<id>`, `engine:<entry>`."""
    return f"{actor.kind}:{actor.ref}" if actor.ref else actor.kind

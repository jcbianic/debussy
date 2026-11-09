"""model: the words and the pure rules of the Card brick. Nothing here touches a file, a process or the ledger.

A **card** carries a piece of work that will be delivered: what is asked (`title`, `brief`), the **board** it sits on (a name, fixed
at creation), its current **state** (one word the core keeps without understanding it), and its **journal** (the ordered, append-only
list of what happened to it, the only truth). The sessions that work on it are those whose owner it is (`card:<id>`); nothing about
them is stored on the card; its board may give it one, its **orchestrator** (`card-<id>`), started with it, which makes it move
forward. Its **artifacts** (files deposited on it) and the **decisions** taken on it are lines of its journal, with their data; the
board says which types and which decisions exist, and what they open. A card is never destroyed: **archiving** takes it out of the
default lists and off its board, keeps it and its journal (whose line says who archived it and why), and freezes its state;
**unarchiving** brings it back, at its state, and its journal says who and why.

The core gives a state no meaning: which states exist, which one comes first and what it takes to enter one are the board's, declared
by the instance (the Board brick, which the service asks). On no board, any word is a state. The form of a state and of a board's
id are the Board brick's words, a title's is the kernel's (`kernel.text`): the service applies them, the card copies none."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Literal, get_args

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import not_found

type EntryKind = Literal["created", "state", "archived", "unarchived", "artifact", "decision"]  # what the core writes; the rest is #165's

ENTRY_KINDS: tuple[EntryKind, ...] = get_args(EntryKind.__value__)


@dataclass(frozen=True)
class CardEntry:
    """A card as the ledger holds it. `id` is the ledger's number (0 before it is added); `state` is the last word written in its
    journal (empty: none yet), `state_at` when it was; `archived_at` set means it is archived (its journal says by whom and why, and
    who brought it back)."""

    title: str
    created_at: str
    id: int = 0
    brief: str = ""
    board: str = ""
    state: str = ""
    updated_at: str = ""
    requester: Caller = DIRECTOR
    state_at: str = ""
    archived_at: str | None = None


@dataclass(frozen=True)
class Entry:
    """One line of a card's journal: when, who (declared, never proven), what kind, its text (a state's word, a title, a file's name, a
    decision in words), and its data: an artifact's `type` and `file` (its name where it is kept); a decision's `decision`, `option`
    and `note`. `id` is its place in the journal, the order a board reads."""

    card: int
    at: str
    actor: Caller
    kind: EntryKind
    text: str = ""
    id: int | None = None
    data: dict[str, str] = field(default_factory=dict)


# ---------------------------------------------------------------------------------------------------------------- the rules


def key(text: str) -> int:
    """A card's id from what a caller typed (`12`). Anything else answers to no card."""
    if not text.isdigit() or text.startswith("0"):
        raise not_found("UNKNOWN", f"pas de carte {text!r} : une carte se désigne par son numéro")
    return int(text)


def orchestrator(card: int) -> str:
    """The name of a card's orchestrator."""
    return f"card-{card}"


def fold(entries: Iterable[Entry]) -> tuple[dict[str, int], dict[str, tuple[str, int]]]:
    """What a board reads of a journal: the place of the last deposit of each type of artifact, and the last decision of each (its
    option, its place)."""
    deposits: dict[str, int] = {}
    decisions: dict[str, tuple[str, int]] = {}
    for e in entries:
        if e.kind == "artifact" and e.id is not None:
            deposits[e.data["type"]] = e.id
        elif e.kind == "decision" and e.id is not None:
            decisions[e.data["decision"]] = (e.data["option"], e.id)
    return deposits, decisions


def briefed(c: CardEntry, board: str) -> str:
    """What a card's orchestrator is told first: what its board says (`Boards.orchestration`), then its card and how to move it."""
    n = c.id
    return "\n".join(
        [
            board,
            "",
            f"## Ta carte : {n} « {c.title} »",
            c.brief or "(pas de brief : le titre dit ce qui est demandé)",
            "",
            "## Comment la faire avancer",
            f"- La lire, avec ses artefacts, ses décisions, où elle peut aller et ce qu'elle attend : `debussy card show --id {n}`.",
            f"- Déposer un artefact (un fichier, gardé par Debussy hors de ton dossier) : `debussy card artifact --id {n} --type <type> --file <chemin>`.",
            f"- Prendre une décision qui n'est pas réservée au Directeur : `debussy card decide --id {n} --decision <id> --option <id> [--note …]`.",
            f"- La déplacer : `debussy card state --id {n} --to <état>` ; le board refuse ce qui ne tient pas, et dit pourquoi.",
            "Une décision que prend quelqu'un d'autre t'est dite par un message ; une option qui n'est pas verte ne déplace rien : lis sa note,"
            " ramène la carte où il faut et refais ce qu'il faut.",
        ]
    )

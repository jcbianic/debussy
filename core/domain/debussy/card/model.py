"""model: the words and the pure rules of the Card brick. Nothing here touches a file, a process or the ledger.

A **card** carries a piece of work that will be delivered: what is asked (`title`, `brief`), the **board** it sits on (a name, fixed
at creation), its current **state** (one word the core keeps without understanding it), and its **journal** (the ordered, append-only
list of what happened to it, the only truth). The sessions that work on it are those whose owner it is (`card:<id>`); nothing about
them is stored on the card; its board may give it one, its **orchestrator** (`card-<id>`), started with it, which makes it move
forward. Its **artifacts** (files deposited on it) and the **decisions** taken on it are lines of its journal, with their data; the
board says which types and which decisions exist, and what they open. A card is never destroyed: **archiving** takes it out of the
default lists and off its board, keeps it and its journal (whose line says who archived it and why), and freezes its state;
**unarchiving** brings it back, at its state, and its journal says who and why. Its **progress** is a line of its journal in which who
works on it says where it is. Its **activity** is what it is doing now, one word computed and never kept (ADR 0023).

The core gives a state no meaning: which states exist, which one comes first and what it takes to enter one are the board's, declared
by the instance (the Board brick, which the service asks). On no board, any word is a state. The form of a state and of a board's
id are the Board brick's words, a title's is the kernel's (`kernel.text`): the service applies them, the card copies none."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, get_args

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import invalid, not_found
from debussy.kernel.text import TITLE_MAX

# what the core writes, by its verbs
type EntryKind = Literal["created", "state", "archived", "unarchived", "artifact", "decision", "progress"]
type Activity = Literal["done", "awaits", "failed", "running", "queued", "unstarted", "idle", "manual"]

ENTRY_KINDS: tuple[EntryKind, ...] = get_args(EntryKind.__value__)  # the others are the kinds a card type declares (ADR 0022)
ACTIVITIES: tuple[Activity, ...] = get_args(Activity.__value__)
STAMP = "%Y-%m-%dT%H:%M:%SZ"  # the ledger's stamps (`kernel.clock`)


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
    archived_at: str | None = None
    type: str = ""  # its card type on its board, fixed at creation; empty: the board's first (a card of before types, or on no board)
    state_at: str = ""


@dataclass(frozen=True)
class Entry:
    """One line of a card's journal: when, who (declared, never proven), what kind, its text (a state's word, a title, a file's name, a
    decision in words, a line of a kind its type declares), and its data: an artifact's `type` and `file` (its name where it is kept); a
    decision's `decision`, `option` and `note`. `id` is its place in the journal, the order a board reads."""

    card: int
    at: str
    actor: Caller
    kind: str  # one of ENTRY_KINDS, or a kind the card's type declares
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


def checked_progress(text: str) -> str:
    """A card's progress, trimmed, or refused: a few words on one line, `TITLE_MAX` characters at most (a title's rules)."""
    text = text.strip()
    if not text:
        raise invalid("PROGRESS", "avancement vide : dites en quelques mots où en est la carte")
    if len(text) > TITLE_MAX or "\n" in text or "\r" in text:
        raise invalid("PROGRESS", f"avancement invalide : une ligne, {TITLE_MAX} caractères au plus")
    return text


def activity(*, end: bool, awaits: bool, failed_first: bool, orchestrated: bool, orchestrator: str, active: int) -> Activity:
    """What a card is doing now, the first that holds (ADR 0023): `done` at an end state of its board; then `awaits` (a decision the
    Director alone takes) and `failed` (its orchestrator failed or was lost), in the order its board says; `running` when one of its
    sessions or of their trees is in a run (`active`); `queued` when a soft gate holds its orchestrator; `unstarted` when its type
    gives it an orchestrator it does not have; `idle` when its orchestrator rests; `manual` when its type gives it none.
    `orchestrator` is its orchestrator's status, empty when it has none."""
    if end:
        return "done"
    pair: list[tuple[Activity, bool]] = [("awaits", awaits), ("failed", orchestrator in ("failed", "lost"))]
    for word, holds in reversed(pair) if failed_first else pair:
        if holds:
            return word
    if active:
        return "running"
    if orchestrator == "held":
        return "queued"
    if orchestrator:
        return "idle"
    return "unstarted" if orchestrated else "manual"


def awaiting_since(on: Iterable[Sequence[str]], deposits: Mapping[str, int], at: Mapping[int, str], default: str) -> str:
    """Since when a card awaits the Director: for each decision it awaits, the last deposit of the artifacts it is taken on (`default`,
    the card's entry in its state, for a decision on none); the earliest of them. `deposits` are journal places, `at` their stamps."""
    return min((max((at[deposits[a]] for a in x), default=default) for x in on), default="")


def minutes(since: str, now: str) -> float:
    """The minutes from one of the ledger's stamps to another."""
    return (datetime.strptime(now, STAMP) - datetime.strptime(since, STAMP)).total_seconds() / 60


def relaunched(c: CardEntry) -> str:
    """What a card's orchestrator is told when the card is relaunched: say where it is, then go on."""
    n = c.id
    return (
        f"Où en est ta carte {n} « {c.title} » ? Relis-la (`debussy card show --id {n}`), dis où elle en est en une ligne "
        f'(`debussy card progress --id {n} "…"`), puis reprends où tu en étais.'
    )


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
            f'- Écrire à son journal, d\'un genre que son type déclare (une phase, un blocage, une question…) : `debussy card write --id {n} --kind <genre> "…"`.',
            f"- La déplacer : `debussy card state --id {n} --to <état>` ; le board refuse ce qui ne tient pas, et dit pourquoi.",
            f'- Dire où elle en est, en une ligne, à chaque pas : `debussy card progress --id {n} "…"` ; le Directeur le lit sur le board.',
            "Une décision que prend quelqu'un d'autre t'est dite par un message ; une option qui n'est pas verte ne déplace rien : lis sa note,"
            " ramène la carte où il faut et refais ce qu'il faut.",
        ]
    )


def commands_on_board(board: str) -> str:
    """What a session that watches a board is told of its cards, in the Card brick's words: how to list them, read one and where it
    may go, and move one (`debussy card`). The Board brick, below, names no card command: the composition root hands it this."""
    return (
        f"Ses cartes : `debussy card list --board {board}` ; une carte, et où elle peut aller : `debussy card show --id N` ; la déplacer : "
        "`debussy card state --id N --to <état>` (le board refuse ce qu'il ne permet pas) ; écrire au journal d'une carte, d'un genre que son "
        'type déclare : `debussy card write --id N --kind <genre> "…"`.'
    )

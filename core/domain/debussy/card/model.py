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

import re
import tomllib
from dataclasses import dataclass, field
from typing import Any, Literal, get_args

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, invalid, not_found

type EntryKind = Literal[
    "created", "state", "archived", "unarchived", "artifact", "decision", "reply"
]  # what the core writes, by its verbs

ENTRY_KINDS: tuple[EntryKind, ...] = get_args(EntryKind.__value__)  # the others are the kinds a card type declares (ADR 0022)


@dataclass(frozen=True)
class CardEntry:
    """A card as the ledger holds it. `id` is the ledger's number (0 before it is added); `state` is the last word written in its
    journal (empty: none yet); `archived_at` set means it is archived (its journal says by whom and why, and who brought it back)."""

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


@dataclass(frozen=True)
class Entry:
    """One line of a card's journal: when, who (declared, never proven), what kind, its text (a state's word, a title, a file's name, a
    decision in words, a reason, a line of a kind its type declares), its data as kept (`journal` writes and reads it: an artifact's
    type and file, a decision's option and note), and the state the card was at once it was written (`state`: the one a `state` line
    enters). `id` is its place in the journal, the order a board reads."""

    card: int
    at: str
    actor: Caller
    kind: str  # one of ENTRY_KINDS, or a kind the card's type declares
    text: str = ""
    id: int | None = None
    data: dict[str, str] = field(default_factory=dict)
    state: str = ""


@dataclass(frozen=True)
class Question:
    """A question of a questionnaire: its id (a word), its text, its options (id, label), and what may come with it: its context, the
    option the orchestrator recommends and why."""

    id: str
    text: str
    options: tuple[tuple[str, str], ...]
    context: str = ""
    recommend: str = ""
    why: str = ""

    def option(self, id: str) -> str | None:
        """The label of the option `id`, or None."""
        return next((label for o, label in self.options if o == id), None)


@dataclass(frozen=True)
class Deposit:
    """What an artifact's line holds: its type (one its board declares), the name of its file where Debussy keeps it, and, when its
    type is a questionnaire, its questions (read from the file once, at the deposit)."""

    type: str
    file: str
    questions: tuple[Question, ...] = ()


@dataclass(frozen=True)
class Reply:
    """What an answer's line holds: the questionnaire it answers (its line in the journal), the question, the option chosen (empty:
    none, the note says it all) and the note."""

    artifact: int
    question: str
    option: str = ""
    note: str = ""


@dataclass(frozen=True)
class Choice:
    """What a decision's line holds: which decision, the option chosen, its note, and whether that option was green when taken."""

    decision: str
    option: str
    note: str = ""
    green: bool = False


# ---------------------------------------------------------------------------------------------------------------- the rules

QUESTIONS_MAX = 20
TEXT_MAX = 300
_WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")


def questionnaire(text: str) -> tuple[Question, ...]:
    """The questions of a questionnaire's file, checked whole (a mistake is refused with its place): TOML, a `[[questions]]` table per
    question, each with `id` (a word), `text` (one line), `options` (two at least, `{ id, label }`), and, optionally, `context`,
    `recommend` (one of its options) and `why`."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("QUESTIONNAIRE", f"un questionnaire est un fichier TOML : {e}") from None
    if set(data) - {"questions"}:
        raise invalid("QUESTIONNAIRE", f"clé inconnue {sorted(set(data) - {'questions'})[0]!r} (connue : questions)")
    raw = data.get("questions")
    if not isinstance(raw, list) or not raw or not all(isinstance(q, dict) for q in raw):
        raise invalid("QUESTIONNAIRE", "un questionnaire pose au moins une question ([[questions]])")
    if len(raw) > QUESTIONS_MAX:
        raise invalid("QUESTIONNAIRE", f"{QUESTIONS_MAX} questions au plus, pas {len(raw)}")
    found = tuple(_question(q, f"questions[{i}]") for i, q in enumerate(raw))
    ids = [q.id for q in found]
    if twice := sorted({x for x in ids if ids.count(x) > 1}):
        raise invalid("QUESTIONNAIRE", f"questions : {twice[0]} est posée deux fois")
    return found


def _question(q: dict[str, Any], at: str) -> Question:
    def bad(where: str, why: str) -> DomainError:
        return invalid("QUESTIONNAIRE", f"{at}.{where} : {why}")

    if unknown := sorted(set(q) - {"id", "text", "options", "context", "recommend", "why"}):
        raise bad(unknown[0], "clé inconnue (connues : context, id, options, recommend, text, why)")
    id = q.get("id")
    if not isinstance(id, str) or not _WORD.fullmatch(id):
        raise bad("id", f"un mot est attendu (minuscules, chiffres, _ -), pas {id!r}")
    text = q.get("text")
    if not isinstance(text, str) or not text.strip() or "\n" in text.strip() or len(text) > TEXT_MAX:
        raise bad("text", f"une ligne, {TEXT_MAX} caractères au plus")
    options = q.get("options")
    if not isinstance(options, list) or len(options) < 2 or not all(isinstance(o, dict) for o in options):
        raise bad("options", 'deux options au moins, { id = "…", label = "…" }')
    pairs: list[tuple[str, str]] = []
    for i, o in enumerate(options):
        oid, label = o.get("id"), o.get("label")
        if (
            set(o) - {"id", "label"}
            or not isinstance(oid, str)
            or not _WORD.fullmatch(oid)
            or not isinstance(label, str)
            or not label.strip()
        ):
            raise bad(f"options[{i}]", '{ id = "<un mot>", label = "<un texte>" }')
        pairs.append((oid, label.strip()))
    if len({p[0] for p in pairs}) < len(pairs):
        raise bad("options", "deux options ont le même id")
    extra = {k: q.get(k, "") for k in ("context", "recommend", "why")}
    for k, v in extra.items():
        if not isinstance(v, str):
            raise bad(k, "un texte est attendu")
    if extra["recommend"] and extra["recommend"] not in {p[0] for p in pairs}:
        raise bad("recommend", f"{extra['recommend']!r} n'est pas une de ses options")
    return Question(id, text.strip(), tuple(pairs), extra["context"].strip(), extra["recommend"], extra["why"].strip())


def key(text: str) -> int:
    """A card's id from what a caller typed (`12`). Anything else answers to no card."""
    if not text.isdigit() or text.startswith("0"):
        raise not_found("UNKNOWN", f"pas de carte {text!r} : une carte se désigne par son numéro")
    return int(text)


def orchestrator(card: int) -> str:
    """The name of a card's orchestrator."""
    return f"card-{card}"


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
            "- Poser des questions au Directeur : déposer un artefact d'un type questionnaire ; chaque réponse t'est dite par un message.",
            f"- La déplacer : `debussy card state --id {n} --to <état>` ; le board refuse ce qui ne tient pas, et dit pourquoi.",
            "Une décision que prend quelqu'un d'autre t'est dite par un message ; une option qui n'est pas verte ne déplace rien : lis sa note,"
            " ramène la carte où il faut et refais ce qu'il faut.",
        ]
    )

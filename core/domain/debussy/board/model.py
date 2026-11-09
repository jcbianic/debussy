"""model: the words and the pure rules of the Board brick. Nothing here touches a file, a process or the ledger.

A **board** says what its cards' states mean: which states exist and in what order, which one a card is born in, whence a card may
enter each and what must hold for it to enter, how the console groups them in columns, which types of artifact its cards carry,
which **decisions** are taken on them, the **orchestrator** each of its cards is given (the session that makes it move forward), the
**repository** its cards move forward (the instance's Product unless it names another), the instructions of its **master**, the
session it owns that watches over it as a whole, which of its states are **end states**, and how it weighs its cards' **activity**
(ADR 0022). The core keeps no meaning of its own: a board
is declared by the instance, in a file of its repository (`boards/<id>.toml`), whose grammar is this module's:

    [board]
    name = "Livraison"                  # required: what the console shows
    description = "…"                   # optional
    repository = "acme/livraison"       # optional: the repository its cards move forward, owner/name (default: the instance's Product)

    [[states]]                          # one or more, in order; a card is born in the first (or in the one marked `start = true`)
    id = "todo"                         # a word: lowercase, digits, _ - (40 at most), what the card's state holds
    label = "À faire"                   # optional (default: the id)

    [[states]]
    id = "review"
    from = ["doing"]                    # optional: the states a card may come from (default: any)
    when = { decision = "framing" }     # optional: what must hold to enter (default: nothing); a list is all of them

    [[states]]
    id = "done"
    end = true                          # optional: an end state: a card there is done, whatever its sessions do (none, one or several)

    [[columns]]                         # optional: how the console groups the states (default: a column per state);
    id = "work"                         # when given, every state is in exactly one column
    label = "Travail"
    states = ["doing", "review"]

    [[artifacts]]                       # optional: the types of artifact a card of the board may carry (files deposited on it)
    id = "diff"
    label = "Le changement"

    [[decisions]]                       # optional: the decisions taken on a card of the board
    id = "framing"                      # a word
    label = "Verdict de cadrage"        # optional (default: the id)
    on = ["diff"]                       # optional: the artifacts it is taken on (each deposited before it may be taken)
    by = "director"                     # optional: the Director only (default: the Director or a session)
    options = [                         # one or more, at least one green
      { id = "go", label = "Go", green = true },               # green: it opens the condition `{ decision = "framing" }`
      { id = "revise", label = "Réviser", note = true },       # note: it is taken with a note, for the orchestrator
    ]

    [orchestrator]                      # optional: each card of the board is given one, a session it owns, started with the card
    model = "sonnet"
    instructions = "…"

    [master]                            # optional: the board's master, a session the board owns
    model = "sonnet"
    instructions = "…"

    [activity]                          # optional: how the board weighs its cards' activity
    first = "failed"                    # optional: "awaits" (default) or "failed", which a card shows when it awaits the Director
                                        # and its orchestrator failed
    late = 60                           # optional: minutes after which a card awaiting the Director is late (default: never)

Every key is known: an unknown one is a mistake, refused. A card at a state the board does not declare (a **stray**, after the
board was edited) may move to any state of its board, whatever its `from`; once there, the board's `from` holds again.

A condition (`when`) is one of two forms: `{ artifact = "<type>" }` an artifact of a declared type was deposited on the card;
`{ decision = "<id>" }` that decision is green and fresh: its last option taken is green, and it was taken after the last deposit of
each artifact it is on (in the journal's order). A decision that is not green moves nothing: the card's orchestrator reads it and
moves the card (ADR 0021)."""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass, field
from typing import Any

from debussy.kernel.errors import DomainError, invalid, not_found, refused

ID_MAX = 40
ID = re.compile(rf"[a-z0-9][a-z0-9._-]{{0,{ID_MAX - 1}}}")  # a board: its file's name, `board:<id>` as an owner
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")  # a board's repository, owner/name (like the instance's Product)
WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")  # a state, a column, an artifact type, a decision, an option (a card's word)
LABEL_MAX = 60
MASTER_ROLE = "board-master"
AUTHOR_ROLE = "board-author"  # the session that writes a new board's file, in the instance's repository
ORCHESTRATOR_ROLE = "card-orchestrator"  # the session a card of the board owns, started with it
DIRECTOR_ONLY = "director"  # a decision's `by`: the Director only
AWAITS, FAILED = "awaits", "failed"  # the two activities of a card its board puts in order (`[activity] first`)
LATE_MAX = 7 * 24 * 60  # `[activity] late`, in minutes: a week at most


# ------------------------------------------------------------------------------------------------------------------ conditions


@dataclass(frozen=True)
class Deposited:
    """`{ artifact = "<type>" }`: an artifact of that type was deposited on the card."""

    type: str


@dataclass(frozen=True)
class Decided:
    """`{ decision = "<id>" }`: that decision is green and fresh."""

    decision: str


type Condition = Deposited | Decided


@dataclass(frozen=True)
class Facts:
    """What a board reads of a card, gathered by the card from its journal: where it is, the place in the journal of the last deposit
    of each type of artifact, and the last decision taken of each (its option, its place). The journal's order, not the clock's."""

    state: str = ""
    deposits: dict[str, int] = field(default_factory=dict)
    decisions: dict[str, tuple[str, int]] = field(default_factory=dict)


# ------------------------------------------------------------------------------------------------------------------ the board


@dataclass(frozen=True)
class State:
    id: str
    label: str
    sources: tuple[str, ...] | None = None  # `from`: the states a card may come from; None: any
    when: tuple[Condition, ...] = ()  # what must hold to enter, all of it
    end: bool = False  # an end state: a card there is done


@dataclass(frozen=True)
class Column:
    id: str
    label: str
    states: tuple[str, ...]


@dataclass(frozen=True)
class ArtifactType:
    id: str
    label: str


@dataclass(frozen=True)
class Option:
    id: str
    label: str
    green: bool = False  # it opens the condition on its decision
    note: bool = False  # it is taken with a note


@dataclass(frozen=True)
class Decision:
    id: str
    label: str
    options: tuple[Option, ...]
    on: tuple[str, ...] = ()  # the artifact types it is taken on
    by: str = ""  # DIRECTOR_ONLY, or "": the Director or a session

    def option(self, id: str) -> Option | None:
        return next((o for o in self.options if o.id == id), None)


@dataclass(frozen=True)
class Master:
    model: str = ""  # empty: the instance's default model
    instructions: str = ""


@dataclass(frozen=True)
class Orchestrator:
    model: str = ""  # empty: the instance's default model
    instructions: str = ""


@dataclass(frozen=True)
class Activity:
    """How the board weighs its cards' activity: which comes `first` when a card awaits the Director and its orchestrator failed
    (`AWAITS` or `FAILED`), and after how many minutes a card awaiting the Director is `late` (0: never)."""

    first: str = AWAITS
    late: int = 0


@dataclass(frozen=True)
class Definition:
    """A board as its file declares it, checked whole. `columns` is always filled (a column per state when the file gives none)."""

    name: str
    states: tuple[State, ...]
    start: str
    columns: tuple[Column, ...]
    description: str = ""
    artifacts: tuple[ArtifactType, ...] = ()
    master: Master = field(default_factory=Master)
    repository: str = ""  # owner/name; empty: the instance's Product
    decisions: tuple[Decision, ...] = ()
    orchestrator: Orchestrator | None = None  # None: its cards are given none
    activity: Activity = field(default_factory=Activity)

    def state(self, id: str) -> State | None:
        return next((s for s in self.states if s.id == id), None)

    def artifact(self, id: str) -> ArtifactType | None:
        return next((a for a in self.artifacts if a.id == id), None)

    def decision(self, id: str) -> Decision | None:
        return next((x for x in self.decisions if x.id == id), None)


# ------------------------------------------------------------------------------------------------------------------ the rules


def key(text: str) -> str:
    """A board's id from what a caller typed. Anything else answers to no board."""
    if not ID.fullmatch(text):
        raise not_found("UNKNOWN", f"pas de board {text!r}")
    return text


def checked_id(text: str) -> str:
    """A new board's id, or refused: it names its file and its owner (`board:<id>`)."""
    text = text.strip()
    if not ID.fullmatch(text):
        raise invalid("ID", f"id de board invalide {text!r} : minuscules, chiffres, . _ - ({ID_MAX} au plus)")
    return text


def checked_state(text: str) -> str:
    """A card's state by its form, trimmed, or refused: one word (`WORD`). Which states exist is each board's; on no board, any word."""
    text = text.strip()
    if not WORD.fullmatch(text):
        raise invalid("STATE", f"état invalide {text!r} : un mot, minuscules, chiffres, _ - (40 au plus)")
    return text


def checked_repository(text: str) -> str:
    """A repository a caller named (owner/name), or "" for none."""
    text = text.strip()
    if text and not REPOSITORY.fullmatch(text):
        raise invalid("REPOSITORY", f"un dépôt s'écrit owner/name, pas {text!r}")
    return text


def green(d: Definition, decision: str, f: Facts) -> bool:
    """The decision is green and fresh: its last option taken is green on the board, and it was taken after the last deposit of each
    artifact it is on."""
    x, last = d.decision(decision), f.decisions.get(decision)
    if x is None or last is None:
        return False
    option, at = last
    o = x.option(option)
    return o is not None and o.green and all(f.deposits.get(a, 0) < at for a in x.on)


def holds(d: Definition, c: Condition, f: Facts) -> bool:
    match c:
        case Deposited(type=t):
            return t in f.deposits
        case Decided(decision=x):
            return green(d, x, f)


def describe(d: Definition, c: Condition) -> str:
    """A condition in words, for a person (and for the orchestrator): `un artefact « Le cadrage »`."""
    match c:
        case Deposited(type=t):
            a = d.artifact(t)
            return f"un artefact « {a.label if a else t} »"
        case Decided(decision=x):
            dx = d.decision(x)
            return f"une décision verte « {dx.label if dx else x} »"


def admit(d: Definition, f: Facts, to: str) -> None:
    """A card with these facts may enter `to`, or the refusal says why: `to` is not a state of the board, the card may not come from
    where it is, or what it takes to enter does not hold."""
    s = d.state(to)
    if s is None:
        raise invalid("STATE", f"le board « {d.name} » n'a pas d'état {to!r} : {', '.join(x.id for x in d.states)}")
    if why := _whence(d, f.state, s):
        raise refused("FROM", why)
    if missing := [describe(d, c) for c in s.when if not holds(d, c, f)]:
        raise refused("CONDITION", f"pour entrer dans {to}, il faut {' et '.join(missing)}")


def _whence(d: Definition, state: str, s: State) -> str:
    """Why a card at `state` may not come to `s` by its `from` (empty: it may). A stray (at a state the board does not declare, or
    none) may enter any state of its board: `from` holds only for a card at one of its states."""
    if s.sources is None or state in s.sources or d.state(state) is None:
        return ""
    return f"on n'entre dans {s.id} que depuis {', '.join(s.sources) or 'aucun état'}, pas depuis {state}"


def moves(d: Definition, f: Facts) -> tuple[tuple[State, str], ...]:
    """Each state of the board but the card's, with why the card may not enter it now (empty: it may): `admit`, asked of each."""
    found: list[tuple[State, str]] = []
    for s in d.states:
        if s.id == f.state:
            continue
        try:
            admit(d, f, s.id)
        except DomainError as e:
            found.append((s, e.why))
        else:
            found.append((s, ""))
    return tuple(found)


def awaited(d: Definition, f: Facts) -> tuple[Decision, ...]:
    """The decisions a card awaits: asked by a condition of a state it may come to (by `from`), the artifacts they are on deposited,
    and none taken since their last deposit. In the order the board declares them."""
    asked = {c.decision for s in d.states if s.id != f.state and not _whence(d, f.state, s) for c in s.when if isinstance(c, Decided)}
    found: list[Decision] = []
    for x in d.decisions:
        if x.id not in asked or any(a not in f.deposits for a in x.on):
            continue
        last = f.decisions.get(x.id)
        if last is None or last[1] < max((f.deposits[a] for a in x.on), default=0):
            found.append(x)
    return tuple(found)


def allow(d: Definition, f: Facts, decision: str, option: str, note: str, director: bool) -> tuple[Decision, Option]:
    """A decision the card may be given, or the refusal says why: the board declares it and the option, the note it asks for is there,
    the artifacts it is on were deposited, and `by = "director"` is taken by the Director (`director`: the caller is)."""
    x = d.decision(decision)
    if x is None:
        known = ", ".join(y.id for y in d.decisions) or "aucune"
        raise invalid("DECISION", f"le board « {d.name} » n'a pas de décision {decision!r} : {known}")
    o = x.option(option)
    if o is None:
        raise invalid("OPTION", f"la décision « {x.label} » n'a pas d'option {option!r} : {', '.join(y.id for y in x.options)}")
    if o.note and not note.strip():
        raise invalid("NOTE", f"« {o.label} » se prend avec une note : ce qui ne va pas, pour l'orchestrateur")
    if x.by == DIRECTOR_ONLY and not director:
        raise refused("DIRECTOR_ONLY", f"la décision « {x.label} » est prise par le Directeur seul")
    if missing := [a for a in x.on if a not in f.deposits]:
        labels = ", ".join(f"« {a.label} »" for a in d.artifacts if a.id in missing)
        raise refused("NO_ARTIFACT", f"la décision « {x.label} » se prend sur {labels} : pas encore déposé")
    return x, o


def parse(text: str) -> Definition:
    """A board from the text of its file, checked whole, or the first mistake refused with where it is."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("DEFINITION", f"TOML illisible : {e}") from None
    return _Reader().board(data)


def starter(name: str) -> str:
    """The definition a new board starts from when none is given: three states, a card going forward or back one step, then a column
    each. Meant to be edited."""
    q = json.dumps  # a TOML basic string
    return f"""# Un board de Debussy : ce que veulent dire les états de ses cartes. Son id est le nom de ce fichier.
[board]
name = {q(name)}
description = ""

# Les états d'une carte, dans l'ordre ; une carte naît dans le premier (ou celui qui porte `start = true`).
# `from` : les états d'où l'on peut venir (sans : de partout).
[[states]]
id = "todo"
label = "À faire"
from = ["doing"]

[[states]]
id = "doing"
label = "En cours"
from = ["todo", "done"]

[[states]]
id = "done"
label = "Fait"
from = ["doing"]
end = true  # un état de fin : une carte qui y est a fini

# Le master du board : une session que le board possède, qui veille sur lui tout entier.
[master]
instructions = \"\"\"
Tu es le master de ce board. Tu regardes ses cartes (`debussy card list --board <id>`), où elles en sont et ce qui bloque,
et tu en rends compte au Directeur en quelques lignes.
\"\"\"
"""


class _Reader:
    """Reads a parsed TOML document as a board, refusing the first thing out of the grammar, with its place (`states[2].from`)."""

    def __init__(self) -> None:
        self.state_ids: set[str] = set()
        self.artifact_ids: set[str] = set()
        self.decision_ids: set[str] = set()

    def board(self, data: dict[str, Any]) -> Definition:
        self.keys(data, "", {"board", "states", "columns", "artifacts", "decisions", "orchestrator", "master", "activity"})
        head = self.table(data.get("board"), "board")
        self.keys(head, "board", {"name", "description", "repository"})
        name = self.text(head.get("name"), "board.name", required=True)
        description = self.text(head.get("description", ""), "board.description", one_line=False)
        repository = self.text(head.get("repository", ""), "board.repository")
        if repository and not REPOSITORY.fullmatch(repository):
            raise self.bad("board.repository", f"un dépôt, owner/name, pas {repository!r}")
        artifacts = tuple(self.artifact(a, f"artifacts[{i}]") for i, a in enumerate(self.tables(data.get("artifacts", []), "artifacts")))
        self.unique([a.id for a in artifacts], "artifacts")
        self.artifact_ids = {a.id for a in artifacts}
        decisions = tuple(self.decision(x, f"decisions[{i}]") for i, x in enumerate(self.tables(data.get("decisions", []), "decisions")))
        self.unique([x.id for x in decisions], "decisions")
        self.decision_ids = {x.id for x in decisions}
        raw = self.tables(data.get("states", []), "states")
        if not raw:
            raise self.bad("states", "un board déclare au moins un état ([[states]])")
        ids = [self.word(s.get("id"), f"states[{i}].id") for i, s in enumerate(raw)]
        self.unique(ids, "states")
        self.state_ids = set(ids)
        states = tuple(self.state(s, f"states[{i}]") for i, s in enumerate(raw))
        starts = [s.get("start") for s in raw]
        for i, v in enumerate(starts):
            if v is not None and not isinstance(v, bool):
                raise self.bad(f"states[{i}].start", "true ou false")
        marked = [ids[i] for i, v in enumerate(starts) if v is True]
        if len(marked) > 1:
            raise self.bad("states", f"un seul état porte start = true, pas {', '.join(marked)}")
        columns = self.columns(data.get("columns"), states)
        master = self.master(data.get("master", {}))
        orchestrator = self.orchestrator(data["orchestrator"]) if "orchestrator" in data else None
        activity = self.activity(data.get("activity", {}))
        start = marked[0] if marked else ids[0]
        return Definition(name, states, start, columns, description, artifacts, master, repository, decisions, orchestrator, activity)

    def state(self, s: dict[str, Any], at: str) -> State:
        self.keys(s, at, {"id", "label", "from", "when", "start", "end"})
        id = s["id"]
        sources = None
        if "from" in s:
            sources = tuple(self.ref(x, f"{at}.from", self.state_ids, "un état du board") for x in self.items(s["from"], f"{at}.from"))
        when = self.when(s["when"], f"{at}.when") if "when" in s else ()
        return State(id, self.label(s.get("label"), id, f"{at}.label"), sources, when, self.flag(s, "end", at))

    def when(self, value: Any, at: str) -> tuple[Condition, ...]:
        """A condition, or a list of them (all of them)."""
        if not isinstance(value, list):
            return (self.condition(value, at),)
        if not value:
            raise self.bad(at, "au moins une condition")
        return tuple(self.condition(c, f"{at}[{i}]") for i, c in enumerate(value))

    def condition(self, value: Any, at: str) -> Condition:
        c = self.table(value, at)
        if len(c) != 1 or not {"artifact", "decision"} & c.keys():
            raise self.bad(at, 'une condition est { artifact = "<type>" } ou { decision = "<id>" }')
        if "artifact" in c:
            return Deposited(self.ref(c["artifact"], f"{at}.artifact", self.artifact_ids, "un type d'artefact du board ([[artifacts]])"))
        return Decided(self.ref(c["decision"], f"{at}.decision", self.decision_ids, "une décision du board ([[decisions]])"))

    def decision(self, x: dict[str, Any], at: str) -> Decision:
        self.keys(x, at, {"id", "label", "on", "by", "options"})
        id = self.word(x.get("id"), f"{at}.id")
        on = tuple(
            self.ref(a, f"{at}.on", self.artifact_ids, "un type d'artefact du board ([[artifacts]])")
            for a in self.items(x.get("on", []), f"{at}.on")
        )
        by = x.get("by", "")
        if by not in ("", DIRECTOR_ONLY):
            raise self.bad(f"{at}.by", f"director, ou rien (le Directeur ou une session), pas {by!r}")
        raw = self.tables(x.get("options", []), f"{at}.options")
        options = tuple(self.option(o, f"{at}.options[{i}]") for i, o in enumerate(raw))
        self.unique([o.id for o in options], f"{at}.options")
        if not any(o.green for o in options):
            raise self.bad(f"{at}.options", "au moins une option verte (green = true)")
        return Decision(id, self.label(x.get("label"), id, f"{at}.label"), options, on, by)

    def option(self, o: dict[str, Any], at: str) -> Option:
        self.keys(o, at, {"id", "label", "green", "note"})
        id = self.word(o.get("id"), f"{at}.id")
        return Option(id, self.label(o.get("label"), id, f"{at}.label"), self.flag(o, "green", at), self.flag(o, "note", at))

    def orchestrator(self, value: Any) -> Orchestrator:
        o = self.table(value, "orchestrator")
        self.keys(o, "orchestrator", {"model", "instructions"})
        return Orchestrator(
            self.text(o.get("model", ""), "orchestrator.model"),
            self.text(o.get("instructions", ""), "orchestrator.instructions", one_line=False),
        )

    def activity(self, value: Any) -> Activity:
        a = self.table(value, "activity")
        self.keys(a, "activity", {"first", "late"})
        first = a.get("first", AWAITS)
        if first not in (AWAITS, FAILED):
            raise self.bad("activity.first", f"{AWAITS} ou {FAILED}, pas {first!r}")
        late = a.get("late", 0)
        if "late" in a and (not isinstance(late, int) or isinstance(late, bool) or not 1 <= late <= LATE_MAX):
            raise self.bad("activity.late", f"des minutes, de 1 à {LATE_MAX} (une semaine), pas {late!r}")
        return Activity(first, late)

    def columns(self, value: Any, states: tuple[State, ...]) -> tuple[Column, ...]:
        if value is None:
            return tuple(Column(s.id, s.label, (s.id,)) for s in states)
        cols: list[Column] = []
        seen: dict[str, str] = {}
        for i, c in enumerate(self.tables(value, "columns")):
            at = f"columns[{i}]"
            self.keys(c, at, {"id", "label", "states"})
            id = self.word(c.get("id"), f"{at}.id")
            held = tuple(
                self.ref(x, f"{at}.states", self.state_ids, "un état du board") for x in self.items(c.get("states"), f"{at}.states")
            )
            for x in held:
                if x in seen:
                    raise self.bad(f"{at}.states", f"{x} est déjà dans la colonne {seen[x]}")
                seen[x] = id
            cols.append(Column(id, self.label(c.get("label"), id, f"{at}.label"), held))
        self.unique([c.id for c in cols], "columns")
        if missing := [s.id for s in states if s.id not in seen]:
            raise self.bad("columns", f"chaque état est dans une colonne : {', '.join(missing)} n'est dans aucune")
        return tuple(cols)

    def artifact(self, a: dict[str, Any], at: str) -> ArtifactType:
        self.keys(a, at, {"id", "label"})
        id = self.word(a.get("id"), f"{at}.id")
        return ArtifactType(id, self.label(a.get("label"), id, f"{at}.label"))

    def master(self, value: Any) -> Master:
        m = self.table(value, "master")
        self.keys(m, "master", {"model", "instructions"})
        return Master(
            self.text(m.get("model", ""), "master.model"), self.text(m.get("instructions", ""), "master.instructions", one_line=False)
        )

    # ---- the shapes

    def bad(self, at: str, why: str) -> Exception:
        return invalid("DEFINITION", f"{at} : {why}" if at else why)

    def keys(self, t: dict[str, Any], at: str, known: set[str]) -> None:
        if unknown := sorted(set(t) - known):
            raise self.bad(f"{at}.{unknown[0]}" if at else unknown[0], f"clé inconnue (connues : {', '.join(sorted(known))})")

    def table(self, value: Any, at: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise self.bad(at, "une table est attendue")
        return value

    def tables(self, value: Any, at: str) -> list[dict[str, Any]]:
        if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
            raise self.bad(at, f"une liste de tables est attendue ([[{at}]])")
        return value

    def items(self, value: Any, at: str) -> list[Any]:
        if not isinstance(value, list):
            raise self.bad(at, "une liste est attendue")
        return value

    def text(self, value: Any, at: str, *, required: bool = False, one_line: bool = True) -> str:
        if not isinstance(value, str) or (required and not value.strip()):
            raise self.bad(at, "un texte non vide est attendu" if required else "un texte est attendu")
        if one_line and ("\n" in value or len(value) > LABEL_MAX * 2):
            raise self.bad(at, f"une ligne, {LABEL_MAX * 2} caractères au plus")
        return value.strip()

    def flag(self, t: dict[str, Any], name: str, at: str) -> bool:
        v = t.get(name, False)
        if not isinstance(v, bool):
            raise self.bad(f"{at}.{name}", "true ou false")
        return v

    def label(self, value: Any, default: str, at: str) -> str:
        if value is None:
            return default
        label = self.text(value, at, required=True)
        if len(label) > LABEL_MAX:
            raise self.bad(at, f"{LABEL_MAX} caractères au plus")
        return label

    def word(self, value: Any, at: str) -> str:
        if not isinstance(value, str) or not WORD.fullmatch(value):
            raise self.bad(at, f"un mot est attendu (minuscules, chiffres, _ -, 40 au plus), pas {value!r}")
        return value

    def ref(self, value: Any, at: str, known: set[str], what: str) -> str:
        word = self.word(value, at)
        if word not in known:
            raise self.bad(at, f"{word!r} n'est pas {what}")
        return word

    def unique(self, ids: list[str], at: str) -> None:
        if twice := sorted({x for x in ids if ids.count(x) > 1}):
            raise self.bad(at, f"{twice[0]} est déclaré deux fois")


INSTRUCTIONS = "Tu es le master de ce board : tu veilles sur lui tout entier, où en sont ses cartes et ce qui les retient, et tu en rends compte au Directeur."


ORCHESTRATION = (
    "Tu es l'orchestrateur de cette carte : tu fais le travail qu'elle demande, en le déléguant à des sessions s'il le faut, tu déposes"
    " ses artefacts, tu demandes les décisions qu'il lui faut et tu la fais avancer d'état en état."
)


def brief(id: str, d: Definition) -> str:
    """What a board's master is told first: its instructions, the board in a few lines, and how it reads and moves the cards."""
    return "\n".join(
        [
            d.master.instructions or INSTRUCTIONS,
            "",
            *_described(id, d),
            "",
            f"Ses cartes : `debussy card list --board {id}` ; une carte, et où elle peut aller : `debussy card show --id N` ; la déplacer : "
            "`debussy card state --id N --to <état>` (le board refuse ce qu'il ne permet pas).",
            f"Le board lui-même : `debussy board show --id {id}`.",
        ]
    )


def orchestration(id: str, d: Definition) -> str:
    """What the orchestrator of a card of the board is told first, before its card: its instructions and the board in a few lines."""
    instructions = d.orchestrator.instructions if d.orchestrator else ""
    return "\n".join([instructions or ORCHESTRATION, "", *_described(id, d)])


def _described(id: str, d: Definition) -> list[str]:
    """The board for a session: its states (whence, what it takes to enter), its artifacts, its decisions and their options."""
    lines = [f"## Le board « {d.name} » (`{id}`)"]
    if d.description:
        lines += [d.description]
    lines += ["", "Ses états, dans l'ordre :"]
    for s in d.states:
        line = f"- `{s.id}` {s.label}" + (" (une carte y naît)" if s.id == d.start else "")
        line += " (une carte y a fini)" if s.end else ""
        if s.sources is not None:
            line += f" ; depuis {', '.join(s.sources) or 'aucun état'}"
        if s.when:
            line += f" ; il faut {' et '.join(describe(d, c) for c in s.when)}"
        lines.append(line)
    if d.artifacts:
        lines += ["", "Ses artefacts (des fichiers déposés sur une carte) :", *(f"- `{a.id}` {a.label}" for a in d.artifacts)]
    if d.decisions:
        lines += ["", "Ses décisions :"]
        for x in d.decisions:
            on = ", ".join(a.label for a in d.artifacts if a.id in x.on)
            who = "le Directeur seul" if x.by == DIRECTOR_ONLY else "le Directeur ou une session"
            options = ", ".join(
                f"`{o.id}` {o.label}" + (" (verte)" if o.green else "") + (" (avec une note)" if o.note else "") for o in x.options
            )
            lines.append(f"- `{x.id}` {x.label}" + (f", sur {on}" if on else "") + f", prise par {who} : {options}")
    return lines


def author_prompt(id: str, name: str, brief: str, instance: str, repository: str = "") -> str:
    """What the session that creates a board is told: the file to write in the instance's repository, what the Director wants (its
    repository, when it is not the instance's Product), the grammar (this module's) with the starter as an example, how to check the
    file, and to commit it."""
    path = f"boards/{id}.toml"
    grammar = "\n".join(line.removeprefix("    ") for line in (__doc__ or "").split("is this module's:", 1)[-1].strip("\n").splitlines())
    return "\n".join(
        [
            f"Tu crées le board `{id}` (« {name} ») de l'instance {instance} : son fichier `{path}`, dans ce dépôt (ton dossier de travail).",
            "",
            "## Ce que le Directeur veut",
            brief.strip() or f"Un board « {name} » : pars de l'exemple ci-dessous et ajuste-le à son nom.",
            "",
            f'Son dépôt : `{repository}` ; écris `repository = "{repository}"` dans `[board]`.'
            if repository
            else "Son dépôt est le Product de l'instance : n'écris pas `repository`.",
            "",
            "## La grammaire d'un board (TOML)",
            grammar,
            "",
            "## Un exemple (la définition de départ)",
            starter(name).rstrip(),
            "",
            "## Comment faire",
            f"1. Écris `{path}` : son id est le nom du fichier, ne le change pas.",
            f"2. Vérifie-le : `debussy board check --file {path}` ; corrige jusqu'à ce qu'il passe (une erreur dit sa place).",
            f'3. Commite-le seul sur la branche courante : `git add {path} && git commit -m "board {id} : sa définition"`.',
            "4. Debussy l'enregistre de lui-même à sa prochaine passe. Réponds en quelques lignes : les états, d'où l'on entre dans chacun.",
            "Ne touche à aucun autre fichier.",
        ]
    )

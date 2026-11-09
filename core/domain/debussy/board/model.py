"""model: the words and the pure rules of the Board brick. Nothing here touches a file, a process or the ledger.

A **board** says what its cards' states mean: which states exist and in what order, whence a card may enter each, which ones end a
card and how (its **outcome**), its **card types** (each a **path** among its states: a card is born in the first state of its type's
path and goes only through it), how the console groups the states in columns, which types of artifact its cards carry, the
**repository** its cards move forward (the instance's Product unless it names another), and the instructions of its **master**, the
session it owns that watches over it as a whole. The core keeps no meaning of its own: a board is declared by the instance, in a
file of its repository (`boards/<id>.toml`), whose grammar is this module's:

    [board]
    name = "Livraison"                  # required: what the console shows
    description = "…"                   # optional
    repository = "acme/livraison"       # optional: the repository its cards move forward, owner/name (default: the instance's Product)

    [[states]]                          # one or more, in order
    id = "todo"                         # a word: lowercase, digits, _ - (40 at most), what the card's state holds
    label = "À faire"                   # optional (default: the id)

    [[states]]
    id = "review"
    from = ["doing"]                    # optional: the states a card may come from (default: any; [] : none)

    [[states]]
    id = "done"
    from = ["review"]
    outcome = "success"                 # optional: a card here has finished, "success" or "failure"

    [[types]]                           # the card types, a card has one; the first is the home type (a card named none is of it)
    id = "rapide"                       # a word, what the card's type holds
    label = "Rapide"                    # optional (default: the id)
    description = "…"                   # optional: what it is for, read by whoever chooses a card's type
    states = ["todo", "doing", "review", "done"]   # its path, in the board's order: a card is born in the first
    from = { done = ["review"] }        # optional: replaces the board's `from` for these states, for this type's cards

    [[columns]]                         # optional: how the console groups the states (default: a column per state);
    id = "work"                         # when given, every state is in exactly one column
    label = "Travail"
    states = ["doing", "review"]

    [[artifacts]]                       # optional: the types of artifact a card of the board may carry
    id = "diff"
    label = "Le changement"

    [master]                            # optional: the board's master, a session the board owns
    model = "sonnet"
    instructions = "…"

Every key is known: an unknown one is a mistake, refused. A path holds at least one state of success, and is reached whole from its
first state; once the board has types, every state is on some type's path. A board without types takes no card. A card goes only
through its type's path, entering a state from where its type allows (its `from`, else the board's, kept to the path). A card at a
state off its type's path (a **stray**, after the board was edited) may always go back to the state its type is born in, whatever
its `from`. A card whose type the board no longer declares (or that has none) is **off its type**: it moves by the board's states and
`from` alone, and may be given any type. A card may change type only to one whose path holds its state.

There is no condition of entry (`when`) yet: a card carries no artifact, no verdict, no child and no journal line a board could
declare (ticket #165), so a condition would hold always or never and gate nothing. Conditions come back with the tickets that give a
card what they read; until then a board that writes `when` is refused (ADR 0017, amended)."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, get_args

from debussy.kernel.errors import DomainError, invalid, not_found, refused

type Outcome = Literal["", "success", "failure"]  # where a card at a state stands: in progress, or finished and how

OUTCOMES: tuple[Outcome, ...] = get_args(Outcome.__value__)

ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,39}")  # a board: its file's name, `board:<id>` as an owner
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")  # a board's repository, owner/name (like the instance's Product)
WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")  # a state, a column, an artifact type (a card's word)
LABEL_MAX = 60
MASTER_ROLE = "board-master"
AUTHOR_ROLE = "board-author"  # the session that writes a new board's file, in the instance's repository
WHEN = (  # why `when` is refused, until a card carries what a condition would read
    "pas de condition d'entrée (when) : une carte n'a encore ni artefact, ni verdict, ni enfant, ni ligne de journal qu'un board"
    " puisse lire, elle ne tiendrait jamais ou toujours ; seul `from` dit d'où l'on entre dans un état"
)
START = "start n'existe plus : une carte naît au premier état du chemin de son type ([[types]], states)"  # ADR 0019


# ------------------------------------------------------------------------------------------------------------------ the board


@dataclass(frozen=True)
class State:
    id: str
    label: str
    sources: tuple[str, ...] | None = None  # `from`: the states a card may come from; None: any
    outcome: Outcome = ""  # a card here has finished: "success" or "failure"; "": in progress


@dataclass(frozen=True)
class CardType:
    """A kind of card the board declares: its path among the board's states, in the board's order (a card is born in the first), and
    the `from` it gives some of them in place of the board's."""

    id: str
    label: str
    states: tuple[str, ...]
    description: str = ""
    sources: tuple[tuple[str, tuple[str, ...]], ...] = ()  # (state, from) pairs; the others keep the board's, kept to the path

    @property
    def birth(self) -> str:
        return self.states[0]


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
class Master:
    model: str = ""  # empty: the instance's default model
    instructions: str = ""


@dataclass(frozen=True)
class Definition:
    """A board as its file declares it, checked whole. `columns` is always filled (a column per state when the file gives none)."""

    name: str
    states: tuple[State, ...]
    columns: tuple[Column, ...]
    description: str = ""
    artifacts: tuple[ArtifactType, ...] = ()
    master: Master = field(default_factory=Master)
    repository: str = ""  # owner/name; empty: the instance's Product
    types: tuple[CardType, ...] = ()

    def state(self, id: str) -> State | None:
        return next((s for s in self.states if s.id == id), None)

    def card_type(self, id: str) -> CardType | None:
        return next((t for t in self.types if t.id == id), None)

    def births(self) -> set[str]:
        """The states a card of some type is born in."""
        return {t.birth for t in self.types}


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
        raise invalid("ID", f"id de board invalide {text!r} : minuscules, chiffres, . _ - (40 au plus)")
    return text


def checked_state(text: str) -> str:
    """A card's state by its form, trimmed, or refused: one word (`WORD`). Which states exist is each board's; on no board, any word."""
    text = text.strip()
    if not WORD.fullmatch(text):
        raise invalid("STATE", f"état invalide {text!r} : un mot, minuscules, chiffres, _ - (40 au plus)")
    return text


def checked_type(text: str) -> str:
    """A card type by its form, trimmed, or refused: one word (`WORD`). Which types exist is each board's."""
    text = text.strip()
    if not WORD.fullmatch(text):
        raise invalid("TYPE", f"type de carte invalide {text!r} : un mot, minuscules, chiffres, _ - (40 au plus)")
    return text


def checked_repository(text: str) -> str:
    """A repository a caller named (owner/name), or "" for none."""
    text = text.strip()
    if text and not REPOSITORY.fullmatch(text):
        raise invalid("REPOSITORY", f"un dépôt s'écrit owner/name, pas {text!r}")
    return text


def birth(d: Definition, type: str = "") -> tuple[CardType, str]:
    """The type a new card of the board is of (`type`, or else the board's first, its home type) and the state it is born in; refused
    when the board has no type yet, `invalid` when it does not declare `type`."""
    if not d.types:
        raise refused("NO_TYPE", f"le board « {d.name} » n'a pas encore de type de carte : créez-en un, une carte n'y est posée qu'ensuite")
    t = d.card_type(type) if type else d.types[0]
    if t is None:
        raise invalid("TYPE", f"le board « {d.name} » n'a pas de type {type!r} : {', '.join(x.id for x in d.types)}")
    return t, t.birth


def sources(d: Definition, t: CardType | None, state: str) -> tuple[str, ...] | None:
    """Whence a card of type `t` (None: off its type, the board alone) may enter `state`: its type's `from`, else the board's kept to
    its path; None: from anywhere."""
    s = d.state(state)
    board = s.sources if s is not None else None
    if t is None:
        return board
    own = dict(t.sources)
    if state in own:
        return own[state]
    return None if board is None else tuple(x for x in board if x in t.states)


def admit(d: Definition, type: str, state: str, to: str) -> None:
    """A card of `type` at `state` may enter `to`, or the refusal says why: `to` is not a state of the board, not on the type's path,
    or the card may not come from where it is. A card off its type (`type` not declared, or none) moves by the board alone; a stray (at
    a state off its type's path) may always go back to the state its type is born in."""
    s = d.state(to)
    if s is None:
        raise invalid("STATE", f"le board « {d.name} » n'a pas d'état {to!r} : {', '.join(x.id for x in d.states)}")
    t = d.card_type(type) if type else None
    if t is not None and to not in t.states:
        raise refused("PATH", f"une carte {t.label} ne passe pas par {to} : son chemin est {' → '.join(t.states)}")
    whence = sources(d, t, to)
    back = t.birth if t is not None and state not in t.states else None  # a stray goes back to where its type is born
    if whence is not None and state not in whence and to != back:
        back = f" ; hors de son chemin, une carte {t.label} revient d'abord à {back}" if t is not None and back else ""
        raise refused(
            "FROM", f"on n'entre dans {to} que depuis {', '.join(whence) or 'aucun état'}, pas depuis {state or 'sans état'}{back}"
        )


def moves(d: Definition, type: str, state: str) -> tuple[tuple[State, str], ...]:
    """Each state of the board but `state`, with why a card of `type` there may not enter it now (empty: it may): `admit`, asked of
    each."""
    return tuple((s, _why(admit, d, type, state, s.id)) for s in d.states if s.id != state)


def retype(d: Definition, type: str, state: str, to: str) -> CardType:
    """The type a card of `type` at `state` may take, or the refusal says why: the board declares `to`, and its path holds the card's
    state. A card off its type (its own not declared, or none) may take any."""
    t = d.card_type(to)
    if t is None:
        raise invalid("TYPE", f"le board « {d.name} » n'a pas de type {to!r} : {', '.join(x.id for x in d.types) or 'aucun'}")
    if d.card_type(type) is not None and state not in t.states:
        able = [x.id for x in d.types if state in x.states and x.id != type]
        raise refused(
            "PATH",
            f"une carte {t.label} ne passe pas par {state} : depuis {state}, une carte peut devenir {', '.join(able) or 'aucun autre type'}",
        )
    return t


def retypes(d: Definition, type: str, state: str) -> tuple[tuple[CardType, str], ...]:
    """Each type of the board but `type`, with why a card at `state` may not take it now (empty: it may): `retype`, asked of each."""
    return tuple((t, _why(retype, d, type, state, t.id)) for t in d.types if t.id != type)


def outcome(d: Definition, state: str) -> Outcome:
    """Where a card at `state` stands: finished ("success", "failure") when the board says so of the state, in progress otherwise."""
    s = d.state(state)
    return s.outcome if s is not None else ""


def _why(act: Callable[..., object], *args: Any) -> str:
    """Why `act(*args)` is refused, or "" when it is not."""
    try:
        act(*args)
    except DomainError as e:
        return e.why
    return ""


def parse(text: str) -> Definition:
    """A board from the text of its file, checked whole, or the first mistake refused with where it is."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("DEFINITION", f"TOML illisible : {e}") from None
    return _Reader().board(data)


def starter(name: str) -> str:
    """The definition a new board starts from when none is given: three states, a card going forward or back one step, the last a
    success, a column each, and one card type through them all. Meant to be edited."""
    q = json.dumps  # a TOML basic string
    return f"""# Un board de Debussy : ce que veulent dire les états de ses cartes. Son id est le nom de ce fichier.
[board]
name = {q(name)}
description = ""

# Les états d'une carte, dans l'ordre. `from` : les états d'où l'on peut venir (sans : de partout).
# `outcome` : une carte à cet état a fini, "success" ou "failure".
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
outcome = "success"

# Les types de carte : chacun un chemin parmi les états (dans leur ordre), où une carte naît au premier.
# Le premier type est celui d'une carte qui n'en nomme pas ; le cadrage peut changer le type d'une carte.
[[types]]
id = "carte"
label = "Carte"
description = "Une pièce de travail, de bout en bout."
states = ["todo", "doing", "done"]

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

    def board(self, data: dict[str, Any]) -> Definition:
        self.keys(data, "", {"board", "states", "columns", "artifacts", "master", "types"})
        head = self.table(data.get("board"), "board")
        self.keys(head, "board", {"name", "description", "repository"})
        name = self.text(head.get("name"), "board.name", required=True)
        description = self.text(head.get("description", ""), "board.description", one_line=False)
        repository = self.text(head.get("repository", ""), "board.repository")
        if repository and not REPOSITORY.fullmatch(repository):
            raise self.bad("board.repository", f"un dépôt, owner/name, pas {repository!r}")
        artifacts = tuple(self.artifact(a, f"artifacts[{i}]") for i, a in enumerate(self.tables(data.get("artifacts", []), "artifacts")))
        self.unique([a.id for a in artifacts], "artifacts")
        raw = self.tables(data.get("states", []), "states")
        if not raw:
            raise self.bad("states", "un board déclare au moins un état ([[states]])")
        ids = [self.word(s.get("id"), f"states[{i}].id") for i, s in enumerate(raw)]
        self.unique(ids, "states")
        self.state_ids = set(ids)
        states = tuple(self.state(s, f"states[{i}]") for i, s in enumerate(raw))
        columns = self.columns(data.get("columns"), states)
        master = self.master(data.get("master", {}))
        d = Definition(name, states, columns, description, artifacts, master, repository)
        types = tuple(self.card_type(d, t, f"types[{i}]") for i, t in enumerate(self.tables(data.get("types", []), "types")))
        self.unique([t.id for t in types], "types")
        if types and (dead := [s.id for s in states if not any(s.id in t.states for t in types)]):
            raise self.bad("states", f"{dead[0]} n'est dans le chemin d'aucun type : retirez-le, ou mettez-le dans un chemin")
        return Definition(name, states, columns, description, artifacts, master, repository, types)

    def state(self, s: dict[str, Any], at: str) -> State:
        if "when" in s:
            raise self.bad(f"{at}.when", WHEN)
        if "start" in s:
            raise self.bad(f"{at}.start", START)
        self.keys(s, at, {"id", "label", "from", "outcome"})
        id = s["id"]
        sources = None
        if "from" in s:
            sources = tuple(self.ref(x, f"{at}.from", self.state_ids, "un état du board") for x in self.items(s["from"], f"{at}.from"))
        end: Outcome = next((o for o in OUTCOMES if o and o == s.get("outcome")), "")
        if "outcome" in s and not end:
            raise self.bad(f"{at}.outcome", f'"success" ou "failure", pas {s["outcome"]!r}')
        return State(id, self.label(s.get("label"), id, f"{at}.label"), sources, end)

    def card_type(self, d: Definition, t: dict[str, Any], at: str) -> CardType:
        """A type read against its board: a path in the board's order, its own `from` taken from its path, reached whole from its
        first state, with a state of success."""
        self.keys(t, at, {"id", "label", "description", "states", "from"})
        id = self.word(t.get("id"), f"{at}.id")
        order = [s.id for s in d.states]
        path = [self.ref(x, f"{at}.states", self.state_ids, "un état du board") for x in self.items(t.get("states"), f"{at}.states")]
        if not path:
            raise self.bad(f"{at}.states", "un type passe par au moins un état : son chemin")
        self.unique(path, f"{at}.states")
        if path != sorted(path, key=order.index):
            raise self.bad(f"{at}.states", f"un chemin suit l'ordre du board : {', '.join(sorted(path, key=order.index))}")
        own = self.table(t.get("from", {}), f"{at}.from")
        pairs = []
        for state, whence in own.items():
            where = f"{at}.from.{state}"
            self.ref(state, where, set(path), "un état de son chemin")
            pairs.append((state, tuple(self.ref(x, where, set(path), "un état de son chemin") for x in self.items(whence, where))))
        label = self.label(t.get("label"), id, f"{at}.label")
        x = CardType(id, label, tuple(path), self.text(t.get("description", ""), f"{at}.description", one_line=False), tuple(pairs))
        reached = {x.birth}
        grew = True
        while grew:
            grew = False
            for s in path:
                whence = sources(d, x, s)
                if s not in reached and (whence is None or reached & set(whence)):
                    reached.add(s)
                    grew = True
        if lost := [s for s in path if s not in reached]:
            empty = sources(d, x, lost[0]) == ()
            why = "le from du board, réduit au chemin, est vide : donnez-lui un from dans le type" if empty else "rien n'y mène"
            raise self.bad(f"{at}.states", f"{lost[0]} est inatteignable depuis {x.birth}, où une carte {x.label} naît : {why}")
        if not any(s.outcome == "success" for s in d.states if s.id in path):
            raise self.bad(f"{at}.states", "son chemin n'a pas d'état de succès (outcome = \"success\") : une carte n'y finirait jamais")
        return x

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


def brief(id: str, d: Definition) -> str:
    """What a board's master is told first: its instructions, the board in a few lines, and how it reads and moves the cards."""
    lines = [d.master.instructions or INSTRUCTIONS, "", f"## Le board « {d.name} » (`{id}`)"]
    if d.description:
        lines += [d.description]
    lines += ["", "Ses états, dans l'ordre :"]
    for s in d.states:
        line = f"- `{s.id}` {s.label}" + (f" (une carte y finit : {s.outcome})" if s.outcome else "")
        if s.sources is not None:
            line += f" ; depuis {', '.join(s.sources) or 'aucun état'}"
        lines.append(line)
    lines += [
        "",
        "Ses types de carte (le premier est celui d'une carte qui n'en nomme pas) :"
        if d.types
        else "Pas encore de type de carte : aucune carte ne s'y pose.",
    ]
    for t in d.types:
        lines.append(
            f"- `{t.id}` {t.label} : {' → '.join(t.states)}"
            + "".join(f" ; {s} depuis {', '.join(w) or 'aucun état'}" for s, w in t.sources)
        )
        if t.description:
            lines.append(f"  {t.description.strip()}")
    lines += [
        "",
        f"Ses cartes : `debussy card list --board {id}` ; une carte, et où elle peut aller : `debussy card show --id N` ; la déplacer : "
        "`debussy card state --id N --to <état>` (le board refuse ce qu'il ne permet pas).",
        f"Le board lui-même : `debussy board show --id {id}`.",
    ]
    return "\n".join(lines)


def author_prompt(id: str, name: str, brief: str, instance: str, repository: str = "") -> str:
    """What the session that creates a board is told: the file to write in the instance's repository, what the Director wants (its
    repository, when it is not the instance's Product), the grammar (this module's) with the starter as an example, how to check the
    file, and to commit it."""
    path = f"boards/{id}.toml"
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
            _grammar(),
            "",
            "## Un exemple (la définition de départ)",
            starter(name).rstrip(),
            "",
            "## Comment faire",
            f"1. Écris `{path}` : son id est le nom du fichier, ne le change pas. Il a au moins un type de carte (`[[types]]`).",
            f"2. Vérifie-le : `debussy board check --file {path}` ; corrige jusqu'à ce qu'il passe (une erreur dit sa place).",
            f'3. Commite-le seul sur la branche courante : `git add {path} && git commit -m "board {id} : sa définition"`.',
            "4. Debussy l'enregistre de lui-même à sa prochaine passe. Réponds en quelques lignes : les états, d'où l'on entre dans chacun,"
            " et les types de carte.",
            "Ne touche à aucun autre fichier.",
        ]
    )


def type_prompt(id: str, type: str, label: str, brief: str) -> str:
    """What the board's author session is told to add a card type: the entry to write at the end of the board's file (the first type
    is the home type, and stays so), what the Director wants, the grammar, how to check the file, and to commit it."""
    path = f"boards/{id}.toml"
    return "\n".join(
        [
            f"Le Directeur demande un nouveau type de carte pour le board `{id}` : `{type}` (« {label} »). Ajoute-le à `{path}`, dans ce"
            " dépôt (ton dossier de travail).",
            "",
            "## Ce que le Directeur veut",
            brief.strip() or f"Un type « {label} » : choisis son chemin parmi les états du board, et décris-le en une phrase.",
            "",
            "## La grammaire d'un board (TOML)",
            _grammar(),
            "",
            "## Comment faire",
            f"1. Ajoute une entrée `[[types]]` à la fin de `{path}`, `id = \"{type}\"` : le premier type reste celui d'une carte qui n'en"
            " nomme pas. Si son chemin demande un état que le board n'a pas, ajoute l'état aussi (et sa colonne, si le board en déclare).",
            f"2. Vérifie-le : `debussy board check --file {path}` ; corrige jusqu'à ce qu'il passe (une erreur dit sa place).",
            f'3. Commite-le seul sur la branche courante : `git add {path} && git commit -m "board {id} : le type {type}"`.',
            "4. Debussy l'adopte de lui-même à sa prochaine passe. Réponds en quelques lignes : le chemin du type, et d'où l'on entre dans"
            " chacun de ses états.",
            "Ne touche à aucun autre fichier.",
        ]
    )


def _grammar() -> str:
    """The grammar of a board's file, as this module's docstring gives it."""
    return "\n".join(line.removeprefix("    ") for line in (__doc__ or "").split("is this module's:", 1)[-1].strip("\n").splitlines())

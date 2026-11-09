"""model: the words and the pure rules of the Board brick. Nothing here touches a file, a process or the ledger.

A **board** says what its cards' states mean: which states exist and in what order, which one a card is born in, whence a card may
enter each, how the console groups them in columns, which types of artifact its cards carry, the **repository** its cards move
forward (the instance's Product unless it names another), and the instructions of its **master**, the session it owns that watches over it as a whole. The core keeps no meaning of its own: a board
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

Every key is known: an unknown one is a mistake, refused. A card at a state the board does not declare (a **stray**, after the
board was edited) may always go back to the state a card is born in, whatever its `from`.

There is no condition of entry (`when`) yet: a card carries no artifact, no verdict, no child and no journal line a board could
declare (ticket #165), so a condition would hold always or never and gate nothing. Conditions come back with the tickets that give a
card what they read; until then a board that writes `when` is refused (ADR 0017, amended)."""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass, field
from typing import Any

from debussy.kernel.errors import DomainError, invalid, not_found, refused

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


# ------------------------------------------------------------------------------------------------------------------ the board


@dataclass(frozen=True)
class State:
    id: str
    label: str
    sources: tuple[str, ...] | None = None  # `from`: the states a card may come from; None: any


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
    start: str
    columns: tuple[Column, ...]
    description: str = ""
    artifacts: tuple[ArtifactType, ...] = ()
    master: Master = field(default_factory=Master)
    repository: str = ""  # owner/name; empty: the instance's Product

    def state(self, id: str) -> State | None:
        return next((s for s in self.states if s.id == id), None)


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


def checked_repository(text: str) -> str:
    """A repository a caller named (owner/name), or "" for none."""
    text = text.strip()
    if text and not REPOSITORY.fullmatch(text):
        raise invalid("REPOSITORY", f"un dépôt s'écrit owner/name, pas {text!r}")
    return text


def admit(d: Definition, state: str, to: str) -> None:
    """A card at `state` may enter `to`, or the refusal says why: `to` is not a state of the board, or the card may not come from
    where it is. A stray (at a state the board does not declare, or none) may always go back to the state a card is born in."""
    s = d.state(to)
    if s is None:
        raise invalid("STATE", f"le board « {d.name} » n'a pas d'état {to!r} : {', '.join(x.id for x in d.states)}")
    stray = d.state(state) is None
    if s.sources is not None and state not in s.sources and not (stray and to == d.start):
        whence = state or "sans état"
        back = f" ; hors du board, une carte revient d'abord à {d.start}" if stray else ""
        raise refused("FROM", f"on n'entre dans {to} que depuis {', '.join(s.sources) or 'aucun état'}, pas depuis {whence}{back}")


def moves(d: Definition, state: str) -> tuple[tuple[State, str], ...]:
    """Each state of the board but `state`, with why a card there may not enter it now (empty: it may): `admit`, asked of each."""
    found: list[tuple[State, str]] = []
    for s in d.states:
        if s.id == state:
            continue
        try:
            admit(d, state, s.id)
        except DomainError as e:
            found.append((s, e.why))
        else:
            found.append((s, ""))
    return tuple(found)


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
        self.keys(data, "", {"board", "states", "columns", "artifacts", "master"})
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
        starts = [s.get("start") for s in raw]
        for i, v in enumerate(starts):
            if v is not None and not isinstance(v, bool):
                raise self.bad(f"states[{i}].start", "true ou false")
        marked = [ids[i] for i, v in enumerate(starts) if v is True]
        if len(marked) > 1:
            raise self.bad("states", f"un seul état porte start = true, pas {', '.join(marked)}")
        columns = self.columns(data.get("columns"), states)
        master = self.master(data.get("master", {}))
        start = marked[0] if marked else ids[0]
        return Definition(name, states, start, columns, description, artifacts, master, repository)

    def state(self, s: dict[str, Any], at: str) -> State:
        if "when" in s:
            raise self.bad(f"{at}.when", WHEN)
        self.keys(s, at, {"id", "label", "from", "start"})
        id = s["id"]
        sources = None
        if "from" in s:
            sources = tuple(self.ref(x, f"{at}.from", self.state_ids, "un état du board") for x in self.items(s["from"], f"{at}.from"))
        return State(id, self.label(s.get("label"), id, f"{at}.label"), sources)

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
        line = f"- `{s.id}` {s.label}" + (" (une carte y naît)" if s.id == d.start else "")
        if s.sources is not None:
            line += f" ; depuis {', '.join(s.sources) or 'aucun état'}"
        lines.append(line)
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

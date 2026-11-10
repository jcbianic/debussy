"""model: the words and the pure rules of the Card brick. Nothing here touches a file, a process or the ledger.

A **card** carries a piece of work that will be delivered: what is asked (`title`, `brief`), the **board** it sits on (a name, fixed
at creation), its current **state** (one word the core keeps without understanding it), and its **journal** (the ordered, append-only
list of what happened to it, the only truth). The sessions that work on it are those whose owner it is (`card:<id>`); nothing about
them is stored on the card; its board may give it one, its **orchestrator** (`card-<id>`), started with it, which makes it move
forward. Its **artifacts** (files deposited on it) and the **decisions** taken on it are lines of its journal, with their data; the
board says which types and which decisions exist, and what they open. A card is never destroyed: **archiving** takes it out of the
default lists and off its board, keeps it and its journal (whose line says who archived it and why), and freezes its state;
**unarchiving** brings it back, at its state, and its journal says who and why. Its **progress** is a line of its journal in which who
works on it says where it is. Its **activity** is what it is doing now, one word computed and never kept (ADR 0023). A card may be
**armed** from an issue of one of its board's issue groups: the issue's title and text become its own, and it keeps the issue it comes
from (`owner/name#12`), fixed.

The core gives a state no meaning: which states exist, which one comes first and what it takes to enter one are the board's, declared
by the instance (the Board brick, which the service asks). On no board, any word is a state. The form of a state and of a board's
id are the Board brick's words, a title's is the kernel's (`kernel.text`): the service applies them, the card copies none."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, get_args

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.kernel.text import TITLE_MAX

# what the core writes, by its verbs
type EntryKind = Literal["created", "type", "state", "archived", "unarchived", "artifact", "decision", "reply", "comment", "progress"]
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
    type: str = (
        ""  # its card type on its board, which framing may change; empty: the board's first (a card of before types, or on no board)
    )
    state_at: str = ""
    issue: str = ""  # the issue it was armed from, `owner/name#12`, fixed at creation; empty: none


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
class Proof:
    """A key of a proof plan: what a capture proves (a screen), what to expect of it, and the configs it is asked in (each canonical,
    `axis=value,…` by axis name; empty: the plan has no axes)."""

    id: str
    label: str
    expect: str
    configs: tuple[str, ...] = ("",)


@dataclass(frozen=True)
class Plan:
    """A proof plan, read from the manifest of a deposit: the axes a config varies on (each with its values) and the keys."""

    axes: tuple[tuple[str, tuple[str, ...]], ...] = ()
    keys: tuple[Proof, ...] = ()


@dataclass(frozen=True)
class Shot:
    """What makes a file a capture: the key it proves, its config, its side (one of SIDES) and the commit or branch it was taken from."""

    key: str
    config: str = ""
    side: str = "after"
    ref: str = ""


@dataclass(frozen=True)
class Manifest:
    """The TOML of a captures deposit: its plan, and the captures it brings, by the name of their file."""

    plan: Plan
    shots: tuple[tuple[str, Shot], ...] = ()


@dataclass(frozen=True)
class Deposit:
    """What an artifact's line holds: its type (one its board declares), the name of its file where Debussy keeps it (empty for a link),
    its address when its type is a link, its questions when its type is a questionnaire, its plan (the manifest) or the capture it is when
    it is captures (read at the deposit), and `set`, the token the files of one deposit share (empty on a line from before: it joins the
    version open, as it always did)."""

    type: str
    file: str
    questions: tuple[Question, ...] = ()
    set: str = ""
    url: str = ""
    plan: Plan | None = None
    shot: Shot | None = None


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
KEYS_MAX = 50
CONFIGS_MAX = 12
SIDES = ("before", "after")
_REF = re.compile(r"[A-Za-z0-9._/@+-]{1,100}")
_IMAGES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a")  # what an image starts with (WebP: RIFF…WEBP, below)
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


def is_image(head: bytes) -> bool:
    """Whether a file that starts with `head` (twelve bytes) is a PNG, a JPEG, a GIF or a WebP."""
    return head.startswith(_IMAGES) or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")


def manifest(text: str, files: Sequence[str]) -> Manifest:
    """The manifest of a captures deposit, checked whole (a mistake is refused with its place), against the names of the files deposited
    with it: TOML, an optional `[axes]` (an axis, a word, and its values, words), a `[[keys]]` table per key (`id`, a word; `label`;
    `expect`, one line, what the capture must show; `configs`, each a value for every axis, `axis=value,…`; without it, one config with
    no axis) and a `[[shots]]` table per capture (`file`, one of the files; `key`; `config`; `side`; `ref`). Every file is a capture."""

    def bad(where: str, why: str) -> DomainError:
        return invalid("PLAN", f"{where} : {why}" if where else why)

    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("PLAN", f"un plan de preuves est un fichier TOML : {e}") from None
    if unknown := sorted(set(data) - {"axes", "keys", "shots"}):
        raise bad("", f"clé inconnue {unknown[0]!r} (connues : axes, keys, shots)")
    raw_axes = data.get("axes", {})
    if not isinstance(raw_axes, dict):
        raise bad("axes", "une table est attendue (axe = [valeurs])")
    axes: list[tuple[str, tuple[str, ...]]] = []
    for name, values in raw_axes.items():
        ok = isinstance(values, list) and values and all(isinstance(v, str) and _WORD.fullmatch(v) for v in values)
        if not _WORD.fullmatch(name) or not ok or len(set(values)) < len(values):
            raise bad(f"axes.{name}", "un axe est un mot, ses valeurs une liste de mots, chacun une fois")
        axes.append((name, tuple(values)))
    raw = data.get("keys")
    if not isinstance(raw, list) or not raw or not all(isinstance(k, dict) for k in raw):
        raise bad("", "un plan de preuves demande au moins une clé ([[keys]])")
    if len(raw) > KEYS_MAX:
        raise bad("", f"{KEYS_MAX} clés au plus, pas {len(raw)}")
    keys = tuple(_proof(k, f"keys[{i}]", axes) for i, k in enumerate(raw))
    ids = [k.id for k in keys]
    if twice := sorted({x for x in ids if ids.count(x) > 1}):
        raise bad("keys", f"{twice[0]} est demandée deux fois")
    plan = Plan(tuple(axes), keys)
    raw_shots = data.get("shots", [])
    if not isinstance(raw_shots, list) or not all(isinstance(x, dict) for x in raw_shots):
        raise bad("shots", "une liste de tables est attendue ([[shots]])")
    shots = tuple(_shot(x, f"shots[{i}]", plan, files) for i, x in enumerate(raw_shots))
    named = [f for f, _ in shots]
    if twice := sorted({x for x in named if named.count(x) > 1}):
        raise bad("shots", f"le fichier {twice[0]} est décrit deux fois")
    if loose := [f for f in files if f not in named]:
        raise bad("shots", f"le fichier {loose[0]} n'est décrit par aucune capture : un dépôt de captures n'a que des captures et son plan")
    return Manifest(plan, shots)


def _shot(x: dict[str, Any], at: str, plan: Plan, files: Sequence[str]) -> tuple[str, Shot]:
    def bad(where: str, code: str, why: str) -> DomainError:
        return invalid(code, f"{at}.{where} : {why}")

    if unknown := sorted(set(x) - {"file", "key", "config", "side", "ref"}):
        raise bad(unknown[0], "PLAN", "clé inconnue (connues : config, file, key, ref, side)")
    got = {k: x.get(k, "") for k in ("file", "key", "config", "side", "ref")}
    if not all(isinstance(v, str) for v in got.values()):
        raise bad("file", "PLAN", "des textes sont attendus")
    if got["file"] not in files:
        raise bad("file", "SHOT", f"{got['file']!r} n'est pas un des fichiers déposés : {', '.join(files)}")
    asked = next((k for k in plan.keys if k.id == got["key"]), None)
    if asked is None:
        raise bad("key", "KEY", f"le plan ne demande pas la clé {got['key']!r} : {', '.join(k.id for k in plan.keys)}")
    try:
        cfg = config(got["config"], plan.axes)
    except DomainError as e:
        raise bad("config", e.code, e.why) from None
    if cfg not in asked.configs:
        raise bad(
            "config", "CONFIG", f"le plan ne demande pas {asked.id} en {cfg!r} : {', '.join(c or '(sans axe)' for c in asked.configs)}"
        )
    if got["side"] not in SIDES:
        raise bad("side", "SIDE", f"avant ou après, pas {got['side']!r} : {' ou '.join(SIDES)}")
    if not _REF.fullmatch(got["ref"]):
        raise bad("ref", "REF", "le commit ou la branche dont la capture est tirée, sans espace, 100 caractères au plus")
    return got["file"], Shot(got["key"], cfg, got["side"], got["ref"])


def _proof(k: dict[str, Any], at: str, axes: list[tuple[str, tuple[str, ...]]]) -> Proof:
    def bad(where: str, why: str) -> DomainError:
        return invalid("PLAN", f"{at}.{where} : {why}")

    if unknown := sorted(set(k) - {"id", "label", "expect", "configs"}):
        raise bad(unknown[0], "clé inconnue (connues : configs, expect, id, label)")
    id = k.get("id")
    if not isinstance(id, str) or not _WORD.fullmatch(id):
        raise bad("id", f"un mot est attendu (minuscules, chiffres, _ -), pas {id!r}")
    texts: dict[str, str] = {}
    for name in ("label", "expect"):
        t = k.get(name)
        if not isinstance(t, str) or not t.strip() or "\n" in t.strip() or len(t) > TEXT_MAX:
            raise bad(name, f"une ligne, {TEXT_MAX} caractères au plus")
        texts[name] = t.strip()
    raw = k.get("configs", [""] if not axes else None)
    if not isinstance(raw, list) or not raw or not all(isinstance(c, str) for c in raw) or len(raw) > CONFIGS_MAX:
        raise bad("configs", f"une liste de 1 à {CONFIGS_MAX} configs, `axe=valeur,…`")
    try:
        configs = tuple(config(c, axes) for c in raw)
    except DomainError as e:
        raise bad("configs", e.why) from None
    if len(set(configs)) < len(configs):
        raise bad("configs", "deux configs sont les mêmes")
    return Proof(id, texts["label"], texts["expect"], configs)


def config(text: str, axes: Sequence[tuple[str, Sequence[str]]]) -> str:
    """A config in its canonical form (`axis=value,…`, by axis name): one value for every axis of the plan, none other (a plan with no
    axes has the config `""`), or refused."""
    pairs = [p.strip().split("=", 1) for p in text.split(",") if p.strip()]
    given = dict(p for p in pairs if len(p) == 2)
    declared = dict(axes)
    if len(given) != len(pairs) or set(given) != set(declared):
        raise invalid("CONFIG", f"une valeur pour chaque axe ({', '.join(sorted(declared)) or 'aucun'}), `axe=valeur,…`, pas {text!r}")
    for axis, value in given.items():
        if value not in declared[axis]:
            raise invalid("CONFIG", f"l'axe {axis} n'a pas la valeur {value!r} : {', '.join(declared[axis])}")
    return ",".join(f"{a}={given[a]}" for a in sorted(given))


def key(text: str) -> int:
    """A card's id from what a caller typed (`12`). Anything else answers to no card."""
    if not text.isdigit() or text.startswith("0"):
        raise not_found("UNKNOWN", f"pas de carte {text!r} : une carte se désigne par son numéro")
    return int(text)


def issue_url(ref: str) -> str:
    """Where an issue a card was armed from is read on GitHub (`owner/name#12`: `https://github.com/owner/name/issues/12`)."""
    repository, _, number = ref.partition("#")
    return f"https://github.com/{repository}/issues/{number}" if number else ""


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


@dataclass(frozen=True)
class Turns:
    """A board's capacity held against its cards: how many may work at once (`capacity`, 0: no limit), the cards whose orchestrator
    works (`active`, a card keeps its place while it awaits the Director, until its end or its archiving) and those that need theirs
    started (`waiting`), both by card number, oldest first. A card waits its turn, in the order of their numbers: `starts` are the
    waiting ones a free place is left for, `queue` the others, whose place is their `rank`."""

    capacity: int
    active: tuple[int, ...] = ()
    waiting: tuple[int, ...] = ()

    @property
    def free(self) -> int:
        """The places left: all the waiting cards' when the board has no limit; none when it is full or over it."""
        return len(self.waiting) if not self.capacity else max(0, self.capacity - len(self.active))

    @property
    def starts(self) -> tuple[int, ...]:
        return self.waiting[: self.free]

    @property
    def queue(self) -> tuple[int, ...]:
        return self.waiting[self.free :]

    def rank(self, card: int) -> int:
        """The card's place in the queue, from 1 (the next to start); 0: not in it."""
        return self.queue.index(card) + 1 if card in self.queue else 0


@dataclass(frozen=True)
class StateLine:
    """A board's capacity for one of its states held against the cards at it: how many may be at it at once (`capacity`), those that
    have a place (`placed`) and those in line (`queue`), by card number, in the order they entered the state."""

    capacity: int
    placed: tuple[int, ...] = ()
    queue: tuple[int, ...] = ()

    def rank(self, card: int) -> int:
        """The card's place in the line, from 1 (the next to be placed); 0: not in it."""
        return self.queue.index(card) + 1 if card in self.queue else 0


def lined(capacity: int, entered: Iterable[tuple[int, str]]) -> StateLine:
    """`capacity` held against the cards at a state, each `(number, when it entered)`: the oldest entries take the places, the others
    queue, in order. Nobody is moved out: a capacity lowered under the cards that hold places leaves them there."""
    order = [n for n, _ in sorted(entered, key=lambda x: (x[1], x[0]))]
    return StateLine(capacity, tuple(order[:capacity]), tuple(order[capacity:]))


def activity(*, end: bool, awaits: bool, failed_first: bool, orchestrated: bool, orchestrator: str, active: int, turn: int = 0) -> Activity:
    """What a card is doing now, the first that holds (ADR 0023): `done` at an end state of its board; then `awaits` (a decision the
    Director alone takes, or a waiting line he may answer: ADR 0024, D13) and `failed` (its orchestrator failed or was lost), in the
    order its board says; `running` when one of its
    sessions or of their trees is in a run (`active`); `queued` when it waits its turn (`turn`, its place in the line: its board is full, or its state), or when a soft gate holds its orchestrator; `unstarted` when its type
    gives it an orchestrator it does not have; `idle` when its orchestrator rests; `manual` when its type gives it none.
    `orchestrator` is its orchestrator's status, empty when it has none."""
    if end:
        return "done"
    pair: list[tuple[Activity, bool]] = [("awaits", awaits), ("failed", orchestrator in ("failed", "lost"))]
    for word, holds in reversed(pair) if failed_first else pair:
        if holds:
            return word
    if turn:
        return "queued"
    if active:
        return "running"
    if orchestrator == "held":
        return "queued"
    if orchestrator:
        return "idle"
    return "unstarted" if orchestrated else "manual"


def awaiting_since(
    on: Iterable[Sequence[str]], deposits: Mapping[str, int], at: Mapping[int, str], default: str, lines: Iterable[int] = ()
) -> str:
    """Since when a card awaits the Director, the earliest of what it awaits (empty: nothing): for each decision, the last deposit of
    the artifacts it is taken on (`default`, the card's entry in its state, for a decision on none); for each waiting line (`lines`),
    when it was written. `deposits` and `lines` are journal places, `at` their stamps; a line `at` does not hold is left out."""
    since = [max((at[deposits[a]] for a in x), default=default) for x in on]
    return min([*since, *(at[n] for n in lines if n in at)], default="")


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
    """What a card's orchestrator is told first: what its board says (its rules' `orchestration`), then its card and how to move it."""
    n = c.id
    return "\n".join(
        [
            board,
            "",
            f"## Ta carte : {n} « {c.title} »",
            c.brief or "(pas de brief : le titre dit ce qui est demandé)",
            *_armed(c),
            "",
            "## Comment la faire avancer",
            f"- La lire, avec ses artefacts, ses décisions, où elle peut aller et ce qu'elle attend : `debussy card show --id {n}`.",
            f"- Déposer un artefact (un fichier, gardé par Debussy hors de ton dossier : `--file <chemin>` ; un lien, une PR : `--url <https://…> [--title …]`) : `debussy card artifact --id {n} --type <type>`.",
            f"- Déposer des captures (un seul dépôt : le manifeste TOML et ses images, une version) : `debussy card artifact --id {n} --type <type> --file <manifeste.toml> --file <image> …` (le manifeste décrit chaque image).",
            f"- Prendre une décision qui n'est pas réservée au Directeur : `debussy card decide --id {n} --decision <id> --option <id> [--note …]`.",
            f'- Écrire à son journal, d\'un genre que son type déclare (une phase, un blocage, une question…) : `debussy card write --id {n} --kind <genre> [--to <n>] "…"` ;'
            " un genre qui en répond un autre nomme, par `--to`, la place de la ligne à laquelle il répond (`card show` dit celles qui attendent).",
            "- Poser des questions au Directeur : déposer un artefact d'un type questionnaire ; chaque réponse t'est dite par un message.",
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
        "`debussy card state --id N --to <état>` (le board refuse ce qu'il ne permet pas) ; changer son type, tant que son état est sur le "
        "chemin du nouveau : `debussy card type --id N --to <type>` ; une carte égarée (hors du chemin de son type) est à part sur le board : "
        "replace-la ; écrire au journal d'une carte, d'un genre que son "
        'type déclare : `debussy card write --id N --kind <genre> [--to <n>] "…"` ; lire les issues d\'un groupe du board : '
        f"`debussy card issues --board {board} --group <groupe>`, et armer une carte d'une issue : "
        f"`debussy card arm --board {board} --group <groupe> --issue N`."
    )


def _armed(c: CardEntry) -> list[str]:
    """The issue a card was armed from, for its orchestrator: where it is, how to read it."""
    if not c.issue:
        return []
    repository, _, number = c.issue.partition("#")
    return ["", f"Elle est armée depuis l'issue {c.issue} ({issue_url(c.issue)}) : `gh issue view {number} --repo {repository}`."]

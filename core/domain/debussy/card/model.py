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
from (`owner/name#12`), fixed. An **intervention** of the Director is a line of its journal he wrote on its work (`interventions`):
what the agents of its orchestrator's post are compared on, with its outcome (ADR 0042, D9).

The core gives a state no meaning: which states exist, which one comes first and what it takes to enter one are the board's, declared
by the instance (the Board brick, which the service asks). On no board, any word is a state. The form of a state and of a board's
id are the Board brick's words, a title's is the kernel's (`kernel.text`): the service applies them, the card copies none."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, get_args

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import shifted
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.text import TITLE_MAX, checked_title

# what the core writes, by its verbs
type EntryKind = Literal[
    "created",
    "type",
    "renamed",
    "state",
    "archived",
    "unarchived",
    "paused",
    "resumed",
    "recap",
    "pruned",
    "artifact",
    "decision",
    "demand",
    "reply",
    "closing",
    "comment",
    "progress",
]

ENTRY_KINDS: tuple[EntryKind, ...] = get_args(EntryKind.__value__)  # the others are the kinds a card type declares (ADR 0022)
LIFE: tuple[EntryKind, ...] = (
    "created",
    "renamed",
    "archived",
    "unarchived",
    "paused",
    "resumed",
    "recap",
    "pruned",
)  # lines of its life, not of its work: no intervention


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
    routine: str = ""  # the routine of its board it was opened by (ADR 0041), fixed at creation; empty: none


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
    option the orchestrator recommends and why, and the option of an earlier question it follows (`after`: (question, option); it is
    asked only when that option was chosen)."""

    id: str
    text: str
    options: tuple[tuple[str, str], ...]
    context: str = ""
    recommend: str = ""
    why: str = ""
    after: tuple[str, str] | None = None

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
    """What makes a file a capture: the key it proves, its one-line description, its side (one of SIDES), and, optionally, its config
    (`axis=value,…`), what to expect of it, and the label of what it was taken from (`ref`: a branch, a commit; the commit of its
    version is `Deposit.commit`, read by the brick)."""

    key: str
    description: str
    side: str
    config: str = ""
    expect: str = ""
    ref: str = ""


@dataclass(frozen=True)
class Deposit:
    """What an artifact's line holds: its type (one its board declares), the name of its file where Debussy keeps it (empty for a link),
    its address when its type is a link, its questions when its type is a questionnaire, the capture it is when it is captures (read at
    the deposit; `plan`: the manifest's plan, on the lines from before), the `commit` the capture is tied to and its date `commit_at`
    (empty on a line from before), `set`, the token the files of one deposit share (empty on a line from before: it joins the
    version open, as it always did), and whether it is interactive: it suspends the verdict until it is answered (card 20)."""

    type: str
    file: str
    questions: tuple[Question, ...] = ()
    set: str = ""
    url: str = ""
    plan: Plan | None = None
    shot: Shot | None = None
    interactive: bool = False
    commit: str = ""
    commit_at: str = ""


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
SIDES = ("before", "after")
_REF = re.compile(r"[A-Za-z0-9._/@+-]{1,100}")
_IMAGES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a")  # what an image starts with (WebP: RIFF…WEBP, below)
TEXT_MAX = 300
REVIEW_MAX = 100  # comments of one review
_WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")


def questionnaire(text: str) -> tuple[Question, ...]:
    """The questions of a questionnaire's file, checked whole (a mistake is refused with its place): TOML, a `[[questions]]` table per
    question, each with `id` (a word), `text` (one line), `options` (two at least, `{ id, label }`), and, optionally, `context`,
    `recommend` (one of its options), `why`, and `after = { question, option }` (an option of an earlier question: it is asked only
    when that one was chosen)."""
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
    for i, q in enumerate(found):
        if q.after:
            _checked_after(q, found, i)
    return found


def _checked_after(q: Question, found: tuple[Question, ...], i: int) -> None:
    """A condition names an earlier question and one of its options: a question after itself or a later one is refused, so no cycle."""
    at = f"questions[{i}].after"
    parent, option = q.after or ("", "")
    names = [x.id for x in found]
    if parent not in names:
        raise invalid("QUESTIONNAIRE", f"{at}.question : {parent} n'existe pas ({', '.join(names)})")
    if parent == q.id:
        raise invalid("QUESTIONNAIRE", f"{at}.question : {parent} ne peut pas dépendre d'elle-même")
    if names.index(parent) > i:
        raise invalid("QUESTIONNAIRE", f"{at}.question : {parent} vient après, une condition porte sur une question d'avant")
    if found[names.index(parent)].option(option) is None:
        raise invalid("QUESTIONNAIRE", f"{at}.option : {option} n'est pas une option de {parent}")


def applicable(questions: Sequence[Question], chosen: Mapping[str, str]) -> list[Question]:
    """The questions that are asked, in order, given the option chosen for each question (`chosen`: question id → option id; a question
    with no entry or a free answer has none): one that follows an option is asked only when that question is asked and chose it."""
    asked: list[Question] = []
    for q in questions:
        if q.after is None or (any(a.id == q.after[0] for a in asked) and chosen.get(q.after[0]) == q.after[1]):
            asked.append(q)
    return asked


def _question(q: dict[str, Any], at: str) -> Question:
    def bad(where: str, why: str) -> DomainError:
        return invalid("QUESTIONNAIRE", f"{at}.{where} : {why}")

    if unknown := sorted(set(q) - {"id", "text", "options", "context", "recommend", "why", "after"}):
        raise bad(unknown[0], "clé inconnue (connues : after, context, id, options, recommend, text, why)")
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
    after = q.get("after")
    cond: tuple[str, str] | None = None
    if after is not None:
        if not isinstance(after, dict) or set(after) != {"question", "option"} or not all(isinstance(v, str) and v for v in after.values()):
            raise bad("after", '{ question = "<id>", option = "<id>" }')
        cond = (after["question"], after["option"])
    return Question(id, text.strip(), tuple(pairs), extra["context"].strip(), extra["recommend"], extra["why"].strip(), cond)


PROTOTYPE_MAX = 200_000  # bytes: a page with everything inline, no library


def prototype(name: str, data: bytes) -> None:
    """A prototype's file is checked: an HTML page (`.html`), UTF-8, `PROTOTYPE_MAX` bytes at most. Refused with its place otherwise."""
    if not name.lower().endswith(".html"):
        raise invalid("PROTOTYPE", f"{name} : un prototype est un fichier .html")
    if len(data) > PROTOTYPE_MAX:
        raise invalid(
            "PROTOTYPE", f"{name} : un prototype fait {PROTOTYPE_MAX // 1000} Ko au plus (tout est dedans : script, style, images)"
        )
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise invalid("PROTOTYPE", f"{name} : un prototype est en UTF-8") from None


def is_image(head: bytes) -> bool:
    """Whether a file that starts with `head` (twelve bytes) is a PNG, a JPEG, a GIF or a WebP."""
    return head.startswith(_IMAGES) or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")


def manifest(text: str, files: Sequence[str]) -> tuple[tuple[str, Shot], ...]:
    """The captures a manifest describes, by the name of their file, checked whole (a mistake is refused with its place) against the
    names of the files deposited with it: TOML with a `[[shots]]` table per image (`file`, one of the files; `key`, a word;
    `description`, one line; `side`, before or after; optionally `config`, `expect`, `ref`). Every file is a capture; the keys are born
    of the captures, the axes are the board's."""

    def bad(where: str, why: str) -> DomainError:
        return invalid("PLAN", f"{where} : {why}" if where else why)

    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("PLAN", f"un manifeste de captures est un fichier TOML : {e}") from None
    if old := sorted(set(data) & {"axes", "keys"}):
        raise bad(old[0], "plus déclaré ici : les clés naissent des captures, les axes sont ceux du board (sa déclaration)")
    if unknown := sorted(set(data) - {"shots"}):
        raise bad("", f"clé inconnue {unknown[0]!r} (connue : shots)")
    raw = data.get("shots", [])
    if not isinstance(raw, list) or not all(isinstance(x, dict) for x in raw):
        raise bad("shots", "une liste de tables est attendue ([[shots]])")
    if not raw:
        raise invalid("SHOT", "un manifeste sans capture ne dit rien : un [[shots]] par image")
    shots = tuple(_shot(x, f"shots[{i}]", files) for i, x in enumerate(raw))
    named = [f for f, _ in shots]
    if twice := sorted({x for x in named if named.count(x) > 1}):
        raise bad("shots", f"le fichier {twice[0]} est décrit deux fois")
    if loose := [f for f in files if f not in named]:
        raise bad(
            "shots", f"le fichier {loose[0]} n'est décrit par aucune capture : un dépôt de captures n'a que des captures et son manifeste"
        )
    return shots


def _shot(x: dict[str, Any], at: str, files: Sequence[str]) -> tuple[str, Shot]:
    def bad(where: str, code: str, why: str) -> DomainError:
        return invalid(code, f"{at}.{where} : {why}")

    if unknown := sorted(set(x) - {"file", "key", "description", "side", "config", "expect", "ref"}):
        raise bad(unknown[0], "PLAN", "clé inconnue (connues : config, description, expect, file, key, ref, side)")
    got = {k: x.get(k, "") for k in ("file", "key", "description", "side", "config", "expect", "ref")}
    if not all(isinstance(v, str) for v in got.values()):
        raise bad("file", "PLAN", "des textes sont attendus")
    if got["file"] not in files:
        raise bad("file", "SHOT", f"{got['file']!r} n'est pas un des fichiers déposés : {', '.join(files)}")
    if not _WORD.fullmatch(got["key"]):
        raise bad("key", "KEY", f"un mot est attendu (minuscules, chiffres, _ -), pas {got['key']!r}")
    try:
        description = checked_title(got["description"], required=True)
    except DomainError:
        raise bad("description", "DESCRIPTION", f"une ligne, {TITLE_MAX} caractères au plus, ce que la capture montre") from None
    if got["side"] not in SIDES:
        raise bad("side", "SIDE", f"avant ou après, pas {got['side']!r} : {' ou '.join(SIDES)}")
    expect = got["expect"].strip()
    if "\n" in expect or len(expect) > TEXT_MAX:
        raise bad("expect", "EXPECT", f"une ligne, {TEXT_MAX} caractères au plus")
    try:
        cfg = config(got["config"])
    except DomainError as e:
        raise bad("config", e.code, e.why) from None
    if got["ref"] and not _REF.fullmatch(got["ref"]):
        raise bad("ref", "REF", "le commit ou la branche dont la capture est tirée, sans espace, 100 caractères au plus")
    return got["file"], Shot(got["key"], description, got["side"], cfg, expect, got["ref"])


def configured(shots: Sequence[tuple[str, Shot]], axes: Mapping[str, Sequence[str]]) -> None:
    """Every capture's config checked against the axes its board declares, or refused (`CONFIG`) with what is allowed: a capture
    may carry none; one that does gives a value for each axis, none for an axis or a value undeclared (no axis declared, no config)."""
    for file, s in shots:
        if not s.config:
            continue
        given = dict(p.split("=", 1) for p in s.config.split(","))
        if not axes:
            raise invalid("CONFIG", f"{file} : le board ne déclare aucun axe pour cet artefact, une capture n'y a pas de config")
        allowed = "; ".join(f"{a} ({', '.join(v)})" for a, v in axes.items())
        if bad := [f"{a}={v}" for a, v in given.items() if v not in axes.get(a, ())]:
            raise invalid("CONFIG", f"{file} : {bad[0]} n'est pas permis ; permis : {allowed}")
        if missing := [a for a in axes if a not in given]:
            raise invalid(
                "CONFIG", f"{file} : la config donne une valeur pour chaque axe, il manque {', '.join(missing)} ; permis : {allowed}"
            )


def config(text: str) -> str:
    """A config in its canonical form (`axis=value,…`, by axis name, each a word), or refused; empty: a capture with no axis."""
    pairs = [p.strip().split("=", 1) for p in text.split(",") if p.strip()]
    given = {a.strip(): v.strip() for a, v in (p for p in pairs if len(p) == 2)}
    if len(given) != len(pairs) or not all(_WORD.fullmatch(x) for x in (*given, *given.values())):
        raise invalid("CONFIG", f"une config est `axe=valeur,…`, des mots (minuscules, chiffres, _ -), pas {text!r}")
    return ",".join(f"{a}={given[a]}" for a in sorted(given))


def key(text: str) -> int:
    """A card's id from what a caller typed (`12`). Anything else answers to no card."""
    if not text.isdigit() or text.startswith("0"):
        raise not_found("UNKNOWN", f"pas de carte {text!r} : une carte se désigne par son numéro")
    return int(text)


def own_card(home: int, card: int) -> None:
    """A session whose home is the card `home` writes on that card alone (`home` 0: it belongs to no card, so nothing holds it); any other
    is refused. Declared, never proven (ADR 0018): it guards against a mistake, not against a session that means to leave its card."""
    if home and home != card:
        raise refused(
            "NOT_YOURS",
            f"cette session est celle de la carte {home} : elle n'écrit que sur sa carte, pas sur la carte {card} "
            "(le Directeur, ou le master du board, peut le faire)",
        )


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


def resumed(c: CardEntry, held: Sequence[str]) -> str:
    """What a card's orchestrator is told when the card resumes: the messages that came while it was put aside (ADR 0059), in the order
    they came, in one message. Empty when none came."""
    if not held:
        return ""
    return f"Ta carte {c.id} « {c.title} » reprend après une pause. Ce qui t'a été dit pendant ce temps :\n" + "\n---\n".join(held)


def due_at(last: str, every: int) -> str:
    """When a routine that last opened a card at `last` (one of the ledger's stamps) is due again, `every` minutes later."""
    return shifted(last, every * 60)


@dataclass(frozen=True)
class Turns:
    """A board's capacity held against its cards: how many may work at once (`capacity`, 0: no limit), the cards whose orchestrator
    works (`active`: a run, a gate, a sub-session or a message to read; a card whose orchestrator rests holds no place, even awaiting the Director) and those that need theirs
    started (`waiting`), both by card number, oldest first. A card waits its turn, in the order of their numbers: `starts` are the
    waiting ones a free place is left for, `queue` the others, whose place is their `rank`. A board `paused` (ADR 0048) leaves no
    place: the cards at work finish, those that wait queue, and its capacity, whatever it is, is untouched."""

    capacity: int
    active: tuple[int, ...] = ()
    waiting: tuple[int, ...] = ()
    paused: bool = False

    @property
    def free(self) -> int:
        """The places left: all the waiting cards' when the board has no limit; none when it is full, over it or paused."""
        if self.paused:
            return 0
        return len(self.waiting) if not self.capacity else max(0, self.capacity - len(self.active))

    @property
    def starts(self) -> tuple[int, ...]:
        return self.waiting[: self.free]

    @property
    def queue(self) -> tuple[int, ...]:
        return self.waiting[self.free :]

    @property
    def spare(self) -> int | None:
        """The places left once the cards that wait have theirs, what a routine asks (`when.places`); None: the board has no limit.
        A paused board has none."""
        if self.paused:
            return 0
        return max(0, self.capacity - len(self.active) - len(self.waiting)) if self.capacity else None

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
    paused: bool = False

    def rank(self, card: int) -> int:
        """The card's place in the line, from 1 (the next to be placed); 0: not in it."""
        return self.queue.index(card) + 1 if card in self.queue else 0


def lined(capacity: int, entered: Iterable[tuple[int, str]], paused_since: str = "") -> StateLine:
    """`capacity` (0: no limit) held against the cards at a state, each `(number, when it entered)`: the oldest entries take the places,
    the others queue, in order. Nobody is moved out: a capacity lowered under the cards that hold places leaves them there. A state
    paused since `paused_since` (ADR 0037) places no card that entered after: those that were there keep their places, and the
    others queue behind, in order, until the pause is lifted."""
    order = sorted(entered, key=lambda x: (x[1], x[0]))
    before = [n for n, at in order if not paused_since or at < paused_since]
    held = [n for n, at in order if paused_since and at >= paused_since]
    room = capacity or len(before)
    return StateLine(capacity, tuple(before[:room]), tuple(before[room:] + held), bool(paused_since))


def relaunched(c: CardEntry) -> str:
    """What a card's orchestrator is told when the card is relaunched: say where it is, then go on."""
    n = c.id
    return (
        f"Où en est ta carte {n} « {c.title} » ? Relis-la (`debussy card show --id {n}`), dis où elle en est en une ligne "
        f'(`debussy card progress --id {n} "…"`), puis reprends où tu en étais.'
    )


class Cloned(Protocol):
    """A repository of the card's board with its clone, as the Board brick says it (`Boards.repositories`)."""

    id: str
    repository: str
    role: str
    default: bool
    path: str
    present: bool


def repositories_brief(c: CardEntry, repositories: Sequence[Cloned]) -> str:
    """What an orchestrator is told of the repositories of its card's board, when it has several (ADR 0056): where each one's clone is,
    and that its branch and worktree are made in the clone concerned. Empty for one repository: its brief is what it always was."""
    if len(repositories) < 2:
        return ""
    n = c.id
    lines = [
        "## Les dépôts du board",
        f"Une carte touche les dépôts où sa branche `card-{n}` existe : fais ta branche `card-{n}` et ton worktree dans le clone du dépôt "
        f"concerné (`git -C <clone> worktree add …`) ; une carte qui touche deux dépôts a une branche `card-{n}` dans chacun. "
        "L'ordre de fusion des PR est à toi : dis-le au journal.",
    ]
    for r in repositories:
        where = (
            f"{r.path} (présent)"
            if r.present
            else f"{r.path or 'nulle part'} (absent : `debussy board clone --id {c.board} --repository {r.id}`)"
        )
        lines.append(
            f"- `{r.id}`{' (par défaut)' if r.default else ''} : {r.repository}{', ' + r.role if r.role else ''} ; clone : {where}"
        )
    return "\n".join(lines)


def briefed(c: CardEntry, board: str, repositories: str = "") -> str:
    """What a card's orchestrator is told first: what its board says (its rules' `orchestration`), the repositories it works in when it
    has several (`repositories_brief`), then its card and how to move it."""
    n = c.id
    return "\n".join(
        [
            board,
            *(["", repositories] if repositories else []),
            "",
            f"## Ta carte : {n} « {c.title} »",
            c.brief or "(pas de brief : le titre dit ce qui est demandé)",
            *_armed(c),
            "",
            "## Comment la faire avancer",
            f"- La lire, avec ses artefacts, ses décisions, où elle peut aller et ce qu'elle attend : `debussy card show --id {n}`.",
            f"- Déposer un artefact (un fichier, gardé par Debussy hors de ton dossier : `--file <chemin>` ; un lien, une PR : `--url <https://…> [--title …]`) : `debussy card artifact --id {n} --type <type>`.",
            f"- Déposer des captures (le manifeste TOML, un `[[shots]]` par image, et les images ; la version est le commit de la branche de la carte, à commiter avant) : `debussy card artifact --id {n} --type <type> --file <manifeste.toml> --file <image> …` (le manifeste décrit chaque image : `key`, `description`, `side`).",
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


def interventions(journal: Sequence[Entry]) -> int:
    """How many times the Director stepped in on a card's work: the lines of its journal he wrote (a move, a decision, an answer, a
    comment, a deposit, a line of its type), but those of its life (its creation and the state it is born at, its archiving)."""
    birth = next((e.id for e in journal if e.kind == "state"), None)
    return sum(1 for e in journal if e.actor == DIRECTOR and e.kind not in LIFE and e.id != birth)


type Part = Literal["orchestrator", "delegation", "direct"]
PARTS: tuple[Part, ...] = get_args(Part.__value__)


@dataclass(frozen=True)
class Spend:
    """What one assignment working for a card cost, its sessions and their sub-sessions together. `depth`: 0 for an assignment the card
    owns, 1 for one its orchestrator delegated to, 2 for one that one delegated to…; None for a session given to the card by hand
    (outside an agent), which has no agent."""

    depth: int | None
    agent: str
    cost: float


@dataclass(frozen=True)
class Intervener:
    """What an agent, in one part, cost a card: how many assignments of it, and their cost together."""

    part: Part
    agent: str
    count: int
    cost: float


def part_of(depth: int | None) -> Part:
    """The part a spend plays on a card: its orchestrator (the assignments it owns), a delegation (those below them, at any depth: the
    masters of its board and its states are no part of it, they belong to the board), or a session given to it by hand."""
    return "direct" if depth is None else "orchestrator" if depth == 0 else "delegation"


def interveners(spends: Iterable[Spend]) -> list[Intervener]:
    """The spends by part then by agent (a delegation to each agent delegated to has a line of its own), the orchestrator's first, then
    the delegations', then the hand's; the dearest first within a part. Their costs add up to the spends'."""
    by: dict[tuple[Part, str], list[float]] = {}
    for s in spends:
        by.setdefault((part_of(s.depth), s.agent), []).append(s.cost)
    rows = [Intervener(part, agent, len(c), round(sum(c), 6)) for (part, agent), c in by.items()]
    return sorted(rows, key=lambda i: (PARTS.index(i.part), -i.cost, i.agent))

"""model: the words and the pure rules of the Card brick. Nothing here touches a file, a process or the ledger.

A **card** carries a piece of work that will be delivered: what is asked (`title`, `brief`), the **board** it sits on (a name, fixed
at creation), its current **state** (one word the core keeps without understanding it), and its **journal** (the ordered, append-only
list of what happened to it, the only truth, kept by the module Journal for its owner `card:<id>`: Card writes its lines, of its
kinds, and reads them back, ADR 0062). The sessions that work on it are those whose owner it is (`card:<id>`); nothing about
them is stored on the card; its board may give it one, its **handler** (`card-<id>`), started with it, which makes it move
forward. Its **artifacts** (files deposited on it) and the **decisions** taken on it are lines of its journal, with their data; the
board says which types and which decisions exist, and what they open. A card is never destroyed: **archiving** takes it out of the
default lists and off its board, keeps it and its journal (whose line says who archived it and why), and freezes its state;
**unarchiving** brings it back, at its state, and its journal says who and why. Its **progress** is a line of its journal in which who
works on it says where it is. Its **activity** is what it is doing now, one word computed and never kept (ADR 0023). A card may be
**armed** from an issue of one of its board's issue groups: the issue's title and text become its own, and it keeps the issue it comes
from (`owner/name#12`), fixed. An **intervention** of the Director is a line of its journal he wrote on its work (`interventions`):
what the agents of its handler's post are compared on, with its outcome (ADR 0042, D9).

The core gives a state no meaning: which states exist, which one comes first and what it takes to enter one are the board's, declared
by the instance (the Board brick, which the service asks). On no board, any word is a state. The form of a state and of a board's
id are the Board brick's words, a title's is the kernel's (`kernel.text`): the service applies them, the card copies none."""

from __future__ import annotations

import mimetypes
import re
import shlex
import unicodedata
from collections import Counter
from collections.abc import Callable, Collection, Container, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, NamedTuple, Protocol, get_args

from debussy.card.board import Posting, post_of, steward_name
from debussy.cycle import Gap, PostView
from debussy.git import Issue
from debussy.journal import Entry, FileRef
from debussy.kernel.caller import DIRECTOR, Caller, is_director
from debussy.kernel.clock import seconds, shifted
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.text import TITLE_MAX
from debussy.session import with_files

PROVISIONAL_MAX = 60  # a title derived from the brief is cut here, not at `TITLE_MAX`

# what the core writes, by its verbs
type EntryKind = Literal[
    "created",
    "type",
    "renamed",
    "theme",
    "split",
    "state",
    "archived",
    "unarchived",
    "paused",
    "resumed",
    "relieved",
    "recap",
    "pruned",
    "artifact",
    "decision",
    "demand",
    "reply",
    "closing",
    "comment",
    "progress",
    "measured",
    "watch",
    "staged",
    "branch",
]

ENTRY_KINDS: tuple[EntryKind, ...] = get_args(EntryKind.__value__)  # the others are the kinds a card type declares (ADR 0022)
LIFE: tuple[EntryKind, ...] = (
    "created",
    "renamed",
    "theme",
    "archived",
    "unarchived",
    "paused",
    "resumed",
    "recap",
    "pruned",
)  # lines of its life, not of its work: no intervention


class Known(NamedTuple):
    """What the ledger holds of a card, for a brick below that names no Card (`Cards.known`): no journal, no activity."""

    title: str
    board: str
    state: str
    aside: bool  # the Director put it aside (ADR 0059)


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
    parent: int = 0  # the card whose split it was born of (ADR 0069), fixed at birth; 0: none
    brief_files: str = ""  # the names its media keeps the files of its brief under, one per line (ADR 0080), fixed at birth
    learns: str = ""  # the agent it makes learn (ADR 0042, D8), the id, fixed at birth; empty: none
    asked_from: str = (
        ""  # where a request for an evolution was asked from (ADR 0101), a key (`asked_from_key`), fixed at birth; empty: none
    )
    director: str = ""  # the login of the Director of the card (ADR 0102), fixed at birth; empty: a shared card
    theme: str = ""  # the subject of the product it moved forward (ADR 0111), one short line; empty: none
    tuning: str = ""  # what it asked of its handler's agent at its creation (ADR 0115), the JSON of the values chosen alone, fixed at birth; empty: none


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

TEXT_MAX = 300  # a comment's text
LINE_MAX = 4000  # a line written to a journal, or the reason one keeps: a few paragraphs at most
ANCHOR_MAX = 2000  # the text of the line a comment is made on, kept to find it again
DENIED = ("Bash(debussy card decide *)",)  # what no agent ever runs (ADR 0065, D6): a decision is the Director's, an agent asks for it.
# A permission handed to Claude Code at an assignment's birth, never a word to the agent: the whole verb, its options in any order.
REVIEW_MAX = 100  # comments of one review
MAX_SUB_CARDS = 20  # a card is cut into 2 to this many sub-cards, one level (ADR 0069, amended 2026-11-23)
COMMENT_MAX = 100  # comments of one batch of feedback on artifacts


def fold(text: str) -> str:
    """A text as a search reads it: accents removed, case ignored (`Évolution` is `evolution`, `ß` is `ss`)."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def key(text: str) -> int:
    """A card's id from what a caller typed (`12`). Anything else answers to no card."""
    if not text.isdigit() or text.startswith("0"):
        raise not_found("UNKNOWN", f"pas de carte {text!r} : une carte se désigne par son numéro")
    return int(text)


def director_only(caller: Caller, act: str) -> None:
    """An act that is the Director's: a session is refused, its own card's included. Declared, never proven (ADR 0018): it guards
    against a mistake."""
    if not is_director(caller):
        raise refused("DIRECTOR_ONLY", f"{act} : le Directeur seul le décide")


ORIGINS = ("board", "agent", "card")  # the places a request is asked from, besides the instance itself (ADR 0101)
_ORIGIN = re.compile(r"(?P<kind>board|agent|card):(?P<ref>[^\s:]{1,64})")


def asked_from(text: str) -> tuple[str, str]:
    """Where a request is asked from, as a caller typed it, read into its kind and its reference: `instance` (no reference), `board:<id>`,
    `agent:<id>`, `card:<n>` (a number of 18 digits at most, which a ledger's integer holds); INVALID (ORIGIN) for any other form. Its form only: that the place exists is for the brick that
    knows it (ADR 0101)."""
    if text == "instance":
        return "instance", ""
    found = _ORIGIN.fullmatch(text)
    if found is None or (
        found["kind"] == "card" and (not found["ref"].isdigit() or found["ref"].startswith("0") or len(found["ref"]) > 18)
    ):
        raise invalid("ORIGIN", f"origine invalide {text!r} : `board:<id>`, `agent:<id>`, `card:<n>` ou `instance`")
    return found["kind"], found["ref"]


def born_director(caller: Caller, home: str, mother: str | None, routine: str = "") -> str:
    """The Director a new card is born with (ADR 0102): its mother's, whoever asks (`mother` None: it has none); else the login of a named
    Director who creates it; a card of a routine (`routine`) is born shared, whoever runs it; else, for a session, the Director of its card (`home`, empty when it belongs to none); any other caller
    (the anonymous Director, the engine, a routine) leaves it shared, empty."""
    if mother is not None:
        return mother
    if routine:
        return ""
    if caller.kind == "session":
        return home
    return caller.ref if is_director(caller) else ""


def counts_for(director: str, caller: Caller) -> bool:
    """Whether a card of this Director counts for the caller: always, but for a named Director, for whom only his own and the shared
    ones do. The anonymous Director, a session and the engine see every card."""
    return not (is_director(caller) and caller.ref) or director in (caller.ref, "")


def own_card(home: int, card: int, kin: tuple[int, int] | None = None) -> None:
    """A session whose home is the card `home` writes on that card alone (`home` 0: it belongs to no card, so nothing holds it); any other
    is refused. A message alone (`kin` given: the parent cards of `home` and of `card`, 0 for none) also passes between a parent card and
    its sub-cards, either way, never between sisters: those go through their parent card (ADR 0109). Declared, never proven (ADR 0018):
    it guards against a mistake, not against a session that means to leave its card."""
    if not home or home == card:
        return
    if kin is not None:
        mine, theirs = kin
        if theirs == home or mine == card:
            return
        if mine and mine == theirs:
            raise refused(
                "NOT_YOURS",
                f"cette session est celle de la carte {home} : elle n'écrit pas à la carte {card}, sa sœur ; "
                f"son message passe par la carte mère {mine}",
            )
    raise refused(
        "NOT_YOURS",
        f"cette session est celle de la carte {home} : elle n'écrit que sur sa carte, pas sur la carte {card} "
        "(le Directeur, ou le steward du board, peut le faire)",
    )


def issue_ref(repository: str, number: int) -> str:
    """An issue's reference, what a card armed from it keeps: `owner/name#12`."""
    return f"{repository}#{number}"


def statuses(issues: Iterable[Issue]) -> list[str]:
    """The statuses the issues have on their projects, each once, in the order they are met: what the arming dialog may filter on."""
    return list(dict.fromkeys(p.status for i in issues for p in i.projects if p.status))


def issue_url(ref: str) -> str:
    """Where an issue a card was armed from is read on GitHub (`owner/name#12`: `https://github.com/owner/name/issues/12`)."""
    repository, _, number = ref.partition("#")
    return f"https://github.com/{repository}/issues/{number}" if number else ""


def owner(card: int) -> str:
    """The owner a card is to what it holds below it (its journal, its artifacts, its assignments, its sessions): `card:<n>`."""
    return f"card:{card}"


def number(e: Entry) -> int:
    """The card whose journal holds the line `e` (its owner, `card:<n>`)."""
    return int(e.owner.removeprefix("card:"))


def branch(card: int) -> str:
    """The name a card's branch takes in each repository it touches, `card-<n>` (or `card-<n>-…`): its diff is read on it."""
    return f"card-{card}"


def handler(card: int) -> str:
    """The name of a card's handler."""
    return f"card-{card}"


REF_MAX = 200  # a branch name a card declares


def checked_ref(name: str) -> str:
    """A branch name a card declares, trimmed, or refused: one line, no space or control character, no `..`, no leading `-`, no trailing
    `/`, `REF_MAX` characters at most. It is only ever compared with the clone's list of refs, never given to git."""
    name = name.strip()
    if (
        not name
        or len(name) > REF_MAX
        or name.startswith("-")
        or name.endswith("/")
        or ".." in name
        or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in name)
    ):
        raise invalid(
            "BRANCH",
            f"nom de branche invalide : {name[:40]!r} (une ligne, sans espace, ni `..`, ni `-` en tête, {REF_MAX} caractères au plus)",
        )
    return name


def checked_progress(text: str) -> str:
    """A card's progress, trimmed, or refused: a few words on one line, `TITLE_MAX` characters at most (a title's rules)."""
    text = text.strip()
    if not text:
        raise invalid("PROGRESS", "avancement vide : dites en quelques mots où en est la carte")
    if len(text) > TITLE_MAX or "\n" in text or "\r" in text:
        raise invalid("PROGRESS", f"avancement invalide : une ligne, {TITLE_MAX} caractères au plus")
    return text


def resumed(c: CardEntry, held: Sequence[str]) -> str:
    """What a card's handler is told when the card resumes: the messages that came while it was put aside (ADR 0059), in the order
    they came, in one message. Empty when none came."""
    if not held:
        return ""
    return f"Ta carte {c.id} « {c.title} » reprend après une pause. Ce qui t'a été dit pendant ce temps :\n" + "\n---\n".join(held)


def recipe_out(template: Sequence[str], command: str) -> str | None:
    """The value of `{out}` in the `command` a job ran, when that command is the recipe's `template` (its words, `{out}` in some of
    them) with one non-empty value in place of every `{out}`: the same number of words, each equal to the recipe's or reproducing it
    around `{out}`. None otherwise (ADR 0099)."""
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    if len(words) != len(template):
        return None
    found: set[str] = set()
    for t, w in zip(template, words, strict=True):
        if "{out}" not in t:
            if t != w:
                return None
            continue
        head, _, tail = t.partition("{out}")
        if "{out}" in tail:
            return None
        if not (w.startswith(head) and w.endswith(tail) and len(w) > len(head) + len(tail)):
            return None
        found.add(w[len(head) : len(w) - len(tail)])
    return found.pop() if len(found) == 1 else None


@dataclass(frozen=True)
class Job:
    """A live job of the queue, as Card is handed it (`build.py`: Card names no Queue): `owner`, the bare id of the session that asked
    for it; `requested` and `started`, its two stamps (`started` is empty while it waits its place, `place`, 1 the next to start). It
    carries data alone: whether it runs and since when are the brick's to say (`running`, `job_since`). Card attaches it to the card
    its session belongs to."""

    id: int
    owner: str
    command: str
    requested: str
    started: str = ""
    place: int = 0
    ended: str = ""  # a job that ended (the history port gives them): when, how in one word (`queue.model.ending`), its return code
    ending: str = ""
    code: int | None = None
    detached: bool = False  # asked with `--detach`: it blocks no session
    cwd: str = ""  # the folder it ran in


def running(job: Job) -> bool:
    """Whether a job runs: it has started and not ended."""
    return bool(job.started) and not job.ended


def job_since(job: Job) -> str:
    """Since when a job is where it is: when it started if it runs, else when it was asked."""
    return job.started if running(job) else job.requested


JOB_WORDS = 60  # a job's command, cut here


def clipped(command: str) -> str:
    return command if len(command) <= JOB_WORDS else command[: JOB_WORDS - 1] + "…"


def in_order(jobs: Iterable[Job]) -> list[Job]:
    """A card's live jobs as it says them: those that run first, the oldest asked first, then those in line, by place."""
    live = list(jobs)
    return sorted((j for j in live if running(j)), key=lambda j: (j.requested, j.id)) + sorted(
        (j for j in live if not running(j)), key=lambda j: (j.place, j.id)
    )


@dataclass(frozen=True)
class Turns:
    """A board's capacity held against its cards: how many may work at once (`capacity`, 0: no limit), the cards whose handler
    works (`active`: a run, a barrier, a sub-session or a message to read; a card whose handler rests holds no place, even awaiting the Director) and those that need theirs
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


def relieving(c: CardEntry) -> str:
    """What a card's new handler is told first when the Director relieves the former one: whose place it takes (data, no order),
    then what a relaunched handler is told."""
    return f"Tu prends la relève du handler précédent de la carte {c.id}. {relaunched(c)}"


def relaunched(c: CardEntry) -> str:
    """What a card's handler is told when the card is relaunched: say where it is, then go on."""
    n = c.id
    return (
        f"Où en est ta carte {n} « {c.title} » ? Relis-la (`debussy card show --id {n}`), dis où elle en est en une ligne "
        f'(`debussy card progress --id {n} "…"`), puis reprends où tu en étais.'
    )


class Played(Protocol):
    """A session as `steward_status` reads it."""

    @property
    def status(self) -> str: ...

    @property
    def tree_active(self) -> int: ...


class Seat(Protocol):
    """An assignment of a steward (`Assignments.owned`), as `steward_status` and `at_work` read it."""

    @property
    def role(self) -> str: ...

    @property
    def current(self) -> Played | None: ...


class Declared(Protocol):
    """A steward a board declares, read without drawing (`Posts.stewards`), as Card reads it: Board's own type is not exported."""

    @property
    def state(self) -> str: ...
    @property
    def post(self) -> PostView: ...
    @property
    def brief(self) -> str: ...
    @property
    def after(self) -> int: ...
    @property
    def archiving(self) -> bool: ...
    @property
    def stalled(self) -> int: ...
    @property
    def pool(self) -> int: ...
    @property
    def tries(self) -> int: ...


def stop_told(key: tuple[str, ...] | None, since: str) -> bool:
    """Whether the stop that began at `since` was told to a task steward: the key of what the card was last told (`card_told`, `watch`)
    ends with this stop's stamp (a try's key is its state, its count, then the stamp)."""
    return key is not None and key[-1:] == (since,)


def _working(a: Seat) -> bool:
    """Whether an assignment is at work: its current session is held, starting or running, or has a tree at work."""
    return bool(a.current and (a.current.status in ("held", "starting", "running") or a.current.tree_active))


def at_work(seats: Sequence[Seat]) -> list[str]:
    """The agents (by id, once each, in the order of `seats`) with an assignment at work, by the rule `steward_status` calls `running`."""
    return list(dict.fromkeys(a.role for a in seats if _working(a)))


HANDLED = 20  # how many cards a steward's list of those it handled keeps


def task_outcome(said: str, current: str | None, asked: bool) -> Literal["lifted", "raised", "ongoing"]:
    """How a task steward's notice stands: `raised` when the Director was asked (a card that asks no more stands still: its stop is
    his now); else `lifted` when the stop it said (`said`, empty for a line that did not carry it) is no more the card's (`current`: the
    stamp of the stop the card is at now, None when it is at none); else `ongoing`."""
    if asked:
        return "raised"
    return "lifted" if current is None or (said and said != current) else "ongoing"


def stage_outcome(state: str, entered: str, moves: Sequence[tuple[str, str]]) -> tuple[Literal["left", "still"], str, str]:
    """Whether a card told to the steward of `state` at its entry (`entered`) left it, to which state and when: read from the card's
    moves, each (when, state entered), in order. The first move after that entry is the way out; none: still there, nothing to say. The
    entry is found by its own move when the card has it, as stamps have the second's resolution: a move of the same second that came
    before it is not a way out."""
    own = max((i for i, m in enumerate(moves) if m == (entered, state)), default=-1)
    after = list(moves[own + 1 :]) if own >= 0 else [m for m in moves if m[0] > entered or (m[0] == entered and m[1] != state)]
    return ("left", after[0][1], after[0][0]) if after else ("still", "", "")


def stage_way(states: Sequence[str], state: str, to: str) -> Literal["forward", "back", ""]:
    """The way a card leaves the state `state` for `to`, by the order of the cycle's `states`: `forward` to a later one, `back` to an
    earlier one, empty for a state the board does not declare (or none, or the same)."""
    if state not in states or to not in states or to == state:
        return ""
    return "forward" if states.index(to) > states.index(state) else "back"


@dataclass(frozen=True)
class Notice:
    """A notice of a stage steward, as `reliefs` reads it: a `staged` line, or an entry of `card_told` that has none (`assignment` empty)."""

    card: int
    at: str
    assignment: str
    entered: str
    relief: bool = False


@dataclass(frozen=True)
class Spell:
    """A card in the hands of a relief, and how it stands there (`stage_outcome`, but for a card passed to the next relief)."""

    card: int
    at: str
    outcome: Literal["left", "still"]
    to: str = ""
    way: Literal["forward", "back", ""] = ""
    came_from: int = 0
    passed_to: int = 0


@dataclass(frozen=True)
class Holding:
    """A relief of a stage steward and the cards it had in hand; `assignment` and `n` empty and 0 for the cards told before the lines."""

    assignment: str
    n: int
    born_at: str
    ended_at: str
    live: bool
    spells: tuple[Spell, ...]


def reliefs(
    agents: Sequence[Any],
    notices: Sequence[Notice],
    moves: Mapping[int, Sequence[tuple[str, str]]],
    states: Sequence[str],
    state: str,
    legacy: Sequence[Notice] = (),
) -> tuple[list[Holding], int]:
    """The reliefs of the stage steward of `state` and under each the cards it had in hand, the most recent first, the unknown one
    (the notices of no known assignment) last; and how many reliefs are older than the window the `notices` are (the last `HANDLED`
    lines, oldest first: when it is full, the reliefs that ended before its oldest one are counted, not drawn; else none is). `agents`: the post's assignments, archived
    ones too, each with `id`, `key`, `born_at`, `archived`, `thread`. `legacy`: the notices of before the lines, of no known assignment:
    the unknown relief's, and they do not move the window.

    A notice is the hands of its assignment, or, held for its relief, of the next one born; a card still in the state when a relief
    is born is in the hands of both, passed from one to the next, until the state is left (`moves`, each card's, in order)."""
    born = sorted(agents, key=lambda a: a.id)
    place = {a.key: i for i, a in enumerate(born)}
    rank = {a.key: relief_rank(born, a.key) for a in born}
    spells: dict[str, list[Spell]] = {a.key: [] for a in born}
    unknown: list[Spell] = []
    for x in sorted([*legacy, *notices], key=lambda x: (x.at, x.card)):
        out, to, left = stage_outcome(state, x.entered, moves.get(x.card, ()))
        i = place.get(x.assignment)
        if i is None:
            unknown.append(Spell(x.card, x.at, out, to, stage_way(states, state, to) if to else ""))
            continue
        i = min(i + 1, len(born) - 1) if x.relief else i
        chain = [i]
        while chain[-1] + 1 < len(born) and (not left or born[chain[-1] + 1].born_at < left):
            chain.append(chain[-1] + 1)
        for k, j in enumerate(chain):
            last = k == len(chain) - 1
            spells[born[j].key].append(
                Spell(
                    card=x.card,
                    at=x.at if k == 0 else born[j].born_at,
                    outcome=out if last else "still",
                    to=to if last else "",
                    way=stage_way(states, state, to) if last and to else "",
                    came_from=rank[born[chain[k - 1]].key] if k else 0,
                    passed_to=0 if last else rank[born[chain[k + 1]].key],
                )
            )
    since = notices[0].at if len(notices) >= HANDLED else ""  # a window not full cut nothing: every relief is drawn
    made, hidden = [], 0
    for i, a in enumerate(born):
        ended = born[i + 1].born_at if i + 1 < len(born) else ""
        if since and ended and ended <= since:
            hidden += 1
            continue
        made.append(Holding(a.key, rank[a.key], a.born_at, ended, not a.archived, tuple(spells[a.key])))
    made.reverse()
    if unknown:
        made.append(Holding("", 0, "", "", False, tuple(unknown)))
    return made, hidden


class Heard(Protocol):
    """What a session says of whom it speaks to (`SessionState`): it waits for whoever sent it the last message it was given."""

    @property
    def awaits(self) -> bool: ...

    @property
    def heard(self) -> str: ...


def awaits_director(session: Heard | None) -> bool:
    """Whether a steward's current session waits for the Director: its last run ended on something said, no message is left for it, and
    the last it was given came from him (it is not the engine's notice, which nobody answers). The fact behind the pastille of a
    stage's mark: no card asks, nothing is counted."""
    return session is not None and session.awaits and is_director(session.heard)


def steward_status(agents: Sequence[Seat]) -> Literal["unborn", "idle", "running", "failed"]:
    """Where a steward is, from its assignments, the newest first: `unborn` with none; `running` when a current session is held, starting
    or running, or has a tree at work; else `failed` when the newest one's session failed or was lost; else `idle`."""
    if not agents:
        return "unborn"
    if any(_working(a) for a in agents):
        return "running"
    last = agents[0].current
    return "failed" if last and last.status in ("failed", "lost") else "idle"


class Cloned(Protocol):
    """A repository of the card's board with its clone, as the Board brick says it (`Boards.repositories`)."""

    id: str
    repository: str
    role: str
    default: bool
    path: str
    present: bool


def diff_brief(n: int) -> str:
    """What a handler is told of the diff of its card, as data (ADR 0103, ADR 0017 A12): no command, its file has it."""
    return (
        f"Debussy lit la diff de la carte, dans chaque dépôt, sur la tête et la base que la carte déclare pour ce dépôt, "
        f"sinon sur la tête et la base de la PR déposée pour ce dépôt, sinon sur `card-{n}` contre la branche par défaut du dépôt distant."
    )


def clone_at_runner(r: Cloned) -> str:
    """Where a repository's clone is at a runner, said relative to a card's folder: its default place `<runtime>/clones/<name>` (ADR 0106,
    D9), never a path of the Hub."""
    return f"../../clones/{r.repository.rsplit('/', 1)[-1]}"


def repositories_brief(c: CardEntry, repositories: Sequence[Cloned], at_runner: bool = False) -> str:
    """What a handler is told of the repositories of its card's board, when it has several (ADR 0056): where each one's clone is,
    and the branch Debussy reads the card's diff on in each, `card-<n>`. How to make it is the agent's (ADR 0063). Empty for one
    repository: its brief is what it always was. `at_runner`: the handler works at a runner, told the clone's default place there, and
    nothing the Hub knows of it (its path, whether it is there)."""
    if len(repositories) < 2:
        return ""
    n = c.id
    lines = [
        "## Les dépôts du board",
        f"Une carte touche les dépôts où sa branche `card-{n}` existe, dans leur clone ; une carte qui touche deux dépôts a une branche "
        f"`card-{n}` dans chacun. L'ordre de fusion des PR est à toi : dis-le au journal.",
        diff_brief(n),
    ]
    for r in repositories:
        where = (
            clone_at_runner(r)
            if at_runner
            else f"{r.path} (présent)"
            if r.present
            else f"{r.path or 'nulle part'} (absent : pas encore cloné)"
        )
        lines.append(
            f"- `{r.id}`{' (par défaut)' if r.default else ''} : {r.repository}{', ' + r.role if r.role else ''} ; clone : {where}"
        )
    return "\n".join(lines)


def bench_brief(path: str) -> str:
    """What a card's handler is told of its bench (card 296): where it is, absolute, and what it is. Data only, never a command and never
    the folder it works in. Empty when the card has none."""
    if not path:
        return ""
    return f"## Son établi\n`{path}` : un dossier à la carte seule, dans le runtime de l'instance, hors de tout dépôt, qui part avec elle."


def workplaces_brief(c: CardEntry, places: Sequence[tuple[Cloned, str]], at_runner: bool = False) -> str:
    """What a card's handler is told of the card's work folders (ADR 0075, D4): one per repository of its board, its own, out of the
    board's clone, empty at its birth, with the clone it is made from. Data only: what to do with them is the handler's file. `at_runner`:
    each folder is said relative to the card's, and the clone at its default place there (ADR 0106, D9): nothing of the Hub."""
    if not places:
        return ""
    lines = [
        "## Ses dossiers de travail",
        f"Un par dépôt, à la carte {c.id} seule, hors du clone du board, vides à sa naissance ; sa branche `card-{c.id}` est dans le clone.",
        diff_brief(c.id),
    ]
    for r, work in places:
        clone = (
            clone_at_runner(r)
            if at_runner
            else f"{r.path} (présent)"
            if r.present
            else f"{r.path or 'nulle part'} (absent : pas encore cloné)"
        )
        lines.append(f"- `{r.id}`{' (par défaut)' if r.default else ''} : {r.repository} ; dossier de travail : {work} ; clone : {clone}")
    return "\n".join(lines)


def file_refs(names: str) -> list[FileRef]:
    """The files named in `names`, one per line, as the media keeps them (a card's brief, a line's `attached`): each with whether it is an image."""
    return [FileRef(name=n, image=(mimetypes.guess_type(n)[0] or "").startswith("image/")) for n in names.splitlines()]


def brief_files(c: CardEntry) -> list[FileRef]:
    """The files a card was created with, each a name its media keeps it under, and whether it is an image."""
    return file_refs(c.brief_files)


def briefed(
    c: CardEntry,
    board: str,
    repositories: str = "",
    mother: CardEntry | None = None,
    provisional: bool = False,
    files: Sequence[str] = (),
    heads: Mapping[str, tuple[str, str]] | None = None,
) -> str:
    """What a card's handler is told first, its opening message (ADR 0032, D7 bis): what its board says (its rules' `handler`),
    the repositories it works in when it has several (`repositories_brief`), then the data of its card and where to read it again, and
    when the card is a sub-card its parent card (`mother`): her number, title and brief, and where to read her (ADR 0069). What to do
    with it is its agent's instructions, never here (ADR 0017, A12). `heads`: what the parent card declared, repository by repository, that
    the sub-card is told as data (ADR 0109). `files`: where the files of its brief are, said under it (ADR 0080)."""
    n = c.id
    return "\n".join(
        [
            board,
            *(["", repositories] if repositories else []),
            "",
            f"## Ta carte : {n} « {c.title} »",
            *(["Son titre est provisoire : la première ligne de la demande."] if provisional else []),
            with_files(c.brief or "(pas de brief : le titre dit ce qui est demandé)", files),
            *_armed(c),
            *_mothered(mother, heads or {}),
            "",
            f"Relis-la, avec ses artefacts, ses décisions, où elle peut aller et ce qu'elle attend : `debussy card show --id {n}`.",
        ]
    )


def _mothered(m: CardEntry | None, heads: Mapping[str, tuple[str, str]]) -> list[str]:
    """The parent card of a sub-card, for its handler: what she is and where to read her, and the branch she declared in each repository
    (ADR 0109), as data: what to do with it is the agent's."""
    if m is None:
        return []
    named = [(r, h) for r, (h, _) in heads.items() if h]
    return [
        "",
        f"## Ta carte mère : {m.id} « {m.title} »",
        "Ta carte est une sous-carte, née du découpage de cette carte mère.",
        m.brief or "(pas de brief : le titre dit ce qui est demandé)",
        f"Relis-la : `debussy card show --id {m.id}`.",
        *(f"Sa branche : `{h}`{f' (dépôt `{r}`)' if r else ''}." for r, h in named),
    ]


def _armed(c: CardEntry) -> list[str]:
    """The issue a card was armed from, for its handler: where it is (how to read it is the agent's, ADR 0063)."""
    if not c.issue:
        return []
    return ["", f"Elle est armée depuis l'issue {c.issue} : {issue_url(c.issue)}."]


def interventions(journal: Sequence[Entry]) -> int:
    """How many times the Director stepped in on a card's work: the lines of its journal he wrote (a move, a decision, an answer, a
    comment, a deposit, a line of its type), but those of its life (its creation and the state it is born at, its archiving)."""
    birth = next((e.id for e in journal if e.kind == "state"), None)
    return sum(1 for e in journal if is_director(e.actor) and e.kind not in LIFE and e.id != birth)


type Part = Literal["handler", "delegation", "direct", "sub-cards"]
PARTS: tuple[Part, ...] = get_args(Part.__value__)


@dataclass(frozen=True)
class Spend:
    """What one assignment working for a card cost, its sessions and their sub-sessions together. `depth`: 0 for an assignment the card
    owns, 1 for one its handler delegated to, 2 for one that one delegated to…; None for a session given to the card by hand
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
    """The part a spend plays on a card: its handler (the assignments it owns), a delegation (those below them, at any depth: the
    stewards of its board and its states are no part of it, they belong to the board), or a session given to it by hand (the part
    `sub-cards` is not a spend: `interveners` adds it)."""
    return "direct" if depth is None else "handler" if depth == 0 else "delegation"


def interveners(spends: Iterable[Spend], sub_cards: Sequence[float] = ()) -> list[Intervener]:
    """The spends by part then by agent (a delegation to each agent delegated to has a line of its own), the handler's first, then
    the delegations', then the hand's; the dearest first within a part. A parent card adds one last part, its `sub_cards` (what each
    cost, one level: ADR 0069), none for a card with none. Their costs add up to the spends' and the sub-cards'."""
    by: dict[tuple[Part, str], list[float]] = {}
    for s in spends:
        by.setdefault((part_of(s.depth), s.agent), []).append(s.cost)
    if sub_cards:
        by[("sub-cards", "")] = list(sub_cards)
    rows = [Intervener(part, agent, len(c), round(sum(c), 6)) for (part, agent), c in by.items()]
    return sorted(rows, key=lambda i: (PARTS.index(i.part), -i.cost, i.agent))


@dataclass(frozen=True)
class Served:
    """A session of an agent that worked on a card: the agent (its role), the session, its status and when it started."""

    agent: str
    session: str
    status: str
    started_at: str


class Lent(Protocol):
    """A session of a card or of one of its delegations, as the card's activity and its turns read it: `SessionView` and
    `SessionState` both are."""

    @property
    def id(self) -> str: ...
    @property
    def name(self) -> str: ...
    @property
    def label(self) -> str: ...
    @property
    def owner(self) -> str: ...
    @property
    def role(self) -> str: ...
    @property
    def status(self) -> str: ...
    @property
    def started_at(self) -> str: ...
    @property
    def ended_at(self) -> str | None: ...
    @property
    def pending(self) -> int: ...
    @property
    def pending_since(self) -> str: ...
    @property
    def held_why(self) -> str: ...
    @property
    def held_at(self) -> str: ...
    @property
    def tree_active(self) -> int: ...
    @property
    def tree_pending(self) -> int: ...
    @property
    def busy(self) -> bool: ...
    @property
    def tree_cost_usd(self) -> float: ...
    @property
    def failure(self) -> str: ...
    @property
    def cut_at(self) -> str: ...


def _assigned(sessions: Iterable[Lent], handler_agent: str, only_working: bool) -> list[tuple[str, str]]:
    """`(agent, session)` of the roles of the sessions an assignment owns (not one given to the card by hand) besides the handler, each agent
    once on its newest session, the first to come first (its first session, then its id); `only_working` keeps the sessions that start or
    run, or whose tree works."""
    first: dict[str, Lent] = {}
    newest: dict[str, Lent] = {}
    for s in sorted(sessions, key=lambda s: (s.started_at, s.id)):
        if s.owner.partition(":")[0] != "assignment" or not s.role or s.role == handler_agent:
            continue
        if only_working and not (s.status in ("starting", "running") or s.tree_active > 0):
            continue
        first.setdefault(s.role, s)
        newest[s.role] = s
    return [(a, newest[a].id) for a in first]


def agents_at_work(sessions: Iterable[Lent], handler_agent: str) -> list[tuple[str, str]]:
    """The agents at work on a card besides its handler, as `(agent, session)`: a session an assignment owns that starts or runs, or whose
    tree works, puts its role at work. Each agent once, on its newest session at work."""
    return _assigned(sessions, handler_agent, True)


def participants(sessions: Iterable[Lent], handler_agent: str) -> list[tuple[str, str]]:
    """Every agent that took part in a card besides its handler, as `(agent, session)`, at work or finished: the roles of all the sessions
    its assignments own, each once on its newest session, the first to come first."""
    return _assigned(sessions, handler_agent, False)


@dataclass(frozen=True)
class Worker:
    """An agent that intervened on a card: its newest session there, that session's status, and how many sessions of it worked."""

    agent: str
    session: str
    status: str
    interventions: int


def workers(served: Iterable[Served]) -> list[Worker]:
    """The agents that intervened on a card, one each, the first to come first: the status and the session are its newest's, and its
    interventions are its sessions that worked there (a session rotated or restarted counts again; its lines do not)."""
    by: dict[str, list[Served]] = {}
    for s in sorted(served, key=lambda s: (s.started_at, s.session)):
        by.setdefault(s.agent, []).append(s)
    return [Worker(agent, mine[-1].session, mine[-1].status, len(mine)) for agent, mine in by.items()]


def served(links: Iterable[tuple[int, str, bool]]) -> dict[str, tuple[list[int], bool]]:
    """What each agent serves, from the links `(card, agent, working)` of live cards: its cards, each once and in order, and whether any
    of its links works (a session of it runs). An agent that serves nothing is not there."""
    cards: dict[str, set[int]] = {}
    at_work: set[str] = set()
    for card, agent, working in links:
        cards.setdefault(agent, set()).add(card)
        if working:
            at_work.add(agent)
    return {agent: (sorted(found), agent in at_work) for agent, found in cards.items()}


class Held(Protocol):
    """An assignment reached below an owner, as the lines of an agent's work read it: `Reached` is one."""

    @property
    def key(self) -> str: ...
    @property
    def parent(self) -> str: ...
    @property
    def depth(self) -> int: ...
    @property
    def role(self) -> str: ...
    @property
    def thread(self) -> str: ...
    @property
    def sessions(self) -> Sequence[Lent]: ...


@dataclass(frozen=True)
class WorkLine:
    """A session of an agent on a board, as the work of the agent reads it (card 171): `kind` is `card` (under a live card), `post`
    (a steward's relief, `post` its label: the thread it was born with) or `talk` (a conversation); `card` the number, 0 when none."""

    session: str
    kind: Literal["card", "post", "talk"]
    card: int
    post: str
    delegated: bool
    working: bool
    awaits: bool
    since: str
    said: str


def work_lines(found: Iterable[tuple[str, Sequence[Held]]], agent: str, busy: Callable[[Lent], bool]) -> list[WorkLine]:
    """The sessions `agent` holds for these owners (`card:<n>` or `board:<id>`, each with every assignment it reaches, of any role, so
    that a delegation finds its root), not archived. A line under a card is a `card` one, delegated below depth 0; under a board, a thread
    `talk` is a `talk`, any other a `post`, and a delegation below it takes its root's post. The work first, the conversations last; in
    each, what works, the most recent, the card's number. A thread is read, a name never."""
    lines: list[tuple[bool, WorkLine]] = []
    for owner, reached in found:
        by_key = {a.key: a for a in reached}
        for a in reached:
            if a.role != agent:
                continue
            root = a
            while root.parent and root.parent in by_key:
                root = by_key[root.parent]
            ref = owner.partition(":")[2]
            on_card = owner.startswith("card:")
            kind: Literal["card", "post", "talk"] = "card" if on_card else "talk" if root.thread == "talk" else "post"
            for s in (x for x in a.sessions if not getattr(x, "archived", False)):
                lines.append(
                    (
                        kind == "talk",
                        WorkLine(
                            session=s.id,
                            kind=kind,
                            card=int(ref) if on_card else 0,
                            post=root.thread if kind == "post" else "",
                            delegated=a.depth > 0,
                            working=busy(s),
                            awaits=bool(getattr(s, "awaits", False)),
                            since=str(getattr(s, "started_at", "")),
                            said=str(getattr(s, "said", "")),
                        ),
                    )
                )
    lines.sort(key=lambda x: (x[1].card, x[1].session))  # a stable base: the card's number
    lines.sort(key=lambda x: x[1].since, reverse=True)
    lines.sort(key=lambda x: (x[0], not x[1].working))
    return [w for _, w in lines]


@dataclass(frozen=True)
class Steward:
    """A board's agent a card is told to (a stage steward, the archivist, a task steward): its name, its title, and the post's `o`."""

    board: str
    name: str
    title: str
    o: Posting
    thread: str = ""  # what the board gives it to hold, as it is born with it: `stage:<state>`, `task:<n>` (ADR 0076, H6)


TargetKind = Literal["target-cost", "target-lead", "target-stay"]
TARGET_PROOF: dict[str, TargetKind] = {"cost": "target-cost", "lead": "target-lead", "stay": "target-stay"}  # a measure's proof (ADR 0078)


@dataclass(frozen=True)
class Proof:
    """What says a summons was told, once it was: the entry told (`key`: a state and its `state_at`, or a stop's stamp; None: a card
    told it waits is told its turn, no more told it waits) under its `kind`: `line`, `stage`, `wake`, `watch`, `children` (the mother's `state_at` and the
    states of the gates open that read her sub-cards) or `target-cost`, `target-lead`, `target-stay` (a figure over its target, ADR 0078: the card's type,
    or its state and `state_at`). `keeper`: the task steward that keeps the card, for a `watch`."""

    kind: Literal["line", "stage", "wake", "watch", "children"] | TargetKind
    key: tuple[str, ...] | None
    keeper: str = ""


Wake = Callable[[str, Caller], bool]  # text, caller -> told: whom a card entering a state is told to (a post: the composition root's)


@dataclass(frozen=True)
class Summons:
    """What the pass tells about a card, once per entry: `text`, to its handler, to `steward` or by `wake`, and the `proof` kept
    when it was told. `archiving`: it counts on the archivist's budget of the pass."""

    card: CardEntry
    text: str
    proof: Proof
    steward: Steward | None = None
    archiving: bool = False
    wake: Wake | None = None
    ask: tuple[str, str] | None = None  # (kind, text): the line the core writes to the Director's journal with the proof, as `engine`
    tell: bool = True  # False: nobody is told (a task steward past its tries), only `ask` is written
    line: str = ""  # the core's own `watch` line, written with the proof once told: who was told, and which try


def announced(
    by_id: Mapping[int, CardEntry],
    lines: Mapping[str, StateLine],
    told: Mapping[int, tuple[str, ...]],
    aside: Iterable[int],
) -> list[Summons]:
    """What each card in line at a state is told once, its rank and who holds the place, and what a card that waited and has a place
    now is told (its turn): `told`, where each was last told it waits; `aside`, the cards put aside, told nothing."""
    away = set(aside)
    out: list[Summons] = []
    for state, line in lines.items():
        for id in line.queue:
            c = by_id[id]
            if id in away or told.get(id) == (state, c.state_at):
                continue
            holders = ", ".join(map(str, line.placed))
            why = "l'état est en pause" if line.paused else f"la carte {holders} y a sa place"
            text = (
                f"Ta carte {id} « {c.title} » est en file à l'état {state} : {why}, tu es n° {line.rank(id)}. "
                "Ne rebase rien, ne lance rien de long : tu seras prévenue quand ce sera ton tour."
            )
            out.append(Summons(c, text, Proof("line", (state, c.state_at))))
        for id in line.placed:
            if id in told and id not in away and told[id] == (state, by_id[id].state_at):
                c = by_id[id]
                text = f"À toi : la place de ta carte {id} « {c.title} » à l'état {state} est libre. L'état a avancé pendant que tu attendais : mets ta branche à jour avant de continuer."
                out.append(Summons(c, text, Proof("line", None)))
    return out


def stage_told(key: Sequence[str] | None, c: CardEntry) -> bool:
    """Whether the stage steward of the state `c` is in was told this entry (`key`: what `card_told` kept for it, the state and its `state_at`)."""
    return key == (c.state, c.state_at)


def staged(
    board: str,
    live: Sequence[CardEntry],
    told: Mapping[int, tuple[str, ...]],
    stage: Callable[[str], Posting | None],
    now: str,
    outcome: Callable[[str], str],
    entered: Callable[[int], Sequence[str]],
    named: str = "",
    aside: Iterable[int] = (),
) -> list[Summons]:
    """What each card that entered a state naming a stage steward is told, in the order they entered, once per entry: to the steward
    (when its state says `steward_after`, once the card has stayed that long); a final state that names the archivist tells it the
    card's data. `entered`: the states a card went through, the last one this. `named`: the board's name, what its title says (its id when empty).
    `aside`: the cards put aside, summoned by no one (their proof is not written: they are due once resumed)."""
    out: list[Summons] = []
    away = set(aside)
    for c in sorted(live, key=lambda c: (c.state_at, c.id)):
        o = stage(c.state)
        if c.id in away or o is None or stage_told(told.get(c.id), c) or (o.after and shifted(c.state_at, o.after * 60) > now):
            continue
        if o.archiving:
            text = archiving(c, outcome(c.state), o.pruning)
        else:
            came = entered(c.id)
            there = [x.id for x in live if x.state == c.state and x.id != c.id]
            where = f"venue de `{came[-2]}`" if len(came) > 1 else "née là"
            sojourn = f"est dans l'état `{c.state}` depuis {c.state_at}" if o.after else f"est entrée dans l'état `{c.state}`"
            text = f"La carte {c.id} « {c.title} » {sojourn} ({where}). " + (
                f"Les cartes déjà là : {', '.join(map(str, there))}." if there else "Aucune autre carte n'y est."
            )
            text += f"\nRelis-la : `debussy card show --id {c.id}`."
        out.append(Summons(c, text, Proof("stage", (c.state, c.state_at)), stage_steward(board, c.state, o, named), o.archiving))
    return out


def stage_steward(board: str, state: str, o: Posting, named: str = "") -> Steward:
    """The steward of a state of `board` as `o` posts it (the stage steward, or the archivist of a final state): its name, its title and
    its thread. What `staged` tells and what an answer to a question it asked is told to (`answer_route`)."""
    title = f"{'Archiviste' if o.archiving else 'Stage Steward'} de l'état {state} du board {named or board}"
    return Steward(board, steward_name(board, state), title, o, f"stage:{state}")


@dataclass(frozen=True)
class Route:
    """To whom an answer is told: `kind` `handler` (the card's), `post` (the stage steward of `state`, whoever holds it) or `assignment`
    (`name`, an agent that holds no stage post). `key`: the author's assignment, empty for the handler (what the answer line keeps as `for`)."""

    kind: Literal["handler", "post", "assignment"] = "handler"
    state: str = ""
    name: str = ""
    key: str = ""


def answer_route(session: str, reach: Collection[str], held: tuple[str, str, str, str] | None, board: str) -> Route:
    """To whom the answer to a line written by `session` goes (an answer is told to whom asked): to the stage steward's post when the
    author holds one of `board` (`stage:<state>`), to its assignment when it holds another, and to the handler when the author is in its
    reach (`reach`: the sessions of the handler and its delegations) or is not known (`held` None: key, name, owner and thread of its
    assignment)."""
    if held is None or session in reach:
        return Route()
    key, name, owner, thread = held
    if owner == f"board:{board}" and thread.startswith("stage:"):
        return Route("post", thread.removeprefix("stage:"), name, key)
    return Route("assignment", "", name, key)


def line_told(label: str, to: int, text: str) -> str:
    """What a line written to a card's journal says to whoever it is told to: its kind's `label`, the place it answers (`to`, 0: none),
    and its `text`. What `Cards.write` composes, and what an answer not received is told again as."""
    return f"{label}{f', ligne {to}' if to else ''} : {text}"


RECEIPT_S = 300
"""How long an answer waits to be taken up before the Director is told it was not received, and how long a receipt stays once it was."""


@dataclass(frozen=True)
class Receipt:
    """Where an answer stands: `step` (`sent`, `read`, `resumed`), when it is lost (`lost_at`, empty when it cannot be) and until when its
    receipt is shown after the resumption (`until`, empty before it)."""

    step: Literal["sent", "read", "resumed"]
    lost_at: str = ""
    until: str = ""


def receipt(at: str, read_at: str, resumed_at: str, running: bool) -> Receipt:
    """The receipt of the answer given at `at` to a recipient: `sent` once it is written and routed, `read` when a run of the recipient
    started at `read_at` (at or after `at`; empty: none did), `resumed` when the recipient wrote on the card at `resumed_at`. An answer
    is lost `RECEIPT_S` after it was given, unless it was resumed or the recipient is in a run (it may be reading it); a resumed one is
    shown `RECEIPT_S` more."""
    if resumed_at:
        return Receipt("resumed", "", shifted(resumed_at, RECEIPT_S))
    return Receipt("read" if read_at else "sent", "" if running else shifted(at, RECEIPT_S))


def relief_rank(agents: Sequence[Any], key: str) -> int:
    """The rank of the assignment `key` among the births of its post (same `post_of(thread)`, archived ones too): 1 for the first;
    0 when `key` is none of `agents`. `agents`: the post's board's assignments, as `Assignments.owned` gives them."""
    me = next((a for a in agents if a.key == key), None)
    if me is None:
        return 0
    return sum(1 for a in agents if post_of(a.thread) == post_of(me.thread) and a.id <= me.id)


def staged_text(agent: str, n: int, relief: bool) -> str:
    """What a `staged` line says: the agent told, and its relief by rank, or that the notice waits for the next relief."""
    if relief:
        return f"annoncée à {agent}, gardée pour sa relève"
    return f"annoncée à {agent}, relève {n}" if n else f"annoncée à {agent}"


def woken(
    board: str,
    live: Sequence[CardEntry],
    told: Mapping[int, tuple[str, ...]],
    wake: Callable[[str], Wake | None],
    aside: Iterable[int] = (),
) -> list[Summons]:
    """What each card that entered a state that wakes someone (`wake`: a post, for the request that enters its board's `cadrage`) is
    told to them once per entry, in the order they entered, with how to read it; none for a card put aside (`aside`), due once it resumes."""
    out: list[Summons] = []
    away = set(aside)
    tellers: dict[str, Wake | None] = {}
    for c in sorted(live, key=lambda c: (c.state_at, c.id)):
        if c.id in away or told.get(c.id) == (c.state, c.state_at):
            continue
        if c.state not in tellers:
            tellers[c.state] = wake(c.state)
        if (tell := tellers[c.state]) is not None:
            text = f"La requête {c.id} « {c.title} » t'attend sur le board {board}. Relis-la : `debussy card show --id {c.id}`."
            out.append(Summons(c, text, Proof("wake", (c.state, c.state_at)), wake=tell))
    return out


def relief_text(board: str, name: str, kept: Sequence[tuple[int, str, str, str, int, int]], named: str = "") -> str:
    """What the relief of the steward `name` is told of what its former one kept: for each card (`kept`: its number, title, state, since
    when it stands still or entered its state, the try it is at and the tries, 0 for none), the data and where to read it, no order.
    Empty when it keeps none. `named`: the board's name, what the text says (its id when empty)."""
    if not kept:
        return f"{name} ne garde aucune carte du board {named or board}."
    lines = []
    for id, title, state, since, n, tries in kept:
        at = f"depuis {since}" if since else "à ce jour"
        try_ = f", essai {n}/{tries}" if n and tries else ""
        lines.append(f"- La carte {id} « {title} » est dans l'état `{state}` {at}{try_}. Relis-la : `debussy card show --id {id}`.")
    return f"{name} gardait ces cartes du board {named or board} :\n" + "\n".join(lines)


def reunited(
    mothers: Sequence[tuple[CardEntry, Sequence[tuple[str, str, str]]]],
    told: Mapping[int, tuple[str, ...]],
    aside: Iterable[int],
) -> list[Summons]:
    """What each parent card alive is told, once, when a gate that reads its sub-cards opens (ADR 0069, D7 bis): to its handler, the data
    and where to read it, no verdict. `mothers`: each with the gates open now that read them (`CycleRules.reunion`: state, label, what
    it asks); one message per mother names them all, keyed by (`state_at`, the states sorted), so a gate that shuts and opens again in the
    same entry tells nothing again; `told`: where each was told; `aside`: the cards put aside, told nothing (a later pass tells it
    once it resumes)."""
    away = set(aside)
    out: list[Summons] = []
    for mother, gates in sorted(mothers, key=lambda m: m[0].id):
        if not gates or mother.id in away:
            continue
        ordered = sorted(gates)
        key = (mother.state_at, *(g[0] for g in ordered))
        if told.get(mother.id) == key:
            continue
        names = " et ".join(f"« {label} »" for _, label, _ in ordered)
        one = len(ordered) == 1
        what = ordered[0][2] if one else " ; ".join(f"« {label} » : {what}" for _, label, what in ordered)
        text = (
            f"{'La gate' if one else 'Les gates'} {names} de ta carte {mother.id} « {mother.title} » "
            f"{'est ouverte' if one else 'sont ouvertes'} : {what}. Relis-la : `debussy card show --id {mother.id}`."
        )
        out.append(Summons(mother, text, Proof("children", key)))
    return out


def watched(
    board: str,
    stalled: Sequence[tuple[CardEntry, str, bool, str, str]],
    told: Mapping[int, tuple[str, ...]],
    kept: Mapping[int, str],
    o: Posting,
    now: str,
    questions: Mapping[int, str] = {},
    named: str = "",
) -> list[Summons]:
    """What each card stalled or silent (`stalled`: each with the stamp it is keyed by, since it stands still or since its journal's last
    line, and whether it is silent, ADR 0046 D2 bis, then whom it waits for and what) is told to a task steward of the board, once per stop or silence: the agent that
    already keeps it (`kept`), or the first with a place in its pool (`o.pool` cards), or a new one, born at its first card. The places
    are counted as if every summons were told; one that is not is chosen again by the next pass.

    A try (ADR 0046, D5) counts the stops of one entry in a state: its key is (`state_at`, n, `since`), a key of the old form (`since`)
    standing for none before. From the first to the last of `o.tries` the task steward is told, « essai n/N »; at the last the core also
    asks the Director, a line of the kind `questions` gives for the card (the kind his answer answers; none: no question, and the
    message says it is the last try); past it (the Director answered, the card stopped again) the question alone is written."""
    keepers = Counter(kept.values())
    numbered = {
        i: steward_name(board, n=i) for i in range(1, len(kept) + len(stalled) + 2)
    }  # the number a keeper's name was given: kept, never read back
    out: list[Summons] = []
    for c, since, silent, waits_for, waits_on in sorted(stalled, key=lambda x: x[0].id):
        before = told.get(c.id, ())
        if stop_told(before, since):
            continue
        n = int(before[1]) + 1 if len(before) == 3 and before[0] == c.state_at else 1
        key = (c.state_at, str(n), since)
        kind = questions.get(c.id, "")
        ask = (kind, _stopped(c, since, now, silent)) if kind and n >= o.tries else None
        if n > o.tries:
            out.append(Summons(c, "", Proof("watch", key, kept.get(c.id, "")), ask=ask, tell=False))
            continue
        if c.id in kept:
            name = kept[c.id]
            number = next((i for i, n in numbered.items() if n == name), 0)  # 0: a name this pass did not number, its thread born with it
        else:
            number = next(i for i in range(1, len(keepers) + 2) if keepers[numbered[i]] < o.pool)
            name = numbered[number]
        ago = round(seconds(since, now) / 60)
        what = "travaille sans un mot" if silent else "est arrêtée"
        why = "" if silent else ", sans explication"
        text = f"La carte {c.id} « {c.title} » {what} depuis {since} (il y a {ago} min){why}. Relis-la : `debussy card show --id {c.id}`."
        waits = f"{waits_for} : {waits_on}" if waits_for and waits_on else waits_for or waits_on or "rien d'identifié"
        text += "" if silent else f" Elle attend : {waits}."  # a silent card works: it waits for nothing
        last = " Dernier essai : " + ("le Directeur est interrogé." if ask else "aucune question ne lui est posée.") if n == o.tries else ""
        text = f"{text} Essai {n}/{o.tries}.{last}"
        steward = Steward(board, name, f"Task Steward {number or name} du board {named or board}", o, f"task:{number}" if number else "")
        out.append(
            Summons(
                c,
                text,
                Proof("watch", key, name),
                steward,
                ask=ask,
                line=f"signalée à {name}, essai {n}/{o.tries} (arrêtée depuis {since})",
            )
        )
        keepers[name] += c.id not in kept
    return out


def target_key(measure: str, c: CardEntry) -> tuple[str, ...]:
    """What a figure over its target is told by (ADR 0078): the card's type for its cost and its lead, which the type that changes
    rearms; its state and `state_at` for its stay, which each entry in a state rearms."""
    return (c.state, c.state_at) if measure == "stay" else (c.type,)


def targeted(
    board: str,
    found: Sequence[tuple[CardEntry, Sequence[Gap]]],
    told: Mapping[TargetKind, Mapping[int, tuple[str, ...]]],
    wake: Wake | None,
) -> list[Summons]:
    """What each card over a target is told to the Board Steward (`wake`), once per figure and per key (`target_key`): the data and
    where to read it, no verdict. `found`: each live card with its gaps, `told`: the keys kept by proof kind. `wake` None: the board has
    no steward, so nobody is told and the proof is kept all the same, or the pass would judge it again at each turn."""
    out: list[Summons] = []
    for c, gaps in found:
        for g in gaps:
            kind, key = TARGET_PROOF[g.measure], target_key(g.measure, c)
            if not g.over or told.get(kind, {}).get(c.id) == key:
                continue
            text = f"La carte {c.id} « {c.title} » (type {c.type}) est hors cible : {_gap_said(g)}. Relis-la : `debussy card show --id {c.id}`."
            out.append(Summons(c, text, Proof(kind, key), wake=wake, tell=wake is not None))
    return out


def missed(c: CardEntry, told: Mapping[str, tuple[str, ...]]) -> list[str]:
    """The measures (`cost`, `lead`, `stay`) the pass judged `c` over their target and whose proof still holds (`told`: its keys, by proof
    kind): a type changed or a state entered again is no more the entry judged."""
    return [m for m, kind in TARGET_PROOF.items() if told.get(kind) == target_key(m, c)]


def _gap_said(g: Gap) -> str:
    """A figure beside its target, in words: dollars for a cost, a span for the others."""
    if g.measure == "cost":
        return f"coût {g.value:.2f} $ pour {g.target:g} $ visés".replace(".", ",")
    what = f"délai {_span(g.value)}" if g.measure == "lead" else f"séjour de {_span(g.value)} à l'état `{g.state}`"
    return f"{what} pour une cible de {_span(g.target)}"


def _span(seconds: float) -> str:
    """A span in the words a person reads, to the minute: `20 min`, `2 h`, `1 h 5 min`, `3 j 4 h`."""
    minutes = round(seconds / 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    parts = [f"{n} {unit}" for n, unit in ((days, "j"), (hours, "h"), (minutes, "min")) if n]
    return " ".join(parts[:2]) or "0 min"


def _stopped(c: CardEntry, since: str, now: str, silent: bool = False) -> str:
    """The question the core asks the Director of a card stalled for good: that it stopped, and what he may do."""
    ago = round(seconds(since, now) / 60)
    what = "travaille sans un mot" if silent else "est arrêtée"
    return (
        f"La carte {c.id} « {c.title} » {what} depuis {since} (il y a {ago} min) et le task steward n'a pas pu la relancer. "
        "Que faire : la relancer, la déplacer, ou la fermer ?"
    )


def archiving(c: CardEntry, outcome: str, pruning: bool) -> str:
    """What the archivist is told of a card that stayed at a final state: the data (the card, its state and since when, delivered or
    closed, whether the instance asks to prune) and where to read it; what to do is its agent's instructions (ADR 0055, D6)."""
    how = "livrée" if outcome == "success" else "fermée sans être livrée"
    head = f"La carte {c.id} « {c.title} » est {how} : elle est restée à l'état `{c.state}` depuis {c.state_at}."
    ask = " L'instance demande l'élagage de ses artefacts (`[archive] prune`)." if pruning else ""
    return f"{head}{ask} Relis-la : `debussy card show --id {c.id}`."


def waits_for_the_director(word: str, failure: str) -> bool:
    """Whether a card waits for the Director, from its activity (ADR 0023): it `asks` an answer, `awaits` a verdict, or `failed` with a
    `failure` (its handler's run was stopped for a tool it lacks; no other failure is his). The one rule of « what waits for you »: the
    sidebar's badge, a board's header and a card's page all count by it."""
    return word in ("asks", "awaits") or (word == "failed" and bool(failure))


def split_counts(pieces: Iterable[tuple[str, str]]) -> tuple[int, int, int]:
    """What a split's bar says (ADR 0069), from its sub-cards not archived, each as (its outcome, its activity word): how many are done
    (at an end state, whatever its outcome: a closed card counts), how many in all, and how many wait for the Director (`asks` or
    `awaits`). An archived sub-card is left out by the caller: it is out of the split's counts."""
    seen = list(pieces)
    return sum(1 for o, _ in seen if o), len(seen), sum(1 for _, w in seen if w in ("asks", "awaits"))


def split_drawn(mother_open: bool, members: Iterable[int], read: Container[int]) -> bool:
    """Whether a board draws a split (ADR 0069): its parent card is neither archived nor at an end state (`mother_open`), and one of its
    sub-cards (`members`, not archived) is among the cards read."""
    return mother_open and any(m in read for m in members)


def grouped(on_path: bool, ended: bool) -> bool:
    """Whether a sub-card of a drawn split is shown in its group (ADR 0069): it stands on its type's path and not at an end state; the
    others are drawn as any card."""
    return on_path and not ended

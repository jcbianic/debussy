"""model: the words and the pure rules of the Board brick. Nothing here touches a file, a process or the ledger.

What a board's file declares (`Definition`: the cycle of its cards and of its lanes, their states, its card types, its columns, its
routines), the fold of a journal into a card's facts (`fold`), the activity rule (`activity`) and the checks of what a request names
(`checked_id`, `checked_state`…). The file's grammar and its reader are `grammar`'s; what the board tells its agents is `prompts`'s."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal, Protocol

from debussy.kernel.clock import seconds
from debussy.kernel.errors import DomainError, invalid, not_found, refused

ID_MAX = 40
ID = re.compile(rf"[a-z0-9][a-z0-9._-]{{0,{ID_MAX - 1}}}")  # a board: its file's name, `board:<id>` as an owner
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")  # a board's repository, owner/name (like the instance's Product)
LOGIN = re.compile(r"@me|[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")  # an issue group's assignee: a GitHub login, or the one gh runs as
EVERY = re.compile(r"(\d{1,4})([mhd])")  # a routine's interval: a number, then m (minutes), h (hours) or d (days)
EVERY_UNIT = {"m": 1, "h": 60, "d": 24 * 60}  # in minutes
EVERY_MAX = 7 * 24 * 60  # a routine's interval, in minutes: a week at most (a minute at least)
ROUTINE_QUOTAS = ("ok", "warn")  # the levels of the account's quota a routine may ask at worst (`bad` would ask for nothing)
CAPACITY_MAX = 99  # the most a board's capacity may be (`SetCapacity`), so the most places a routine may ask
ISSUE_STATES = {"open": "ouvertes", "closed": "fermées", "all": "ouvertes ou fermées"}  # an issue group's state, in words
WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")  # a state, a column, an artifact type, a decision, an option (a card's word)
OTHERS = "Autres artefacts"  # the group of the artifacts no state asks for, when the others are filed by stage
LANE_BRANCH = "lane"  # the prefix of a lane's branch when its type names none: `lane/<id>`
LABEL_MAX = 60
MASTER_ROLE = "board-master"
AUTHOR_ROLE = "board-author"  # the session that writes a new board's file, in the instance's repository
ORCHESTRATOR_ROLE = "card-orchestrator"  # the session a card of the board owns, started with it
LANE_ORCHESTRATOR_ROLE = "lane-orchestrator"  # the session a lane owns (ADR 0024, D4)
ROLE = re.compile(r"[a-z][a-z0-9-]{0,31}")  # a role's name, as the Agent brick has it
CORE_AGENTS = (
    MASTER_ROLE,
    AUTHOR_ROLE,
    ORCHESTRATOR_ROLE,
    LANE_ORCHESTRATOR_ROLE,
)  # the agents the core declares for a board's assignments
NAME_AN_AGENT = 'nommez un agent : {key} = "<id>", déclaré dans [agents.<id>] ou dans agents/<id>.toml de l\'instance'
DIRECTOR_ONLY = "director"  # a decision's or a journal kind's `by`: the Director only
SESSION_ONLY = "session"  # a journal kind's `by`: a session only
CORE_KINDS = (
    "created",
    "type",
    "state",
    "archived",
    "unarchived",
    "artifact",
    "decision",
    "reply",
    "comment",
    "progress",
)  # the kinds the Card brick writes itself
AWAITS, FAILED = "awaits", "failed"  # the two activities of a card its board puts in order (`[activity] first`, ADR 0023)
LATE_MAX = 7 * 24 * 60  # `[activity] late`, in minutes: a week at most

# the words of an activity, what a card is doing now (ADR 0023, D1)
type ActivityWord = Literal["done", "awaits", "failed", "running", "queued", "unstarted", "idle", "manual"]

FORMS = ("file", "questionnaire", "link", "captures")  # an artifact type's `form`
OUTCOMES = ("success", "failure")  # how an end state ends a card (`end`, ADR 0030)

# A board's look, to tell it apart at a glance: its icon, a name of Lucide's (the icons the console draws), and its colour, a tint every
# skin of the console defines. Closed lists, like the rest of the grammar: a name out of them is a mistake refused, not a blank drawn.
ICONS = (
    *("kanban", "rocket", "package", "truck", "ship", "target", "flag", "trophy", "zap"),
    *("lightbulb", "sparkles", "puzzle", "gem"),
    *("code", "bug", "wrench", "hammer", "git-pull-request", "server", "database", "cloud", "layers", "shield", "lock"),
    *("flask-conical", "microscope", "search", "compass", "map", "globe"),
    *("book-open", "file-text", "feather", "pen-tool", "palette", "image"),
    *("users", "heart", "star", "megaphone", "message-circle", "headphones", "inbox"),
    *("calendar", "chart-line", "coins", "briefcase", "scale", "leaf", "music"),
)
DEFAULT_ICON = ICONS[0]
COLORS = ("red", "orange", "yellow", "green", "teal", "blue", "violet", "pink")


# ------------------------------------------------------------------------------------------------------------------ conditions


@dataclass(frozen=True)
class Deposited:
    """`{ artifact = "<type>" }`: an artifact of that type was deposited on the card."""

    type: str


@dataclass(frozen=True)
class Decided:
    """`{ decision = "<id>" }`: that decision is green and fresh."""

    decision: str


@dataclass(frozen=True)
class AllCards:
    """`{ cards = "<state>" }`, or a list: every card of the lane (not archived) is at one of these states of the board's cards. A
    lane's condition only, true when it has no card."""

    states: tuple[str, ...]


@dataclass(frozen=True)
class AllLanes:
    """`{ lanes = "<state>" }`, or a list: every lane (not archived) that lands in this one is at one of these states of lanes. A
    lane's condition only, true when none lands in it."""

    states: tuple[str, ...]


type Condition = Deposited | Decided | AllCards | AllLanes


@dataclass(frozen=True)
class Line:
    """A line of a card's journal as the board reads it: its place in the journal, its kind and, for a line that answers another, the
    place of the line it names (`to`; 0: none)."""

    id: int
    kind: str
    to: int = 0


@dataclass(frozen=True)
class Facts:
    """What a board reads of a card or a lane, gathered by its brick from its journal: where it is, its type, the place in the journal of the last deposit
    of each type of artifact, the last decision taken of each (its option, its place), and the lines it was given, in order (the whole
    journal when a card is read, the kinds a board reads on its page: `weighed`). The journal's order, not the clock's."""

    state: str = ""
    deposits: dict[str, int] = field(default_factory=dict)
    decisions: dict[str, tuple[str, int]] = field(default_factory=dict)
    type: str = ""  # its card type (a lane's, for a lane); empty: the board's first
    lines: tuple[Line, ...] = ()
    cards: tuple[str, ...] = ()  # a lane's: the state of each of its cards, not archived; empty for a card
    lanes: tuple[str, ...] = ()  # a lane's: the state of each lane, not archived, that lands in it; empty for a card


class Journaled(Protocol):
    """A line of a journal as `fold` reads it, whichever brick keeps the journal: its place in it (None: not placed yet), its kind
    and its data."""

    @property
    def id(self) -> int | None: ...
    @property
    def kind(self) -> str: ...
    @property
    def data(self) -> Mapping[str, str]: ...


def fold(lines: Iterable[Journaled]) -> tuple[dict[str, int], dict[str, tuple[str, int]]]:
    """What a board reads of a journal, in its order: the place of the last deposit of each type of artifact (a line of kind `artifact`,
    its data's `type`), and the last decision taken of each (a line of kind `decision`: its data's `decision`, `option`), with its place.
    A line not yet placed in the journal is left out. They are `Facts.deposits` and `Facts.decisions`."""
    deposits: dict[str, int] = {}
    decisions: dict[str, tuple[str, int]] = {}
    for e in lines:
        if e.id is None:
            continue
        if e.kind == "artifact":
            deposits[e.data["type"]] = e.id
        elif e.kind == "decision":
            decisions[e.data["decision"]] = (e.data["option"], e.id)
    return deposits, decisions


# ------------------------------------------------------------------------------------------------------------------ the board


@dataclass(frozen=True)
class State:
    id: str
    label: str
    sources: tuple[str, ...] | None = None  # `from`: the states a card may come from; None: any
    when: tuple[Condition, ...] = ()  # what must hold to enter, all of it
    end: str = ""  # an end state, a card there is done: "success" or "failure" (OUTCOMES); "": none
    fold: bool = False  # the console shows its cards folded to a line by default
    master: str = ""  # the role of its stage master, the agent told each card that enters it (ADR 0040); "": none
    master_after: int = (
        0  # minutes a card must have stayed in the state before its stage master is told (ADR 0040, D3 amended); 0: on entry
    )


@dataclass(frozen=True)
class Column:
    id: str
    label: str
    states: tuple[str, ...]


@dataclass(frozen=True)
class ArtifactType:
    id: str
    label: str
    group: str = ""  # the category the console files it under, with the others of the same group; empty: none
    form: str = "file"  # FORMS: a file shown as it is, a questionnaire the Director answers question by question, a link, or captures (a proof plan, then screenshots)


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
class JournalKind:
    id: str
    label: str
    by: str = ""  # DIRECTOR_ONLY, SESSION_ONLY, or "": either
    answers: str = ""  # the kind of its type it answers (ADR 0024, D13): its lines name the line they answer; empty: it answers none


@dataclass(frozen=True)
class CardType:
    """What a card of this type carries (its types of artifact, its decisions, the kinds of line of its journal, its orchestrator) and
    where it goes: its path among the board's states, in their order, and the `from` it gives some of them in place of the board's.
    A lane type has the same shape (ADR 0024, D3), with the two keys that are a lane's only: `branch` and `wake`."""

    id: str
    label: str
    artifacts: tuple[ArtifactType, ...] = ()
    decisions: tuple[Decision, ...] = ()
    journal: tuple[JournalKind, ...] = ()
    orchestrator: str | None = None  # the role of its cards' orchestrator; None: its cards are given none
    states: tuple[str, ...] = ()  # its path; empty: every state (a card off its type, moved by the board alone)
    sources: tuple[tuple[str, tuple[str, ...]], ...] = ()  # (state, from) its own; the others keep the board's, kept to its path
    branch: str = ""  # a lane type's: the prefix of its lanes' branch (`<branch>/<id>`); empty for a card type
    wake: tuple[str, ...] = ()  # a lane type's: the states of cards that wake its orchestrator; empty: every state

    def artifact(self, id: str) -> ArtifactType | None:
        return next((a for a in self.artifacts if a.id == id), None)

    def decision(self, id: str) -> Decision | None:
        return next((x for x in self.decisions if x.id == id), None)

    def kind(self, id: str) -> JournalKind | None:
        return next((k for k in self.journal if k.id == id), None)

    def answering(self, id: str) -> tuple[JournalKind, ...]:
        """The kinds that answer the kind `id`, in the order the type declares them."""
        return tuple(k for k in self.journal if k.answers == id)

    def answered(self, f: Facts) -> set[tuple[int, str]]:
        """The lines of the card already answered, each as (its place, its kind): those a line of a kind that answers it names (`to`)."""
        return {(x.to, k.answers) for x in f.lines if x.to and (k := self.kind(x.kind)) is not None and k.answers}


OFF = CardType("", "hors type")  # the type of a card whose board no longer declares its own: it carries nothing, moves by the board alone


@dataclass(frozen=True)
class IssueGroup:
    """Issues of the board's repository a card may be armed from, by their filters: their state (`ISSUE_STATES`), whom they are
    assigned to (a login, or `@me`; empty: anyone) and their milestone (its title; empty: any). Kept by the ledger, never by the board's
    file; GitHub reads the issues, the core keeps none."""

    id: str
    label: str
    state: str = "open"
    assignee: str = ""
    milestone: str = ""
    status: str = (
        ""  # a status on a GitHub Project (its column); empty: none. What the arming dialog first shows: a choice, not a filter of the read
    )


@dataclass(frozen=True)
class IssueProject:
    """An issue's place on a GitHub Project: the project's title and the issue's status there (its column; empty: none)."""

    project: str
    status: str = ""


@dataclass(frozen=True)
class Issue:
    """An issue as GitHub tells it, when it is read: its number in its repository, its title and text, its address, whether it is open,
    whom it is assigned to, its milestone and labels, when it last changed."""

    number: int
    title: str
    url: str = ""
    body: str = ""
    state: str = "open"  # open | closed
    assignees: tuple[str, ...] = ()
    milestone: str = ""
    labels: tuple[str, ...] = ()
    updated_at: str = ""
    projects: tuple[IssueProject, ...] = ()


PULL_URL = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/pull/\d+(?:[/?#]\S*)?")


def is_pull(url: str) -> bool:
    """Whether `url` is the address of a pull request of GitHub: the one rule that says a link is a pull request."""
    return PULL_URL.fullmatch(url) is not None


@dataclass(frozen=True)
class Pull:
    """A pull request as GitHub tells it, when it is read: whether it is open, merged or closed, and its title."""

    state: str  # open | merged | closed
    title: str = ""


@dataclass(frozen=True)
class Waiting:
    """A line of a card's journal that waits for its answer (ADR 0024, D13): the line, its kind, and the kinds that answer it."""

    line: Line
    kind: JournalKind
    answering: tuple[JournalKind, ...]

    @property
    def directors(self) -> tuple[JournalKind, ...]:
        """The kinds the Director may write to answer it: when there is one, the line waits for him."""
        return tuple(k for k in self.answering if may_write(k, "director"))

    @property
    def by(self) -> str:
        """Who may write the answer: `DIRECTOR_ONLY`, `SESSION_ONLY`, or "" (the Director or a session)."""
        kinds = {k.by for k in self.answering}
        return kinds.pop() if len(kinds) == 1 else ""


@dataclass(frozen=True)
class Works:
    """What a card tells its board of the agent that makes it move forward and of its sessions, for its activity (`Activity.doing`):
    whether its type gives it an orchestrator (`orchestrated`), that orchestrator's status (`orchestrator_status`; empty: it has none)
    and when its last run started and ended (empty: none, or still going), how many of its sessions, or of their trees, are in a run
    (`active`), and its place in its board's queue (`turn`; 0: it waits for none)."""

    orchestrated: bool = False
    orchestrator_status: str = ""
    started_at: str = ""
    ended_at: str = ""
    active: int = 0
    turn: int = 0


@dataclass(frozen=True)
class Doing:
    """What a card is doing now: its activity (`word`), since when (a stamp) and whether it has awaited the Director longer than its
    board allows (`late`)."""

    word: ActivityWord
    since: str
    late: bool = False


@dataclass(frozen=True)
class Activity:
    """How the board weighs its cards' activity (ADR 0023): which comes `first` when a card awaits the Director and its orchestrator
    failed (`AWAITS` or `FAILED`), and after how many minutes a card awaiting the Director is `late` (0: never). `doing` weighs a
    card by them: the weighing is the board's, not its cycle's (ADR 0024, D14)."""

    first: str = AWAITS
    late: int = 0

    def doing(
        self,
        *,
        end: bool,
        works: Works,
        on: Sequence[Sequence[str]],
        lines: Sequence[int],
        deposits: Mapping[str, int],
        at: Mapping[int, str],
        entered: str,
        now: str,
    ) -> Doing:
        """What a card is doing now (`activity`), since when and whether it is late at `now`. `end`: it is at an end state of its
        cycle. It awaits the Director for each decision only he takes (`on`: the artifact types it is taken on, one list a decision)
        and each waiting line he may answer (`lines`: its place in the journal); `awaiting_since` dates the wait from `deposits`
        and `at`. A wait is `late` once it has lasted this board's `late` minutes. `entered`: when it entered its state, what an
        activity with no date of its own is since."""
        waits = bool(on or lines)
        awaiting = awaiting_since(on, deposits, at, entered, lines)
        word = activity(
            end=end,
            awaits=waits,
            failed_first=self.first == FAILED,
            orchestrated=works.orchestrated,
            orchestrator=works.orchestrator_status,
            active=works.active,
            turn=works.turn,
        )
        rested = works.ended_at or works.started_at
        since = {"awaits": awaiting, "failed": rested, "idle": rested, "queued": rested}
        return Doing(word, since.get(word) or entered, waits and bool(self.late) and minutes(awaiting, now) >= self.late)


@dataclass(frozen=True)
class Edge:
    """A `from` of the board's graph (`Cycle.workflow`): a card may go `source` → `target`; `types`: the card types that may; `back`:
    it goes back in the declaration order."""

    source: str
    target: str
    types: tuple[str, ...]
    back: bool


def state_lines(text: str) -> list[int]:
    """The line (from 1) of each `[[states]]` header of a definition's text, in order: where an editor puts its cursor for a state."""
    return [text.count("\n", 0, m.start()) + 1 for m in re.finditer(r"^[ \t]*\[\[states\]\]", text, re.M)]


@dataclass(frozen=True)
class Cycle:
    """The life cycle of a board's cards (`Definition.cards`), or of its lanes (`Definition.lanes`, one step higher: the same rules,
    `noun` saying which): its states, in order, the one a card is born in, those where it is done
    (its end states, `State.end`), and its card types (what a card of each carries, and its path; none: the board takes no card). Its
    rules judge a card on its facts: where a new card of a type is born (`birth`), which state it may enter (`admit`, `moves`; a stray,
    off its type's path, may enter any of it), which type it may take (`retype`, `retypes`), the decisions it awaits and may be given
    (`awaited`, `allow`), the kinds of line its journal takes (`writable`, `allow_write`) and the lines of it that wait for an answer
    (`waiting`)."""

    name: str  # the board's name, which its refusals name
    states: tuple[State, ...]
    start: str
    types: tuple[CardType, ...] = ()
    noun: str = "carte"  # what it is the cycle of, which its refusals say: "carte" or "lane"

    def state(self, id: str) -> State | None:
        return next((s for s in self.states if s.id == id), None)

    def type(self, id: str) -> CardType | None:
        """A card type by its id; "" is the first, the default (None when the board declares none)."""
        if not id:
            return self.types[0] if self.types else None
        return next((t for t in self.types if t.id == id), None)

    def type_of(self, f: Facts) -> CardType:
        """A card's type: its own, or `OFF` when the board no longer declares it (the card moves by the board alone)."""
        return self.type(f.type) or OFF

    def birth(self, t: CardType) -> str:
        """Where a new card of type `t` is born: the board's first state if it is on its path, its path's first otherwise."""
        return self.start if not t.states or self.start in t.states else t.states[0]

    def on_path(self, t: CardType, state: str) -> bool:
        """Whether `state` is a state of the board on the path of `t` (every state, for a card off its type)."""
        return self.state(state) is not None and (not t.states or state in t.states)

    def sources(self, t: CardType, s: State) -> tuple[str, ...] | None:
        """Whence a card of type `t` may enter `s`: its type's `from` for it, else the board's kept to its path; None: from anywhere."""
        own = dict(t.sources)
        if s.id in own:
            return own[s.id]
        return None if s.sources is None else tuple(x for x in s.sources if not t.states or x in t.states)

    def staged(self, t: CardType) -> tuple[ArtifactType, ...]:
        """The artifacts of type `t` filed by stage, unless its board files them (`group`): a type with no `group` goes to the stage
        where it is deposited, the state of its path that comes before the one whose entry asks for it (a deposit, or a decision taken
        on it), under that state's label, in the order of the path, before the types the board files. A type no entry asks for goes
        last, under « Autres artefacts »; when no entry asks for any, nothing is staged and the board's order stays."""
        path = [s for s in self.states if self.on_path(t, s.id)]

        def asked(c: Condition, a: ArtifactType) -> bool:
            if isinstance(c, Deposited):
                return c.type == a.id
            x = t.decision(c.decision) if isinstance(c, Decided) else None
            return x is not None and a.id in x.on

        def stage(a: ArtifactType) -> int | None:
            i = next((i for i, s in enumerate(path) if any(asked(c, a) for c in s.when)), None)
            return None if i is None else max(i - 1, 0)

        at = {a.id: stage(a) for a in t.artifacts if not a.group}
        if all(i is None for i in at.values()):
            return t.artifacts
        filed = [a if a.group else replace(a, group=OTHERS if at[a.id] is None else path[at[a.id] or 0].label) for a in t.artifacts]
        rank = {a.id: (0, at[a.id] or 0) if at.get(a.id) is not None else (2 if a.id in at else 1, 0) for a in t.artifacts}
        return tuple(sorted(filed, key=lambda a: rank[a.id]))

    def describe(self, c: Condition) -> str:
        """A condition in words, for a person (and for the orchestrator): `un artefact « Le cadrage »`."""
        match c:
            case Deposited(type=a):
                found = next((x for t in self.types if (x := t.artifact(a))), None)
                return f"un artefact « {found.label if found else a} »"
            case Decided(decision=x):
                dx = next((y for t in self.types if (y := t.decision(x))), None)
                return f"une décision verte « {dx.label if dx else x} »"
            case AllCards(states=ss):
                return f"toutes ses cartes à l'un de ces états : {', '.join(ss)}"
            case AllLanes(states=ss):
                return f"toutes les lanes qui y atterrissent à l'un de ces états : {', '.join(ss)}"

    def workflow(self) -> tuple[dict[str, int], tuple[Edge, ...]]:
        """The states as a graph, for a person to read: each state's rank (its column, the longest way to it along the `from` that
        look forward in the declaration order; a state nothing leads to stands one past the one declared before it) and the edges,
        each with the card types that may take it (the board's `from` and those a type gives its own). A `from` that looks back
        (a source declared at or after its target) is a `back` edge, which does not rank."""
        order = {s.id: i for i, s in enumerate(self.states)}
        found: dict[tuple[str, str], list[str]] = {}
        for s in self.states:
            for src in s.sources or ():
                found.setdefault((src, s.id), [])
            for t in self.types:
                if self.on_path(t, s.id):
                    for src in self.sources(t, s) or ():
                        types = found.setdefault((src, s.id), [])
                        if t.id not in types:
                            types.append(t.id)
        ranks: dict[str, int] = {}
        for i, s in enumerate(self.states):
            ahead = [ranks[a] + 1 for (a, b) in found if b == s.id and order[a] < i]
            ranks[s.id] = max(ahead) if ahead else ranks[self.states[i - 1].id] + 1 if i else 0
        return ranks, tuple(Edge(a, b, tuple(types), order[a] >= order[b]) for (a, b), types in found.items())

    def admit(self, f: Facts, to: str) -> None:
        """A card with these facts may enter `to`, or the refusal says why: `to` is not a state of the board, the card may not come
        from where it is, or what it takes to enter does not hold."""
        s = self.state(to)
        if s is None:
            raise invalid("STATE", f"le board « {self.name} » n'a pas d'état {to!r} : {', '.join(x.id for x in self.states)}")
        t = self.type_of(f)
        if not self.on_path(t, to):
            raise refused("PATH", f"une {self.noun} « {t.label} » ne passe pas par {to} : son chemin est {' → '.join(t.states)}")
        if why := self._whence(t, f.state, s):
            raise refused("FROM", why)
        if missing := [self.describe(c) for c in s.when if not holds(t, c, f)]:
            raise refused("CONDITION", f"pour entrer dans {to}, il faut {' et '.join(missing)}")

    def _whence(self, t: CardType, state: str, s: State) -> str:
        """Why a card of type `t` at `state` may not come to `s` by its `from` (empty: it may). A stray (at a state off its type's path,
        or that the board does not declare, or none) may enter any state of its path: `from` holds only for a card on its path."""
        sources = self.sources(t, s)
        if sources is None or state in sources or not self.on_path(t, state):
            return ""
        return f"on n'entre dans {s.id} que depuis {', '.join(sources) or 'aucun état'}, pas depuis {state}"

    def retype(self, f: Facts, to: str) -> CardType:
        """The type a card with these facts may take, or the refusal says why: the board declares `to`, and its path holds the card's
        state. A card off its type (its own no longer declared) may take any."""
        t = self.type(to) if to else None
        if t is None:
            raise invalid(
                "TYPE", f"le board « {self.name} » n'a pas de type de {self.noun} {to!r} : {', '.join(x.id for x in self.types) or 'aucun'}"
            )
        if self.type_of(f) is not OFF and not (t.states == () or f.state in t.states):
            able = [x.id for x in self.types if (not x.states or f.state in x.states) and x.id != f.type]
            raise refused(
                "PATH",
                f"une {self.noun} « {t.label} » ne passe pas par {f.state} : depuis {f.state}, une {self.noun} peut devenir {', '.join(able) or 'aucun autre type'}",
            )
        return t

    def retypes(self, f: Facts) -> tuple[tuple[CardType, str], ...]:
        """Each type of the board but the card's, with why the card may not take it now (empty: it may): `retype`, asked of each."""
        found: list[tuple[CardType, str]] = []
        for t in self.types:
            if t.id == self.type_of(f).id:
                continue
            try:
                self.retype(f, t.id)
            except DomainError as e:
                found.append((t, e.why))
            else:
                found.append((t, ""))
        return tuple(found)

    def outcome(self, state: str) -> str:
        """How a card at `state` has finished, as its board says: "success", "failure", or "" (in progress)."""
        s = self.state(state)
        return s.end if s is not None else ""

    def moves(self, f: Facts) -> tuple[tuple[State, str], ...]:
        """Each state of the board but the card's, with why the card may not enter it now (empty: it may): `admit`, asked of each."""
        found: list[tuple[State, str]] = []
        for s in self.states:
            if s.id == f.state:
                continue
            try:
                self.admit(f, s.id)
            except DomainError as e:
                found.append((s, e.why))
            else:
                found.append((s, ""))
        return tuple(found)

    def awaited(self, f: Facts) -> tuple[Decision, ...]:
        """The decisions a card awaits: of its type, asked by a condition of a state it may come to (by `from`), the artifacts they are
        on deposited, and none taken since their last deposit. In the order its type declares them."""
        t = self.type_of(f)
        asked = {
            c.decision
            for s in self.states
            if s.id != f.state and self.on_path(t, s.id) and not self._whence(t, f.state, s)
            for c in s.when
            if isinstance(c, Decided)
        }
        found: list[Decision] = []
        for x in t.decisions:
            if x.id not in asked or any(a not in f.deposits for a in x.on):
                continue
            last = f.decisions.get(x.id)
            if last is None or last[1] < max((f.deposits[a] for a in x.on), default=0):
                found.append(x)
        return tuple(found)

    def allow(self, f: Facts, decision: str, option: str, note: str, director: bool) -> tuple[Decision, Option]:
        """A decision the card may be given, or the refusal says why: its type declares it and the option, the note it asks for is
        there, the artifacts it is on were deposited, and `by = "director"` is taken by the Director (`director`: the caller is)."""
        t = self.type_of(f)
        x = t.decision(decision)
        if x is None:
            known = ", ".join(y.id for y in t.decisions) or "aucune"
            raise invalid("DECISION", f"le type « {t.label} » n'a pas de décision {decision!r} : {known}")
        o = x.option(option)
        if o is None:
            raise invalid("OPTION", f"la décision « {x.label} » n'a pas d'option {option!r} : {', '.join(y.id for y in x.options)}")
        if o.note and not note.strip():
            raise invalid("NOTE", f"« {o.label} » se prend avec une note : ce qui ne va pas, pour l'orchestrateur")
        if x.by == DIRECTOR_ONLY and not director:
            raise refused("DIRECTOR_ONLY", f"la décision « {x.label} » est prise par le Directeur seul")
        if missing := [a for a in x.on if a not in f.deposits]:
            labels = ", ".join(f"« {a.label} »" for a in t.artifacts if a.id in missing)
            raise refused("NO_ARTIFACT", f"la décision « {x.label} » se prend sur {labels} : pas encore déposé")
        return x, o

    def writable(self, f: Facts, author: str) -> tuple[JournalKind, ...]:
        """The kinds of line a caller of this kind may write to the card's journal on its own, in the order its type declares them: a
        kind that answers another names the line it answers (`waiting` says which, and with what the Director may answer it)."""
        return tuple(k for k in self.type_of(f).journal if may_write(k, author) and not k.answers)

    def allow_write(self, f: Facts, kind: str, author: str, to: int = 0) -> JournalKind:
        """A kind of line the card's journal takes from this author, or the refusal says why: its type declares it (the core's own
        kinds are its verbs'), its `by` lets this author write it, and `to` (the place of a line) is given when the kind answers one,
        names a line of the journal (else not found) of the kind it answers (else invalid) that is not yet answered (else refused), and
        is given for no other kind."""
        t = self.type_of(f)
        k = t.kind(kind)
        if k is None:
            known = ", ".join(x.id for x in t.journal) or "aucun"
            raise invalid("KIND", f"le journal d'une {self.noun} « {t.label} » ne prend pas de ligne {kind!r} : {known}")
        if not may_write(k, author):
            who = "le Directeur" if k.by == DIRECTOR_ONLY else "une session"
            raise refused("NOT_YOURS", f"une ligne « {k.label} » s'écrit par {who} seulement")
        asked = t.kind(k.answers)
        if asked is None:
            if to:
                raise invalid("TO", f"une ligne « {k.label} » ne répond à rien : pas de --to")
            return k
        places = ", ".join(str(w.line.id) for w in self.waiting(f) if w.kind.id == asked.id)
        waits = f" (celles qui attendent : {places})" if places else " (aucune n'attend)"
        if not to:
            raise invalid("TO", f"une ligne « {k.label} » répond à une ligne « {asked.label} » du journal : --to en donne la place{waits}")
        line = next((x for x in f.lines if x.id == to), None)
        if line is None:
            raise not_found("TO", f"le journal n'a pas de ligne {to}{waits}")
        if line.kind != asked.id:
            raise invalid("TO", f"la ligne {to} n'est pas une ligne « {asked.label} »{waits}")
        if (to, asked.id) in t.answered(f):
            raise refused("ANSWERED", f"la ligne {to} « {asked.label} » a déjà sa réponse{waits}")
        return k

    def waiting(self, f: Facts) -> tuple[Waiting, ...]:
        """The lines of the card's journal that wait for an answer (ADR 0024, D13): those of a kind that another kind of its type answers,
        until a line of such a kind names them. In the journal's order. The core knows only this form, never what a line asks."""
        t = self.type_of(f)
        done = t.answered(f)
        found: list[Waiting] = []
        for x in f.lines:
            k = t.kind(x.kind)
            if k is not None and (x.id, k.id) not in done and (answering := t.answering(k.id)):
                found.append(Waiting(x, k, answering))
        return tuple(found)

    @property
    def weighed(self) -> tuple[str, ...]:
        """The kinds of line of its types that take part in an answer, whether they answer or are answered, sorted: what a card's
        journal is read for, besides the core's own kinds, to know what waits."""
        return tuple(sorted({x for t in self.types for k in t.journal if k.answers for x in (k.id, k.answers)}))


@dataclass(frozen=True)
class Routine:
    """A card the board opens by itself (ADR 0041): `every` minutes apart, of `type` (empty: the board's first), with this `title` and
    `brief`, when the conditions hold: the account's `quota` at worst this level, at least `places` places left (empty, 0: no condition)."""

    id: str
    label: str
    every: int
    title: str
    type: str = ""
    brief: str = ""
    quota: str = ""
    places: int = 0


@dataclass(frozen=True)
class Definition:
    """A board as its file declares it, checked whole: the cycle of its cards (`cards`: its states, the one a card is born in, its end
    states, its card types, the implicit one when the file gives none), its `columns`, always filled (a column per state when the file
    gives none), how it weighs its cards' `activity` (the board's, not a cycle's: ADR 0024, D14) and the cycle of its `lanes` (empty when
    the file has no `lanes`: the board opens none)."""

    name: str
    cards: Cycle
    columns: tuple[Column, ...]
    description: str = ""
    master: str = MASTER_ROLE  # the role of its master
    repository: str = ""  # owner/name; empty: the instance's Product
    icon: str = DEFAULT_ICON
    color: str = ""  # empty: none
    activity: Activity = field(default_factory=Activity)
    agents: tuple[tuple[str, dict[str, Any]], ...] = ()  # the agents it declares for its assignments, as their tables say them: read as
    # agents by the Agent brick's grammar (`rules.declared`), each completing the instance's and the core's of its id
    lanes: Cycle = field(default_factory=lambda: Cycle("", (), "", noun="lane"))
    routines: tuple[Routine, ...] = ()

    def agent(self, id: str) -> dict[str, Any] | None:
        """The table in which the board declares the agent `id`, None when it declares nothing of it."""
        return next((r for i, r in self.agents if i == id), None)


# ------------------------------------------------------------------------------------------------------------------ the rules


def activity(
    *, end: bool, awaits: bool, failed_first: bool, orchestrated: bool, orchestrator: str, active: int, turn: int = 0
) -> ActivityWord:
    """What a card is doing now, the first that holds (ADR 0023): `done` at an end state of its board; then `awaits` (a decision the
    Director alone takes, or a waiting line he may answer: ADR 0024, D13) and `failed` (its orchestrator failed or was lost), in the
    order its board says; `running` when one of its sessions or of their trees is in a run (`active`); `queued` when it waits its turn (`turn`, its place in
    the line: its board is full, or its state), or when a soft gate holds its orchestrator; `unstarted` when its type gives
    it an orchestrator it does not have; `idle` when its orchestrator rests; `manual` when its type gives it none. `orchestrator` is
    its orchestrator's status, empty when it has none."""
    if end:
        return "done"
    pair: list[tuple[ActivityWord, bool]] = [("awaits", awaits), ("failed", orchestrator in ("failed", "lost"))]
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
    the artifacts it is taken on (`default`, the card's entry in its state, for a decision on none); for each waiting line (`lines`), when it
    was written. `deposits` and `lines` are journal places, `at` their stamps; a line `at` does not hold is left out."""
    since = [max((at[deposits[a]] for a in x), default=default) for x in on]
    return min([*since, *(at[n] for n in lines if n in at)], default="")


def minutes(since: str, now: str) -> float:
    """The minutes from one of the ledger's stamps to another."""
    return seconds(since, now) / 60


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


def checked_group(id: str, label: str = "", state: str = "open", assignee: str = "", milestone: str = "", status: str = "") -> IssueGroup:
    """An issue group as a caller set it, trimmed, or refused: its id a word, its label one line (default: the id), its state one of
    `ISSUE_STATES`, its assignee a GitHub login or @me (empty: anyone), its milestone one line (empty: any),
    its status one line (empty: none)."""
    id, label, assignee, milestone = id.strip(), label.strip() or id.strip(), assignee.strip(), milestone.strip()
    status = status.strip()
    if not WORD.fullmatch(id):
        raise invalid("GROUP", f"id de groupe invalide {id!r} : un mot, minuscules, chiffres, _ - (40 au plus)")
    if len(label) > LABEL_MAX or "\n" in label:
        raise invalid("LABEL", f"le libellé d'un groupe : une ligne, {LABEL_MAX} caractères au plus")
    if state not in ISSUE_STATES:
        raise invalid("STATE", f"l'état des issues d'un groupe : {', '.join(ISSUE_STATES)}, pas {state!r}")
    if assignee and not LOGIN.fullmatch(assignee):
        raise invalid("ASSIGNEE", f"un login GitHub, ou @me (vide : n'importe qui), pas {assignee!r}")
    if len(milestone) > LABEL_MAX * 2 or "\n" in milestone:
        raise invalid("MILESTONE", f"le titre d'un milestone : une ligne, {LABEL_MAX * 2} caractères au plus")
    if len(status) > LABEL_MAX or "\n" in status:
        raise invalid("STATUS", f"le statut d'une issue sur son projet : une ligne, {LABEL_MAX} caractères au plus")
    return IssueGroup(id, label, state, assignee, milestone, status)


def statuses(issues: tuple[Issue, ...]) -> list[str]:
    """The statuses the issues have on their projects, each once, in the order they are met: what the arming dialog may filter on."""
    return list(dict.fromkeys(p.status for i in issues for p in i.projects if p.status))


def criteria(g: IssueGroup) -> str:
    """An issue group's criteria in words, for a person: `ouvertes · assignées à octocat · milestone « v5 »`."""
    who = {"": "", "@me": "assignées à vous (@me)"}.get(g.assignee, f"assignées à {g.assignee}")
    return " · ".join(
        x
        for x in (
            ISSUE_STATES[g.state],
            who,
            f"milestone « {g.milestone} »" if g.milestone else "",
            f"statut « {g.status} »" if g.status else "",
        )
        if x
    )


def issue_ref(repository: str, number: int) -> str:
    """An issue's reference, what a card armed from it keeps: `owner/name#12`."""
    return f"{repository}#{number}"


def green(x: Decision, f: Facts) -> bool:
    """The decision is green and fresh: its last option taken is green, and it was taken after the last deposit of each artifact it is
    on."""
    last = f.decisions.get(x.id)
    if last is None:
        return False
    option, at = last
    o = x.option(option)
    return o is not None and o.green and all(f.deposits.get(a, 0) < at for a in x.on)


def holds(t: CardType, c: Condition, f: Facts) -> bool:
    """A condition on a card of type `t`; one that reads what `t` does not declare does not concern it, and holds."""
    match c:
        case Deposited(type=a):
            return t.artifact(a) is None or a in f.deposits
        case Decided(decision=x):
            dx = t.decision(x)
            return dx is None or green(dx, f)
        case AllCards(states=ss):
            return all(c in ss for c in f.cards)
        case AllLanes(states=ss):
            return all(c in ss for c in f.lanes)


def may_write(k: JournalKind, author: str) -> bool:
    """Whether a caller of this kind (director, session, engine) may write a line of `k`."""
    return not k.by or k.by == author


def changed(before: Definition | None, after: Definition) -> str:
    """What a new definition did to a board's states, a word each: the states it gained (`+review`), then those it lost (`-qa`); empty
    when it kept them all (it changed a label, a rule, a role…). What the journal's `defined` line says. `before`
    None: the definition it replaces no longer reads, so nothing is compared."""
    if before is None:
        return ""
    old, new = [s.id for s in before.cards.states], [s.id for s in after.cards.states]
    return " ".join([*(f"+{s}" for s in new if s not in old), *(f"-{s}" for s in old if s not in new)])

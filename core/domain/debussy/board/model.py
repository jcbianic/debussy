"""model: the words and the pure rules of the Board brick. Nothing here touches a file, a process or the ledger.

A **board** says what its cards' states mean: which states exist and in what order, which one a card is born in, whence a card may
enter each and what must hold for it to enter, how the console groups them in columns, its **card types** (what a card of each type
carries: its types of artifact, its **decisions**, the kinds of line of its journal, the role of the **orchestrator** it is given, the
agent that makes it move forward), the **repository** its cards move forward (the instance's Product unless it names another), its look
(an icon and a colour, to tell it apart at a glance), the role of its **master**, the agent it owns that watches over it as a whole, the
**agents** it declares or completes for its assignments (ADR 0032), which of its states are **end states**, how it weighs its cards' **activity** (ADR 0023),
the cycle of its **lanes** (ADR 0024), the bodies of work its cards are grouped into, and its **routines** (ADR 0041), the cards it opens
by itself at a regular interval, under conditions. The core keeps no meaning of its own: a board is declared by the instance, in a file of its repository (`boards/<id>.toml`),
whose grammar is this module's:

    [board]
    name = "Livraison"                  # required: what the console shows
    description = "…"                   # optional
    repository = "acme/livraison"       # optional: the repository its cards move forward, owner/name (default: the instance's Product)
    icon = "truck"                      # optional: its icon, one of ICONS (default: kanban)
    color = "teal"                      # optional: its colour, one of COLORS (default: none)
    master = "chef"                     # optional: the role of its master (default: board-master, the core's)

    [[states]]                          # one or more, in order; a card is born in the first (or in the one marked `start = true`)
    id = "todo"                         # a word: lowercase, digits, _ - (40 at most), what the card's state holds
    label = "À faire"                   # optional (default: the id)

    [[states]]
    id = "review"
    from = ["doing"]                    # optional: the states a card may come from (default: any)
    when = { decision = "framing" }     # optional: what must hold to enter (default: nothing); a list is all of them

    [[states]]
    id = "done"
    end = "success"                     # optional: an end state, a card there is done whatever its sessions do: "success" or "failure"
    fold = true                         # optional: the console shows the cards there folded to a line by default (the reader may unfold one)
    master = "promoter"                 # optional: the role of its stage master, an agent the board owns, told each card that enters (ADR 0040)
    master_after = "7d"                 # optional, with master: told a card only once it has stayed that long (1m to 7d), not on entry

    [[columns]]                         # optional: how the console groups the states (default: a column per state);
    id = "work"                         # when given, every state is in exactly one column
    label = "Travail"
    states = ["doing", "review"]

    [[types]]                           # the board's card types (none: the board takes no card); a card has one, the first by default,
    id = "idea"                         # which framing may change while the card's state is on the new type's path
    label = "Idée"                      # optional (default: the id)
    orchestrator = "card-orchestrator"  # optional: the role of the agent each card of this type is given, born with the card (default:
                                        # none; card-orchestrator is the core's)
    states = ["todo", "review", "done"] # optional: its path, the states its cards go through, in the board's order (default: all)
    from = { done = ["review"] }        # optional: replaces the board's `from` for these states, for its cards

    [[types.artifacts]]                 # optional: the types of artifact a card of this type may carry (files deposited on it)
    id = "diff"
    label = "Le changement"
    group = "Revue"                     # optional: the category the console files it under (its tabs, group by group)
    form = "file"                       # optional: file (shown as it is, the default), questionnaire (a TOML of [[questions]],
                                        # each answered by the Director), captures (a proof plan in TOML, then the screenshots it asks for),
                                        # prototype (one self-contained HTML page the console plays in an isolated frame)
                                        # or link (an https address, a PR, a ticket); see the Card brick

    [[types.decisions]]                 # optional: the decisions taken on a card of this type
    id = "framing"                      # a word
    label = "Verdict de cadrage"        # optional (default: the id)
    on = ["diff"]                       # optional: the artifacts it is taken on (each deposited before it may be taken)
    by = "director"                     # optional: the Director only (default: the Director or a session)
    options = [                         # one or more, at least one green
      { id = "go", label = "Go", green = true },               # green: it opens the condition `{ decision = "framing" }`
      { id = "revise", label = "Réviser", note = true },       # note: it is taken with a note, for the orchestrator
    ]

    [[types.journal]]                   # optional: the kinds of line its journal takes besides the core's, written by `Cards.write`
    id = "question"                     # a word, none of the core's (created, state, archived, unarchived, artifact, decision, reply, progress)
    label = "Question au Directeur"     # optional (default: the id)
    by = "session"                      # optional: director | session (default: either)

    [[types.journal]]
    id = "answer"
    label = "Réponse du Directeur"
    by = "director"
    answers = "question"                # optional: the kind of this type it answers. A line of that kind waits, and the card awaits the
                                        # Director when he may write the answer (`by`), until a line of this kind names it by its place
                                        # in the journal (its author says which line it answers). Never itself, nor a core kind.

    [agents.chef]                       # optional: an agent for its assignments, declared, or completing the instance's (agents/<id>.toml) or the
    model = "sonnet"                    # core's of the same id, field by field: the grammar of a role is the Agent brick's (ADR 0032)
    instructions = "…"
    [agents.chef.persona]
    name = "Ravel"

    [activity]                          # optional: how the board weighs its cards' activity (ADR 0023)
    first = "failed"                    # optional: "awaits" (default) or "failed", which a card shows when it awaits the Director
                                        # and its orchestrator failed
    late = 60                           # optional: minutes after which a card awaiting the Director is late (default: never)

    [[routines]]                        # optional: a card the board opens by itself, every so often, under conditions (ADR 0041)
    id = "architecture"                 # a word, unique among the routines
    label = "Hygiène d'architecture"    # optional (default: the id)
    every = "30m"                       # required: the interval, 1m to 7d (m minutes, h hours, d days)
    type = "work"                       # optional: the type of the card it opens, one the board declares (default: the first)
    title = "Hygiène d'architecture"    # required: the card's title, one line
    brief = "…"                         # optional: the card's text, what the task asks
    [routines.when]                     # optional: what must hold for it to open one, all of it (default: always)
    quota = "ok"                        # the account's quota at worst this level: ok | warn (an unknown quota passes)
    places = 1                          # at least this many places left in the board's capacity (1 to 99)

    [[lanes.states]]                    # optional: the cycle of its lanes, read like the cards' (id, label, start, from, when, end; no fold)
    id = "scope"                        # a board without it opens no lane; with it, at least one state and one type of lane
    [[lanes.states]]
    id = "ready"
    from = ["scope"]
    when = [{ cards = ["integrated", "closed"] }, { lanes = "landed" }]   # the cards' conditions, and these two, a lane's only (a state, or a
                                        # list): every card of the lane is at one of these states of the board; every lane that lands in
                                        # this one is at one of these states of lanes. Both hold when there is nothing to wait for.

    [[lanes.types]]                     # at least one: a lane has one, fixed when it opens, and is born at the first state of its path
    id = "release"                      # like a card type's (label, artifacts, decisions, journal, orchestrator, states, from), and
    branch = "release"                  # optional: the prefix of its lanes' branch, `release/<id>` (default: lane, so `lane/<id>`)
    wake = ["integrated"]               # optional: the states of cards that wake its lanes' orchestrator (default: all)
    orchestrator = "chef"               # optional: the role of its lanes' orchestrator (default: none; lane-orchestrator is the core's)

Every key is known: an unknown one is a mistake, refused. A card goes only through its type's path: it is born at the board's first
state if that is on its path, at its path's first otherwise, and enters a state from where its type, or else the board (kept to the
path), allows. A path follows the board's order and is reached whole from its birth. A card at a state off its type's path, or that the
board does not declare (a **stray**, after the board was edited or its type changed), may move to any state of its path, whatever its
`from`; once there, the `from` holds again. A card whose type the board no longer declares is **off its type**: it moves by the board
alone and carries nothing; it may be given any type. A card may change type only to one whose path holds its state (ADR 0030).

A role the board names (its `master`, a type's `orchestrator`) is declared by the board, the instance or the core: checked when the
file is checked, edited or adopted, given what the instance declares (`parse(text, agents=...)`).

A condition (`when`) is one of two forms, naming what at least one card type (a lane type, for a lane) declares, and concerning only
the cards whose type declares it (it holds for the others): `{ artifact = "<type>" }` an artifact of that type was deposited on the card;
`{ decision = "<id>" }` that decision is green and fresh: its last option taken is green, and it was taken after the last deposit of
each artifact it is on (in the journal's order). A decision that is not green moves nothing: the card's orchestrator reads it and
moves the card (ADR 0021, 0022).

A board's **issue groups** are no part of its file: they are kept by the ledger, set on this machine (ADR 0029). Each names issues of
the board's repository on GitHub by their filters (`IssueGroup`, checked by `checked_group`); a card is **armed** from one of them."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Collection, Iterable, Mapping, Sequence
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

FORMS = ("file", "questionnaire", "link", "captures", "prototype")  # an artifact type's `form`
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
    form: str = "file"  # FORMS: a file shown as it is, a questionnaire the Director answers question by question, a link, captures (a proof plan, then screenshots), or a prototype (one HTML page, played apart)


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


def parse(text: str, agents: Collection[str] | None = None) -> Definition:
    """A board from the text of its file, checked whole, or the first mistake refused with where it is. `agents`: the agents the instance
    declares, the agents it names checked declared by the board, the instance or the core; None: not checked (an adopted definition)."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("DEFINITION", f"TOML illisible : {e}") from None
    x = _Reader().board(data)
    if agents is not None:
        known = {*CORE_AGENTS, *agents, *(id for id, _ in x.agents)}
        named = [("board.master", x.master)] + [(f"types[{i}].orchestrator", t.orchestrator) for i, t in enumerate(x.cards.types)]
        named += [(f"lanes.types[{i}].orchestrator", t.orchestrator) for i, t in enumerate(x.lanes.types)]
        named += [(f"states[{i}].master", s.master or None) for i, s in enumerate(x.cards.states)]
        for at, role in named:
            if role is not None and role not in known:
                raise invalid(
                    "DEFINITION",
                    f"{at} : l'agent {role!r} n'est déclaré ni par le board ([agents.{role}]), ni par l'instance (agents/{role}.toml), ni par le core",
                )
    return x


def starter(name: str) -> str:
    """The definition a new board starts from when none is given: three states, a card going forward or back one step, the last a
    success, a column each, and one card type through them all. Meant to be edited."""
    q = json.dumps  # a TOML basic string
    return f"""# Un board de Debussy : ce que veulent dire les états de ses cartes. Son id est le nom de ce fichier.
[board]
name = {q(name)}
description = ""
# Son allure, pour le repérer d'un coup d'œil : une icône et une couleur, chacune parmi celles que Debussy connaît.
icon = "kanban"
color = "blue"

# Les états d'une carte, dans l'ordre ; une carte naît dans le premier (ou celui qui porte `start = true`).
# `from` : les états d'où l'on peut venir (sans : de partout). `end` : une carte y a fini, "success" ou "failure".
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
end = "success"  # un état de fin : une carte qui y est a fini, réussie
fold = true  # ses cartes s'affichent repliées sur une ligne par défaut (le lecteur peut en déplier une)

# Les types de carte : ce qu'une carte porte et son chemin parmi les états (sans `states` : tous). Le premier est
# celui d'une carte qui n'en nomme pas ; le cadrage peut changer le type d'une carte. Sans type, le board ne prend aucune carte.
[[types]]
id = "carte"
label = "Carte"

# Le master du board : un agent que le board possède, qui veille sur lui tout entier. Son agent, board-master, est celui du core ;
# le board le complète ici (ses instructions, son modèle, son persona…), champ à champ.
[agents.board-master]
instructions = \"\"\"
Tu es le master de ce board. Tu regardes ses cartes, où elles en sont et ce qui bloque,
et tu en rends compte au Directeur en quelques lignes.
\"\"\"
"""


class _Reader:
    """Reads a parsed TOML document as a board, refusing the first thing out of the grammar, with its place (`states[2].from`)."""

    def __init__(self) -> None:
        self.state_ids: set[str] = set()
        self.artifact_ids: set[str] = set()
        self.decision_ids: set[str] = set()
        self.paths: dict[str, tuple[Any, Any, str]] = {}  # a type's raw `states` and `from`, and its place, read once the states are
        self.card_states: set[str] = set()  # the states of the cards, which a lane's `wake` and `cards` name
        self.lane = False  # whether the cycle being read is the lanes'
        self.noun, self.types_at = "carte", "types"  # what the cycle being read is of, and where its types are declared

    def board(self, data: dict[str, Any]) -> Definition:
        for moved in ("artifacts", "decisions", "orchestrator"):  # ADR 0021's board-wide keys: a card type's now (ADR 0022)
            if moved in data:
                raise self.bad(
                    moved,
                    f"se déclare dans un type de carte : [[types]] puis [[types.{moved}]]"
                    if moved != "orchestrator"
                    else 'se déclare dans un type de carte : [[types]] puis orchestrator = "<agent>"',
                )
        if "roles" in data:  # the agents' former name, before ADR 0042
            raise self.bad("roles", "se déclare [agents.<id>] ; « roles » ne se lit plus")
        if "master" in data:  # its inline instructions, before ADR 0032
            raise self.bad("master", NAME_AN_AGENT.format(key="master") + ", dans [board]")
        self.keys(data, "", {"board", "states", "columns", "types", "activity", "agents", "lanes", "routines"})
        head = self.table(data.get("board"), "board")
        self.keys(head, "board", {"name", "description", "repository", "icon", "color", "master"})
        name = self.text(head.get("name"), "board.name", required=True)
        description = self.text(head.get("description", ""), "board.description", one_line=False)
        repository = self.text(head.get("repository", ""), "board.repository")
        if repository and not REPOSITORY.fullmatch(repository):
            raise self.bad("board.repository", f"un dépôt, owner/name, pas {repository!r}")
        icon = self.among(head.get("icon", DEFAULT_ICON), "board.icon", ICONS, "une icône")
        color = self.among(head["color"], "board.color", COLORS, "une couleur") if "color" in head else ""
        cards = self.cycle(name, data, "")
        columns = self.columns(data.get("columns"), cards.states)
        master = self.agent_named(head.get("master", MASTER_ROLE), "board.master")
        activity = self.activity(data.get("activity", {}))
        agents = self.agents(data.get("agents", {}))
        lanes = (
            self.cycle(name, self.table(data["lanes"], "lanes"), "lanes.", lane=True)
            if "lanes" in data
            else Cycle(name, (), "", noun="lane")
        )
        routines = self.routines(data.get("routines", []), cards)
        return Definition(name, cards, columns, description, master, repository, icon, color, activity, agents, lanes, routines)

    def cycle(self, name: str, data: dict[str, Any], at: str, *, lane: bool = False) -> Cycle:
        """The cycle of the cards (the file's root, `at` empty) or of the lanes (`[lanes]`, `at` its place): its types, then its states,
        whose conditions name what the types declare. A lane's states and types are the cards' one step higher (ADR 0024, D3)."""
        self.lane, self.paths = lane, {}
        self.noun, self.types_at = ("lane", "lanes.types") if lane else ("carte", "types")
        if lane:
            self.keys(data, "lanes", {"states", "types"})
        types = tuple(self.card_type(x, f"{at}types[{i}]") for i, x in enumerate(self.tables(data.get("types", []), f"{at}types")))
        self.unique([x.id for x in types], f"{at}types")
        if lane and not types:
            raise self.bad(
                "lanes.types",
                "un board qui déclare des lanes déclare au moins un type de lane ([[lanes.types]]) : sans type, aucune lane ne s'ouvre",
            )
        self.artifact_ids = {a.id for x in types for a in x.artifacts}
        self.decision_ids = {y.id for x in types for y in x.decisions}
        raw = self.tables(data.get("states", []), f"{at}states")
        if not raw:
            raise self.bad(f"{at}states", f"un board déclare au moins un état ([[{at}states]])")
        ids = [self.word(s.get("id"), f"{at}states[{i}].id") for i, s in enumerate(raw)]
        self.unique(ids, f"{at}states")
        self.state_ids = set(ids)
        if not lane:
            self.card_states = self.state_ids
        states = tuple(self.state(s, f"{at}states[{i}]") for i, s in enumerate(raw))
        starts = [s.get("start") for s in raw]
        for i, v in enumerate(starts):
            if v is not None and not isinstance(v, bool):
                raise self.bad(f"{at}states[{i}].start", "true ou false")
        marked = [ids[i] for i, v in enumerate(starts) if v is True]
        if len(marked) > 1:
            raise self.bad(f"{at}states", f"un seul état porte start = true, pas {', '.join(marked)}")
        cycle = Cycle(name, states, marked[0] if marked else ids[0], noun=self.noun)
        return replace(cycle, types=tuple(self.path(t, cycle) for t in types))

    def card_type(self, x: dict[str, Any], at: str) -> CardType:
        if not self.lane:
            for only in ("wake", "branch"):
                if only in x:
                    raise self.bad(f"{at}.{only}", "n'existe que pour une lane : [[lanes.types]]")
        known = {"id", "label", "artifacts", "decisions", "journal", "orchestrator", "states", "from"}
        self.keys(x, at, {*known, "wake", "branch"} if self.lane else known)
        id = self.word(x.get("id"), f"{at}.id")
        self.paths[id] = (x.get("states"), x.get("from", {}), at)
        artifacts = tuple(
            self.artifact(a, f"{at}.artifacts[{i}]") for i, a in enumerate(self.tables(x.get("artifacts", []), f"{at}.artifacts"))
        )
        self.unique([a.id for a in artifacts], f"{at}.artifacts")
        own = {a.id for a in artifacts}
        decisions = tuple(
            self.decision(y, f"{at}.decisions[{i}]", own) for i, y in enumerate(self.tables(x.get("decisions", []), f"{at}.decisions"))
        )
        self.unique([y.id for y in decisions], f"{at}.decisions")
        journal = tuple(self.kind(k, f"{at}.journal[{i}]") for i, k in enumerate(self.tables(x.get("journal", []), f"{at}.journal")))
        self.unique([k.id for k in journal], f"{at}.journal")
        self.answering(journal, f"{at}.journal")
        orchestrator = self.agent_named(x["orchestrator"], f"{at}.orchestrator") if "orchestrator" in x else None
        wake = (
            tuple(
                self.ref(w, f"{at}.wake", self.card_states, "un état des cartes du board ([[states]])")
                for w in self.items(x["wake"], f"{at}.wake")
            )
            if "wake" in x
            else ()
        )
        if "wake" in x and not wake:
            raise self.bad(f"{at}.wake", "au moins un état de carte (sans wake : tous)")
        branch = self.word(x["branch"], f"{at}.branch") if "branch" in x else LANE_BRANCH if self.lane else ""
        return CardType(
            id, self.label(x.get("label"), id, f"{at}.label"), artifacts, decisions, journal, orchestrator, branch=branch, wake=wake
        )

    def path(self, t: CardType, cycle: Cycle) -> CardType:
        """A type's path read against its board's states: in their order (all of them when it names none), its own `from` taken from
        it, reached whole from its birth."""
        raw, own, at = self.paths[t.id]
        order = [s.id for s in cycle.states]
        if raw is None:
            path = order
        else:
            path = [self.ref(x, f"{at}.states", self.state_ids, "un état du board") for x in self.items(raw, f"{at}.states")]
            if not path:
                raise self.bad(f"{at}.states", "un type passe par au moins un état : son chemin (sans states : tous)")
            self.unique(path, f"{at}.states")
            if path != sorted(path, key=order.index):
                raise self.bad(f"{at}.states", f"un chemin suit l'ordre du board : {', '.join(sorted(path, key=order.index))}")
        pairs = []
        for state, whence in self.table(own, f"{at}.from").items():
            where = f"{at}.from.{state}"
            self.ref(state, where, set(path), "un état de son chemin")
            pairs.append((state, tuple(self.ref(w, where, set(path), "un état de son chemin") for w in self.items(whence, where))))
        x = replace(t, states=tuple(path), sources=tuple(pairs))
        born = cycle.birth(x)
        reached, grew = {born}, True
        while grew:
            grew = False
            for st in cycle.states:
                whence = cycle.sources(x, st)
                if st.id in path and st.id not in reached and (whence is None or reached & set(whence)):
                    reached.add(st.id)
                    grew = True
        if lost := [p for p in path if p not in reached]:
            gone = cycle.state(lost[0])
            empty = gone is not None and cycle.sources(x, gone) == ()
            why = "le from du board, réduit au chemin, est vide : donnez-lui un from dans le type" if empty else "rien n'y mène"
            raise self.bad(f"{at}.states", f"{lost[0]} est inatteignable depuis {born}, où naît une {self.noun} « {x.label} » : {why}")
        return x

    def kind(self, k: dict[str, Any], at: str) -> JournalKind:
        self.keys(k, at, {"id", "label", "by", "answers"})
        id = self.word(k.get("id"), f"{at}.id")
        if id in CORE_KINDS:
            raise self.bad(f"{at}.id", f"{id} est un genre du core ({', '.join(CORE_KINDS)}) : choisissez-en un autre")
        by = k.get("by", "")
        if by not in ("", DIRECTOR_ONLY, SESSION_ONLY):
            raise self.bad(f"{at}.by", f"director, session, ou rien (l'un et l'autre), pas {by!r}")
        answers = self.word(k["answers"], f"{at}.answers") if "answers" in k else ""
        return JournalKind(id, self.label(k.get("label"), id, f"{at}.label"), by, answers)

    def answering(self, journal: tuple[JournalKind, ...], at: str) -> None:
        """What a kind answers is a kind of its own type (a core kind waits for nothing, and a kind never answers itself)."""
        for i, k in enumerate(journal):
            where = f"{at}[{i}].answers"
            if not k.answers:
                continue
            if k.answers in CORE_KINDS:
                raise self.bad(where, f"{k.answers} est un genre du core, qui n'attend aucune réponse")
            if k.answers == k.id:
                raise self.bad(where, f"{k.id} ne peut pas se répondre à lui-même")
            if k.answers not in {x.id for x in journal}:
                raise self.bad(where, f"{k.answers!r} n'est pas un genre de ce type de {self.noun} ([[{self.types_at}.journal]])")

    def state(self, s: dict[str, Any], at: str) -> State:
        known = {"id", "label", "from", "when", "start", "end"}
        self.keys(s, at, known if self.lane else {*known, "fold", "master", "master_after"})
        id = s["id"]
        sources = None
        if "from" in s:
            sources = tuple(self.ref(x, f"{at}.from", self.state_ids, "un état du board") for x in self.items(s["from"], f"{at}.from"))
        when = self.when(s["when"], f"{at}.when") if "when" in s else ()
        end = s.get("end", "")
        if "end" in s and end not in OUTCOMES:
            raise self.bad(f"{at}.end", f'comment une {self.noun} y finit : "success" ou "failure", pas {end!r}')
        master = self.agent_named(s["master"], f"{at}.master") if "master" in s else ""
        after = self.minutes(s["master_after"], f"{at}.master_after") if "master_after" in s else 0
        if after and not master:
            raise self.bad(f"{at}.master_after", "un délai n'a de sens qu'avec un stage master : ajoutez master = \"<agent>\"")
        return State(id, self.label(s.get("label"), id, f"{at}.label"), sources, when, str(end), self.flag(s, "fold", at), master, after)

    def minutes(self, value: Any, at: str) -> int:
        """A duration written `30m`, `2h` or `1d`, in minutes: one minute to a week."""
        found = EVERY.fullmatch(value) if isinstance(value, str) else None
        minutes = int(found[1]) * EVERY_UNIT[found[2]] if found else 0
        if not 1 <= minutes <= EVERY_MAX:
            raise self.bad(at, f'une durée de 1m à 7d ("30m", "2h", "1d"), pas {value!r}')
        return minutes

    def when(self, value: Any, at: str) -> tuple[Condition, ...]:
        """A condition, or a list of them (all of them)."""
        if not isinstance(value, list):
            return (self.condition(value, at),)
        if not value:
            raise self.bad(at, "au moins une condition")
        return tuple(self.condition(c, f"{at}[{i}]") for i, c in enumerate(value))

    def condition(self, value: Any, at: str) -> Condition:
        c = self.table(value, at)
        lane = {"cards", "lanes"} & c.keys()
        if len(c) != 1 or not ({"artifact", "decision"} & c.keys() or lane):
            more = " ou { cards = [...] } ou { lanes = [...] }" if self.lane else ""
            raise self.bad(at, f'une condition est {{ artifact = "<type>" }} ou {{ decision = "<id>" }}{more}')
        if lane and not self.lane:
            raise self.bad(f"{at}.{next(iter(lane))}", "n'existe que pour une lane : [[lanes.states]]")
        if "cards" in c:
            return AllCards(self.named(c["cards"], f"{at}.cards", self.card_states, "un état des cartes du board ([[states]])"))
        if "lanes" in c:
            return AllLanes(self.named(c["lanes"], f"{at}.lanes", self.state_ids, "un état de lane ([[lanes.states]])"))
        if "artifact" in c:
            what = f"un type d'artefact d'un type de {self.noun} ([[{self.types_at}.artifacts]])"
            return Deposited(self.ref(c["artifact"], f"{at}.artifact", self.artifact_ids, what))
        what = f"une décision d'un type de {self.noun} ([[{self.types_at}.decisions]])"
        return Decided(self.ref(c["decision"], f"{at}.decision", self.decision_ids, what))

    def named(self, value: Any, at: str, known: set[str], what: str) -> tuple[str, ...]:
        """A state or a non-empty list of them, each one of `known`."""
        found = tuple(self.ref(x, at, known, what) for x in (value if isinstance(value, list) else [value]))
        if not found:
            raise self.bad(at, f"au moins un état : {what}")
        return found

    def decision(self, x: dict[str, Any], at: str, artifacts: set[str]) -> Decision:
        self.keys(x, at, {"id", "label", "on", "by", "options"})
        id = self.word(x.get("id"), f"{at}.id")
        on = tuple(
            self.ref(a, f"{at}.on", artifacts, f"un type d'artefact de ce type de {self.noun} ([[{self.types_at}.artifacts]])")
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

    def agent_named(self, value: Any, at: str) -> str:
        """A role named: its id. A table is the inline form before ADR 0032, refused saying what to write."""
        if isinstance(value, dict):
            raise self.bad(at, NAME_AN_AGENT.format(key=at.rsplit(".", 1)[-1]))
        if not isinstance(value, str) or not ROLE.fullmatch(value):
            raise self.bad(at, f"le nom d'un agent, un mot en minuscules, pas {value!r}")
        return value

    def agents(self, value: Any) -> tuple[tuple[str, dict[str, Any]], ...]:
        """The agents' tables, each under an agent's name: what they say is the Agent brick's grammar (`rules.declared`)."""
        table = self.table(value, "agents")
        for id, r in table.items():
            self.agent_named(id, f"agents.{id}")
            self.table(r, f"agents.{id}")
        return tuple(table.items())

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

    def routines(self, value: Any, cards: Cycle) -> tuple[Routine, ...]:
        raw = self.tables(value, "routines")
        if raw and not cards.types:
            raise self.bad(
                "routines", "un board qui déclare des routines déclare au moins un type de carte ([[types]]) : sans type, aucune ne s'ouvre"
            )
        found = tuple(self.routine(x, f"routines[{i}]", {t.id for t in cards.types}) for i, x in enumerate(raw))
        self.unique([r.id for r in found], "routines")
        return found

    def routine(self, x: dict[str, Any], at: str, types: set[str]) -> Routine:
        self.keys(x, at, {"id", "label", "every", "type", "title", "brief", "when"})
        id = self.word(x.get("id"), f"{at}.id")
        minutes = self.minutes(x.get("every"), f"{at}.every")
        type = self.ref(x["type"], f"{at}.type", types, "un type de carte du board ([[types]])") if "type" in x else ""
        when = self.table(x.get("when", {}), f"{at}.when")
        self.keys(when, f"{at}.when", {"quota", "places"})
        quota = self.among(when["quota"], f"{at}.when.quota", ROUTINE_QUOTAS, "un niveau du quota") if "quota" in when else ""
        places = when.get("places", 0)
        if "places" in when and (not isinstance(places, int) or isinstance(places, bool) or not 1 <= places <= CAPACITY_MAX):
            raise self.bad(f"{at}.when.places", f"un nombre de places, de 1 à {CAPACITY_MAX}, pas {places!r}")
        return Routine(
            id,
            self.label(x.get("label"), id, f"{at}.label"),
            minutes,
            self.text(x.get("title"), f"{at}.title", required=True),
            type,
            self.text(x.get("brief", ""), f"{at}.brief", one_line=False),
            quota,
            places,
        )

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
        self.keys(a, at, {"id", "label", "group", "form"})
        id = self.word(a.get("id"), f"{at}.id")
        group = self.label(a["group"], "", f"{at}.group") if "group" in a else ""
        form = a.get("form", "file")
        if form not in FORMS:
            raise self.bad(f"{at}.form", f"{' ou '.join(FORMS)}, pas {form!r}")
        return ArtifactType(id, self.label(a.get("label"), id, f"{at}.label"), group, form)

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

    def among(self, value: Any, at: str, known: tuple[str, ...], what: str) -> str:
        if value not in known:
            raise self.bad(at, f"{what} parmi {', '.join(known)}, pas {value!r}")
        return str(value)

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


AUTHORING = (
    "Tu es l'auteur d'un board de Debussy : tu écris son fichier dans le dépôt de l'instance, selon la grammaire d'un board, tu le"
    " vérifies et tu le commites, sans toucher à rien d'autre."
)


ORCHESTRATION = (
    "Tu es l'orchestrateur de cette carte : tu fais le travail qu'elle demande, en le déléguant à des sessions s'il le faut, tu déposes"
    " ses artefacts, tu demandes les décisions qu'il lui faut et tu la fais avancer d'état en état."
)


LANE_ORCHESTRATION = (
    "Tu es l'orchestrateur de cette lane : tu la fais avancer d'état en état, tu tiens ses cartes en mouvement par leurs orchestrateurs,"
    " tu déposes ses artefacts, tu poses ses questions au Directeur et tu demandes les décisions qu'il lui faut, sans jamais décider à sa place."
)


QUESTIONNAIRE = (
    "Un questionnaire se dépose comme un fichier TOML : des `[[questions]]`, chacune avec `id` (un mot), `text`, `options` (deux au moins,"
    ' `{ id = "…", label = "…" }`) et, au choix, `context`, `recommend` (l\'option que tu conseilles) et `why`. Le Directeur répond'
    " question par question ; chaque réponse t'est dite par un message, et ne déplace pas la carte."
)

PROTOTYPE = (
    "Un prototype se dépose comme un seul fichier `.html`, en UTF-8, de 200 Ko au plus : une page autonome (son script et son style"
    " dedans, ses images en `data:`). La console la joue dans un cadre isolé : sans requête réseau (ni fetch, ni ressource, ni script"
    ' externes), sans accès à la console. Le Directeur l\'essaie, et la page lui propose une réponse par `parent.postMessage(message, "*")`'
    " (la cible est `*` : un cadre isolé n'a pas d'origine, et n'envoie que des données) : un choix, `{type: \"choice\", artifact: <la"
    ' ligne du questionnaire que tu as déposé avant>, question: "<id>", option: "<id>", note: "…"}` (la note est facultative), qui'
    ' répond à la question de ce questionnaire ; ou une note libre, `{type: "note", text: "…"}`, une ligne `prototype-answer` du journal'
    " (si le type de ta carte la déclare). `question` et `option` font 200 caractères au plus, une note 4000 ; un autre message est ignoré."
    " Rien n'est écrit sur le seul message : la console montre au Directeur ce que le prototype propose, et le retour ne part qu'à son clic"
    " sur Envoyer. Un seul message attend à la fois, le dernier remplace le précédent : n'en envoie pas deux d'affilée. La page ne sait"
    " pas si son message a été accepté ou refusé (le refus du core n'est montré qu'au Directeur) : ne bâtis pas sur un accusé. Chaque retour"
    " envoyé t'est dit par un message ; le dernier compte ; il ne déplace pas la carte."
)

CAPTURES = (
    "Des captures se déposent en un seul dépôt, une version : un fichier TOML, le manifeste, et les images qu'il décrit. Le manifeste est le"
    " plan de preuves que tu écris avec le Directeur : des `[[keys]]` (`id`, `label`, `expect` : ce qu'on doit voir sur la capture, et"
    ' `configs` : les combinaisons attendues, `"axe=valeur,…"`), `[axes]` si elles varient (`axe = ["valeur", …]`), et un `[[shots]]` par'
    " image (`file`, `key`, `config`, `side` : before ou after, `ref` : le commit ou la branche dont elle est tirée). Un dépôt sans `[[shots]]`"
    " ne pose que le plan : ce qui manque se voit. Le Directeur commente une capture ; chaque commentaire t'est dit par un message."
)


def brief(id: str, d: Definition, cards: str = "", groups: tuple[IssueGroup, ...] = ()) -> str:
    """What a board's master is told first, its role saying what it is (ADR 0032): the board in a few lines (and its issue groups, which
    the ledger keeps), how it reads and moves the cards (`cards`, in the Card brick's words: the board names no card command), and how it
    reads the board."""
    return "\n".join(
        [
            *_described(id, d),
            *_grouped(groups),
            "",
            *([cards] if cards else []),
            f"Le board lui-même et son journal : `debussy board show --id {id}` ; ce que tu constates ou décides pour le board, "
            f'note-le à son journal : `debussy board note --id {id} "…"`.',
        ]
    )


def orchestration(id: str, d: Definition, t: CardType) -> str:
    """What the orchestrator of a card of type `t` is told first, before its card, its role saying what it is (ADR 0032): the board in a
    few lines, and its type: what its card carries and what its journal takes."""
    return "\n".join([*_described(id, d), "", *_typed(t)])


def stage(id: str, d: Definition, state: str) -> str:
    """What the stage master of a state is told first, before its first card, its role saying what it is (ADR 0040): the board in a few
    lines and the state it watches, which it hears of each card that enters."""
    return "\n".join(
        [
            *_described(id, d),
            "",
            f"Tu es le stage master de l'état `{state}` : tu es prévenu de chaque carte qui y entre, et des cartes qui y sont déjà.",
        ]
    )


def lane_orchestration(id: str, d: Definition, t: CardType) -> str:
    """What the orchestrator of a lane of type `t` is told first, before its lane, its role saying what it is: the board in a few
    lines (its cards' states, which its lane's cards go through), the cycle of its lanes, and its type: where its branch is named, what
    wakes it, what its lane carries and what its journal takes."""
    wakes = ", ".join(t.wake) or "tous"
    return "\n".join(
        [
            *_described(id, d),
            "",
            *_cycled(d.lanes),
            "",
            *_typed(t, "lane"),
            "",
            f"Sa branche est `{t.branch}/<id de la lane>` ; tu es réveillé par les cartes qui entrent dans l'un de ces états : {wakes}.",
        ]
    )


def _cycled(c: Cycle) -> list[str]:
    """The cycle of the lanes for a session: its states (whence, what it takes to enter), and its types of lane."""
    lines = ["Les états d'une lane, dans l'ordre :"]
    for s in c.states:
        line = f"- `{s.id}` {s.label}" + (" (une lane y naît)" if s.id == c.start else "")
        line += {"success": " (une lane y a fini, réussie)", "failure": " (une lane y a fini, échouée)"}.get(s.end, "")
        if s.sources is not None:
            line += f" ; depuis {', '.join(s.sources) or 'aucun état'}"
        if s.when:
            line += f" ; il faut {' et '.join(c.describe(x) for x in s.when)}"
        lines.append(line)
    lines += ["", "Ses types de lane :"]
    for x in c.types:
        own = "".join(f" ; {st} depuis {', '.join(w) or 'aucun état'}" for st, w in x.sources)
        lines.append(f"- `{x.id}` {x.label} : {' → '.join(x.states)}{own}")
    return lines


def _described(id: str, d: Definition) -> list[str]:
    """The board for a session: its cards' states (whence, what it takes to enter), and its card types."""
    lines = [f"## Le board « {d.name} » (`{id}`)"]
    if d.description:
        lines += [d.description]
    lines += ["", "Ses états, dans l'ordre :"]
    for s in d.cards.states:
        line = f"- `{s.id}` {s.label}" + (" (une carte y naît)" if s.id == d.cards.start else "")
        line += {"success": " (une carte y a fini, réussie)", "failure": " (une carte y a fini, échouée)"}.get(s.end, "")
        line += " (ses cartes s'affichent repliées)" if s.fold else ""
        if s.master:
            line += f" (son stage master, de rôle {s.master}, est prévenu de chaque carte qui y entre"
            line += f", une fois qu'elle y est restée {s.master_after} min)" if s.master_after else ")"
        if s.sources is not None:
            line += f" ; depuis {', '.join(s.sources) or 'aucun état'}"
        if s.when:
            line += f" ; il faut {' et '.join(d.cards.describe(c) for c in s.when)}"
        lines.append(line)
    if not d.cards.types:
        return [*lines, "", "Pas encore de type de carte : aucune carte ne s'y pose (`debussy board type` en demande un)."]
    lines += ["", "Ses types de carte (le premier est celui d'une carte qui n'en nomme pas ; le cadrage peut en changer) :"]
    for x in d.cards.types:
        own = "".join(f" ; {st} depuis {', '.join(w) or 'aucun état'}" for st, w in x.sources)
        lines.append(f"- `{x.id}` {x.label} : {' → '.join(x.states)}{own}")
    return lines


def _grouped(groups: tuple[IssueGroup, ...]) -> list[str]:
    """A board's issue groups for its master: each with its filters in words."""
    if not groups:
        return []
    return [
        "",
        "Ses groupes d'issues (une carte s'arme depuis l'une d'elles) :",
        *(f"- `{g.id}` {g.label} : {criteria(g)}" for g in groups),
    ]


_FORM_NOTE = {"questionnaire": " (un questionnaire)", "captures": " (des captures)"}


def _typed(t: CardType, noun: str = "carte") -> list[str]:
    """A card type (a lane type, `noun` "lane") for a session: its artifacts (a questionnaire said so, with its grammar), its decisions
    and their options, its journal's kinds and who writes them."""
    lines = [f"## Le type de {noun} « {t.label} » (`{t.id}`)"]
    if t.artifacts:
        lines += ["", f"Ses artefacts (des fichiers, ou des liens, déposés sur une {noun}) :"]
        shown = {
            "questionnaire": " (un questionnaire)",
            "link": " (un lien : `--url`, pas `--file`)",
            "captures": " (des captures)",
            "prototype": " (un prototype)",
        }
        lines += [f"- `{a.id}` {a.label}" + shown.get(a.form, "") for a in t.artifacts]
        if any(a.form == "questionnaire" for a in t.artifacts):
            lines += [QUESTIONNAIRE]
        if any(a.form == "captures" for a in t.artifacts):
            lines += [CAPTURES]
        if any(a.form == "prototype" for a in t.artifacts):
            lines += [PROTOTYPE]
    if t.decisions:
        lines += ["", "Ses décisions :"]
        for x in t.decisions:
            on = ", ".join(a.label for a in t.artifacts if a.id in x.on)
            who = "le Directeur seul" if x.by == DIRECTOR_ONLY else "le Directeur ou une session"
            options = ", ".join(
                f"`{o.id}` {o.label}" + (" (verte)" if o.green else "") + (" (avec une note)" if o.note else "") for o in x.options
            )
            lines.append(f"- `{x.id}` {x.label}" + (f", sur {on}" if on else "") + f", prise par {who} : {options}")
    if t.journal:
        lines += ["", "Ce que son journal prend :"]
        for k in t.journal:
            who = {DIRECTOR_ONLY: "le Directeur seul", SESSION_ONLY: "une session seule"}.get(k.by, "le Directeur ou une session")
            line = f"- `{k.id}` {k.label}, écrit par {who}"
            if k.answers:
                line += f" : répond à `{k.answers}` (`--to` : la place de la ligne)"
            if answered := t.answering(k.id):
                line += (" : " if not k.answers else " ; ") + "attend une réponse (" + ", ".join(f"`{a.id}`" for a in answered) + ")"
            lines.append(line)
    return lines


def unreadable(id: str, problem: str) -> str:
    """Why a board's active definition no longer reads, and how to see and check it: what its master is told before each message
    while it does not read."""
    path = f"boards/{id}.toml"
    return (
        f"Le board `{id}` ne se lit plus : sa définition active ne suit plus la grammaire de Debussy ({problem}). Ses cartes attendent"
        f" qu'il soit réparé. Sa définition : `debussy board show --id {id} --definition` ; son fichier, `{path}`, se vérifie par"
        f" `debussy board check --file {path}`, et Debussy l'adopte à sa prochaine passe dès qu'il se lit."
    )


def repair(id: str, problem: str) -> str:
    """What the master of a board whose definition no longer reads is told first, in place of its brief: why, the grammar (this
    module's), and how to repair the file with the Director, check it and commit it. Its file's instructions no longer read either:
    its role is the core's."""
    path = f"boards/{id}.toml"
    return "\n".join(
        [
            unreadable(id, problem),
            "",
            "## La grammaire d'un board (TOML)",
            _grammar(),
            "",
            "## Comment le réparer",
            f"1. Lis `{path}` et dis au Directeur, en quelques lignes, ce qui ne se lit plus et ce que tu proposes d'y changer.",
            f"2. Une fois d'accord, corrige `{path}` et vérifie-le : `debussy board check --file {path}` ; jusqu'à ce qu'il passe.",
            f'3. Commite-le seul sur la branche courante : `git add {path} && git commit -m "board {id} : sa définition réparée"`.',
            "Ne touche à aucun autre fichier.",
        ]
    )


def type_prompt(id: str, type: str, label: str, wanted: str) -> str:
    """What a board's master is told when the Director asks for a card type: the entry to write in the board's file (the first type is
    the home type, and stays so), what the Director wants, the grammar, how to check the file and to commit it."""
    path = f"boards/{id}.toml"
    return "\n".join(
        [
            f"Le Directeur demande un type de carte pour ce board : `{type}` (« {label} »). Écris-le dans `{path}`, avec lui si besoin.",
            "",
            "## Ce qu'il veut",
            wanted.strip() or f"Un type « {label} » : propose-lui son chemin parmi les états du board et ce qu'une carte de ce type porte.",
            "",
            "## La grammaire d'un board (TOML)",
            _grammar(),
            "",
            "## Comment faire",
            f"1. Ajoute une entrée `[[types]]` à la fin de `{path}`, `id = \"{type}\"` : le premier type reste celui d'une carte qui n'en"
            " nomme pas. Si son chemin demande un état que le board n'a pas, dis-le au Directeur avant de l'ajouter.",
            f"2. Vérifie-le : `debussy board check --file {path}` ; corrige jusqu'à ce qu'il passe (une erreur dit sa place).",
            f'3. Commite-le seul sur la branche courante : `git add {path} && git commit -m "board {id} : le type {type}"`.',
            "4. Debussy l'adopte à sa prochaine passe. Réponds en quelques lignes : son chemin, et ce qu'une carte de ce type porte.",
            "Ne touche à aucun autre fichier.",
        ]
    )


def _grammar() -> str:
    """The grammar of a board's file as this module's docstring writes it, for a session that writes one."""
    return "\n".join(line.removeprefix("    ") for line in (__doc__ or "").split("is this module's:", 1)[-1].strip("\n").splitlines())


def author_prompt(id: str, name: str, brief: str, instance: str, repository: str = "") -> str:
    """What the session that creates a board is told: the file to write in the instance's repository, what the Director wants (its
    repository, when it is not the instance's Product), its look to choose, the grammar (this module's) with the starter as an example,
    how to check the file, and to commit it."""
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
            "Donne-lui une allure dans `[board]`, une icône (`icon`) et une couleur (`color`) qui disent ce qu'il fait et le distinguent des"
            " autres boards de l'instance (les fichiers de `boards/`) : le Directeur le repère d'un coup d'œil dans la console.",
            f"Les icônes : {', '.join(ICONS)}.",
            f"Les couleurs : {', '.join(COLORS)}.",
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
            "4. Debussy l'enregistre de lui-même à sa prochaine passe. Réponds en quelques lignes : les états, d'où l'on entre dans chacun.",
            "Ne touche à aucun autre fichier.",
        ]
    )

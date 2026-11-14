"""model: the words and the pure rules of the Board brick. Nothing here touches a file, a process or the ledger.

The parts a board's file declares (`State`, `CardType` and what a type carries, `Column`, `Activity`), the fold of a journal into a
card's facts (`fold`), what a card waits for and what it is doing (`Waiting`, `Doing`), the activity rule (`activity`), its issues on
GitHub, and the checks of what a request names (`checked_id`, `checked_state`…). The definition they make up, and its cycles, are
`definition`'s; the file's grammar and its reader, `grammar`'s; what the board tells its agents, `prompts`'s."""

from __future__ import annotations

import random
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol

from debussy.kernel.clock import seconds
from debussy.kernel.errors import invalid, not_found

ID_MAX = 40
AXES_MAX = 4  # the most axes a captures artifact declares
AXIS_VALUES_MAX = 12  # the most values an axis has
ID = re.compile(rf"[a-z0-9][a-z0-9._-]{{0,{ID_MAX - 1}}}")  # a board: its file's name, `board:<id>` as an owner
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")  # a board's repository, owner/name (like the instance's Product)
LOGIN = re.compile(r"@me|[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")  # an issue group's assignee: a GitHub login, or the one gh runs as
EVERY = re.compile(r"(\d{1,4})([mhd])")  # a routine's interval: a number, then m (minutes), h (hours) or d (days)
EVERY_UNIT = {"m": 1, "h": 60, "d": 24 * 60}  # in minutes
EVERY_MAX = 7 * 24 * 60  # a routine's interval, in minutes: a week at most (a minute at least)
ROUTINE_QUOTAS = ("ok", "warn")  # the levels of the account's quota a routine may ask at worst (`bad` would ask for nothing)
TEST_STEPS_MAX = 30  # the most test steps a board declares (`[[test]]`, ADR 0052)
SHELL_OPERATORS = frozenset(
    {"&&", "||", "|", "|&", ";", "&", ">", ">>", "<", "<<", "2>&1", ">&", "&>", "<&"}
)  # a step is run without a shell: these are refused
CAPACITY_MAX = 99  # the most a board's capacity may be (`SetCapacity`), so the most places a routine may ask
ISSUE_STATES = {"open": "ouvertes", "closed": "fermées", "all": "ouvertes ou fermées"}  # an issue group's state, in words
WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")  # a state, a column, an artifact type, a decision, an option (a card's word)
OTHERS = "Autres artefacts"  # the group of the artifacts no state asks for, when the others are filed by stage
LANE_BRANCH = "lane"  # the prefix of a lane's branch when its type names none: `lane/<id>`
LABEL_MAX = 60
DESCRIPTION_MAX = 600  # what a type of artifact may say of what it holds
MASTER_ROLE = "board-master"
AUTHOR_ROLE = "board-author"  # the session that writes a new board's file, in the instance's repository
ORCHESTRATOR_ROLE = "card-orchestrator"  # the session a card of the board owns, started with it
LANE_ORCHESTRATOR_ROLE = "lane-orchestrator"  # the session a lane owns (ADR 0024, D4)
ROLE = re.compile(r"[a-z][a-z0-9-]{0,31}")  # a role's name, as the Agent brick has it
BOARD_MASTER, LANE_MASTER, STAGE_MASTER, TASK_MASTER, ORCHESTRATOR = (
    "board-master",
    "lane-master",
    "stage-master",
    "task-master",
    "orchestrator",
)
FUNCTIONS = {
    BOARD_MASTER: "Board Master",
    LANE_MASTER: "Lane Master",
    STAGE_MASTER: "Stage Master",
    TASK_MASTER: "Task Master",
    ORCHESTRATOR: "Orchestrateur",
}  # the posts a board gives, an agent's function among them (ADR 0042), each with the label a person reads
CORE_AGENTS = {
    MASTER_ROLE: BOARD_MASTER,
    AUTHOR_ROLE: "",  # no post: the board's author is born to write its file
    ORCHESTRATOR_ROLE: ORCHESTRATOR,
    LANE_ORCHESTRATOR_ROLE: LANE_MASTER,  # a lane's orchestrator is its Lane Master (ADR 0042)
}  # the agents the core declares for a board's assignments, with their functions
WEIGHT_MAX = 99  # the most an agent may weigh at a post
NAME_AN_AGENT = 'nommez un agent : {key} = "<id>", déclaré dans [agents.<id>] ou dans agents/<id>.toml de l\'instance'
DIRECTOR_ONLY = "director"  # a decision's or a journal kind's `by`: the Director only
SESSION_ONLY = "session"  # a journal kind's `by`: a session only
CORE_KINDS = (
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
)  # the kinds the Card brick writes itself
AWAITS, FAILED = (
    "awaits",
    "failed",
)  # what `[activity] first` says comes first: "awaits" is « à toi » (a card that asks or awaits), ADR 0023
LATE_MAX = 7 * 24 * 60  # `[activity] late`, in minutes: a week at most
STOPPED = ("idle", "failed", "unstarted")  # the activities of a card whose orchestrator stopped without a word, a watch's matter (ADR 0046)
WATCH_POOL = 5  # the cards a task master keeps when the board's `[watch]` says no `pool`
POOL_MAX = 20  # the most cards `[watch] pool` may give a task master

# the words of an activity, what a card is doing now (ADR 0023, D1)
type ActivityWord = Literal["done", "paused", "asks", "awaits", "failed", "running", "queued", "unstarted", "idle", "manual"]

FORMS = ("file", "questionnaire", "link", "captures", "prototype")  # an artifact type's `form`
INTERACTIVES = ("never", "optional", "always")  # an artifact type's `interactive`: whether a deposit of it may suspend the verdict
OUTCOMES = ("success", "failure")  # how an end state ends a card (`end`, ADR 0030)

# A board's look, to tell it apart at a glance: its icon, a name of Lucide's (the icons the console draws), and its colour, a tint every
# palette of the console defines. Closed lists, like the rest of the grammar: a name out of them is a mistake refused, not a blank drawn.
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


@dataclass(frozen=True)
class Demanded:
    """`{ demanded = true }`: every artifact the Director demanded for the entry into this state, as required, was deposited after the
    demand. A card's condition only; it holds when nothing was demanded for the state. It adds to the board's other conditions."""


type Condition = Deposited | Decided | AllCards | AllLanes | Demanded


@dataclass(frozen=True)
class Demand:
    """What the Director demanded for the entry into a state: the place of the line that says it (the last demand of a state replaces
    the one before) and the types of artifact it asks, those a card needs (`required`) and those it only shows (`optional`)."""

    place: int
    required: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()


@dataclass(frozen=True)
class Wanted:
    """An artifact type demanded for a state, as a card shows it: whether it is `required`, whether it was `deposited` after the
    demand, whether the board asks for it anyway (`always`: a condition of the state names it)."""

    state: str
    type: str
    required: bool
    deposited: bool
    always: bool

    @property
    def missing(self) -> bool:
        """It is required and still not deposited."""
        return self.required and not self.deposited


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
    demands: dict[str, Demand] = field(default_factory=dict)  # the last demand for each state, by the state (`Demanded`)
    type: str = ""  # its card type (a lane's, for a lane); empty: the board's first
    lines: tuple[Line, ...] = ()
    cards: tuple[str, ...] = ()  # a lane's: the state of each of its cards, not archived; empty for a card
    lanes: tuple[str, ...] = ()  # a lane's: the state of each lane, not archived, that lands in it; empty for a card
    interactive_at: int = 0  # the place of the last interactive deposit (0: none); a verdict is asked on pieces deposited after it
    unresolved: tuple[str, ...] = ()  # the types whose last deposit is interactive and has no answer yet; they suspend the verdict


class Journaled(Protocol):
    """A line of a journal as `fold` reads it, whichever brick keeps the journal: its place in it (None: not placed yet), its kind
    and its data."""

    @property
    def id(self) -> int | None: ...
    @property
    def kind(self) -> str: ...
    @property
    def data(self) -> Mapping[str, str]: ...


def fold(lines: Iterable[Journaled]) -> tuple[dict[str, int], dict[str, tuple[str, int]], dict[str, Demand]]:
    """What a board reads of a journal, in its order: the place of the last deposit of each type of artifact (a line of kind `artifact`,
    its data's `type`), the last decision taken of each (a line of kind `decision`: its data's `decision`, `option`), with its place,
    and the last demand for each state (a line of kind `demand`: its data's `for`, and `required` and `optional`, each a list of
    types separated by spaces). A line not yet placed in the journal is left out. They are `Facts.deposits`, `Facts.decisions` and
    `Facts.demands`."""
    deposits: dict[str, int] = {}
    decisions: dict[str, tuple[str, int]] = {}
    demands: dict[str, Demand] = {}
    for e in lines:
        if e.id is None:
            continue
        if e.kind == "artifact":
            deposits[e.data["type"]] = e.id
        elif e.kind == "decision":
            decisions[e.data["decision"]] = (e.data["option"], e.id)
        elif e.kind == "demand":
            demands[e.data["for"]] = Demand(e.id, tuple(e.data["required"].split()), tuple(e.data["optional"].split()))
    return deposits, decisions, demands


# ------------------------------------------------------------------------------------------------------------------ the board


type Draw = Callable[[Sequence[str], Sequence[int]], str]  # an agent drawn among ids, each with its weight


def weighted(ids: Sequence[str], weights: Sequence[int]) -> str:
    """An agent drawn at weighted random: the chance a post draws with, unless a test fixes it."""
    return random.choices(ids, weights)[0]


@dataclass(frozen=True)
class Post:
    """A post the board gives (ADR 0042, D3): its function, and the agents who hold it, each with its weight. Each assignment it gives
    draws its agent at weighted random; an agent alone takes them all."""

    function: str
    agents: tuple[tuple[str, int], ...]
    threshold: int = 0  # its own threshold, in percent of its sessions' window (ADR 0042, D6); 0: none, its model's or the instance's

    def draw(self, chance: Draw) -> str:
        """The agent an assignment of this post is given, drawn by `chance` among its agents by their weights."""
        if len(self.agents) == 1:
            return self.agents[0][0]
        return chance([a for a, _ in self.agents], [w for _, w in self.agents])

    def shares(self) -> dict[str, int]:
        """Each agent's share of the post's assignments, in percent (rounded: they may not add up to 100)."""
        total = sum(w for _, w in self.agents)
        return {a: round(100 * w / total) for a, w in self.agents}


HANDOVER_MAX = 1500  # how much of the end of its last run a relief that leaves writes as its handover


def handed_over(result: str) -> str:
    """The handover a relief that leaves writes in its owner's journal (ADR 0042, D5): the end of its last run, its last words."""
    said = result.strip()
    if len(said) > HANDOVER_MAX:
        said = "…" + said[-HANDOVER_MAX:]
    return said or "(son dernier run n'a rien dit)"


MASTER_POST = Post(BOARD_MASTER, ((MASTER_ROLE, 1),))  # a board's Board Master when its file names none: the core's agent


@dataclass(frozen=True)
class State:
    id: str
    label: str
    sources: tuple[str, ...] | None = None  # `from`: the states a card may come from; None: any
    when: tuple[Condition, ...] = ()  # what must hold to enter, all of it
    end: str = ""  # an end state, a card there is done: "success" or "failure" (OUTCOMES); "": none
    fold: bool = False  # the console shows its cards folded to a line by default
    master: Post | None = None  # its Stage Master's post, the agents told each card that enters it (ADR 0040, 0042); None: none
    master_after: int = (
        0  # minutes a card must have stayed in the state before its stage master is told (ADR 0040, D3 amended); 0: on entry
    )
    demandable: tuple[str, ...] = ()  # the artifact types the Director may demand for the entry into it (ADR 0044, D4); none: none


@dataclass(frozen=True)
class Watch:
    """A board's watch (ADR 0046): the post of its task masters, `stalled` the minutes a card must have stood still, unexplained, to be
    told to one of them, and `pool` the cards each keeps at most."""

    master: Post
    stalled: int
    pool: int = WATCH_POOL

    def stalls(self, word: str, since: str, spoke: str, now: str) -> bool:
        """Whether a card doing `word` since `since` is stalled at `now` (ADR 0046, D2): its orchestrator stopped (`STOPPED`) at least
        `stalled` minutes ago, and none of its lines of `spoke` (the stamp of the last line it said where it is, or of a kind its type
        declares; empty: none) was written since. No state's name enters it."""
        return word in STOPPED and minutes(since, now) >= self.stalled and not (spoke and seconds(since, spoke) > 0)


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
    optional: bool = False  # a card may never carry it: its page shows it from the first deposit, and no entry or decision may ask for it
    interactive: str = "never"  # INTERACTIVES: "always" suspends the verdict at each deposit, "optional" when deposited with the flag
    description: str = ""  # what it must hold, in a few lines of free text (DESCRIPTION_MAX): told to the orchestrator when it is asked for
    axes: tuple[tuple[str, tuple[str, ...]], ...] = ()  # captures only: the axes a capture's config gives a value on, each with its values


def brief(a: ArtifactType) -> str:
    """What a type of artifact must hold, as a line for a session: « Label » : description (empty: it has none)."""
    return f"« {a.label} » : {a.description}" if a.description else ""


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
    orchestrator: Post | None = None  # the post of its cards' orchestrators (a lane type's: its Lane Master's); None: none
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
    """Issues of one of the board's repositories a card may be armed from, by their filters: their state (`ISSUE_STATES`), whom they are
    assigned to (a login, or `@me`; empty: anyone) and their milestone (its title; empty: any). Kept by the ledger, never by the board's
    file; GitHub reads the issues, the core keeps none. `repository`: the id of the board's repository it reads; empty: its default one."""

    id: str
    label: str
    state: str = "open"
    assignee: str = ""
    milestone: str = ""
    status: str = (
        ""  # a status on a GitHub Project (its column); empty: none. What the arming dialog first shows: a choice, not a filter of the read
    )
    repository: str = ""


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
    (`active`), how many sub-sessions of its sessions have a message waiting (`sub_waiting`) and its place in its board's queue (`turn`; 0: it waits
    for none), and since when the Director has put it aside (`paused`; empty: it is not, ADR 0057)."""

    orchestrated: bool = False
    orchestrator_status: str = ""
    started_at: str = ""
    ended_at: str = ""
    active: int = 0
    sub_waiting: int = 0
    turn: int = 0
    paused: str = ""


@dataclass(frozen=True)
class Doing:
    """What a card is doing now: its activity (`word`), since when (a stamp) and whether it has awaited the Director longer than its
    board allows (`late`), and whether it is stalled."""

    word: ActivityWord
    since: str
    late: bool = False
    stalled: bool = False  # its orchestrator stopped without a word for longer than its board's watch allows (ADR 0046, D2)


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
        replies: Sequence[int] = (),
        deposits: Mapping[str, int],
        at: Mapping[int, str],
        entered: str,
        now: str,
        questions: Sequence[int] = (),
    ) -> Doing:
        """What a card is doing now (`activity`), since when and whether it is late at `now`. `end`: it is at an end state of its
        cycle. It asks the Director an answer for each waiting line he may answer (`lines`: its place in the journal; `asking_since`
        dates it from `at`), and for each open question of a questionnaire (`questions`: their places, v5 ADR 0023 D15), and awaits his verdict for each decision only he takes (`on`: the artifact types it is taken on, one list
        a decision; `awaiting_since` dates it from `deposits` and `at`, not before the last of the `replies`, the answers it was
        given). It never does both: it asks first. A wait is `late` once it has lasted this board's `late` minutes, whichever word. `entered`: when it entered its state, what an
        activity with no date of its own is since."""
        asked = [*lines, *questions]
        asking = asking_since(asked, at)
        awaiting = awaiting_since(on, deposits, at, entered, replies)
        word = activity(
            end=end,
            asks=bool(asked),
            awaits=bool(on),
            failed_first=self.first == FAILED,
            orchestrated=works.orchestrated,
            orchestrator=works.orchestrator_status,
            active=works.active,
            turn=works.turn,
            sub_waiting=works.sub_waiting,
            paused=bool(works.paused),
        )
        rested = works.ended_at or works.started_at
        since = {"asks": asking, "awaits": awaiting, "failed": rested, "idle": rested, "queued": rested}.get(word) or entered
        since = works.paused if word == "paused" else since
        return Doing(word, since, word in ("asks", "awaits") and bool(self.late) and minutes(since, now) >= self.late)


# ------------------------------------------------------------------------------------------------------------------ the rules


def activity(
    *,
    end: bool,
    asks: bool = False,
    awaits: bool,
    failed_first: bool,
    orchestrated: bool,
    orchestrator: str,
    active: int,
    turn: int = 0,
    sub_waiting: int = 0,
    paused: bool = False,
) -> ActivityWord:
    """What a card is doing now, the first that holds (ADR 0023): `done` at an end state of its board; then `paused` when the Director
    put it aside (ADR 0057), whatever it awaits; then `asks` (a waiting line the
    Director may answer: ADR 0024, D13), `awaits` (a decision he alone takes) and `failed` (its orchestrator failed or was lost): a
    card that asks is never said to await, and its board says whether `failed` comes before them both; `running` when one of its sessions or of their trees is in a run (`active`); `queued` when it waits its turn
    (`turn`, its place in the line: its board is full, or its state), when a soft gate holds its orchestrator, or when a session below
    its own has a message waiting (`sub_waiting`); `unstarted` when its type gives it an orchestrator it does not have; `idle` when its
    orchestrator rests; `manual` when its type gives it none. `orchestrator` is its orchestrator's status, empty when it has none."""
    if end:
        return "done"
    if paused:
        return "paused"
    you: list[tuple[ActivityWord, bool]] = [("asks", asks), ("awaits", awaits)]
    failed: tuple[ActivityWord, bool] = ("failed", orchestrator in ("failed", "lost"))
    for word, holds in [failed, *you] if failed_first else [*you, failed]:
        if holds:
            return word
    if turn:
        return "queued"
    if active:
        return "running"
    if orchestrator == "held" or sub_waiting:
        return "queued"
    if orchestrator:
        return "idle"
    return "unstarted" if orchestrated else "manual"


def awaiting_since(
    on: Iterable[Sequence[str]], deposits: Mapping[str, int], at: Mapping[int, str], default: str, replies: Iterable[int] = ()
) -> str:
    """Since when a card awaits the Director's verdict, the earliest of what it awaits (empty: nothing): for each decision, the last
    deposit of the artifacts it is taken on (`default`, the card's entry in its state, for a decision on none), and not before the last
    answer it was given (`replies`). `deposits` and `replies` are journal places, `at` their stamps; a line `at` does not hold is left out."""
    last = max((at[n] for n in replies if n in at), default="")
    return min((max(last, *(at[deposits[a]] for a in x)) if x else max(last, default) for x in on), default="")


def asking_since(lines: Iterable[int], at: Mapping[int, str]) -> str:
    """Since when a card asks the Director an answer: the earliest of the waiting `lines` (journal places, `at` their stamps; empty:
    none; a line `at` does not hold is left out)."""
    return min((at[n] for n in lines if n in at), default="")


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


def checked_group(
    id: str, label: str = "", state: str = "open", assignee: str = "", milestone: str = "", status: str = "", repository: str = ""
) -> IssueGroup:
    """An issue group as a caller set it, trimmed, or refused: its id a word, its label one line (default: the id), its state one of
    `ISSUE_STATES`, its assignee a GitHub login or @me (empty: anyone), its milestone one line (empty: any),
    its status one line (empty: none), its repository a repository's id in the board (empty: the default one)."""
    id, label, assignee, milestone = id.strip(), label.strip() or id.strip(), assignee.strip(), milestone.strip()
    status, repository = status.strip(), repository.strip()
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
    if repository and not WORD.fullmatch(repository):
        raise invalid("REPOSITORY", f"l'id d'un dépôt du board : un mot, minuscules, chiffres, _ - (40 au plus), pas {repository!r}")
    return IssueGroup(id, label, state, assignee, milestone, status, repository)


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


def lacking(t: CardType, f: Facts, to: str) -> tuple[str, ...]:
    """The artifact types demanded as required for the entry into `to` that the card still lacks: those `t` declares and that were
    not deposited after the demand."""
    ask = f.demands.get(to)
    return tuple(a for a in ask.required if t.artifact(a) is not None and f.deposits.get(a, 0) < ask.place) if ask else ()


def holds(t: CardType, c: Condition, f: Facts, to: str = "") -> bool:
    """A condition on a card of type `t` entering the state `to`; one that reads what `t` does not declare does not concern it, and
    holds."""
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
        case Demanded():
            return not lacking(t, f, to)


def may_write(k: JournalKind, author: str) -> bool:
    """Whether a caller of this kind (director, session, engine) may write a line of `k`."""
    return not k.by or k.by == author

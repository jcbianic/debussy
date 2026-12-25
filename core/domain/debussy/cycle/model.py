"""model: the words of a board's cycle and their pure rules, as a board's file declares them. Nothing here touches a file, a process or
the ledger, nor names a brick.

The parts of a cycle (`State`, `Column`, `CardType` and what a type carries: its types of artifact, its decisions, the kinds of line of
its journal, the `Post` of its handlers), the conditions of a state (`Deposited`, `Decided`, `Demanded`, `Tested`: a clean `measured` line after the last `state` line, card 187)
and their judgement (`holds`), the facts a cycle judges a card on (`Facts`, folded from its journal by `fold`), what it waits
for and what it is doing (`Waiting`, `Doing`), how a board weighs its activity (`Activity`, `activity`, `Watch`), and the order it gives the cards of a state (`Sort`). The cycle they make
up, and its judgement, are `judge`'s."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import ClassVar, Literal, Protocol, get_args

from debussy.artifact import ArtifactType
from debussy.kernel.clock import instant, seconds, shifted
from debussy.kernel.usual import UsualRange, usual_range
from debussy.kernel.views import View

DIRECTOR_ONLY = "director"
SESSION_ONLY = "session"
AWAITS, FAILED = (
    "awaits",
    "failed",
)  # what `[activity] first` says comes first: "awaits" is « à toi » (a card that asks or awaits), ADR 0023
STOPPED = ("idle", "failed", "unstarted")
WATCH_TRIES = 2  # the times a card stalled is told to a task steward before the core asks the Director, when `[watch]` says no `tries`
WATCH_POOL = 5  # the cards a task steward keeps when the board's `[watch]` says no `pool`

type ActivityWord = Literal[
    "done", "paused", "asks", "awaits", "failed", "running", "queued", "handed", "unstarted", "idle", "blocked", "manual"
]
DIRECTOR_WORDS: tuple[ActivityWord, ...] = (
    "asks",
    "awaits",
)  # the activities of a card that waits for the Director (ADR 0023), in the order he reads them: an answer before a verdict

OUTCOMES = ("success", "failure")


@dataclass(frozen=True)
class Sort:
    """The order a board gives the cards at one of its states (`sort` on its `[[states]]`, card 84): first the words of their activity it
    names, in that order, each a group of its own, the others after in one; then, within a group, the highest number first (`newest`, the
    default) or the last entry into the state first (`entered`). It reads no clock: a card changes place only when its number, its entry
    or its activity changes."""

    activity: tuple[ActivityWord, ...] = ()
    by: Literal["newest", "entered"] = "newest"
    WORDS: ClassVar[tuple[str, ...]] = get_args(ActivityWord.__value__)  # the vocabulary, which the grammar reads without copying it
    BY: ClassVar[tuple[str, ...]] = ("newest", "entered")

    def key(self, number: int, entered: str, word: str) -> tuple[int, bool, float, int]:
        """Where a card ranks, the smallest first: its group, then (by `entered`) no date last and the latest entry first, then its
        number, the highest first. Total: the numbers differ, so the order does not depend on the order the cards come in."""
        group = self.activity.index(word) if word in self.activity else len(self.activity)
        if self.by != "entered":
            return group, False, 0.0, -number
        return (group, True, 0.0, -number) if not entered else (group, False, -instant(entered).timestamp(), -number)


@dataclass(frozen=True)
class Deposited:
    """`{ artifact = "<type>" }`: an artifact of that type was deposited on the card."""

    type: str


@dataclass(frozen=True)
class Decided:
    """`{ decision = "<id>" }`: that decision is green and fresh."""

    decision: str


@dataclass(frozen=True)
class Demanded:
    """`{ demanded = true }`: every artifact the Director demanded for the entry into this state, as required, was deposited after the
    demand. A card's condition only; it holds when nothing was demanded for the state. It adds to the board's other conditions."""


@dataclass(frozen=True)
class ChildrenEnded:
    """`{ children = "ended" }`: every sub-card of the card, those not archived, is at an end state, whatever its outcome (ADR 0069, D7). It
    holds for a card with no sub-card."""


@dataclass(frozen=True)
class ChildrenDecided:
    """`{ children = { decision = "<id>" } }`: every sub-card of the card, those not archived, either is at an end state or has that
    decision green and fresh (card 274). A sub-card whose type declares no such decision counts, and so does a card with no sub-card.
    A class of its own, never a `Decided`: it reads the sub-cards' decisions, so it awaits no verdict of the card's."""

    decision: str


@dataclass(frozen=True)
class Blocked:
    """`{ blockers = "<state>" }`: every card that blocks this one has reached that state, one further in the board's order, or an end of
    success (card 641). A blocker ended in failure has reached none. It holds for a card nothing blocks."""

    state: str


@dataclass(frozen=True)
class Tested:
    """`{ tested = true }`: the card's tree was measured clean (`debussy test`, which measures only once every step passed, on a committed
    tree) after the card entered its current state (card 187, T4). It asks no command: the measure is the proof."""


type Condition = Deposited | Decided | Demanded | ChildrenEnded | ChildrenDecided | Blocked | Tested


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
class Child:
    """A sub-card of a card as its parent's board reads it: its number, its outcome ("": at work), the decisions of its type that are
    not green and fresh (`pending`)."""

    number: int
    outcome: str
    pending: tuple[str, ...] = ()


@dataclass(frozen=True)
class Blocker:
    """A card that blocks a card, as their board reads it: its number, the label of the state it is at, and the states of the board it
    has reached: its own and those before it, every state at an end of success, none at an end of failure. `gone`: archived or at an
    end of failure, so it reaches no further."""

    number: int
    at: str
    reached: tuple[str, ...]
    gone: bool = False


@dataclass(frozen=True)
class Facts:
    """What a board reads of a card, gathered by its brick from its journal: where it is, its type, the place in the journal of the last deposit
    of each type of artifact, the last decision taken of each (its option, its place), and the lines it was given, in order (the whole
    journal when a card is read, the kinds a board reads on its page: `weighed`). The journal's order, not the clock's."""

    state: str = ""
    deposits: dict[str, int] = field(default_factory=dict)
    decisions: dict[str, tuple[str, int]] = field(default_factory=dict)
    demands: dict[str, Demand] = field(default_factory=dict)
    wishes: dict[str, int] = field(default_factory=dict)
    type: str = ""
    lines: tuple[Line, ...] = ()
    interactive_at: int = 0  # the place of the last interactive deposit that asks something, or answer (0: none); a verdict is asked on pieces deposited after it
    feedback: dict[str, tuple[int, ...]] = field(
        default_factory=dict
    )  # for each type, the places of the Director's comments on its last deposit that ask something (a bare `conform` asks nothing): the deposit is deposited again
    talking: bool = (
        False  # the Director said something to the card's handler that it has not yet taken in (`journal.talking`): it suspends the verdict
    )
    unresolved: tuple[str, ...] = ()
    children: tuple[Child, ...] = ()
    tested: int = 0  # the place of the last `measured` line whose tree was clean (0: none), which `Tested` compares with `moved`
    moved: int = 0  # the place of the last `state` line (0: none): a verdict taken not green is asked again after it
    blockers: tuple[Blocker, ...] = ()

    @property
    def _children_at_work(self) -> tuple[int, ...]:
        """The numbers of its sub-cards, not archived, that have no outcome yet: the one definition of a parent card still waiting."""
        return tuple(k.number for k in self.children if not k.outcome)

    def _blockers_short_of(self, state: str) -> str:
        """The cards that block it and have not reached `state`, each with where it is, in words; empty: none."""
        return ", ".join(f"{b.number} ({b.at})" for b in self.blockers if state not in b.reached)

    def _children_undecided(self, decision: str) -> tuple[int, ...]:
        """The numbers of its sub-cards, not archived, still at work and without that decision green and fresh."""
        return tuple(k.number for k in self.children if not k.outcome and decision in k.pending)


class Journaled(Protocol):
    """A line of a journal as `fold` reads it, whichever brick keeps the journal: its place in it (None: not placed yet), its kind
    and its data."""

    @property
    def id(self) -> int | None: ...
    @property
    def kind(self) -> str: ...
    @property
    def data(self) -> Mapping[str, str]: ...


def fold(
    lines: Iterable[Journaled],
) -> tuple[dict[str, int], dict[str, tuple[str, int]], dict[str, Demand], int, int, dict[str, int]]:
    """What a board reads of a journal, in its order: the place of the last deposit of each type of artifact (a line of kind `artifact`,
    its data's `type`), the last decision taken of each (a line of kind `decision`: its data's `decision`, `option`), with its place,
    and the last demand for each state (a line of kind `demand`: its data's `for`, and `required` and `optional`, each a list of
    types separated by spaces), and the place of the last clean measure (a line of kind `measured` whose data's `dirty` is not `"1"`), and the place of the last `state` line, and the place of the last wish for each type (a line of kind `demand` whose `for` is empty: it
    is no demand for a state, it is never in the demands). A line not yet placed in the journal is left out. They are `Facts.deposits`,
    `Facts.decisions`, `Facts.demands`, `Facts.tested`, `Facts.moved` and `Facts.wishes`."""
    deposits: dict[str, int] = {}
    decisions: dict[str, tuple[str, int]] = {}
    demands: dict[str, Demand] = {}
    wishes: dict[str, int] = {}
    tested = 0
    moved = 0
    for e in lines:
        if e.id is None:
            continue
        if e.kind == "artifact":
            deposits[e.data["type"]] = e.id
        elif e.kind == "decision":
            decisions[e.data["decision"]] = (e.data["option"], e.id)
        elif e.kind == "demand" and not e.data["for"]:
            for t in (*e.data["required"].split(), *e.data["optional"].split()):
                wishes[t] = e.id
        elif e.kind == "demand":
            demands[e.data["for"]] = Demand(e.id, tuple(e.data["required"].split()), tuple(e.data["optional"].split()))
        elif e.kind == "measured" and e.data.get("dirty") != "1":
            tested = e.id
        elif e.kind == "state":
            moved = e.id
    return deposits, decisions, demands, tested, moved, wishes


@dataclass(frozen=True)
class Post:
    """A post the board gives (ADR 0042, D3, amended): its kind (read from the key that declares it), its brief, and the one agent who holds it:
    every assignment it gives is that agent's."""

    function: str
    agent: str
    threshold: int = 0  # its own threshold, in percent of its sessions' window (ADR 0042, D6); 0: none, its model's or the instance's
    brief: str = ""
    tunable: bool = (
        False  # a card type's handler post only: its cards may be created with a tuning, a harness, a model, an effort (ADR 0115)
    )


@dataclass(frozen=True)
class State:
    id: str
    label: str
    sources: tuple[str, ...] | None = None
    when: tuple[Condition, ...] = ()
    end: str = ""
    fold: bool = False
    steward: Post | None = None
    steward_after: int = (
        0  # minutes a card must have stayed in the state before its stage steward is told (ADR 0040, D3 amended); 0: on entry
    )
    demandable: tuple[str, ...] = ()
    sort: Sort = Sort()  # the order of the cards the board shows at it; the default: newest first
    steward_relieve_after: int = (
        0  # cards entered since its birth after which its stage steward is relieved (ADR 0042, D5 amended); 0: none
    )


type Side = Literal["high", "low", "both"]
SIDES: tuple[Side, ...] = get_args(Side.__value__)


@dataclass(frozen=True)
class Usual:
    """A figure the board tracks (ADR 0078, amendment of card 260): its `name`, one of the vocabulary Card gives, which Cycle does not
    know; the `side` that worries; and at most two targets set by hand, in the figure's unit (None: none)."""

    name: str
    side: Side
    low: float | None = None
    high: float | None = None


USUAL_LAST = 30


@dataclass(frozen=True)
class Reading:
    """A tracked figure read against its range (ADR 0078, card 262): its `value`, the `low` and `high` bounds (None: none, or no range yet),
    `n` the values a learned range comes from (0 for a fixed target), the `side` that worries and the `source` of the bounds: the
    `usual` range or a fixed `target`. The one place that says a figure is out: a bound crossed on a watched side. A figure out is
    a fact told, never a verdict (ADR 0072, D9): nothing is refused for it."""

    value: float
    low: float | None
    high: float | None
    n: int
    side: Side
    source: Literal["usual", "target"]

    @property
    def delta(self) -> float:
        """The signed gap to the bound crossed: above the high, positive; under the low, negative; 0 inside the range or with none."""
        if self.high is not None and self.value > self.high:
            return round(self.value - self.high, 6)  # no float noise in a gap a person reads
        if self.low is not None and self.value < self.low:
            return round(self.value - self.low, 6)
        return 0

    @property
    def out(self) -> bool:
        """Whether a bound is crossed on a side the board watches: false without a range, and beyond a bound nobody watches."""
        return (self.delta > 0 and self.side != "low") or (self.delta < 0 and self.side != "high")

    @property
    def status(self) -> Literal["out", "within", "unranged"]:
        """The reading in one word, so that no reader deduces it from the bounds: `out`, `within` its range, or `unranged` (no bound yet)."""
        return "out" if self.out else "within" if self.low is not None or self.high is not None else "unranged"


@dataclass(frozen=True)
class Gap:
    """A cost, a lead or a stay read against the target the board fixes it (ADR 0078): the `measure` (`cost`, `lead` or `stay`), the `state` it
    is read in (`stay` alone), its `value` and its `target`, in dollars for a cost and in seconds for the others. It is a `Reading` with
    a high bound and no low one (`reading`, the one place that judges it): its `out`, `delta`, `status`, `side`, `source`, bounds and `n` are
    what they are for any figure; `over` is its `out`. Indicative: nothing is refused or moved for it."""

    measure: str
    state: str
    value: float
    target: float

    @property
    def reading(self) -> Reading:
        """The figure against its target: watched above (a target is a ceiling), no learned range behind it (`n` 0)."""
        return Reading(self.value, None, self.target, 0, "high", "target")

    @property
    def over(self) -> bool:
        """Whether the figure is above its target: a target is indicative, and one met exactly is met."""
        return self.reading.out

    @property
    def delta(self) -> float:
        """What the figure is above its target; 0 inside it."""
        return self.reading.delta


@dataclass(frozen=True)
class Targets:
    """A board's targets (ADR 0078): `cost` in dollars and `lead` in seconds by card type, `stay` in seconds by state, and the figures it
    tracks (`usual`, in the vocabulary's order). Indicative: nothing is refused, held back or moved for them. False without cost, lead
    or stay: `usual` alone asks nothing of the pass (D5, D10)."""

    cost: tuple[tuple[str, float], ...] = ()
    lead: tuple[tuple[str, int], ...] = ()
    stay: tuple[tuple[str, int], ...] = ()
    usual: tuple[Usual, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.cost or self.lead or self.stay)

    def gaps(self, type: str, state: str, *, cost: float | None, lead_s: float | None, stay_s: float | None) -> tuple[Gap, ...]:
        """The gap of each figure read (None: not read) that has a target for the card's `type` or its `state`, in the order cost,
        lead, stay. The figures are the caller's to compute; the rule that sets them against a target is this one."""
        found = (
            ("cost", "", cost, dict(self.cost).get(type)),
            ("lead", "", lead_s, dict(self.lead).get(type)),
            ("stay", state, stay_s, dict(self.stay).get(state)),
        )
        return tuple(Gap(m, st, value, target) for m, st, value, target in found if value is not None and target is not None)

    def read(self, name: str, value: float | None, frozen: UsualRange | None) -> Reading | None:
        """The `value` of a tracked figure read against its range: the fixed target when the board sets one, else the `frozen` usual range
        the measure kept (None: none was). None for a figure the board does not track and for an absent one (`value` None)."""
        u = next((x for x in self.usual if x.name == name), None)
        if u is None or value is None:
            return None
        if u.low is not None or u.high is not None:
            return Reading(value, u.low, u.high, 0, u.side, "target")
        r = frozen or UsualRange(None, None, 0)
        return Reading(value, r.low, r.high, r.n, u.side, "usual")

    def learn(self, history: Mapping[str, Sequence[float]]) -> dict[str, UsualRange]:
        """The usual range of each tracked figure with no target set by hand (a fixed target wins, ADR 0078), from its `history`, the most
        recent value first: the median within three scaled MADs (Hampel) of the last `USUAL_LAST`. Names not tracked are not read."""
        learned: dict[str, UsualRange] = {}
        for u in self.usual:
            if u.low is not None or u.high is not None:
                continue
            learned[u.name] = usual_range(list(history.get(u.name, ()))[:USUAL_LAST])
        return learned


@dataclass(frozen=True)
class Watch:
    """A board's watch (ADR 0046): the post of its task stewards, `stalled` the minutes a card must have stood still, unexplained, to be
    told to one of them, `pool` the cards each keeps at most, `silent` the minutes a card at work may go without a line (0: the
    board does not watch for it, ADR 0046, D2 bis) and `tries` the times a card is told to one for the same entry in a state (past the
    last, the core asks the Director only if nobody did, ADR 0046, D5)."""

    steward: Post
    stalled: int
    pool: int = WATCH_POOL
    silent: int = 0
    tries: int = WATCH_TRIES

    def stalls_at(self, word: str, since: str, spoke: str) -> str:
        """The instant a card doing `word` since `since` is stalled (ADR 0046, D2): `stalled` minutes after its handler stopped
        (`STOPPED`), and none of its lines of `spoke` (the stamp of the last line it said where it is, or of a kind its type declares;
        empty: none) was written since. Empty when it is no candidate. No state's name enters it."""
        if word not in STOPPED or (spoke and seconds(since, spoke) > 0):
            return ""
        return shifted(since, self.stalled * 60)

    def _stalls(self, word: str, since: str, spoke: str, now: str, active: int = 0) -> bool:
        """Whether a card doing `word` since `since` is stalled at `now`: its instant (`stalls_at`) has come. `active`: what still works
        for the card (runs, delegations, waits, jobs): above 0, it is never stalled, whatever the word (`failed` comes before `running`)."""
        at = self.stalls_at(word, since, spoke)
        return not active and bool(at) and seconds(at, now) >= 0

    def silences_at(self, word: str, last: str) -> str:
        """The instant a card doing `word` is silent (ADR 0046, D2 bis): `silent` minutes after `last`, the stamp of the last line of its
        journal, whoever wrote it, while it is `running`. Empty when it is no candidate or the board gives no `silent`. No state's name
        enters it."""
        if not self.silent or word != "running" or not last:
            return ""
        return shifted(last, self.silent * 60)


@dataclass(frozen=True)
class Column:
    id: str
    label: str
    states: tuple[str, ...]
    drain: bool = False


def brief(a: ArtifactType) -> str:
    """What a type of artifact must hold, as a line for a session: « Label » : description (empty: it has none)."""
    return f"« {a.label} » : {a.description}" if a.description else ""


@dataclass(frozen=True)
class Option:
    id: str
    label: str
    green: bool = False
    note: bool = False
    closes: bool = False  # it says so to whoever decides; the handler closes, never the engine


@dataclass(frozen=True)
class Decision:
    id: str
    label: str
    options: tuple[Option, ...]
    on: tuple[str, ...] = ()  # the artifact types it is taken on; always the Director's (ADR 0065, D6)

    def option(self, id: str) -> Option | None:
        return next((o for o in self.options if o.id == id), None)


@dataclass(frozen=True)
class JournalKind:
    id: str
    label: str
    by: str = ""  # DIRECTOR_ONLY, SESSION_ONLY, or "": either
    answers: str = ""


class _Declared(Protocol):
    """What a board's file declares under an id."""

    @property
    def id(self) -> str: ...


def by_id[T: _Declared](declared: Iterable[T]) -> dict[str, T]:
    """What a file declares, by its id (the first of an id declared twice). A cycle and a type keep it: a board judged asks them the same
    few ids for each line of each journal."""
    found: dict[str, T] = {}
    for x in declared:
        found.setdefault(x.id, x)
    return found


@dataclass(frozen=True)
class CardType:
    """What a card of this type carries (its types of artifact, its decisions, the kinds of line of its journal, its handler) and
    where it goes: its path among the board's states, in their order, and the `from` it gives some of them in place of the board's."""

    id: str
    label: str
    artifacts: tuple[ArtifactType, ...] = ()
    decisions: tuple[Decision, ...] = ()
    journal: tuple[JournalKind, ...] = ()
    handler: Post | None = None
    states: tuple[str, ...] = ()  # its path; empty: every state (a card off its type, moved by the board alone)
    sources: tuple[tuple[str, tuple[str, ...]], ...] = ()  # (state, from) its own; the others keep the board's, kept to its path

    @cached_property
    def _artifacts(self) -> dict[str, ArtifactType]:
        return by_id(self.artifacts)

    @cached_property
    def _decisions(self) -> dict[str, Decision]:
        return by_id(self.decisions)

    @cached_property
    def _kinds(self) -> dict[str, JournalKind]:
        return by_id(self.journal)

    @cached_property
    def _answers(self) -> dict[str, tuple[JournalKind, ...]]:
        """The kinds that answer a kind, by its id: only those that something answers."""
        asked = dict.fromkeys(k.answers for k in self.journal if k.answers)
        return {a: tuple(k for k in self.journal if k.answers == a) for a in asked}

    def artifact(self, id: str) -> ArtifactType | None:
        return self._artifacts.get(id)

    def decision(self, id: str) -> Decision | None:
        return self._decisions.get(id)

    def kind(self, id: str) -> JournalKind | None:
        return self._kinds.get(id)

    def answering(self, id: str) -> tuple[JournalKind, ...]:
        """The kinds that answer the kind `id`, in the order the type declares them."""
        return self._answers.get(id, ())

    def question(self) -> JournalKind | None:
        """The kind of line the Director answers (a kind of the type, `by` the Director, that answers another): the kind to ask him with;
        None when the type has none."""
        return next((q for k in self.journal if k.by == DIRECTOR_ONLY and k.answers and (q := self.kind(k.answers)) is not None), None)

    def answered(self, f: Facts) -> set[tuple[int, str]]:
        """The lines of the card already answered, each as (its place, its kind): those a line of a kind that answers it names (`to`)."""
        return {(x.to, k.answers) for x in f.lines if x.to and (k := self.kind(x.kind)) is not None and k.answers}


OFF = CardType("", "hors type")  # the type of a card whose board no longer declares its own: it carries nothing, moves by the board alone


@dataclass(frozen=True)
class Waiting:
    """A line of a card's journal that waits for its answer: the line, its kind, and the kinds that answer it."""

    line: Line
    kind: JournalKind
    answering: tuple[JournalKind, ...]

    @property
    def _directors(self) -> tuple[JournalKind, ...]:
        """The kinds the Director may write to answer it: when there is one, the line waits for him."""
        return tuple(k for k in self.answering if may_write(k, "director"))

    @property
    def by(self) -> str:
        """Who may write the answer: `DIRECTOR_ONLY`, `SESSION_ONLY`, or "" (the Director or a session)."""
        kinds = {k.by for k in self.answering}
        return kinds.pop() if len(kinds) == 1 else ""


class WaitedOn(View):
    """One thing a card waits for, as data: the console writes it in its reader's language, `words` in French for an agent. By `verb`:

    answer, form      the Director's answer to the line, to the questionnaire `n`
    decide            the decision `label`
    deposit, redeposit   the piece `label`, absent, or deposited before what `why` says: the answers, his feedback, the verdict `verdict`
    move              the handler's move after the decision `label`, taken `verdict`
    report            the report of `agent` (`agent_name`), from its `session`, whose mission is `label`
    place             a place for a message to the `session` named `label` (of `agent`, when it is a delegation's); `below`: to one of its sub-sessions
    run               a place for the run of the session named `label`
    barrier           what a barrier of Session says, `label`: its words, as they are
    job               the job `n` of the queue, its command `label`: `place` in line, 0 when it runs
    stage             the stage steward of the state `label`"""

    verb: Literal["answer", "form", "decide", "deposit", "redeposit", "move", "report", "place", "below", "run", "barrier", "job", "stage"]
    label: str = ""
    n: int = 0
    place: int = 0
    why: Literal["", "answers", "feedback", "verdict"] = ""
    verdict: str = ""
    agent: str = ""
    agent_name: str = ""
    session: str = ""

    @property
    def words(self) -> str:
        """What an agent and the CLI read of it."""
        match self.verb:
            case "answer":
                return f"réponse à la question {self.n}"
            case "form":
                return f"réponse au questionnaire {self.n}"
            case "deposit":
                return f"déposer « {self.label} »"
            case "redeposit":
                before = {"answers": "aux réponses", "feedback": "aux retours du Directeur"}.get(self.why, f"au verdict « {self.verdict} »")
                return f"redéposer « {self.label} » (antérieur {before})"
            case "move":
                return f"verdict « {self.label} » : {self.verdict}"
            case "report":
                return f"rapport de {self.agent_name or self.agent} (session {self.session})"
            case "place":
                return f"message à {self.label}, attend une place"
            case "below":
                return f"message à une sous-session de {self.label}, attend une place"
            case "run":
                return f"session {self.label}"
            case "job":
                return f"{self.n} « {self.label} », " + (f"en file n° {self.place}" if self.place else "en cours")
            case "stage":
                return f"stage steward de l'état {self.label}"
            case _:
                return self.label


@dataclass(frozen=True)
class Wait:
    """What moves for a card outside its handler's run, and that the card tells its cycle (card 50): `who` it waits for (`job`, a
    `delegation` at work, or the `queue`: a message that waits a place), `on` what, `since` when (a stamp: queued, started, the
    message's arrival) and whether it `going` on (false: it waits its place)."""

    who: Literal["job", "delegation", "queue"]
    on: WaitedOn
    since: str
    going: bool = False


@dataclass(frozen=True)
class Works:
    """What a card tells its board of the agent that makes it move forward and of its sessions, for its activity (`Activity.doing`):
    whether its type gives it a handler (`handled`), that handler's status (`handler_status`; empty: it has none)
    and when its last run started and ended (empty: none, or still going), how many of its sessions, or of their trees, are in a run
    (`active`), how many sub-sessions of its sessions have a message waiting (`sub_waiting`) and its place in its board's queue (`turn`; 0: it waits
    for none), since when the Director has put it aside (`paused`; empty: it is not, ADR 0059) and what moves for it outside its
    handler's run (`waits`, card 50), and whether its stage steward has it in hand (`handed`: the entry it is in was told to the
    steward of its state, and that post is on)."""

    handled: bool = False
    handler_status: str = ""
    started_at: str = ""
    ended_at: str = ""
    active: int = 0
    sub_waiting: int = 0
    turn: int = 0
    paused: str = ""
    waits: tuple[Wait, ...] = ()
    handed: bool = False

    @property
    def wait(self) -> Wait | None:
        """The wait it shows: none while its handler is in a run (that run is its work); else the first that goes on, then the
        oldest. The one place that chooses."""
        if self.handler_status in ("starting", "running") or not self.waits:
            return None
        return min(self.waits, key=lambda w: (not w.going, w.since))


@dataclass(frozen=True)
class Doing:
    """What a card is doing now: its activity (`word`), since when (a stamp), how late it is and whether it is stalled. `late_by` is how
    many times over its board's threshold it has waited for the Director, whole (0: within it); None when the board has no threshold or
    the card does not wait for him. `late`: it is past the threshold."""

    word: ActivityWord
    since: str
    late: bool = False
    late_by: int | None = None
    stalled: bool = False
    waits_for: str = field(
        default="", compare=False
    )  # who it waits for: `director`, `handler`, `queue`, `stage`, `job` or `delegation`; empty: nothing is identified (`CycleRules.doing`)
    waits_on: tuple[WaitedOn, ...] = field(default=(), compare=False)
    waits_at: str = field(
        default="", compare=False
    )  # since when, when what it waits for dates itself (a barrier's verdict, a message in line); empty: it does not


@dataclass(frozen=True)
class Activity:
    """How the board weighs its cards' activity (ADR 0023): which comes `first` when a card awaits the Director and its handler
    failed (`AWAITS` or `FAILED`), and after how many minutes a card awaiting the Director is `late` (0: never). `doing` weighs a
    card by them: the weighing is the board's, not its cycle's."""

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
        told: str = "",
    ) -> Doing:
        """What a card is doing now (`activity`), since when and whether it is late at `now`. `end`: it is at an end state of its
        cycle. It asks the Director an answer for each waiting line he may answer (`lines`: its place in the journal; `asking_since`
        dates it from `at`), and for each open question of a questionnaire (`questions`: their places, v5 ADR 0023 D15), and awaits his verdict for each decision only he takes (`on`: the artifact types it is taken on, one list
        a decision; `awaiting_since` dates it from `deposits` and `at`, not before the last of the `replies`, the answers it was
        given). It never does both: it asks first. A wait is `late` once it has lasted this board's `late` minutes, whichever word. `entered`: when it entered its state, what an
        activity with no date of its own is since."""
        asked = [*lines, *questions]
        asking = asking_since(asked, at)
        awaiting = awaiting_since(on, deposits, at, entered, replies, told, works.ended_at)
        word = activity(
            end=end,
            asks=bool(asked),
            awaits=bool(on),
            failed_first=self.first == FAILED,
            handled=works.handled,
            handler_status=works.handler_status,
            active=works.active,
            turn=works.turn,
            waiting=works.sub_waiting + sum(not w.going for w in works.waits),
            moving=any(w.going for w in works.waits),
            paused=bool(works.paused),
            handed=works.handed,
        )
        rested = works.ended_at or works.started_at
        since = {"asks": asking, "awaits": awaiting, "failed": rested, "idle": rested, "queued": rested}.get(word) or entered
        if word in ("running", "queued") and not works.turn and (w := works.wait):
            since = w.since
        since = works.paused if word == "paused" else since
        late_by = int(minutes(since, now) // self.late) if self.late and word in DIRECTOR_WORDS else None
        return Doing(word, since, late=bool(late_by), late_by=late_by)


def activity(
    *,
    end: bool,
    asks: bool = False,
    awaits: bool,
    failed_first: bool,
    handled: bool,
    handler_status: str,
    active: int,
    turn: int = 0,
    waiting: int = 0,
    moving: bool = False,
    paused: bool = False,
    handed: bool = False,
) -> ActivityWord:
    """What a card is doing now, the first that holds (ADR 0023): `done` at an end state of its board; then `paused` when the Director
    put it aside (ADR 0059), whatever it awaits; then `asks` (a waiting line the
    Director may answer), `awaits` (a decision he alone takes) and `failed` (its handler failed or was lost): a
    card that asks is never said to await, and its board says whether `failed` comes before them both; `running` when one of its sessions or of their trees is in a run (`active`); `queued` when it waits its turn
    (`turn`, its place in the line: its board is full, or its state), when a soft barrier holds its handler, or when something
    waits a place (`waiting`: a message to a session below its own, to a delegation or to its handler); `running` too when
    something goes on outside its handler's run (`moving`: a delegation at work, card 50); `handed` when its state's stage steward
    has it in hand (`handed`), what comes before `unstarted`, `idle` and `manual`; `unstarted` when its type gives it a handler it does not have; `idle` when its
    handler rests; `manual` when its type gives it none. `handler_status` is its handler's status, empty when it has none."""
    if end:
        return "done"
    if paused:
        return "paused"
    you: list[tuple[ActivityWord, bool]] = [("asks", asks), ("awaits", awaits)]
    failed: tuple[ActivityWord, bool] = ("failed", handler_status in ("failed", "lost"))
    for word, holds in [failed, *you] if failed_first else [*you, failed]:
        if holds:
            return word
    if turn:
        return "queued"
    if active or moving:
        return "running"
    if handler_status == "held" or waiting:
        return "queued"
    if handed:
        return "handed"
    if handler_status:
        return "idle"
    return "unstarted" if handled else "manual"


def awaiting_since(
    on: Iterable[Sequence[str]],
    deposits: Mapping[str, int],
    at: Mapping[int, str],
    default: str,
    replies: Iterable[int] = (),
    told: str = "",
    rested: str = "",
) -> str:
    """Since when a card awaits the Director's verdict, the earliest of what it awaits (empty: nothing): for each decision, the last
    deposit of the artifacts it is taken on (`default`, the card's entry in its state, for a decision on none), and not before the last
    answer it was given (`replies`) nor the card's entry in its state (`default`: a verdict asked again on a deposit older than the
    entry is awaited since the entry). A message of the Director told after a decision's deposits (`told`: its stamp) is taken in when its
    handler rests (`rested`): the verdict is awaited from then. `deposits` and `replies` are journal places, `at` their stamps; a line
    `at` does not hold is left out."""
    last = max((at[n] for n in replies if n in at), default="")
    since = [max(last, default, *(at[deposits[a]] for a in x if a in deposits and deposits[a] in at)) for x in on]
    return min((max(s, rested) if told and told > s else s for s in since), default="")


def asking_since(lines: Iterable[int], at: Mapping[int, str]) -> str:
    """Since when a card asks the Director an answer: the earliest of the waiting `lines` (journal places, `at` their stamps; empty:
    none; a line `at` does not hold is left out)."""
    return min((at[n] for n in lines if n in at), default="")


def minutes(since: str, now: str) -> float:
    """The minutes from one of the ledger's stamps to another."""
    return seconds(since, now) / 60


def pieces(t: CardType, x: Decision, f: Facts) -> tuple[str, ...]:
    """What a decision covers on this card: the artifact types of its `on` that the card must carry, and those it may go without
    once deposited; an optional one not deposited is ignored (ADR 0021, card 67)."""
    return tuple(a for a in x.on if f.deposits.get(a) or not ((d := t.artifact(a)) and d.optional))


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
        case Demanded():
            return not lacking(t, f, to)
        case ChildrenEnded():
            return not f._children_at_work
        case ChildrenDecided(decision=x):
            return not f._children_undecided(x)
        case Blocked(state=s):
            return not f._blockers_short_of(s)
        case Tested():
            return f.tested > f.moved


def may_write(k: JournalKind, author: str) -> bool:
    """Whether a caller of this kind (director, session, engine) may write a line of `k`."""
    return not k.by or k.by == author

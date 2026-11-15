"""views: the requests and the views of the Board brick, as pydantic models: what crosses its interface. The CLI prints them, the
gateway serves them as JSON, the console mirrors them (`core/console/layers/board/app/utils/boards.ts`). A malformed request is a
`pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, Field

from debussy.agent import Agent, AssignmentView
from debussy.artifact import ArtifactType
from debussy.board import definition, poste
from debussy.board import model as d
from debussy.board.records import BoardEntry, BoardLine, LineKind
from debussy.git import Issue
from debussy.kernel.caller import key, shown
from debussy.kernel.views import View
from debussy.session import SessionView

type FileStatus = Literal["same", "changed", "invalid", "missing"]


class NewBoard(BaseModel):
    """What the Director asks for a new board: its id (its file's name, fixed), its name, what it is for, in free text, the repository
    its cards move forward and the path of its clone on this machine. A session writes its file in the instance's repository from
    that."""

    id: str = Field(min_length=1)
    name: str = ""  # default: the id
    brief: str = ""  # what the board is for: its states, what it takes to enter them… in the Director's words
    repository: str = ""  # owner/name; default: the instance's Product
    clone: str = ""  # an absolute path; default: in the instance's runtime (<runtime>/clones/<id>)


class GroupIssues(BaseModel):
    """An issue group of a board, set: its id (a word), its label (default: the id), and its filters: the issues' state (open, closed,
    all), whom they are assigned to (a GitHub login, @me by default; empty: anyone), their milestone (its title; empty: any), the status their project gives them
    (empty: none; what the arming dialog first shows, the Director may choose another there)."""

    id: str = Field(min_length=1)
    label: str = ""
    state: str = "open"
    assignee: str = "@me"
    milestone: str = ""
    status: str = ""
    repository: str = ""  # the id of one of the board's repositories; empty: its default one


CAPACITY_MAX = d.CAPACITY_MAX


class SetCapacity(BaseModel):
    """A board's capacity, set: how many of its cards may work at once, or be at its `state` at once, from 0 (no limit) to `CAPACITY_MAX`."""

    value: int = Field(ge=0, le=CAPACITY_MAX)
    state: str = ""  # empty: the board's own capacity


class ApplyPreset(BaseModel):
    """One of a board's presets, applied (ADR 0054): its id in the board's file."""

    preset: str = Field(min_length=1)


class SetQueueShare(BaseModel):
    """A board's share of the queue, set: how many of the jobs its sessions ask to run may run at once, from 0 (none: only the instance's cap)
    to `CAPACITY_MAX`."""

    value: int = Field(ge=0, le=CAPACITY_MAX)


class Describe(BaseModel):
    """What the Director changes of a board's own words: its name, its description, its icon, its colour; what is not given stays as it
    is, an empty icon or colour goes back to its default."""

    name: str | None = Field(default=None, min_length=1)
    description: str | None = None
    icon: str | None = None
    color: str | None = None


class SetPause(BaseModel):
    """A state paused, or its pause lifted: while it is paused, no card is placed at it that was not there when it was paused. With no
    `state`, the board itself: while it is paused, it starts no card in line and opens no routine (ADR 0048)."""

    paused: bool
    state: str = ""  # empty: the board's own pause


class PauseView(View):
    board: str
    state: str = ""  # empty: the board's own
    paused: bool


class CapacityView(View):
    board: str
    capacity: int = 0  # 0: no limit
    state: str = ""  # empty: the board's own


class QueueShareView(View):
    board: str
    share: int = 0  # 0: none, only the instance's cap holds its jobs


class NewType(BaseModel):
    """A card type the Director asks of a board: its id (a word), its label, and in free text what it is for (its path, when to choose
    it). The board's master writes it in the board's file from that."""

    id: str = Field(min_length=1)
    label: str = ""  # default: the id
    brief: str = ""


class Designate(BaseModel):
    """The path designated for the clone of one of a board's repositories (`repository`, its id in the board; "": its default one),
    absolute; "" designates none (Debussy's clone, in the instance's runtime)."""

    path: str = ""
    repository: str = ""


class HolderView(View):
    """An agent at a post, its weight, and its share of the post's assignments in percent (rounded)."""

    agent: str
    weight: int
    share: int


class PostView(View):
    """A post of the board (ADR 0042, D3): its function, and the agents who hold it."""

    function: str
    agents: list[HolderView]

    @classmethod
    def of(cls, p: d.Post) -> PostView:
        shares = p.shares()
        return cls(function=p.function, agents=[HolderView(agent=a, weight=w, share=shares[a]) for a, w in p.agents])


class StateView(View):
    id: str
    label: str
    start: bool = False  # where a card of the board is born
    sources: list[str] | None = None  # `from`: the states a card may come from; None: any
    when: str = ""  # what it takes to enter, in words; empty: nothing
    end: Literal["", "success", "failure"] = ""  # an end state, a card there is done, and how; empty: none
    fold: bool = False  # the console shows its cards folded to a line by default
    master: PostView | None = None  # its Stage Master's post (ADR 0040, 0042); None: none
    demandable: list[str] = []  # the artifact types the Director may demand for entering it (ADR 0044, D4); empty: none

    @classmethod
    def of(cls, s: d.State, x: definition.Cycle) -> StateView:
        return cls(
            id=s.id,
            label=s.label,
            start=s.id == x.start,
            sources=list(s.sources) if s.sources is not None else None,
            when=" et ".join(x.describe(c) for c in s.when),
            end="success" if s.end == "success" else "failure" if s.end == "failure" else "",
            fold=s.fold,
            master=PostView.of(s.master) if s.master else None,
            demandable=list(s.demandable),
        )


class MoveView(View):
    """A state a card, or a lane, may be moved to on its board, and why its board refuses it now (`refused`, in words; empty: admitted).
    The board judges it once (`model.admit`); the card or the lane carries it, the console draws a refused move disabled with its reason."""

    state: str
    label: str
    refused: str = ""


class StepView(View):
    """A state of a card's board, as a step a demand may aim at: its id, its label and the artifact types that may be demanded for it."""

    state: str
    label: str
    demandable: list[str] = []


class RetypeView(View):
    """A type a card may be given on its board, and why its board refuses it now (`refused`, in words; empty: admitted), judged once
    (`definition.Cycle.retype`); the console offers a refused one disabled, with its reason."""

    type: str
    label: str
    refused: str = ""


class ColumnView(View):
    id: str
    label: str
    states: list[str]

    @classmethod
    def of(cls, c: d.Column) -> ColumnView:
        return cls(id=c.id, label=c.label, states=list(c.states))


class ArtifactTypeView(View):
    id: str
    label: str
    group: str = ""  # the category the console files it under; empty: none
    form: str = "file"  # file, questionnaire, link or captures
    optional: bool = False  # a card may never carry it: its page shows it from the first deposit
    interactive: str = "never"  # never, optional or always: whether a deposit of it suspends the verdict until it is answered
    description: str = ""  # what it must hold; empty: the board says nothing
    axes: dict[str, list[str]] = {}  # captures: each axis its board declares, with its values; empty: none
    default: dict[str, str] = {}  # captures: the value a capture takes on an axis when it names none; an axis left out: its first value

    @classmethod
    def of(cls, a: ArtifactType) -> ArtifactTypeView:
        return cls(
            id=a.id,
            label=a.label,
            group=a.group,
            form=a.form,
            optional=a.optional,
            interactive=a.interactive,
            description=a.description,
            axes={n: list(v) for n, v in a.axes},
            default=dict(a.default),
        )


class OptionView(View):
    id: str
    label: str
    green: bool = False  # it opens the condition on its decision
    note: bool = False  # it is taken with a note


class DecisionView(View):
    """A decision the board declares: its name, the artifacts it is taken on, its options. The Director alone takes it (ADR 0065)."""

    id: str
    label: str
    on: list[str] = []
    options: list[OptionView]

    @classmethod
    def of(cls, x: d.Decision) -> DecisionView:
        return cls(
            id=x.id,
            label=x.label,
            on=list(x.on),
            options=[OptionView(id=o.id, label=o.label, green=o.green, note=o.note) for o in x.options],
        )


class ActivityView(View):
    """How the board weighs its cards' activity (ADR 0023): which comes first when a card awaits the Director and its orchestrator
    failed (`awaits` or `failed`), and after how many minutes a card awaiting the Director is late (0: never)."""

    first: str = d.AWAITS
    late: int = 0

    @classmethod
    def of(cls, a: d.Activity) -> ActivityView:
        return cls(first=a.first, late=a.late)


class RoutineView(View):
    """A routine the board declares (ADR 0041): a card it opens by itself, `every` minutes apart, of `type` (empty: the board's first),
    with its `title` and `brief`, when the account's `quota` is at worst that level and at least `places` places are left (empty, 0:
    no condition)."""

    id: str
    label: str
    every: int
    title: str
    type: str = ""
    brief: str = ""
    quota: str = ""
    places: int = 0

    @classmethod
    def of(cls, r: definition.Routine) -> RoutineView:
        return cls(id=r.id, label=r.label, every=r.every, title=r.title, type=r.type, brief=r.brief, quota=r.quota, places=r.places)


class PresetView(View):
    """A preset the board declares (ADR 0054): its id and what a person reads of it."""

    id: str
    label: str

    @classmethod
    def of(cls, p: definition.Preset) -> PresetView:
        return cls(id=p.id, label=p.label)


class TestStepView(View):
    """A step of the suite `debussy test` runs for the board (ADR 0052): its `argv`, run without a shell in `cwd` (relative to the
    repository's root, empty: the root), through the queue when `heavy`."""

    __test__ = False  # not a test of pytest's

    id: str
    argv: list[str]
    cwd: str = ""
    heavy: bool = False

    @classmethod
    def of(cls, s: definition.TestStep) -> TestStepView:
        return cls(id=s.id, argv=list(s.argv), cwd=s.cwd, heavy=s.heavy)


class WatchView(View):
    """The board's watch (ADR 0046): the post of its task masters, the cards each keeps at most (`pool`) and the minutes (`stalled`) a
    card must have stood still, unexplained, to be told to one."""

    master: PostView
    pool: int
    stalled: int

    @classmethod
    def of(cls, w: d.Watch) -> WatchView:
        return cls(master=PostView.of(w.master), pool=w.pool, stalled=w.stalled)


class JournalKindView(View):
    """A kind of line a card's journal takes besides the core's: its label, who writes it (`director`, `session`; empty: either), and
    the kind it answers (`answers`; empty: none): a line of it names the line it answers (ADR 0024, D13)."""

    id: str
    label: str
    by: str = ""
    answers: str = ""

    @classmethod
    def of(cls, k: d.JournalKind) -> JournalKindView:
        return cls(id=k.id, label=k.label, by=k.by, answers=k.answers)


class WaitingView(View):
    """A line of a card's journal that waits for its answer (ADR 0024, D13), as its board's rules read it: its place (`id`), its kind
    and the kind's label, who may write the answer (`by`: `director`, `session`, empty: either), and the kinds the Director may write
    to answer it (`answerable`; empty: he cannot, and the line does not wait for him)."""

    id: int
    kind: str
    label: str
    by: str = ""
    answerable: list[JournalKindView] = []

    @classmethod
    def of(cls, w: d.Waiting) -> WaitingView:
        return cls(id=w.line.id, kind=w.kind.id, label=w.kind.label, by=w.by, answerable=[JournalKindView.of(k) for k in w.directors])


class CardTypeView(View):
    """A card type of the board: what a card of it carries (its types of artifact, its decisions, the kinds of line of its journal), the
    orchestrator it is given (None: none), and its path: the states its cards go through, in order, where they are born, the `from` it
    gives some of them in place of the board's."""

    id: str
    label: str
    states: list[str] = []
    birth: str = ""
    sources: dict[str, list[str]] = {}
    artifacts: list[ArtifactTypeView] = []
    decisions: list[DecisionView] = []
    journal: list[JournalKindView] = []
    orchestrator: PostView | None = None
    branch: str = ""  # a lane type's: the prefix of its lanes' branch; empty for a card type
    wake: list[str] = []  # a lane type's: the states of cards that wake its orchestrator; empty: every state

    @classmethod
    def of(cls, t: d.CardType, x: definition.Cycle) -> CardTypeView:
        o = t.orchestrator
        return cls(
            id=t.id,
            label=t.label,
            states=list(t.states) or [s.id for s in x.states],
            birth=x.birth(t),
            sources={s: list(w) for s, w in t.sources},
            artifacts=[ArtifactTypeView.of(a) for a in x.staged(t)],
            decisions=[DecisionView.of(y) for y in t.decisions],
            journal=[JournalKindView.of(k) for k in t.journal],
            orchestrator=PostView.of(o) if o else None,
            branch=t.branch,
            wake=list(t.wake),
        )


class IssueGroupView(View):
    """An issue group of the board, as the ledger keeps it: its filters (`state`: open, closed, all; `assignee`: a login or @me, empty:
    anyone; `milestone`: a title, empty: any), and those filters in words (`criteria`), computed once, here."""

    id: str
    label: str
    state: str = "open"
    assignee: str = ""
    milestone: str = ""
    status: str = ""
    criteria: str = ""
    repository: str = ""  # the id of the repository it reads, the default one's when the group names none (`repositories`: the board's)
    connected: bool = False  # it reads a connected repository, not the default one

    @classmethod
    def of(cls, g: d.IssueGroup, repositories: Sequence[definition.Repository] = ()) -> IssueGroupView:
        read = next((r.id for r in repositories if (r.id == g.repository if g.repository else r.default)), g.repository)
        return cls(
            id=g.id,
            label=g.label,
            state=g.state,
            assignee=g.assignee,
            milestone=g.milestone,
            status=g.status,
            criteria=d.criteria(g),
            repository=read,
            connected=bool(g.repository) and not any(r.id == g.repository and r.default for r in repositories),
        )


class IssueGroups(View):
    """A board's issue groups, in the order they were first set (the first is the default), once one was set or removed."""

    board: str
    groups: list[IssueGroupView]


class IssueProjectView(View):
    """An issue's place on a GitHub Project: its title, and the issue's status there (empty: none)."""

    project: str = ""
    status: str = ""


class IssueView(View):
    """An issue of the board's repository as GitHub told it when it was read: `ref` (`owner/name#12`) is what a card armed from it
    keeps."""

    ref: str
    number: int
    title: str
    url: str = ""
    body: str = ""
    state: str = "open"
    assignees: list[str] = []
    milestone: str = ""
    labels: list[str] = []
    updated_at: str = ""
    projects: list[IssueProjectView] = []

    @classmethod
    def of(cls, repository: str, i: Issue) -> IssueView:
        return cls(
            ref=d.issue_ref(repository, i.number),
            number=i.number,
            title=i.title,
            url=i.url,
            body=i.body,
            state=i.state,
            assignees=list(i.assignees),
            milestone=i.milestone,
            labels=list(i.labels),
            updated_at=i.updated_at,
            projects=[IssueProjectView(project=p.project, status=p.status) for p in i.projects],
        )


class IssueListing(View):
    """The issues of one of the board's groups, read on GitHub now, in the board's repository, the newest first."""

    board: str
    group: IssueGroupView
    repository: str
    statuses: list[str]  # the statuses the issues read have on their projects, each once: what the dialog may filter on
    issues: list[IssueView]


class Allowed(View):
    """A decision a card may be given, as its board names it: the decision and the option, their labels, whether the option is green."""

    decision: str
    label: str
    option: str
    option_label: str
    green: bool = False


class Asked(View):
    """A demand a card may be given, as its board names it: the state it aims at and its label, the artifact types it asks (ids), those
    required and those optional."""

    state: str
    label: str
    required: list[str]
    optional: list[str]
    briefs: list[str] = []  # what each type asked that has a description must hold, a line each: « Label » : description


class DemandedView(View):
    """An artifact type demanded for a state of a card, with the labels its board gives: whether it is required, deposited after the
    demand, missing (required and not deposited), and asked by the board anyway (`always`)."""

    state: str
    state_label: str
    type: str
    type_label: str
    required: bool
    deposited: bool
    missing: bool
    always: bool
    description: str = ""  # what the type must hold (its board's)


class Orchestration(View):
    """What a card of the board is given as its orchestrator, from the board's rules alone: its role, the board's declaration of it
    (the instance's, the Agent brick's to read, is below it), and what it is told first before its card. Where it works is
    the board's `workdir`."""

    role: str
    over: Agent | None = None
    brief: str
    after: int = 0  # a stage master's: the minutes a card must have stayed in its state before it is told (0: on entry)
    pruning: bool = False  # the archivist's: the instance asks it to prune the artifacts too (`[archive] prune`, ADR 0056)
    archiving: bool = False  # the archivist's, the instance's (ADR 0056): a stage master of a final state no state of the board names
    threshold: int = 0  # its post's threshold, in percent of its sessions' window (ADR 0042, D6); 0: its post says none
    pool: int = 0  # a task master's: the cards it keeps at most
    stalled: int = 0  # a task master's: the minutes a card must have stood still, unexplained, to be told to it


class RepositoryView(View):
    """One of a board's repositories (ADR 0056): its id in the board, its owner/name, what is found in it, and whether it is the default one."""

    id: str
    repository: str
    role: str = ""
    default: bool = False
    product: bool = False  # the instance's Product, which a file that names no repository gets as its default one


class BoardView(View):
    """A board: who made it and when, and its active definition as the core reads it, its look (its icon and its colour) included; or,
    when that definition no longer reads (Debussy's grammar changed since it was adopted), why (`problem`), with nothing of it but its
    name: no state, no column, no type, the default look, until its file is repaired."""

    id: str
    name: str
    description: str = ""
    created_at: str
    updated_at: str
    requester: str = "director"
    requester_name: str = "director"
    start: str
    states: list[StateView]
    columns: list[ColumnView]
    types: list[CardTypeView] = []  # its card types, the first the default (the implicit one when its file declares none)
    issues: list[
        IssueGroupView
    ] = []  # its issue groups, kept by the ledger, the first the default: what a card may be armed from, each on its repository
    master: PostView | None = PostView.of(d.MASTER_POST)  # its Board Master's post; None: it has none (`master = false`)
    activity: ActivityView = ActivityView()
    routines: list[RoutineView] = []  # the cards it opens by itself, in its file's order (ADR 0041)
    watch: WatchView | None = None  # its task masters (ADR 0046); None: it has none
    repositories: list[
        RepositoryView
    ] = []  # its file's, the default one marked; the instance's Product alone (id `product`) when its file names none
    migration: str = (
        ""  # its file says `[board] repository`, the former form: the `[[repositories]]` to write instead; empty: nothing to migrate
    )
    decided_by: list[str] = []  # where a decision of its file still says `by`, the former form (ADR 0065): to remove; empty: none
    icon: str = d.DEFAULT_ICON  # one of `model.ICONS`, a name of Lucide's
    color: str = ""  # one of `model.COLORS`; empty: none
    is_self: bool = False  # the board of the instance itself (its file says `self = true`)
    group: str = ""  # the name of the group of boards it is in, from the instance's `[[groups]]`; empty: a group without a name
    group_rank: int = 0  # where its group stands, from 0: boards listed one after the other with the same rank are one group
    model: str = ""  # the core's model its file takes (`poste`: a post's board, ADR 0051); empty: it declares its own definition
    capacity: int = 0  # how many of its cards may work at once, kept by the ledger; 0: no limit
    state_capacity: dict[str, int] = {}  # how many may be at a state at once, by state, for those with a limit; kept by the ledger
    state_pause: dict[str, str] = {}  # the states that are paused, by state, with since when; kept by the ledger
    paused: bool = False  # the board is paused (ADR 0048): it starts no card in line, opens no routine; kept by the ledger
    presets: list[PresetView] = []  # the sets of settings its file declares, in its order (ADR 0054)
    preset: str = ""  # the last preset applied, still declared by its file; kept by the ledger; empty: none
    modified: bool = False  # a setting that `preset` names has moved since it was applied (computed here, from the ledger's settings)
    post: bool = False  # a post's board (ADR 0051), reached from its post: the sidebar and the card form leave it out
    problem: str = ""  # why its active definition no longer reads; empty: it reads

    @classmethod
    def unreadable(
        cls,
        b: BoardEntry,
        problem: str,
        names: Mapping[str, str],
        capacity: int = 0,
        state_capacity: Mapping[str, int] | None = None,
        state_pause: Mapping[str, str] | None = None,
        paused: bool = False,
        place: tuple[str, int] = ("", 0),
    ) -> BoardView:
        return cls(
            id=b.id,
            name=b.name,
            created_at=b.created_at,
            updated_at=b.updated_at,
            requester=key(b.requester),
            requester_name=shown(b.requester, names),
            start="",
            states=[],
            columns=[],
            capacity=capacity,
            state_capacity=dict(state_capacity or {}),
            state_pause=dict(state_pause or {}),
            paused=paused,
            group=place[0],
            group_rank=place[1],
            post=poste.addressee(b.id) is not None,
            problem=problem,
        )

    @classmethod
    def of(
        cls,
        b: BoardEntry,
        x: definition.Definition,
        names: Mapping[str, str],
        product: str = "",
        groups: Sequence[d.IssueGroup] = (),
        capacity: int = 0,
        state_capacity: Mapping[str, int] | None = None,
        state_pause: Mapping[str, str] | None = None,
        paused: bool = False,
        place: tuple[str, int] = ("", 0),
        applied: str = "",
    ) -> BoardView:
        """`names`: the names of the sessions among its parties (`Sessions.names`); `product`: the instance's; `groups`: its issue
        groups, which the ledger keeps; `capacity`, `state_capacity`, `state_pause` and `paused`: its capacities and pauses, which it keeps
        too; `place`: the name and the rank of its group, from the instance's file; `applied`: the last preset applied, which the ledger keeps too."""
        last = next((p for p in x.presets if p.id == applied), None)
        repositories = definition.repositories_of(x, product)
        return cls(
            id=b.id,
            name=x.name,
            description=x.description,
            created_at=b.created_at,
            updated_at=b.updated_at,
            requester=key(b.requester),
            requester_name=shown(b.requester, names),
            start=x.cards.start,
            states=[StateView.of(s, x.cards) for s in x.cards.states],
            columns=[ColumnView.of(c) for c in x.columns],
            types=[CardTypeView.of(y, x.cards) for y in x.cards.types],
            issues=[IssueGroupView.of(g, repositories) for g in groups],
            capacity=capacity,
            state_capacity=dict(state_capacity or {}),
            state_pause=dict(state_pause or {}),
            paused=paused,
            master=PostView.of(x.master) if x.master else None,
            activity=ActivityView.of(x.activity),
            routines=[RoutineView.of(r) for r in x.routines],
            presets=[PresetView.of(p) for p in x.presets],
            preset=last.id if last else "",
            modified=last is not None and not last.holds(capacity, state_capacity or {}, state_pause or {}),
            watch=WatchView.of(x.watch) if x.watch else None,
            repositories=[RepositoryView(**vars(r), product=not x.repositories) for r in repositories],
            migration=x.migration,
            decided_by=list(x.decided_by),
            icon=x.icon,
            color=x.color,
            is_self=x.is_self,
            group=place[0],
            group_rank=place[1],
            model=x.model,
            post=x.model == poste.NAME,
        )


class CloneView(View):
    """The clone of one of a board's repositories on this machine: where it is (the path designated, or Debussy's in the instance's runtime; empty without an
    instance), whether that path was designated, and whether its folder is there."""

    path: str
    designated: bool = False
    present: bool = False
    repository: str = ""  # the id, in the board, of the repository it is the clone of; empty: the board has none


class RepositoryClone(View):
    """One of a board's repositories with its clone on this machine, for the sessions that work on its cards: its id in the board,
    its owner/name, its role, whether it is the default one, where its clone is (the path designated, or Debussy's; empty without a
    runtime) and whether its folder is there."""

    id: str
    repository: str
    role: str = ""
    default: bool = False
    path: str = ""
    present: bool = False


class FileView(View):
    """The board's file beside its active definition: `same` (with a `problem` when that definition no longer reads), `changed`
    (valid, adopted at the engine's next pass), `invalid` (the board stays on its active definition; `problem` says why), `missing`."""

    path: str
    status: FileStatus
    problem: str = ""
    text: str = ""  # what the file holds ("" when missing)


class WorkflowText(View):
    """A board's workflow in words, for a session: its cards' states in order, whence each is entered and what it takes, and its card
    types (`Boards.workflow`)."""

    board: str
    text: str


class CardTypeText(View):
    """A card type in words, for a session: what its cards carry and what their journal takes (`Boards.card_type`); `type` is the
    one asked for, the first when none was named."""

    board: str
    type: str
    text: str


class BoardLineView(View):
    """A line of a board's journal: its place, when, who signed it (`actor`, its key, and `actor_name`, what a person reads), what kind,
    its text (the board's name, what a definition did to its states, what was told to its master, a note)."""

    id: int
    at: str
    actor: str
    actor_name: str
    kind: LineKind
    text: str = ""

    @classmethod
    def of(cls, line: BoardLine, names: Mapping[str, str]) -> BoardLineView:
        return cls(id=line.id or 0, at=line.at, actor=key(line.actor), actor_name=shown(line.actor, names), kind=line.kind, text=line.text)


class Recruit(View):
    """An agent that holds a post of a board (card 75), once, with every post it holds there, in the order the board's file says them:
    the first is the head, the Board Master's holder. `on_duty`: a relief of it lives at one of its posts; `conversation`: whether its
    file lets the Director converse with it (ADR 0050)."""

    agent: str
    agent_name: str
    posts: list[str]
    on_duty: bool
    conversation: bool
    has_face: bool  # its file gives it an image to fetch
    assignments: int  # its assignments of this board not archived: the reliefs it holds


class BoardDetail(View):
    """A board, the text of its active definition, its clones, and the sessions of its assignments (newest first, archived ones too, with
    those it owns directly), its master's current session among them, and its journal, oldest first. Its file is no part of it
    (`Boards.file`): the console polls it."""

    board: BoardView
    definition: str
    clones: list[CloneView]  # one per repository, the default one first
    master: SessionView | None = None  # the current session of its newest conversation not archived
    conversations: list[AssignmentView] = []  # its master's conversations, archived ones too, newest first
    sessions: list[SessionView] = []
    journal: list[BoardLineView] = []


class Unloaded(View):
    """A file of the boards' folder that is no board yet: its definition is invalid (`problem`), or its name is no board's id."""

    id: str
    path: str
    problem: str


class Pending(View):
    """A board being created: the agent writing its file (role `board-author`), until the pass registers it."""

    id: str
    session: str  # the author's current session's id, what its page's link follows ("" while it has none)
    session_name: str  # its name, for a person (the author's own while it has none)
    status: str


class BoardListing(View):
    boards: list[BoardView]  # the page asked for, by id
    total: int = 0  # how many boards match, whatever the page
    unloaded: list[Unloaded] = []
    pending: list[Pending] = []


class WorkflowState(View):
    """A state placed in the workflow: its `stage` (the column it is in), its `rank` (its place along the graph), the `line` of its `[[states]]` header in the text (0: not found), what
    it takes to enter (`needs`, in words), whether a card may come to it from anywhere, and the card types whose path goes through it."""

    id: str
    label: str
    stage: str
    start: bool
    end: Literal["", "success", "failure"]
    rank: int
    line: int
    anywhere: bool
    needs: list[str]
    types: list[str]


class WorkflowEdge(View):
    """A `from`: a card may go `source` → `target`; `types`: the card types that may; `back`: it goes back in the declaration order."""

    source: str
    target: str
    types: list[str]
    back: bool


class WorkflowStage(View):
    """A column of the board, the big step of the workflow: its states, the small ones, in order."""

    id: str
    label: str
    states: list[str]


class WorkflowType(View):
    """A card type and its path, the states it goes through."""

    id: str
    label: str
    states: list[str]


class Workflow(View):
    """A board's definition as a graph to draw: its states placed, the `from` between them, the paths of its card types; and, one
    level up, its columns as stages and the edges between them, one per pair of stages (the types of all the edges it gathers, `back`
    when it goes to an earlier stage; an edge inside a stage is not one). A board whose columns hold one state each (a board with no column) is `flat`."""

    states: list[WorkflowState]
    edges: list[WorkflowEdge]
    stages: list[WorkflowStage]
    stage_edges: list[WorkflowEdge]
    flat: bool  # every stage holds one state or none: there is nothing to group, the console draws no zone
    types: list[WorkflowType]

    @classmethod
    def of(cls, board: definition.Definition, text: str) -> Workflow:
        x = board.cards
        ranks, edges = x.workflow()
        stage_of = {s: c.id for c in board.columns for s in c.states}
        place = {c.id: i for i, c in enumerate(board.columns)}
        gathered: dict[tuple[str, str], list[str]] = {}
        for e in edges:
            a, b = stage_of[e.source], stage_of[e.target]
            if a != b:
                types = gathered.setdefault((a, b), [])
                types.extend(t for t in e.types if t not in types)
        lines = definition.state_lines(text)
        found = lines if len(lines) == len(x.states) else [0] * len(x.states)
        return cls(
            states=[
                WorkflowState(
                    id=s.id,
                    label=s.label,
                    stage=stage_of[s.id],
                    start=s.id == x.start,
                    end="success" if s.end == "success" else "failure" if s.end == "failure" else "",
                    rank=ranks[s.id],
                    line=found[i],
                    anywhere=s.sources is None,
                    needs=[x.describe(c) for c in s.when],
                    types=[t.id for t in x.types if x.on_path(t, s.id)],
                )
                for i, s in enumerate(x.states)
            ],
            edges=[WorkflowEdge(source=e.source, target=e.target, types=list(e.types), back=e.back) for e in edges],
            stages=[WorkflowStage(id=c.id, label=c.label, states=list(c.states)) for c in board.columns],
            flat=all(len(c.states) <= 1 for c in board.columns),
            stage_edges=[WorkflowEdge(source=a, target=b, types=types, back=place[a] > place[b]) for (a, b), types in gathered.items()],
            types=[WorkflowType(id=t.id, label=t.label, states=list(t.states) or [s.id for s in x.states]) for t in x.types],
        )


class Checked(View):
    """A definition that reads as a board: its name, its states in order, and its workflow, the graph to draw."""

    name: str
    start: str
    states: list[str]
    workflow: Workflow
    migration: str = ""  # the file says `[board] repository`, the former form: the `[[repositories]]` to write instead
    decided_by: list[str] = []  # where a decision of the file still says `by`, the former form (ADR 0065): to remove


class Synced(View):
    """What the pass did with the boards' files: the boards it registered (a new valid file) and those whose definition it adopted;
    and the reliefs of their posts it relieved, by name (ADR 0042, D5)."""

    registered: list[str] = []
    adopted: list[str] = []
    relieved: list[str] = []


class BoardLimits(View):
    """The most a caller may type where the console asks it, the rules' own numbers and choices: a board's id, its icons and its colours. The gateway serves them, so the
    console never copies them."""

    id: int = d.ID_MAX
    icons: list[str] = list(d.ICONS)  # those a board may take for its icon (Lucide's names)
    colors: list[str] = list(d.COLORS)  # those a board may take for its colour

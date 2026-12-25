"""views: the requests and the views of the Board brick, as pydantic models: what crosses its interface. The CLI prints them, the
gateway serves them as JSON, the console mirrors them (`core/console/layers/board/app/utils/boards.ts`). A malformed request is a
`pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal, cast

from pydantic import BaseModel, Field

from debussy.agent import AgentPersona, AgentPreview, AssignmentView, Attachment, SessionView, Told
from debussy.board import definition, poste
from debussy.board import model as d
from debussy.board.records import BoardEntry, LineKind
from debussy.card import BOARD_ID_MAX, IssueGroupView
from debussy.cycle import AWAITS, WATCH_TRIES, Activity, CardTypeView, ColumnView, PostView, StateView, Watch
from debussy.journal import Entry
from debussy.kernel.caller import key, shown
from debussy.kernel.views import View

type FileStatus = Literal["same", "changed", "invalid", "missing"]
type End = Literal["", "success", "failure"]


class NewBoard(BaseModel):
    """What the Director asks for a new board: its name, what it is for, in free text, the repository its cards move forward and the
    path of its clone on this machine. Its id is not asked: the system emits it (ADR 0076). A session writes its file in the instance's
    repository from that."""

    name: str = Field(min_length=1)
    brief: str = ""
    repository: str = ""  # owner/name; default: the instance's Product
    clone: str = ""  # an absolute path; default: in the instance's runtime (<runtime>/clones/<id>)
    files: list[Attachment] = []


class BoardCreated(Told):
    """A board asked for: its Board Steward told (`Told`), and `board`, the id the system emitted for it: what every command asks for."""

    board: str


class GroupIssues(BaseModel):
    """An issue group of a board, set: its id (a word), its label (default: the id), and its filters: the issues' state (open, closed,
    all), whom they are assigned to (a GitHub login, @me by default; empty: anyone), their milestone (its title; empty: any), the status their project gives them
    (empty: none; what the arming dialog first shows, the Director may choose another there)."""

    id: str = Field(min_length=1)
    label: str = ""
    state: str = "open"
    assignee: str | None = None  # empty: anyone; none said: `@me` for an issue group, anyone for a pull request group
    milestone: str = ""
    status: str = ""
    repository: str = ""
    kind: str = "issues"  # `issues`, or `pulls`: the open pull requests that carry all its `labels`, none: every open one
    labels: list[str] = []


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


class Holding(View):
    """What a board has set aside for its stewards on this machine (`Boards.holding`): the posts switched off, since when, and the entry of each
    card told to its stage steward (`staged`: the state and its `state_at`), which says who has the card in hand; the task steward that keeps each
    card (`kept`), the stop each was last told (`stopped`: the state's `state_at`, the try and the stamp) and the figures judged over their
    targets (`judged`: the proof of each measure, then the key each card was judged at)."""

    off: dict[str, str] = {}
    staged: dict[int, tuple[str, ...]] = {}
    handed: dict[int, tuple[str, ...]] = {}
    kept: dict[int, str] = {}
    stopped: dict[int, tuple[str, ...]] = {}
    judged: dict[str, dict[int, tuple[str, ...]]] = {}


class Removal(View):
    """What goes, or went, with a board that is deleted: its cards, archived ones too."""

    board: str
    name: str
    cards: int
    kept: list[str] = []  # the work folders left on the disk because their work is not pushed, by path


class NewType(BaseModel):
    """A card type the Director asks of a board: its id (a word), its label, and in free text what it is for (its path, when to choose
    it). The board's steward writes it in the board's file from that."""

    id: str = Field(min_length=1)
    label: str = ""  # default: the id
    brief: str = ""
    files: list[Attachment] = []


class NewIncident(BaseModel):
    """An incident a session met in the frame (board, environment, instance): what happened (`text`), its `cause` (one word, free:
    `[a-z0-9][a-z0-9-]*`, 40 characters at most, empty: none) and `card`, the number of the card it met it on (an integer from 1, as
    text; empty: none; its form is checked, not that the card exists)."""

    text: str
    cause: str = ""
    card: str = ""


class Designate(BaseModel):
    """The path designated for the clone of one of a board's repositories (`repository`, its id in the board; "": its default one),
    absolute; "" designates none (Debussy's clone, in the instance's runtime)."""

    path: str = ""
    repository: str = ""


class ActivityView(View):
    """How the board weighs its cards' activity (ADR 0023): which comes first when a card awaits the Director and its handler
    failed (`awaits` or `failed`), and after how many minutes a card awaiting the Director is late (0: never)."""

    first: str = AWAITS
    late: int = 0

    @classmethod
    def of(cls, a: Activity) -> ActivityView:
        return cls(first=a.first, late=a.late)


class PresetView(View):
    """A preset the board declares (ADR 0054): its id and what a person reads of it."""

    id: str
    label: str

    @classmethod
    def of(cls, p: definition.Preset) -> PresetView:
        return cls(id=p.id, label=p.label)


class TestStepView(View):
    """A step of the suite `debussy test` runs for the board (ADR 0052): its `argv`, run without a shell in `cwd` (relative to the
    repository's root, empty: the root), through the queue when `heavy`; `report`, the file of named numbers it writes for the measure
    (relative to `cwd`; empty: none), whose failure fails nothing (ADR 0072, D5)."""

    __test__ = False

    id: str
    argv: list[str]
    cwd: str = ""
    heavy: bool = False
    report: str = ""

    @classmethod
    def of(cls, s: definition.TestStep) -> TestStepView:
        return cls(id=s.id, argv=list(s.argv), cwd=s.cwd, heavy=s.heavy, report=s.report)


class TargetView(View):
    """One of a board's targets (`[targets]`, ADR 0078): the `measure` (`cost`, in dollars; `lead`, in seconds; `stay`, in seconds) it sets, `on`
    the card type (cost, lead) or the state (stay) it is set on, and its `value`. Indicative: nothing is refused for it."""

    measure: Literal["cost", "lead", "stay"]
    on: str
    value: float


class RecipeUse(View):
    """Where a recipe is cited (ADR 0099): the card type and the artifact type of it that name it, each with its label."""

    type: str
    type_label: str
    artifact: str
    artifact_label: str


class RecipeView(View):
    """A recipe the board names (ADR 0099): `argv`, run without a shell in `cwd` of the work folder of `repository` (empty: the default
    one), the seconds a server it launches has to answer (`ready`, 0: the default), and the artifact types that cite it, in the file's order."""

    id: str
    label: str
    argv: list[str]
    cwd: str = ""
    repository: str = ""
    ready: int = 0
    skill: str = ""
    cited_by: list[RecipeUse] = []

    @classmethod
    def of(cls, r: definition.Recipe, x: definition.Definition) -> RecipeView:
        return cls(
            id=r.id,
            label=r.label,
            argv=list(r.argv),
            cwd=r.cwd,
            repository=r.repository,
            ready=r.ready,
            skill=r.skill,
            cited_by=[
                RecipeUse(type=t.id, type_label=t.label, artifact=a.id, artifact_label=a.label)
                for t in x.cards.types
                for a in t.artifacts
                if a.recipe == r.id
            ],
        )


class WatchView(View):
    """The board's watch (ADR 0046): the post of its task stewards, the cards each keeps at most (`pool`) and the minutes (`stalled`) a
    card must have stood still, unexplained, to be told to one, and the times (`tries`) it is, for one entry in a state, before the
    core asks the Director if nobody did."""

    steward: PostView
    pool: int
    stalled: int
    tries: int

    @classmethod
    def of(cls, w: Watch) -> WatchView:
        return cls(steward=PostView.of(w.steward), pool=w.pool, stalled=w.stalled, tries=w.tries)


class RoutineArms(View):
    """What a routine's card may arm (card 670): an issue of the group `group`, into a card of `type`."""

    group: str
    type: str


class RoutineView(View):
    """A routine a board declares (ADR 0041): a card it opens by itself, `every` minutes apart, of `type` (empty: the board's first),
    with its `title` and `brief`, when the account's `quota` is at worst that level and at least `places` places are left (empty, 0:
    no condition), and, if `empty`, only when every card of the board is done or archived. `on` false: its file declares it switched off."""

    id: str
    label: str
    every: int
    title: str
    type: str = ""
    brief: str = ""
    quota: str = ""
    places: int = 0
    empty: bool = False
    on: bool = True
    arms: RoutineArms | None = None


def routine_view(r: definition.Routine) -> RoutineView:
    """A routine the board's file declares, as it crosses the interface."""
    return RoutineView(
        id=r.id,
        label=r.label,
        every=r.every,
        title=r.title,
        type=r.type,
        brief=r.brief,
        quota=r.quota,
        places=r.places,
        empty=r.empty,
        on=r.on,
        arms=RoutineArms(group=r.arms.group, type=r.arms.type) if r.arms else None,
    )


def issue_group_view(g: d.IssueGroup, repositories: Sequence[definition.Repository] = ()) -> IssueGroupView:
    """An issue group as the ledger keeps it, its filters in words (`criteria`), computed once, here, and the repository it reads among
    `repositories`, the board's (the view is Card's, which reads GitHub by it)."""
    read = next((r.id for r in repositories if (r.id == g.repository if g.repository else r.default)), g.repository)
    return IssueGroupView(
        id=g.id,
        label=g.label,
        state=g.state,
        assignee=g.assignee,
        milestone=g.milestone,
        status=g.status,
        kind=g.kind,
        labels=list(g.labels),
        criteria=d.criteria(g),
        repository=read,
        connected=bool(g.repository) and not any(r.id == g.repository and r.default for r in repositories),
    )


class IssueGroups(View):
    """A board's issue groups, in the order they were first set (the first is the default), once one was set or removed."""

    board: str
    groups: list[IssueGroupView]


class SetLot(BaseModel):
    """A lot of a board, set (card 568): its `name`, and what changes: its `goal` (none said: kept), its `state` (`landed` or `abandoned`
    closes it, `open` reopens it; none said: kept). A new lot is born open. Saying a state is the Director's alone."""

    name: str = Field(min_length=1)
    goal: str | None = None
    state: d.LotState | None = None


class LotView(View):
    """A lot of a board: its name, its goal, its state (`open`, `landed` or `abandoned`) and how many cards it carries."""

    name: str
    goal: str
    state: d.LotState
    cards: int = 0  # counted by `get` and by the verbs that answer `Lots`: 0 is « empty » there; in `Boards.lots` it is « not counted »: never read 0 as empty from there


class Lots(View):
    """A board's lots, the open ones first, each group by version then the free names (`lot_rank`), once one was set or removed."""

    board: str
    lots: list[LotView]


class IssueSource(View):
    """Where one of the board's issue groups reads: the group and its filters, and the repository on GitHub (owner/name). What the Card
    brick reads GitHub by, through the module Git: the board reads no issue (ADR 0065, D8)."""

    board: str
    group: IssueGroupView
    repository: str


class Posting(View):
    """What a card of the board is given as its handler, from the board's rules alone: its role, and what it is told first before its
    card (its post's brief, then the data of its birth). Where it works is
    the board's `workdir`."""

    role: str
    brief: str
    tunable: bool = False  # a handler's: its cards are created with a tuning, a harness, a model, an effort (ADR 0115)
    after: int = 0  # a stage steward's: the minutes a card must have stayed in its state before it is told (0: on entry)
    pruning: bool = False  # the archivist's: the instance asks it to prune the artifacts too (`[archive] prune`, ADR 0056)
    archiving: bool = False  # the archivist's, the instance's (ADR 0056): a stage steward of a final state no state of the board names
    threshold: int = 0  # its post's threshold, in percent of its sessions' window (ADR 0042, D6); 0: its post says none
    relieve_after: int = 0  # a stage steward's: the cards entered after which the board relieves it (`steward_relieve_after`, 0: none)
    pool: int = 0  # a task steward's: the cards it keeps at most
    stalled: int = 0  # a task steward's: the minutes a card must have stood still, unexplained, to be told to it
    tries: int = WATCH_TRIES  # a task steward's: the times a card is told to it for one entry in a state


class RepositoryView(View):
    """One of a board's repositories (ADR 0056): its id in the board, its owner/name, what is found in it, and whether it is the default one."""

    id: str
    repository: str
    role: str = ""
    default: bool = False
    product: bool = False


class ArtifactRank(View):
    """An artifact type read first on a board (card 556): its id, and where its place comes from, the board's own list or the instance's."""

    type: str
    origin: Literal["board", "instance"]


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
    artifacts_first: list[ArtifactRank] = []
    types: list[CardTypeView] = []  # its card types, the first the default (the implicit one when its file declares none)
    issues: list[
        IssueGroupView
    ] = []  # its issue groups, kept by the ledger, the first the default: what a card may be armed from, each on its repository
    pulls: list[IssueGroupView] = []
    lots: list[LotView] = []
    lots_meaning: str = ""  # what a lot means on this board (`[lots] meaning`); empty: none
    steward: PostView | None = PostView.of(d.STEWARD_POST)  # its Board Steward's post; None: it has none (`steward = false`)
    activity: ActivityView = ActivityView()
    routines: list[RoutineView] = []
    recipes: list[RecipeView] = []
    watch: WatchView | None = None
    tests: list[TestStepView] = []
    targets: list[TargetView] = []
    split_parent: str = ""  # the type a split gives its card (`[split] parent`, ADR 0069); empty: it keeps its own
    repositories: list[
        RepositoryView
    ] = []  # its file's, the default one marked; the instance's Product alone (id `product`) when its file names none
    icon: str = d.DEFAULT_ICON
    color: str = ""  # one of `model.COLORS`; empty: none
    is_self: bool = False
    group: str = ""  # the name of the group of boards it is in, from the instance's `[[groups]]`; empty: a group without a name
    group_rank: int = 0  # where its group stands, from 0: boards listed one after the other with the same rank are one group
    model: str = ""
    capacity: int = 0  # how many of its cards may work at once, kept by the ledger; 0: no limit
    state_capacity: dict[str, int] = {}
    state_pause: dict[str, str] = {}
    paused: bool = False  # the board is paused (ADR 0048): it starts no card in line, opens no routine; kept by the ledger
    presets: list[PresetView] = []
    preset: str = ""  # the last preset applied, still declared by its file; kept by the ledger; empty: none
    modified: bool = False  # a setting that `preset` names has moved since it was applied (computed here, from the ledger's settings)
    post: bool = False  # a post's board (ADR 0051), reached from its post: the sidebar and the card form leave it out
    problem: str = ""
    project: str = ""
    statuses: dict[str, str] = {}
    bounded: bool = False  # its file says `[board] recruits`: the team is those it lists and its holders, no others (ADR 0079)
    file: str = ""

    def posts(self) -> list[PostView]:
        """Every post the board's file names: its Board Steward's, its watch's, its stage stewards' and its handlers'."""
        found = [self.steward, self.watch.steward if self.watch else None]
        found += [s.steward for s in self.states] + [t.handler for t in self.types]
        return [p for p in found if p is not None]

    def named(self, names: Mapping[str, str]) -> BoardView:
        """The board with the holder of each of its `posts` by its name (`PostView.named`)."""
        self.steward = self.steward and self.steward.named(names)
        if self.watch:
            self.watch.steward = self.watch.steward.named(names)
        self.states = [s.model_copy(update={"steward": s.steward.named(names)}) if s.steward else s for s in self.states]
        self.types = [t.model_copy(update={"handler": t.handler.named(names)}) if t.handler else t for t in self.types]
        return self

    def with_lots(self, lots: Sequence[d.Lot], carried: Mapping[str, int] | None = None) -> BoardView:
        """The board with its `lots` as the ledger keeps them, each with the cards it `carried` (by name; Card's count, none given: none)."""
        got = carried or {}
        self.lots = [LotView(name=x.name, goal=x.goal, state=x.state, cards=got.get(x.name, 0)) for x in lots]
        return self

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
        groups: Sequence[d.IssueGroup] = (),
    ) -> BoardView:
        """`groups`: its issue groups, which the ledger keeps whatever the file reads like; with no file to read, no repository is
        known to them, so each names the one it was set with."""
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
            issues=[issue_group_view(g) for g in groups if g.kind == "issues"],
            pulls=[issue_group_view(g) for g in groups if g.kind == "pulls"],
            capacity=capacity,
            state_capacity=dict(state_capacity or {}),
            state_pause=dict(state_pause or {}),
            paused=paused,
            group=place[0],
            group_rank=place[1],
            post=poste.takes_model(b.definition),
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
        file: str = "",
    ) -> BoardView:
        """`file`: where its file is in the instance's repository, which the service knows; `names`: the names of the sessions among its parties (`Assignments.names`); `product`: the instance's; `groups`: its issue
        groups, which the ledger keeps; `capacity`, `state_capacity`, `state_pause` and `paused`: its capacities and pauses, which it keeps
        too; `place`: the name and the rank of its group, from the instance's file; `applied`: the last preset applied, which the ledger keeps too."""
        last = next((p for p in x.presets if p.id == applied), None)
        repositories = definition.repositories_of(x, product)
        return cls(
            id=b.id,
            name=x.name,
            lots_meaning=x.lots_meaning,
            description=x.description,
            created_at=b.created_at,
            updated_at=b.updated_at,
            requester=key(b.requester),
            requester_name=shown(b.requester, names),
            start=x.cards.start,
            states=[StateView.of(s, x.cards) for s in x.cards.states],
            columns=[ColumnView.of(c) for c in x.columns],
            types=[CardTypeView.of(y, x.cards) for y in x.cards.types],
            issues=[issue_group_view(g, repositories) for g in groups if g.kind == "issues"],
            pulls=[issue_group_view(g, repositories) for g in groups if g.kind == "pulls"],
            capacity=capacity,
            state_capacity=dict(state_capacity or {}),
            state_pause=dict(state_pause or {}),
            paused=paused,
            steward=PostView.of(x.steward) if x.steward else None,
            activity=ActivityView.of(x.activity),
            routines=[routine_view(r) for r in x.routines],
            recipes=[RecipeView.of(r, x) for r in x.recipes],
            presets=[PresetView.of(p) for p in x.presets],
            preset=last.id if last else "",
            modified=last is not None and not last.holds(capacity, state_capacity or {}, state_pause or {}),
            watch=WatchView.of(x.watch) if x.watch else None,
            tests=[TestStepView.of(s) for s in x.tests],
            targets=[
                *(TargetView(measure="cost", on=on, value=v) for on, v in x.targets.cost),
                *(TargetView(measure="lead", on=on, value=v) for on, v in x.targets.lead),
                *(TargetView(measure="stay", on=on, value=v) for on, v in x.targets.stay),
            ],
            split_parent=x.cards.parent,
            repositories=[RepositoryView(**vars(r), product=not x.repositories) for r in repositories],
            bounded=x.recruits is not None,
            project=x.project,
            statuses=dict(x.statuses),
            file=file,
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
    repository: str = ""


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
    text: str = ""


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
    its text (the board's name, what a definition did to its states, what was told to its steward, a note, an incident) and, for an incident, its
    `cause` and `card` (empty: none)."""

    id: int
    at: str
    actor: str
    actor_name: str
    kind: LineKind
    text: str = ""
    cause: str = ""
    card: str = ""

    @classmethod
    def of(cls, line: Entry, names: Mapping[str, str]) -> BoardLineView:
        kind = cast(LineKind, line.kind)  # the board's journal holds only the kinds the core writes there
        return cls(
            id=line.id or 0,
            at=line.at,
            actor=key(line.actor),
            actor_name=shown(line.actor, names),
            kind=kind,
            text=line.text,
            cause=line.data.get("cause", ""),
            card=line.data.get("card", ""),
        )


class RecruitPost(View):
    """A post a recruit holds on its board: its `function` (a word of `FUNCTIONS`) and `post`, the label of what it holds, a state's or a
    card type's, empty when the function says it whole."""

    post: str
    function: str


class Recruit(View):
    """An agent of a board's team (card 75, ADR 0079), once: a holder of its posts, with every post it holds there in the order the file
    says them, or an agent `[board] recruits` lists that holds none (`posts` empty, its `department` says where it sits). The team
    runs in the file's order: the first is the head, the Board Steward's holder. `cards`: the cards it serves on this board (Card's
    `served`); `reliefs`: those of its posts that live; `working`: a session of either runs."""

    agent: str
    agent_name: str
    posts: list[RecruitPost]
    department: str = ""
    title: str = ""
    description: str = ""
    cards: int
    reliefs: int
    working: bool
    awaits: bool = False  # a conversation of the Director with it, at this board, has its last word: it waits for his answer
    has_face: bool


class LotTalk(View):
    """The conversations the Director holds with the steward of one lot (card 598, ADR 0123 D7): the lot's, archived ones too (the newest first), the agent of the board's post and its name (empty: the board has none). Those of a lot that is not
    open are read, no longer written to, until it is reopened: the lot's state says it."""

    conversations: list[AssignmentView] = []
    steward: str = ""
    steward_name: str = ""


class Talks(View):
    """The conversations the Director holds with one recruit of a board (card 42): its assignments owned by the board, newest first,
    archived ones too. `read_only` says how the recruit is held to read: `declared` (it is launched without Write, Edit, NotebookEdit and
    Agent, and its brief asks it to write nothing, but Bash stays whole: measured 2026-11-19), or `real` once a launch can bound Bash."""

    conversations: list[AssignmentView] = []
    read_only: Literal["declared", "real"] = d.READ_ONLY  # said once, here: the plan's recruits are held as a board's are


class Recruitable(View):
    """An agent the instance declares that is not of a board's team: it may be recruited."""

    agent: str
    agent_name: str
    has_face: bool
    title: str = ""
    description: str = ""


class NewRecruit(BaseModel):
    """An agent to recruit into a board's team (`[board] recruits`): a post has one agent, so a recruit holds none."""

    agent: str = Field(min_length=1)


class StewardTally(View):
    """The two counters of the conversations with a board's steward: those open (not archived) and those for the Director (open, and
    the steward spoke last: its session awaits)."""

    open: int = 0
    yours: int = 0


class BoardDetail(View):
    """A board, the text of its active definition, its clones and the tally of its steward's conversations (`Boards.steward_conversations`
    gives them). Its file is no part of it (`Boards.file`), nor its journal (the module Journal's): the console polls it."""

    board: BoardView
    definition: str
    clones: list[CloneView]
    steward: SessionView | None = None
    tally: StewardTally = StewardTally()


class Unloaded(View):
    """A file of the boards' folder that is no board yet: its definition is invalid (`problem`), or its name is no board's id."""

    id: str
    path: str
    problem: str


class WorkingBoard(View):
    """A board that does work, as the ledger keeps it and nothing else (`Boards.working`): its id and name, whether it is paused, and
    why its definition no longer reads (empty: it does)."""

    id: str
    name: str
    paused: bool = False
    problem: str = ""


class BoardConversation(View):
    """A conversation of a working board, as `Boards.conversations` gives it: with the board's steward (`steward`) or with one of its
    recruits (`recruit`), the board's id and name, and the assignment, whose `hand` says whose turn it is."""

    kind: Literal["steward", "recruit"]
    board: str
    board_name: str
    assignment: AssignmentView


class Pending(View):
    """A board being created: its Board Steward writing its file, until the pass registers it."""

    id: str
    session: str
    session_name: str
    status: str


class ListedState(View):
    """A state of a board as the list says it: its name, and whether a card ends there."""

    id: str
    label: str
    end: End = ""


class ListedColumn(View):
    """A column of a board as the list says it: the states it holds, in order."""

    states: list[str]


class ListedType(View):
    """A card type of a board as the list says it: its name."""

    id: str
    label: str


class ListedBoard(View):
    """A board as a list draws it, and no more: every page of the console reads the list, and a board whole (`BoardView`, by `Boards.get`)
    weighs some twenty times this. What its card types carry, its settings, its team and its repositories are read on the board itself. `hidden` says whether *the one who reads the list* hid it from their sidebar (card 287); `steward`, whether it has a Board
    Steward; one that no longer reads (`problem`) keeps its name and its steward, and has no state, no type and the default look."""

    id: str
    name: str
    icon: str = d.DEFAULT_ICON
    color: str = ""
    is_self: bool = False
    group: str = ""
    group_rank: int = 0
    paused: bool = False
    hidden: bool = False
    model: str = ""
    post: bool = False
    steward: bool = True
    start: str = ""  # the state a card is born in
    states: list[ListedState] = []
    columns: list[ListedColumn] = []
    types: list[ListedType] = []
    updated_at: str
    problem: str = ""

    @classmethod
    def of(cls, b: BoardEntry, x: definition.Definition | str, place: tuple[str, int], paused: bool, hidden: bool) -> ListedBoard:
        """`x`: its active definition, or why it no longer reads; `place`, `paused` and `hidden`: as `BoardView.of` takes them."""
        kept: dict[str, Any] = {
            "id": b.id,
            "updated_at": b.updated_at,
            "group": place[0],
            "group_rank": place[1],
            "paused": paused,
            "hidden": hidden,
        }
        if isinstance(x, str):
            return cls(name=b.name, post=poste.takes_model(b.definition), problem=x, **kept)
        return cls(
            name=x.name,
            icon=x.icon,
            color=x.color,
            is_self=x.is_self,
            model=x.model,
            post=x.model == poste.NAME,
            steward=x.steward is not None,
            start=x.cards.start,
            states=[ListedState(id=s.id, label=s.label, end=cast(End, s.end)) for s in x.cards.states],
            columns=[ListedColumn(states=list(c.states)) for c in x.columns],
            types=[ListedType(id=t.id, label=t.label) for t in x.cards.types],
            **kept,
        )


class BoardListing(View):
    boards: list[ListedBoard]
    total: int = 0
    unloaded: list[Unloaded] = []
    pending: list[Pending] = []


class WorkflowOption(View):
    """An option of a decision: its `label`, and whether it is `green` (it opens the condition)."""

    label: str
    green: bool


class WorkflowNeed(View):
    """One condition of a state's entry, read without a card (`cycle.Need`): its `kind`, its `label` as the file writes it, whose `hand`
    it is and, for a `demanded`, the labels of the types the Director may demand."""

    kind: Literal["artifact", "decision", "demanded", "children", "blockers", "tested"]
    label: str
    hand: Literal["director", "handler", "children", "blockers"]
    demandable: list[str] = []
    form: str = ""
    forms: list[str] = []
    id: str = ""
    ids: list[str] = []
    judges: list[str] = []
    options: list[WorkflowOption] = []


class WorkflowAgent(View):
    """An agent the workflow cites, once: its `agent` id, its name (`agent_name`, its id while its file says none) and whether its file
    gives it an image (`has_face`). The states, the types and the board name an agent by its id; this table is where a name is read."""

    agent: str
    agent_name: str
    has_face: bool
    title: str = ""
    description: str = ""


class WorkflowWatch(View):
    """The board's watch as the workflow draws it: its task stewards' `agent` and the minutes a card stands still before it is told them (`stalled`)."""

    agent: str
    stalled: int


class WorkflowPiece(View):
    """What a state is expected to produce (`[[states]] produces`, card 530): an artifact type, its label as the file says it, and its form."""

    id: str
    label: str
    form: str


class WorkflowState(View):
    """A state placed in the workflow: its `stage` (the column it is in), its `rank` (its place along the graph), the `line` of its `[[states]]` header in the text (0: not found), what
    it takes to enter (`entry`, one `WorkflowNeed` per condition), whether a card may come to it from anywhere, and the card types whose path goes through it."""

    id: str
    label: str
    stage: str
    start: bool
    end: Literal["", "success", "failure"]
    rank: int
    line: int
    anywhere: bool
    entry: list[WorkflowNeed]
    types: list[str]
    steward: str = ""
    recruits: list[str] = []  # the agent ids the file names there (`[[states]] recruits`): an intention that gives no right
    produces: list[WorkflowPiece] = []  # what the file says is produced there (`[[states]] produces`): an expectation, nothing is refused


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


class WorkflowVerdict(View):
    """Where a type's path asks the Director's verdict (`cycle.Verdict`): a `state`, the `decision` its entry asks and its `label`; `same_as`
    is empty when this gate is the first of the path to ask it, else the id of the state whose gate it asks again."""

    state: str
    decision: str
    label: str
    same_as: str


class WorkflowType(View):
    """A card type and its path, the states it goes through, and where on it the Director's verdict is asked (`verdicts`)."""

    id: str
    label: str
    states: list[str]
    verdicts: list[WorkflowVerdict]
    handler: str = ""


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
    steward: str = ""
    watch: WorkflowWatch | None = None
    unplaced: list[str] = []  # the agent ids `[board] recruits` lists that hold no post and are named on no state (computed here, once)
    agents: list[WorkflowAgent] = []

    @classmethod
    def of(cls, board: definition.Definition, places: Mapping[str, int], known: Mapping[str, WorkflowAgent] | None = None) -> Workflow:
        """`known`: what a person reads of each agent the instance declares, by id (an id missing keeps its id as its name, with no title)."""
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
        cited = dict.fromkeys(
            a
            for a in [
                board.steward.agent if board.steward else "",
                board.watch.steward.agent if board.watch else "",
                *(s.steward.agent if s.steward else "" for s in x.states),
                *(t.handler.agent if t.handler else "" for t in x.types),
                *(a for ids in board.placed.values() for a in ids),
                *(board.recruits or ()),
            ]
            if a
        )
        held = {p.agent for _, p in board.posts()}
        named = {a for ids in board.placed.values() for a in ids}
        return cls(
            steward=board.steward.agent if board.steward else "",
            watch=WorkflowWatch(agent=board.watch.steward.agent, stalled=board.watch.stalled) if board.watch else None,
            unplaced=[a for a in board.recruits or () if a not in held and a not in named],
            agents=[(known or {}).get(a) or WorkflowAgent(agent=a, agent_name=a, has_face=False) for a in cited],
            states=[
                WorkflowState(
                    id=s.id,
                    label=s.label,
                    stage=stage_of[s.id],
                    start=s.id == x.start,
                    end="success" if s.end == "success" else "failure" if s.end == "failure" else "",
                    rank=ranks[s.id],
                    line=places.get(f"states[{i}]", 0),
                    anywhere=s.sources is None,
                    entry=[
                        WorkflowNeed.model_validate(
                            {
                                "kind": n.kind,
                                "label": n.label,
                                "hand": n.hand,
                                "demandable": list(n.demandable),
                                "form": n.form,
                                "forms": list(n.forms),
                                "id": n.id,
                                "ids": list(n.ids),
                                "judges": list(n.judges),
                                "options": [{"label": label, "green": green} for label, green in n.options],
                            }
                        )
                        for n in x.entry(s.id)
                    ],
                    types=[t.id for t in x.types if x.on_path(t, s.id)],
                    steward=s.steward.agent if s.steward else "",
                    recruits=list(board.placed.get(s.id, ())),
                    produces=[WorkflowPiece(id=a.id, label=a.label, form=a.form) for a in board.produced.get(s.id, ())],
                )
                for i, s in enumerate(x.states)
            ],
            edges=[WorkflowEdge(source=e.source, target=e.target, types=list(e.types), back=e.back) for e in edges],
            stages=[WorkflowStage(id=c.id, label=c.label, states=list(c.states)) for c in board.columns],
            flat=all(len(c.states) <= 1 for c in board.columns),
            stage_edges=[WorkflowEdge(source=a, target=b, types=types, back=place[a] > place[b]) for (a, b), types in gathered.items()],
            types=[
                WorkflowType(
                    id=t.id,
                    label=t.label,
                    states=list(t.states) or [s.id for s in x.states],
                    handler=t.handler.agent if t.handler else "",
                    verdicts=[WorkflowVerdict(state=v.state, decision=v.decision, label=v.label, same_as=v.same_as) for v in x.verdicts(t)],
                )
                for t in x.types
            ],
        )


class Orphan(View):
    """A reference of a file of the instance that leads nowhere: the `file` (as the instance's repository names it), the `key` that holds
    it (`for`, `posts.<post>`, `recruits`, `[[groups]] boards`…) and the `target` it names, which is not there."""

    file: str
    key: str
    target: str


class Checked(View):
    """A definition that reads as a board: its name, its states in order, and its workflow, the graph to draw."""

    name: str
    start: str
    states: list[str]
    workflow: Workflow
    places: dict[str, int] = {}  # the line (from 1) of each setting the text writes, by its place (`states[2].steward`): `grammar.places`


RoutineHeld = Literal["", "off", "paused", "group", "running", "waiting", "nonempty", "live", "quota", "places"]


class RoutineCheck(View):
    """One of a routine's conditions that can be said whatever holds it (card 670): the live cards of the board against the instance's
    bound (`live`, for a routine that arms), the free places against those it asks (`places`), the quota (`quota`, its level is the
    routine's). `held`: it holds the routine back; `have` and `need`, the figures (None: no such figure, no capacity or no bound)."""

    id: Literal["live", "places", "quota"]
    held: bool = False
    have: int | None = None
    need: int | None = None


class RoutineState(View):
    """A routine of a board and where it is (ADR 0041): what it declares (`routine`), whether it is on (the switch of this machine, else what its file declares; `off_by`, `off_by_name`, `off_why`, `off_at`: who
    switched it off here, why and when, empty when it is on or nobody did), the
    card it last opened (`card`, 0: none) and when (`last_at`), when it is due next (`next_at`, empty: now), and what holds it back now
    (`held`: empty nothing, else `off`, `paused`, `group` the board lacks the issue group it arms from, `running` its card is not done,
    `waiting` its interval, `nonempty` the board has a card neither done nor archived, `live` the board has as many cards alive as the
    instance allows (or no bound reads), `quota`, `places`; `why` says it in words). `checks`: its conditions of bound, places and
    quota, all of them, whatever holds it back."""

    routine: RoutineView
    on: bool = True
    off_by: str = ""
    off_by_name: str = ""
    off_why: str = ""
    off_at: str = ""
    card: int = 0
    last_at: str = ""
    next_at: str = ""
    held: RoutineHeld = ""
    why: str = ""
    checks: list[RoutineCheck] = []


class Routines(View):
    """The routines a board declares, each where it is: what the board's page shows of them. Read with the account's quota, so apart
    from the cards the console polls (`CardsOnBoard`)."""

    board: str
    routines: list[RoutineState] = []


class Opened(View):
    """What the board's pass did for its routines (ADR 0041): the cards the due ones opened, by number."""

    opened: list[int] = []


class Synced(View):
    """What the pass did with the boards' files: the boards it registered (a new valid file) and those whose definition it adopted;
    and the reliefs of their posts it relieved, by name (ADR 0042, D5)."""

    registered: list[str] = []
    adopted: list[str] = []
    relieved: list[str] = []


class BoardLimits(View):
    """The most a caller may type where the console asks it, the rules' own numbers and choices: a board's id, its icons and its colours. The gateway serves them, so the
    console never copies them."""

    id: int = BOARD_ID_MAX
    icons: list[str] = list(d.ICONS)
    colors: list[str] = list(d.COLORS)


Answer = Literal["instance", "générique", "à tirer", "inconnu"]


class PostAnswer(View):
    """What the instance answers for an agent a board's file takes, at `place`: `instance` (a file of its own), `générique` (the
    package's template word, served by a generic agent), `à tirer` (a library's `source` offers it, not pulled) or `inconnu`."""

    place: str
    agent: str
    answer: Answer
    source: str = ""


class Dependency(View):
    """A node of the tree of a board a library offers (ADR 0093, D5 c), one per word: an agent its posts or its team take, a skill
    an artifact or an agent to pull names, the avatar an agent to pull wears. `answer` as for a post; `source` and `version` (its short
    commit) for one to pull; `needed_by`, where it is cited (`board.recruits`, `types[0].handler`, `agent:developer`, `artifact:plan`);
    `problem`, why it is unknown; `grants`, for an agent to pull, what it grants (`AgentPreview`, whole: the Director reads every tool)."""

    kind: Literal["agent", "skill", "avatar"]
    word: str
    answer: Answer
    source: str = ""
    version: str = ""
    needed_by: list[str] = []
    problem: str = ""
    grants: AgentPreview | None = None


class BoardOffer(View):
    """A board a library offers, by `word`: `to_pull`, or `pulled` as the board `board` (its emitted id); `update`, the short id of the
    version its source holds when its file differs there from the one pulled (information only)."""

    word: str
    source: str
    state: Literal["to_pull", "pulled"]
    board: str = ""
    update: str = ""


class RepositorySlot(View):
    """A repository slot of a board template (ADR 0093, D5 b): a `[[repositories]]` table whose `repository` is empty, named at the pull:
    its `id`, its `role` (what the console asks for) and whether it is the board's `default` repository."""

    id: str
    role: str = ""
    default: bool = False


class BoardPreview(View):
    """The screen of trust of a board a library offers, written nowhere: its file whole (`text`) at `version`, its grammar read (name,
    states, types), each post's answer, the tree of what it depends on (`dependencies`: its agents, then their skills, then their
    avatars, each once), its repository `slots`, which the pull asks to name, and what it grants, as written: its `[[test]]` steps and
    its routines and the command of each of its `servers`."""

    word: str
    source: str
    version: str
    text: str
    name: str
    states: list[str]
    types: list[str]
    posts: list[PostAnswer]
    tests: list[TestStepView]
    routines: list[RoutineView]
    recipes: list[RecipeView] = []
    dependencies: list[Dependency] = []
    slots: list[RepositorySlot] = []


class WatchedCard(View):
    """A card a task steward keeps (ADR 0046, D6): where it stands (`state`), the stop it was last told of (`since`), when (`told_at`), the
    try it is at (`n` of `tries`: 0 and `told_at` empty for a card kept before the round was written), and whether the Director is
    asked (`asks`: a question of his is open on it)."""

    id: int
    title: str
    state: str
    since: str = ""
    told_at: str = ""
    n: int = 0
    tries: int
    asks: bool = False


class Keeper(View):
    """A task steward of a board, with the cards it keeps: its name, its current session (`session`, its id; empty while it has none)
    and that session's `status`."""

    name: str
    session: str = ""
    status: str = ""
    cost_usd: float = 0.0
    last_said: str = ""
    last_card: int = 0  # the card it was told of last (0: none it keeps now)
    cards: list[WatchedCard] = []


class StewardCard(View):
    """A card told, or to tell, to a steward (`StewardState.cards`)."""

    card: int
    title: str
    since: str  # the watch's: stalled since; a state's: in the state since (`state_at`)
    at: str  # the instant the pass tells it (or told it): `since` + `stalled`, or `state_at` + `after`
    told: bool
    kept_by: str = ""


class Handled(View):
    """A card a steward handled (`StewardState.handled`): `at` the notice, and how it stands. A task steward's: its keeper, the try `n` and
    the stop it said (`since`), `lifted`, `raised` or `ongoing`; a stage steward's: `left` (to `to`) or `still` there."""

    card: int
    title: str
    at: str
    outcome: Literal["lifted", "raised", "ongoing", "left", "still"]
    keeper: str = ""
    n: int = 0
    since: str = ""
    to: str = ""
    way: Literal["forward", "back", ""] = (
        ""  # a stage steward's `left`: to a later state of the cycle, an earlier one, or one it no more declares
    )
    came_from: int = 0  # under a relief: the number of the relief the card came from (0: told to this one)
    passed_to: int = 0  # the number of the relief the card was passed to, still in the state (0: none)


class Relief(View):
    """A relief of a stage steward (`StewardState.reliefs`) and the cards it had in hand, archived ones too (`cards`, in the order they
    came). `n`: its rank among its post's births (1 the first), 0 for the unknown relief, the cards told before the lines said who
    received them; `assignment`: its key, empty for the unknown one; `ended_at`: the birth of the next relief, empty for the last; `live`:
    its assignment is not archived."""

    assignment: str
    n: int
    born_at: str
    ended_at: str
    live: bool
    cards: list[Handled] = []


class StewardState(View):
    """A steward of a board and what it has to watch (card 56): the guard's task stewards (`id` `watch`) or the stage steward of a state
    (`stage:<state>`, the archivist's among them): its post read without drawing, its assignments, the cards told and to tell, the next due."""

    id: str
    kind: Literal["task", "stage"]
    state: str = ""
    post: PostView
    brief: str = ""
    after: int = 0
    archiving: bool = False
    stalled: int = 0
    pool: int = 0
    agents: list[AssignmentView] = []
    status: Literal["unborn", "idle", "running", "failed", "off"]  # `off`, switched off on this machine, comes first
    off_since: str = ""
    awaits: bool = (
        False  # its current session spoke last in an exchange the Director opened: he is awaited, whatever the cards say (no `asks`)
    )
    in_charge: int = 0
    cost_usd: float = 0.0
    held: int = 0  # the notices a suspended post holds back: the cards due, told when it is on again (0 when it is on)
    keepers: list[Keeper] = []
    cards: list[StewardCard] = []
    unsaid: list[int] = []  # the watch's: the cards stopped whose stop is due (`at` passed) and not told yet, by number; a stage's: none
    stopped: int = 0  # the watch's: the cards it has to do with, each once: those kept whose Director is not asked, and `unsaid`
    next_card: int = 0  # the first card to tell; 0: none known (a stage steward's: at the next entry)
    next_at: str = ""
    handled: list[Handled] = []  # the guard's: the cards it handled, the latest first, bounded; empty for a stage steward (see `reliefs`)
    reliefs: list[Relief] = []  # a stage steward's: its reliefs, the latest first, the unknown one last (empty for the guard)
    reliefs_out: int = 0  # the reliefs older than the last `HANDLED` notices: counted, not drawn


class Stewards(View):
    """What watches a board: its stewards, the guard's first, then its states' in the cycle's order. Empty: no `[watch]`, no stage steward.
    `at_work`: the agents with a session at work for the board, whether or not it declares a steward: its Board Steward, its stewards, the
    handlers of its live cards (by agent id)."""

    board: str
    stewards: list[StewardState] = []
    at_work: list[str] = []


class VersionAuthor(View):
    """Who signed a version (card 677): `author`, the key a link and a voice follow, never shown; `author_name`, what a person reads ("":
    this machine does not know them); for an agent, its persona and what it works for in the end (`place`, `place_name`)."""

    author: str
    author_name: str
    persona: AgentPersona | None = None
    place: str = ""
    place_name: str = ""


class BoardVersion(View):
    """One commit of a board's file: its short id, when (UTC), its message without the signatures, whether it creates the file, the lines
    it added and removed, its diff from the first `@@`, and who signed it (empty: not recorded)."""

    commit: str
    at: str
    subject: str
    body: str
    created: bool
    added: int
    removed: int
    lines: list[str]
    authors: list[VersionAuthor]


class BoardVersions(View):
    """The last versions of a board's file, newest first, or why there is none (`absent`)."""

    absent: Literal["", "no_repository", "never_committed"] = ""
    versions: list[BoardVersion] = []

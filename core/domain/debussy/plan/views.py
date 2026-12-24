"""views: what crosses the Plan brick's interface. Pure."""

from __future__ import annotations

from typing import Literal

from debussy.kernel.views import View
from debussy.plan.cut import Cut
from debussy.plan.model import Feature, Intake, PlanChange, Release, feature_key, intake_key, name_of, release_key


class PlanRecruit(View):
    """An agent of the plan's team (`recruits` of `plans/plan.toml`, card 346): the agent, its name, whether its file gives it an image to
    fetch, its title and description (empty when its file writes none), whether one of the Director's conversations with it about the plan runs (`working`) or has its last word (`awaits`: it waits for
    the answer)."""

    agent: str
    agent_name: str
    has_face: bool
    title: str = ""
    description: str = ""
    working: bool = False
    awaits: bool = False


class IntakeProgress(View):
    """What an armed intake reads of its card, computed at each reading (`progress.py`): the card, its phase (`working`, `finished`,
    `failed` or `archived`), its state (`state_label`, what its board calls it), its column and activity word on its board, and its sub-cards counted when it is a parent."""

    card: int
    phase: Literal["working", "finished", "failed", "archived"]
    state: str
    state_label: str = ""
    column: str = ""
    word: str = ""
    sub_done: int = 0
    sub_failed: int = 0
    sub_total: int = 0


class BlockerView(View):
    """One intake that blocks another, as the blocked one reads it: `phase` is its card's (`finished`, `failed`, `working`, `archived`), empty
    while it has no card. It `holds` unless it is finished: a failed one holds, and says so."""

    key: str
    title: str
    phase: Literal["", "working", "finished", "failed", "archived"] = ""
    holds: bool = True
    card: int | None = None
    handoff_type: str = ""  # the type of its card's handoff, empty: none; read for the frontier's blockers alone
    handoff: int = 0  # the version of that handoff a green decision closed, 0: none yet


class IntakeView(View):
    key: str
    source: str
    title: str
    brief: str
    board: str
    board_name: str = ""  # what a person reads of `board` (ADR 0076); empty: none, or a board the ledger no longer has
    group: str
    type: str
    triage: str
    reason: str
    done_by: int | None
    merged_into: str
    card: int | None
    horizon: str  # the effective one: its own, else its feature's
    feature: str = ""
    addressee: str = ""  # the login of the Director its card will be born in the name of, else empty
    addressee_name: str = ""  # their display name, what a person reads (the login when the instance does not know it)
    created_at: str
    created_by: str
    created_by_name: str
    progress: IntakeProgress | None = None  # its card's state, when it is armed (read from Card, never kept)
    blockers: list[BlockerView] = []  # who blocks it, dropped ones left out, merged ones read as who they joined; computed at each reading
    blocked: bool = False
    frontier: bool = False  # ready, no card yet, and nothing holds it: the intakes that arm

    @classmethod
    def of(
        cls, i: Intake, progress: IntakeProgress | None = None, horizon: str | None = None, board_name: str = "", addressee_name: str = ""
    ) -> IntakeView:
        return cls(
            key=intake_key(i.id), source=i.source, title=i.title, brief=i.brief, board=i.board, board_name=board_name, group=i.grp, type=i.type, triage=i.triage,
            reason=i.reason, done_by=i.done_by, merged_into=intake_key(i.merged_into) if i.merged_into is not None else "", card=i.card,
            horizon=i.horizon if horizon is None else horizon, feature=feature_key(i.feature) if i.feature is not None else "",
            addressee=i.addressee, addressee_name=addressee_name or i.addressee, created_at=i.created_at, created_by=i.created_by, created_by_name=name_of(i.created_by),
            progress=progress,
        )  # fmt: skip


class FeatureProgress(View):
    """How far a feature has come, counted in intakes (never in sub-cards), the dropped and the merged left out: `total` is every intake
    that counts, `to_arm` those with no card yet, `working` those whose card is not at an end state; an archived card is none of these."""

    total: int = 0
    done: int = 0
    failed: int = 0
    working: int = 0
    to_arm: int = 0


class FeatureView(View):
    """A feature: its destination, its own horizon, how far it has come, and (in its own view only) its intakes."""

    key: str
    title: str
    destination: str
    horizon: str  # the effective one: its own, else its release's
    release: str = ""
    release_name: str = ""
    progress: FeatureProgress = FeatureProgress()
    intakes: list[IntakeView] = []
    frontier: list[str] = []

    @classmethod
    def of(
        cls,
        f: Feature,
        progress: FeatureProgress | None = None,
        intakes: list[IntakeView] | None = None,
        frontier: list[str] | None = None,
        horizon: str | None = None,
        release_name: str = "",
    ) -> FeatureView:
        return cls(
            key=feature_key(f.id), title=f.title, destination=f.destination, horizon=f.horizon if horizon is None else horizon,
            release=release_key(f.release) if f.release is not None else "", release_name=release_name, progress=progress or FeatureProgress(),
            intakes=intakes or [], frontier=frontier or [],
        )  # fmt: skip


class ReleaseView(View):
    """A release: its name, indicative date, horizon, the features it gathers (their keys, in order), how far its intakes have come and its
    state: `open`, `ready` (every intake finished, one at least), `delivered`, or `reopened` (delivered, then a card reopened)."""

    key: str
    name: str
    date: str
    horizon: str
    state: Literal["open", "ready", "delivered", "reopened"] = "open"
    progress: FeatureProgress = FeatureProgress()
    features: list[str] = []
    delivered_at: str = ""
    delivered_by: str = ""
    delivered_by_name: str = ""

    @classmethod
    def of(cls, r: Release, state: str = "open", progress: FeatureProgress | None = None, features: list[str] | None = None) -> ReleaseView:
        return cls(
            key=release_key(r.id), name=r.name, date=r.date, horizon=r.horizon, state=state,  # type: ignore[arg-type]
            progress=progress or FeatureProgress(), features=features or [], delivered_at=r.delivered_at, delivered_by=r.delivered_by,
            delivered_by_name=name_of(r.delivered_by),
        )  # fmt: skip


class TileView(View):
    """What a cell of the grid holds, typed: an intake, or a feature when the rows are none. `row` is the key of the row it sits in."""

    kind: Literal["intake", "feature"]
    intake: IntakeView | None = None
    feature: FeatureView | None = None
    row: str = ""


class RowView(View):
    """A row of the grid (a feature or a board); the one with an empty key holds what has none."""

    key: str
    name: str = ""
    feature: FeatureView | None = None


class ColumnView(View):
    key: str  # a horizon's key; empty for what has none; `live` for the armed intakes, whose column is read, never dropped on
    live: bool = False
    tiles: list[TileView]


class PlanView(View):
    """The plan read at a cut: its columns, and the intakes still raw, in the order the plan keeps."""

    cut: Cut
    columns: list[ColumnView]
    rows: list[RowView] = []  # every row the cut declares, even empty, the one for what has none last; empty when the rows are none
    feature: FeatureView | None = None
    releases: list[ReleaseView] = []
    triage: list[IntakeView]
    yours: list[IntakeView] = []  # the frontier's intakes addressed to the caller, whole: computed here, not filtered by the console
    problem: str = ""  # why the plan's file is not read, the last valid definition standing; empty: it reads


class PlanCounts(View):
    """How many intakes of the whole plan wait for the Director: `yours`, the caller's to arm, and `triage`, still raw."""

    yours: int
    triage: int


class NewIdea(View):
    title: str
    brief: str = ""
    board: str = ""  # the board it is noted on (a portée of one board): born raw on it; empty: on none


class NewFeature(View):
    title: str
    destination: str = ""


class NewRelease(View):
    name: str
    date: str = ""


class Changed(View):
    """What `set` did: `after` is the decision as taken, `before` the one that undoes it."""

    key: str
    before: PlanChange
    after: PlanChange


class TakeIssue(View):
    """An issue of one of a board's groups, asked to be taken into the plan (a raw intake)."""

    board: str
    group: str = ""
    number: int


class PlanIssue(View):
    """An issue of a board's group not yet taken into the plan: `source` (`owner/name#12`) is what an intake of it keeps; `card` the card
    already armed from it on its board, if any."""

    source: str
    number: int
    title: str
    body: str
    url: str
    board: str
    board_name: str
    group: str
    card: int | None


class PlanIssues(View):
    """What the boards' groups offer to triage, and `failure`, why a group could not be read (GitHub): the rest is still there."""

    issues: list[PlanIssue]
    failure: str = ""


class PlanArming(View):
    """The load of the board an intake would be armed on, at the moment of arming: its place (`capacity`, 0: no limit), the cards that work
    (`running`) and those that wait (`queued`), whether it is full (a card born there would wait) and whether it is paused."""

    key: str
    board: str
    board_name: str
    capacity: int
    running: int
    queued: int
    full: bool
    paused: bool
    addressee: str = ""
    addressee_name: str = ""
    runner_name: str = ""  # the name of the addressee's runner, empty: none (the card runs at the Hub)
    absent: str = ""  # why that runner takes no work now, empty when it may: the card is born and waits
    received: list[BlockerView] = []  # the blocking cards, with the handoff version the brief will freeze


class PlanAddressee(View):
    """A Director an intake may be addressed to: an active login and the name a person reads. Read when the triage opens, never polled."""

    login: str
    name: str

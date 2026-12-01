"""views: what crosses the Plan brick's interface. Pure."""

from __future__ import annotations

from typing import Literal

from debussy.kernel.views import View
from debussy.plan.cut import Cut
from debussy.plan.model import Intake, PlanChange, intake_key, name_of


class IntakeView(View):
    key: str
    source: str
    title: str
    brief: str
    board: str
    group: str
    type: str
    triage: str
    reason: str
    done_by: int | None
    merged_into: str  # the key of the intake it is merged into, else empty
    card: int | None
    horizon: str
    created_at: str
    created_by: str
    created_by_name: str

    @classmethod
    def of(cls, i: Intake) -> IntakeView:
        return cls(
            key=intake_key(i.id), source=i.source, title=i.title, brief=i.brief, board=i.board, group=i.grp, type=i.type, triage=i.triage,
            reason=i.reason, done_by=i.done_by, merged_into=intake_key(i.merged_into) if i.merged_into is not None else "", card=i.card,
            horizon=i.horizon, created_at=i.created_at, created_by=i.created_by, created_by_name=name_of(i.created_by),
        )  # fmt: skip


class TileView(View):
    """What a cell of the grid holds, typed: an intake today, a feature in the slice that adds them."""

    kind: Literal["intake"]
    intake: IntakeView


class ColumnView(View):
    key: str  # a horizon's key; empty for what has none
    tiles: list[TileView]


class PlanView(View):
    """The plan read at a cut: its columns, and the intakes still raw, in the order the plan keeps."""

    cut: Cut
    columns: list[ColumnView]
    triage: list[IntakeView]
    problem: str = ""  # why the plan's file is not read, the last valid definition standing; empty: it reads


class NewIdea(View):
    title: str
    brief: str = ""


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
    group: str
    card: int | None


class PlanIssues(View):
    """What the boards' groups offer to triage, and `failure`, why a group could not be read (GitHub): the rest is still there."""

    issues: list[PlanIssue]
    failure: str = ""

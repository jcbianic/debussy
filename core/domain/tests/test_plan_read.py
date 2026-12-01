"""What `Plan.read` answers: the grid of a cut, its columns in order and the intakes still to triage, and the cuts it refuses."""

from __future__ import annotations

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.plan import Change, Cut, NewIdea, wire
from debussy.schema import open_ledger


def test_the_horizon_cut_has_its_three_columns_in_order_and_one_for_what_has_none_even_empty():
    plan = wire(open_ledger(":memory:"))
    grid = plan.read(Cut(columns="horizon", rows="none", scope="all"))
    assert [c.key for c in grid.columns] == ["now", "next", "later", ""]
    assert [c.tiles for c in grid.columns] == [[], [], [], []]
    assert grid.triage == []


def test_an_intake_is_in_its_horizon_in_the_order_it_was_placed_and_else_in_none():
    plan = wire(open_ledger(":memory:"))
    cut = Cut(columns="horizon", rows="none", scope="all")
    a, b, c = (plan.create(NewIdea(title=t), DIRECTOR).key for t in "ABC")
    plan.set(a, Change.placed("next", after=""), DIRECTOR)
    plan.set(b, Change.placed("next", after=""), DIRECTOR)
    keys = {c.key: [t.intake.key for t in c.tiles] for c in plan.read(cut).columns}
    assert keys == {"now": [], "next": [b, a], "later": [], "": [c]}


@pytest.mark.parametrize(
    "cut",
    [
        Cut(columns="release", rows="none", scope="all"),
        Cut(columns="horizon", rows="feature", scope="all"),
        Cut(columns="horizon", rows="board", scope="all"),
        Cut(columns="horizon", rows="none", scope="feature:1"),
        Cut(columns="week", rows="none", scope="all"),
    ],
)
def test_every_other_cut_is_refused(cut: Cut):
    with pytest.raises(DomainError) as e:
        wire(open_ledger(":memory:")).read(cut)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CUT")

"""What `Plan.read` answers: the grid of a cut, its columns in order and the intakes still to triage, and the cuts it refuses."""

from __future__ import annotations

import pytest

from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.plan import Cut, NewIdea, PlanChange, wire
from debussy.schema import open_ledger


def test_the_horizon_cut_has_the_live_column_first_then_its_three_columns_and_one_for_what_has_none_even_empty():
    plan = wire(open_ledger(":memory:"))
    grid = plan.read(Cut(columns="horizon", rows="none", scope="all"))
    assert [c.key for c in grid.columns] == ["live", "now", "next", "later", ""]
    assert [c.tiles for c in grid.columns] == [[], [], [], [], []]
    assert grid.triage == []


def test_an_intake_is_in_its_horizon_in_the_order_it_was_placed_and_else_in_none():
    plan = wire(open_ledger(":memory:"))
    cut = Cut(columns="horizon", rows="none", scope="all")
    a, b, c = (plan.create(NewIdea(title=t), DIRECTOR).key for t in "ABC")
    plan.set(a, PlanChange.placed("next", after=""), DIRECTOR)
    plan.set(b, PlanChange.placed("next", after=""), DIRECTOR)
    keys = {c.key: [t.intake.key for t in c.tiles if t.intake] for c in plan.read(cut).columns}
    assert keys == {"live": [], "now": [], "next": [b, a], "later": [], "": [c]}


@pytest.mark.parametrize(
    "cut",
    [
        Cut(columns="release", rows="none", scope="feature:1"),
        Cut(columns="horizon", rows="feature", scope="feature:1"),
        Cut(columns="horizon", rows="none", scope="board:p"),
        Cut(columns="horizon", rows="none", scope="feature:"),
        Cut(columns="week", rows="none", scope="all"),
    ],
)
def test_every_other_cut_is_refused(cut: Cut):
    with pytest.raises(DomainError) as e:
        wire(open_ledger(":memory:")).read(cut)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CUT")


def test_placing_an_intake_changes_its_horizon_and_its_place_and_nothing_else_of_it_nor_of_any_card(world):
    a = world.plans.create(NewIdea(title="A"), DIRECTOR).key
    world.plans.set(a, PlanChange.triaged("ready", board="self", type="feature", brief="b"), DIRECTOR)
    cards_before = world.ledger.db.execute("SELECT * FROM cards").fetchall()
    before = world.plans.read(Cut()).columns[4].tiles[0].intake
    undo = world.plans.set(a, PlanChange.placed("next"), DIRECTOR).before
    after = next(t.intake for c in world.plans.read(Cut()).columns if c.key == "next" for t in c.tiles)
    assert after.model_dump() == before.model_dump() | {"horizon": "next"}
    assert world.ledger.db.execute("SELECT * FROM cards").fetchall() == cards_before
    world.plans.set(a, undo, DIRECTOR)
    assert world.plans.read(Cut()).columns[4].tiles[0].intake == before


def _statements(world, boards: int) -> int:
    from conftest import BOARDS
    from debussy.card import NewCard

    for i in range(boards):
        world.define(f"p{i}", BOARDS["build"])
        world.cards.create(NewCard(title=f"Carte {i}", board=f"p{i}"))
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        world.plans.read(Cut())
    finally:
        world.ledger.db.set_trace_callback(None)
    return len([s for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH"))])


def test_the_plan_reads_alike_whatever_the_number_of_boards(tmp_path):
    from conftest import World

    two = _statements(World(cap=40, folder=tmp_path / "two"), 2)
    five = _statements(World(cap=40, folder=tmp_path / "five"), 5)
    assert two == five


@pytest.mark.parametrize(
    "cut", [Cut(), Cut(columns="horizon", rows="board", scope="all"), Cut(boards=("b0",))], ids=["default", "by-board", "on-a-board"]
)
def test_the_plan_reads_the_boards_names_from_the_ledger_whatever_their_number_and_their_cards(world, cut: Cut):
    def statements(n: int) -> int:
        w = type(world)()
        for i in range(n):
            w.add_board(f"b{i}", "todo", "done")
            for t in ("A", "B", "C"):
                w.cards.create(NewCard(title=t, board=f"b{i}"))
        with w.ledger.metered() as took:
            w.plans.read(cut)
        w.close()
        return int(took.statements)

    # the boards' ids and names, which a cut is checked against and its rows are named by, are Board's: no card is read (before: every
    # working board's reading of its cards in progress, 179 statements for the bench's nine boards, ~80 ms a read of the sidebar's badge)
    assert statements(1) == statements(10)


def test_an_intake_carries_the_name_of_its_board_beside_its_id_in_every_view(world):
    world.add_board("fnmcdm", "todo", "done", name="Boutique")
    made = world.plans.create(NewIdea(title="A", board="fnmcdm"), DIRECTOR)
    free = world.plans.create(NewIdea(title="B"), DIRECTOR)
    assert [(i.board, i.board_name) for i in (made, free)] == [("fnmcdm", "Boutique"), ("", "")]
    assert {i.key: i.board_name for i in world.plans.read(Cut()).triage} == {made.key: "Boutique", free.key: ""}

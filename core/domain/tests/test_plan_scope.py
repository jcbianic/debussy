"""The plan limited to boards (card 491, ADR 0110 D8): `Cut.boards`, the scope of the Planification page, and the one rule of what it keeps.
Through the interface, on an in-memory ledger with two boards, p and q."""

from __future__ import annotations

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.plan import Cut, NewFeature, NewIdea, NewRelease, PlanChange


@pytest.fixture
def w(world):
    world.board("parent", "p")
    world.board("parent", "q")
    return world


def raw(w, title: str, board: str = "") -> str:
    key = str(w.plans.create(NewIdea(title=title), DIRECTOR).key)
    if board:
        w.plans.set(key, PlanChange.triaged("raw", board=board), DIRECTOR)
    return key


def ready(w, title: str, board: str) -> str:
    key = str(w.plans.create(NewIdea(title=title, brief="b"), DIRECTOR).key)
    w.plans.set(key, PlanChange.triaged("ready", board=board, type="idea", brief="b"), DIRECTOR)
    return key


def feature(w, *intakes: str) -> str:
    f = str(w.plans.create(NewFeature(title="F", destination="d"), DIRECTOR).key)
    for i in intakes:
        w.plans.set(i, PlanChange.attached(f), DIRECTOR)
    return f


def tile(t) -> str:
    return str(t.feature.key if t.kind == "feature" else t.intake.key)


def tiles(view) -> list[str]:
    return [tile(t) for c in view.columns for t in c.tiles]


@pytest.mark.proves("491:C3")
def test_a_cut_limited_to_a_board_triages_its_intakes_then_those_without_a_board(w):
    x = raw(w, "X")
    q1 = raw(w, "Q1", "q")
    p1 = raw(w, "P1", "p")
    assert [i.key for i in w.plans.read(Cut(boards=("p",))).triage] == [p1, x]
    assert q1 not in tiles(w.plans.read(Cut(boards=("p",))))


@pytest.mark.proves("491:C4")
def test_a_limited_road_shows_no_intake_of_another_board_and_a_feature_across_boards_whole(w):
    p1, q1 = ready(w, "P1", "p"), ready(w, "Q1", "q")
    f = feature(w, p1, q1)
    flat = w.plans.read(Cut(boards=("p",)))
    assert tiles(flat) == [f]
    shown = next(t.feature for c in flat.columns for t in c.tiles)
    assert shown.progress.total == 2
    by_feature = w.plans.read(Cut(rows="feature", boards=("p",)))
    assert tiles(by_feature) == [p1]
    assert q1 not in tiles(by_feature)
    assert [r.key for r in w.plans.read(Cut(rows="board", boards=("p",))).rows] == ["p", ""]


def test_a_feature_with_no_intake_on_the_boards_leaves_the_limited_read_and_its_release_with_it(w):
    q1 = ready(w, "Q1", "q")
    f = feature(w, q1)
    r = str(w.plans.create(NewRelease(name="1.0", date=""), DIRECTOR).key)
    w.plans.set(f, PlanChange.filed(r), DIRECTOR)
    v = w.plans.read(Cut(columns="release", boards=("p",)))
    assert tiles(v) == [] and v.releases == []
    assert [x.key for x in w.plans.read(Cut(columns="release", boards=("q",))).releases] == [r]


def test_an_intake_without_a_board_stays_on_the_limited_road_unless_its_feature_is_left_out(w):
    free = raw(w, "Libre")
    q1 = ready(w, "Q1", "q")
    boardless = raw(w, "Sans board")
    f = feature(w, q1, boardless)
    seen = tiles(w.plans.read(Cut(rows="feature", boards=("p",))))
    assert free in seen and boardless not in seen  # its feature has nothing on p: left out whole
    assert free in tiles(w.plans.read(Cut(boards=("p",)))) and f not in tiles(w.plans.read(Cut(boards=("p",))))
    triage = [v.key for v in w.plans.read(Cut(boards=("p",))).triage]
    assert free in triage and boardless in triage  # a raw idea without a board is never lost from the sorting


def test_yours_keeps_only_the_intakes_of_the_boards(w):
    from debussy.kernel.caller import Caller
    from debussy.kernel.director import Login

    boris = Caller("director", "boris")
    w.logins = [Login("boris", "Boris", "active", False)]
    p1, q1 = ready(w, "P1", "p"), ready(w, "Q1", "q")
    for k in (p1, q1):
        w.plans.set(k, PlanChange.addressed("boris"), DIRECTOR)
    assert [v.key for v in w.plans.read(Cut(), boris).yours] == [p1, q1]
    assert [v.key for v in w.plans.read(Cut(boards=("p",)), boris).yours] == [p1]


@pytest.mark.proves("491:C9")
@pytest.mark.parametrize(
    "cut",
    [Cut(boards=("zz",)), Cut(boards=("p", "zz")), Cut(scope="feature:1", boards=("p",))],
)
def test_an_unknown_board_or_a_feature_s_view_with_boards_is_refused_cut(w, cut):
    feature(w)
    with pytest.raises(DomainError) as e:
        w.plans.read(cut)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CUT")


@pytest.mark.proves("491:C6")
def test_an_idea_noted_on_a_board_is_born_raw_on_it_and_an_unknown_board_is_refused(w):
    made = w.plans.create(NewIdea(title="A", board="p"), DIRECTOR)
    assert (made.board, made.triage) == ("p", "raw")
    with pytest.raises(DomainError) as e:
        w.plans.create(NewIdea(title="B", board="zz"), DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BOARD")


def test_a_cut_without_boards_reads_as_before(w):
    ready(w, "P1", "p")
    raw(w, "X")
    assert w.plans.read(Cut()) == w.plans.read(Cut(boards=()))

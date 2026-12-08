"""The reliefs of a stage steward and their cards (card 186, T3): `Boards.stewards` says, for the stage steward of a state, each relief
(the most recent first) and under it the cards it had in hand, archived ones too: a card is under the relief a `staged` line says
received its notice, and under each relief born while it stayed in the state. Through the interface, on an in-memory ledger."""

import json

import pytest

from debussy.board.reliefs import HANDLED, Staged, reliefs, stage_outcome, stage_way
from debussy.card import Change, NewCard

TEMPO = """
[board]
name = "Tempo"

[[types]]
id = "work"
label = "Travail"

[[states]]
id = "build"

[[states]]
id = "staging"
steward = "promoter"

[[states]]
id = "prod"
end = "success"
"""


@pytest.fixture
def tempo(world):
    world.define("tempo", TEMPO)
    return world


def new(w):
    return str(w.cards.create(NewCard(title=f"Carte {len(w.boards.stewards('tempo').stewards)}", board="tempo")).id)


def stage(w):
    return next(m for m in w.boards.stewards("tempo").stewards if m.id == "stage:staging")


def shape(m):
    """Each relief by rank, its cards as (card, outcome, to, way, came_from, passed_to)."""
    return [(r.n, [(h.card, h.outcome, h.to, h.way, h.came_from, h.passed_to) for h in r.cards]) for r in m.reliefs]


def relieve(w):
    """The Director relieves the live steward once its run has ended."""
    live = next(a for a in w.assignments.list(owner="board:tempo").assignments if a.role == "promoter")
    run = w.sessions.get(live.current.id).runs[-1]
    if run.status in ("starting", "running"):
        w.agent.finish(run.id, result="Fait.")
        w.sessions.sweep()
    w.boards.relieve_steward("tempo", "stage:staging", "x")


def test_each_card_is_under_the_relief_that_was_told_it_and_under_no_other(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set(a, Change.to_state("staging"))
    tempo.cards.set(a, Change.to_state("prod"))
    relieve(tempo)
    tempo.cards.set(b, Change.to_state("staging"))
    m = stage(tempo)
    assert shape(m) == [(2, [(int(b), "still", "", "", 0, 0)]), (1, [(int(a), "left", "prod", "forward", 0, 0)])]
    assert [r.live for r in m.reliefs] == [True, False]
    assert m.reliefs[1].ended_at == m.reliefs[0].born_at and m.reliefs[0].ended_at == "" and m.reliefs_out == 0


def test_a_notice_held_for_the_relief_is_under_the_relief_that_took_it(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set(a, Change.to_state("staging"))
    (first,) = tempo.assignments.list(owner="board:tempo").assignments
    run = tempo.sessions.get(first.current.id).runs[-1].id
    tempo.agent.usage(run, used=150_000, window=200_000)
    tempo.agent.finish(run, result="Fait.")
    tempo.sessions.sweep()
    tempo.cards.set(b, Change.to_state("staging"))  # held for the relief
    assert [(r.n, [h.card for h in r.cards]) for r in stage(tempo).reliefs] == [(1, [int(a), int(b)])]
    relieve(tempo)
    got = {r.n: [h.card for h in r.cards] for r in stage(tempo).reliefs}
    assert got == {1: [int(a)], 2: [int(a), int(b)]}  # `a` stayed in the state: passed on; `b` is the second one's only


def test_a_card_still_in_the_state_at_the_relief_is_under_both_with_its_passage(tempo):
    a = new(tempo)
    tempo.cards.set(a, Change.to_state("staging"))
    relieve(tempo)
    assert shape(stage(tempo)) == [(2, [(int(a), "still", "", "", 1, 0)]), (1, [(int(a), "still", "", "", 0, 2)])]
    tempo.cards.set(a, Change.to_state("prod"))
    assert shape(stage(tempo)) == [
        (2, [(int(a), "left", "prod", "forward", 1, 0)]),
        (1, [(int(a), "still", "", "", 0, 2)]),
    ]


def test_the_way_out_is_forward_to_a_later_state_and_back_to_an_earlier_one(tempo):
    a = new(tempo)
    tempo.cards.set(a, Change.to_state("staging"))
    tempo.cards.set(a, Change.to_state("build"))
    (line,) = tempo.journal.lines(owners=[f"card:{a}"], kinds=("staged",), limit=5)[0]
    (h,) = stage(tempo).reliefs[0].cards
    assert (h.outcome, h.to, h.way) == ("left", "build", "back")
    assert h.at == line.at != tempo.cards.get(a).card.state_at  # the instant of the line, not `state_at` + `after`


def test_a_card_that_left_for_the_archivist_or_was_archived_stays_under_its_relief(tempo):
    a = new(tempo)
    tempo.cards.set(a, Change.to_state("staging"))
    tempo.cards.set(a, Change.to_state("prod"))
    tempo.cards.set(a, Change.archived())
    assert shape(stage(tempo)) == [(1, [(int(a), "left", "prod", "forward", 0, 0)])]
    # the key of `card_told` was overwritten by another steward's: nothing is lost
    tempo.ledger.db.execute("UPDATE board_told SET key = '[\"prod\", \"x\"]' WHERE card_id = ? AND kind = 'stage'", (int(a),))
    assert [h.card for h in stage(tempo).reliefs[0].cards] == [int(a)]


def test_cards_told_before_the_lines_are_under_the_unknown_relief(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set(a, Change.to_state("staging"))  # a line
    tempo.paused = True  # no notice, so no line: the entry is written below as the history left it
    tempo.cards.set(b, Change.to_state("staging"))
    entered = tempo.cards.get(b).card.state_at
    tempo.ledger.db.execute(
        "INSERT INTO board_told (board, card_id, kind, key) VALUES ('tempo', ?, 'stage', ?)", (int(b), json.dumps(["staging", entered]))
    )
    m = stage(tempo)
    assert [(r.assignment == "", r.n, [h.card for h in r.cards]) for r in m.reliefs] == [(False, 1, [int(a)]), (True, 0, [int(b)])]
    h = m.reliefs[-1].cards[0]
    assert h.at == entered


def test_an_unborn_steward_has_no_relief_and_a_first_one_has_one(tempo):
    assert stage(tempo).reliefs == [] and stage(tempo).reliefs_out == 0
    tempo.cards.set(new(tempo), Change.to_state("staging"))
    assert [r.n for r in stage(tempo).reliefs] == [1]


def test_the_guard_has_no_reliefs(world):
    world.define("veille", TEMPO + '\n[watch]\nsteward = "gardien"\nstalled = "15m"\n')
    new_ = world.cards.create(NewCard(title="x", board="veille"))
    assert new_ and all(m.reliefs == [] for m in world.boards.stewards("veille").stewards if m.kind == "task")


# The pure rule.


class A:
    def __init__(self, id, born_at, archived=True):
        self.id, self.key, self.born_at, self.archived, self.thread = id, f"assignment:{id}", born_at, archived, "stage:s"


STATES = ["a", "s", "z"]


def test_the_way_is_forward_back_or_unknown():
    assert [stage_way(STATES, "s", t) for t in ("z", "a", "gone", "", "s")] == ["forward", "back", "", "", ""]


def test_a_move_in_the_second_of_the_entry_that_came_before_it_is_not_the_way_out():
    # A card created and moved at once: the stamps have the second's resolution, the entry and the move before it carry the same one.
    moves = [("10:00:00", "todo"), ("10:00:00", "landing")]
    assert stage_outcome("landing", "10:00:00", moves) == ("still", "", "")
    assert stage_outcome("landing", "10:00:00", [*moves, ("10:00:00", "done")]) == ("left", "done", "10:00:00")


def test_a_card_crosses_a_chain_of_three_reliefs_and_leaves_in_the_second():
    agents = [A(3, "t5", False), A(2, "t3"), A(1, "t1")]
    notices = [Staged(7, "t2", "assignment:1", "t2")]
    got, out = reliefs(agents, notices, {7: [("t4", "z")]}, STATES, "s")
    assert out == 0
    spells = {h.n: [(s.at, s.outcome, s.to, s.came_from, s.passed_to) for s in h.spells] for h in got}
    assert spells == {3: [], 2: [("t3", "left", "z", 1, 0)], 1: [("t2", "still", "", 0, 2)]}
    assert [h.n for h in got] == [3, 2, 1] and got[0].ended_at == "" and got[1].ended_at == "t5"


def test_reliefs_older_than_the_window_are_counted_not_drawn_empty():
    agents = [A(3, "t09", False), A(2, "t05"), A(1, "t01")]
    notices = [Staged(c, f"t{c}", "assignment:3", f"t{c}") for c in range(10, 10 + HANDLED)]
    got, out = reliefs(agents, notices, {}, STATES, "s")
    assert (out, [h.n for h in got]) == (2, [3]) and len(got[0].spells) == HANDLED


def test_a_window_that_is_not_full_draws_every_relief_even_empty_and_counts_none_out():
    agents = [A(3, "t09", False), A(2, "t05"), A(1, "t01")]
    notices = [Staged(c, f"t{c}", "assignment:3", f"t{c}") for c in range(10, 10 + HANDLED - 1)]
    got, out = reliefs(agents, notices, {}, STATES, "s")
    assert (out, [h.n for h in got]) == (0, [3, 2, 1])
    assert reliefs(agents, [], {}, STATES, "s")[1] == 0

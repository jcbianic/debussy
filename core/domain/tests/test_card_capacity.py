"""A board's capacity held by `Cards` (a card waits its turn): the cards whose orchestrator works are its active ones, a card born when
the board is full is created whole but waits, in order, for a place, and the engine's pass (`Cards.sweep`) starts it when one frees up.
Through the interface, on an in-memory ledger shared with `Sessions`, `Agents` and `Boards`."""

import pytest
from pydantic import ValidationError

from debussy.board import SetCapacity
from debussy.card import NewCard
from debussy.kernel.errors import DomainError, Kind

CAP = """
[board]
name = "Cap"

[[types]]
id = "work"
label = "Travail"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict"
on = ["framing"]
by = "director"
options = [{ id = "go", label = "Go", green = true }]

[types.orchestrator]
instructions = "Fais avancer la carte."

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }

[[states]]
id = "done"
end = "success"
"""


@pytest.fixture
def cap(world):
    world.define("cap", CAP)
    world.add_board("plain", "todo", "shipped")  # a board whose cards have no orchestrator
    return world


def new(w, board="cap"):
    return w.cards.create(NewCard(title="Une carte", board=board)).id


def capacity(w, n, board="cap"):
    w.boards.set_capacity(board, SetCapacity(value=n))


def turns(w, board="cap"):
    t = w.cards.on_board(board).turns
    return t.capacity, t.active, t.queue


def word(w, c, board="cap"):
    on = w.cards.on_board(board)
    p = next(p for col in on.columns for s in col.states for p in s.cards if p.card.id == c)
    return p.activity.word, p.activity.turn


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_a_board_with_no_capacity_starts_every_card_and_says_who_is_active(cap):
    a, b = new(cap), new(cap)
    assert turns(cap) == (0, [a, b], [])
    assert [word(cap, a), word(cap, b)] == [("running", 0), ("running", 0)]


def test_a_card_born_when_the_board_is_full_is_created_whole_and_waits_its_turn_in_order(cap):
    capacity(cap, 1)
    first, second, third = new(cap), new(cap), new(cap)
    assert turns(cap) == (1, [first], [second, third])  # in their order: the first in line is the next to start
    assert [word(cap, c) for c in (first, second, third)] == [("running", 0), ("queued", 1), ("queued", 2)]
    waiting = cap.cards.get(str(second))
    assert (waiting.card.state, waiting.orchestrator, waiting.activity.since) == ("framing", None, waiting.card.state_at)


def test_a_card_that_awaits_the_director_keeps_its_place_and_a_card_without_orchestrator_takes_none(cap, tmp_path):
    capacity(cap, 1)
    first = new(cap)
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    cap.cards.deposit(str(first), "framing", f)
    assert word(cap, first) == ("awaits", 0)
    new(cap, "plain")
    assert turns(cap) == (1, [first], [])
    assert word(cap, new(cap)) == ("queued", 1)


def test_the_pass_starts_the_oldest_card_in_line_when_a_card_ends_or_is_archived(cap):
    capacity(cap, 1)
    first, second, third = new(cap), new(cap), new(cap)
    assert cap.cards.sweep().started == []  # the board is full
    cap.cards.set_state(str(first), "done")  # an end state frees its place, set by the Director
    assert cap.cards.sweep().started == [second]
    assert turns(cap) == (1, [second], [third])
    assert cap.cards.get(str(second)).orchestrator is not None and word(cap, third) == ("queued", 1)
    cap.cards.archive(str(second))
    assert cap.cards.sweep().started == [third] and turns(cap) == (1, [third], [])
    assert cap.cards.sweep().started == []  # started once, never again


def test_a_lowered_capacity_interrupts_nothing_and_a_raised_or_lifted_one_starts_what_waits(cap):
    first, second, third, fourth = new(cap), new(cap), new(cap), new(cap)
    capacity(cap, 1)
    assert turns(cap) == (1, [first, second, third, fourth], [])  # four at work on a capacity of one: none stopped
    assert cap.cards.sweep().started == []
    fifth, sixth = new(cap), new(cap)
    assert turns(cap)[2] == [fifth, sixth]
    capacity(cap, 5)
    assert cap.cards.sweep().started == [fifth]
    capacity(cap, 0)
    assert cap.cards.sweep().started == [sixth] and turns(cap)[2] == []


def test_the_pass_starts_a_card_the_pause_refused_once_the_pause_is_lifted(cap):
    cap.paused = True
    c = new(cap)
    assert (word(cap, c), turns(cap)) == (("unstarted", 0), (0, [], []))
    assert cap.cards.sweep().started == []  # still refused: tried again by the next pass
    cap.paused = False
    assert cap.cards.sweep().started == [c] and word(cap, c) == ("running", 0)


def test_a_card_in_line_may_be_moved_but_its_orchestrator_is_not_started_by_hand(cap):
    capacity(cap, 1)
    new(cap)
    waiting = new(cap)
    assert cap.cards.set_state(str(waiting), "done").state == "done"  # nothing refuses its moves; done, it leaves the line
    assert turns(cap)[2] == []
    held = new(cap)
    assert kind_of(lambda: cap.cards.relaunch(str(held))) == (Kind.REFUSED, "QUEUED")
    assert kind_of(lambda: cap.cards.tell(str(held), "vas-y")) == (Kind.REFUSED, "QUEUED")
    assert cap.cards.get(str(held)).orchestrator is None


def test_a_preview_says_what_a_new_capacity_would_do_without_doing_it(cap):
    capacity(cap, 1)
    ids = [new(cap) for _ in range(4)]
    p = cap.cards.preview("cap", 3)
    assert (p.capacity, p.active, p.starts, p.over) == (3, 1, 2, 0)  # two of the three in line would start
    p = cap.cards.preview("cap", 0)
    assert (p.starts, p.over) == (3, 0)  # no limit: all start
    capacity(cap, 4)
    cap.cards.sweep()
    p = cap.cards.preview("cap", 2)
    assert (p.active, p.starts, p.over) == (4, 0, 2)  # two stay beyond it: none is stopped
    assert turns(cap)[0] == 4 and len(ids) == 4  # a preview changes nothing
    with pytest.raises(ValidationError):
        cap.cards.preview("cap", -1)
    assert kind_of(lambda: cap.cards.preview("zz", 1)) == (Kind.NOT_FOUND, "UNKNOWN")

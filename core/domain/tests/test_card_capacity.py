"""A board's capacity held by `Cards` (a card waits its turn): the cards whose orchestrator works are its active ones, a card born when
the board is full is created whole but waits, in order, for a place, and the engine's pass (`Cards.sweep`) starts it when one frees up.
Through the interface, on an in-memory ledger shared with `Sessions`, `Assignments` and `Boards`."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.board import SetCapacity, SetPause
from debussy.card import NewCard
from debussy.card import model as d
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

CAP = """
[board]
name = "Cap"

[[types]]
id = "work"
label = "Travail"
orchestrator = "card-orchestrator"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[agents.card-orchestrator]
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


def rest(w, c):
    """The card's orchestrator ends its run and the pass settles it: it rests, its session is still there."""
    w.agent.finish(w.sessions.get(f"card-{c}").runs[-1].id)
    w.sessions.sweep()


def test_a_card_whose_orchestrator_rests_holds_no_place_and_the_pass_starts_the_next_in_line(cap, tmp_path):
    capacity(cap, 1)
    first, second = new(cap), new(cap)
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    cap.cards.deposit(str(first), "framing", f)
    rest(cap, first)  # it awaits the Director, and its orchestrator no longer consumes anything
    assert word(cap, first) == ("awaits", 0)
    assert turns(cap) == (1, [], [])  # the place is free: the second is the next the pass starts
    assert cap.cards.sweep().started == [second]
    assert turns(cap) == (1, [second], [])


def test_a_card_that_rests_is_not_in_line_and_woken_it_works_again_beyond_the_capacity(cap):
    capacity(cap, 1)
    first, second = new(cap), new(cap)
    rest(cap, first)
    cap.cards.sweep()
    assert turns(cap) == (1, [second], [])
    cap.cards.tell(str(first), "reprends")  # a message is no barrier (ADR 0034): the board is over its capacity, none is stopped
    assert turns(cap) == (1, [first, second], [])
    assert cap.cards.sweep().started == []


@pytest.mark.parametrize("capacity", [0, 3])
def test_a_paused_board_starts_nobody_and_queues_every_card_that_waits(capacity):
    running = d.Turns(capacity, (1,), (2, 3))
    assert running.starts == (2, 3) and running.queue == ()  # without a pause nothing changes: a capacity of 3 has places left
    held = d.Turns(capacity, (1,), (2, 3), paused=True)
    assert (held.free, held.starts, held.queue, held.spare) == (0, (), (2, 3), 0)
    assert (held.rank(2), held.rank(3)) == (1, 2)
    assert held.active == (1,)  # the card at work keeps its place in the count


def halt(w, paused=True, board="cap"):
    w.boards.set_pause(board, SetPause(paused=paused))


@pytest.mark.parametrize("limit", [0, 3])
def test_a_paused_board_holds_back_the_new_cards_and_the_pass_starts_them_in_order_when_resumed(cap, limit):
    capacity(cap, limit)
    working = new(cap)
    halt(cap)
    first, second = new(cap), new(cap)
    assert turns(cap) == (limit, [working], [first, second])  # in line behind the pause, none started
    assert [word(cap, c) for c in (first, second)] == [("queued", 1), ("queued", 2)]
    assert cap.cards.get(str(first)).orchestrator is None
    assert cap.cards.sweep().started == [] and cap.cards.on_board("cap").turns.paused is True
    halt(cap, False)
    assert cap.cards.sweep().started == [first, second]
    assert (turns(cap), cap.cards.on_board("cap").turns.paused) == (
        (limit, [working, first, second], []),
        False,
    )  # the capacity is as it was
    assert cap.boards.capacity("cap") == limit


def test_the_cards_at_work_finish_while_the_board_is_paused_and_their_places_still_count(cap):
    capacity(cap, 2)
    a, b = new(cap), new(cap)
    halt(cap)
    c = new(cap)
    assert turns(cap) == (2, [a, b], [c])
    cap.cards.set_state(str(a), "done")  # a place frees, but the pause holds it
    assert cap.cards.sweep().started == [] and turns(cap) == (2, [b], [c])
    halt(cap, False)
    assert cap.cards.sweep().started == [c]


def test_a_paused_board_whose_cards_have_no_orchestrator_has_nobody_in_line(cap):
    halt(cap, board="plain")
    assert new(cap, "plain")  # a card with no orchestrator takes no place: nothing to hold
    assert cap.cards.on_board("plain").turns.paused is True and cap.cards.on_board("plain").turns.queue == []


def test_a_card_at_rest_is_woken_by_a_message_while_the_board_is_paused(cap):
    capacity(cap, 2)
    first, second = new(cap), new(cap)
    rest(cap, first)
    halt(cap)
    third = new(cap)
    cap.cards.tell(str(first), "reprends")  # a message is no barrier (ADR 0034), nor is the pause: it holds what is new, not a card at work
    assert turns(cap) == (2, [first, second], [third])
    assert cap.cards.sweep().started == [] and cap.cards.on_board("cap").turns.paused is True


def test_a_card_whose_sub_session_waits_for_a_place_holds_one(cap):
    capacity(cap, 1)
    first, second = new(cap), new(cap)  # the second waits its turn
    rest(cap, first)
    for name in "abcd":  # the host is full
        cap.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    cap.sessions.tell(Tell(name="aide", text="x", start=Start(owner=f"session:card-{first}", cwd="/w")), Caller("session", f"card-{first}"))
    assert turns(cap) == (1, [first], [second])  # its sub-session waits: the card is not at rest, and keeps its place
    assert cap.cards.sweep().started == []


def test_a_card_whose_delegation_is_at_work_holds_a_place(cap):
    capacity(cap, 1)
    first, second = new(cap), new(cap)
    rest(cap, first)
    key = cap.assignments.owned(f"card:{first}").assignments[0].key
    cap.assignments.tell(
        AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key))
    )  # owned by an assignment, in no session's tree
    assert turns(cap) == (1, [first], [second])  # its delegation works: the card is not at rest, and keeps its place
    assert cap.cards.sweep().started == []


def test_a_card_at_rest_with_no_sub_session_waiting_leaves_its_place_to_the_next(cap):
    capacity(cap, 1)
    first, second = new(cap), new(cap)
    rest(cap, first)
    assert turns(cap) == (1, [], [])  # nothing waits below it: it holds no place, the second is the next the pass starts
    assert cap.cards.sweep().started == [second]

"""Who is at work on a board (card 85): `Stewards.at_work`, the ids of the agents with a session running for it: its Board Steward, its
stage stewards, its task stewards and the handlers of its live cards. Through the interface, on an in-memory ledger."""

from datetime import timedelta

import pytest

from conftest import World
from debussy.agent import Delegation
from debussy.board import NewBoard
from debussy.card import Change, NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import instant, stamp
from debussy.session import Start, Tell

HEAD = '[board]\nname = "Veille"\n\n[[types]]\nid = "idea"\nhandler = "card-handler"\n'
STATES = '\n[[states]]\nid = "build"\n\n[[states]]\nid = "done"\nend = "success"\n'
WATCH = '\n[watch]\nsteward = "gardien"\nstalled = "15m"\npool = 5\n'
T0 = "2026-11-19T10:00:00Z"


@pytest.fixture
def world(tmp_path):
    w = World(cap=40, folder=tmp_path / "boards")
    w.at = T0
    return w


def rest(w, session):
    w.agent.finish(w.sessions.get(session).runs[-1].id)
    w.sessions.sweep()


def test_a_handler_at_work_is_at_work_until_its_run_ends(world):
    world.define("veille", HEAD + STATES)
    assert world.boards.stewards.on_board("veille").at_work == []
    card = world.cards.create(NewCard(title="Une carte", board="veille"))
    handler = world.cards.get(str(card.id)).handler
    assert world.boards.stewards.on_board("veille").at_work == ["card-handler"]
    rest(world, handler.name)
    assert world.boards.stewards.on_board("veille").at_work == []


def test_a_board_steward_at_work_is_at_work_until_its_run_ends(world):
    id = world.boards.create(NewBoard(name="Veille", brief="x")).board
    world.written(id, HEAD + STATES)
    [steward] = world.assignments.owned_by([f"board:{id}"])[f"board:{id}"].assignments
    assert world.boards.stewards.on_board(id).at_work == [steward.role]
    rest(world, steward.current.id)
    assert world.boards.stewards.on_board(id).at_work == []


def test_a_task_steward_at_work_is_at_work_until_its_run_ends(world):
    world.define("veille", HEAD + WATCH + STATES)
    card = world.cards.create(NewCard(title="Une carte", board="veille"))
    rest(world, world.cards.get(str(card.id)).handler.name)
    world.at = stamp(instant(T0) + timedelta(minutes=16))
    world.sweep()
    [task] = world.boards.stewards.on_board("veille").stewards[0].agents
    assert world.boards.stewards.on_board("veille").at_work == ["gardien"]
    rest(world, task.current.id)
    assert world.boards.stewards.on_board("veille").at_work == []


def test_a_steward_at_work_for_a_card_is_not_among_the_cards_agents_at_work(world):
    world.define("veille", HEAD + WATCH + STATES)
    card = world.cards.create(NewCard(title="Une carte", board="veille"))
    rest(world, world.cards.get(str(card.id)).handler.name)
    world.at = stamp(instant(T0) + timedelta(minutes=16))
    world.sweep()
    [task] = world.boards.stewards.on_board("veille").stewards[0].agents
    assert world.boards.stewards.on_board("veille").at_work == ["gardien"]  # the steward works on the card…
    activity = world.cards.get(str(card.id)).activity
    assert activity.kept_by  # …and keeps its own signal
    assert activity.at_work == []  # …without being one of its agents at work
    assert task.current is not None


def handled(world):
    """A card of `veille` and the session of its handler."""
    world.define("veille", HEAD + STATES)
    card = world.cards.create(NewCard(title="Une carte", board="veille"))
    return card, world.sessions.get(world.cards.get(str(card.id)).handler.name).session


def test_the_handler_of_a_delivered_card_still_running_is_at_work(world):
    card, _ = handled(world)
    world.cards.set(str(card.id), Change.to_state("done"))
    assert world.boards.stewards.on_board("veille").at_work == ["card-handler"]


def test_a_handler_at_rest_with_a_sub_session_running_is_at_work(world):
    _, handler = handled(world)
    kid = Tell(name="kid", text="x", start=Start(cwd="/w", owner=f"session:{handler.name}"))
    world.sessions.tell(kid, DIRECTOR)
    rest(world, handler.name)
    assert world.boards.stewards.on_board("veille").at_work == ["card-handler"]


def test_a_handler_at_rest_with_only_a_delegation_running_is_not_at_work(world):
    world.define("veille", HEAD + WATCH + STATES)
    card = world.cards.create(NewCard(title="Une carte", board="veille"))
    handler = world.sessions.get(world.cards.get(str(card.id)).handler.name).session
    told = world.assignments.tell(Delegation(to="gardien", text="x"), Caller("session", handler.id))
    rest(world, handler.name)
    assert world.sessions.get(told.session).session.status == "running"
    assert world.boards.stewards.on_board("veille").at_work == []

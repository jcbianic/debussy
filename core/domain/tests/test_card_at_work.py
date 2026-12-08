"""Who is at work on a board (card 85): `Stewards.at_work`, the ids of the agents with a session running for it: its Board Steward, its
stage stewards, its task stewards and the handlers of its live cards. Through the interface, on an in-memory ledger."""

from datetime import timedelta

import pytest

from conftest import World
from debussy.board import NewBoard
from debussy.card import NewCard
from debussy.kernel.clock import instant, stamp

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
    assert world.cards.stewards("veille").at_work == []  # a board with no steward declared says it too
    card = world.cards.create(NewCard(title="Une carte", board="veille"))
    handler = world.cards.get(str(card.id)).handler
    assert world.cards.stewards("veille").at_work == ["card-handler"]
    rest(world, handler.name)
    assert world.cards.stewards("veille").at_work == []


def test_a_board_steward_at_work_is_at_work_until_its_run_ends(world):
    id = world.boards.create(NewBoard(name="Veille", brief="x")).board
    world.written(id, HEAD + STATES)
    [steward] = world.assignments.owned_by([f"board:{id}"])[f"board:{id}"].assignments
    assert world.cards.stewards(id).at_work == [steward.role]
    rest(world, steward.current.id)
    assert world.cards.stewards(id).at_work == []


def test_a_task_steward_at_work_is_at_work_until_its_run_ends(world):
    world.define("veille", HEAD + WATCH + STATES)
    card = world.cards.create(NewCard(title="Une carte", board="veille"))
    rest(world, world.cards.get(str(card.id)).handler.name)
    world.at = stamp(instant(T0) + timedelta(minutes=16))
    world.cards.sweep()
    [task] = world.cards.stewards("veille").stewards[0].agents
    assert world.cards.stewards("veille").at_work == ["gardien"]
    rest(world, task.current.id)
    assert world.cards.stewards("veille").at_work == []


def test_a_steward_at_work_for_a_card_is_not_among_the_cards_agents_at_work(world):
    world.define("veille", HEAD + WATCH + STATES)
    card = world.cards.create(NewCard(title="Une carte", board="veille"))
    rest(world, world.cards.get(str(card.id)).handler.name)
    world.at = stamp(instant(T0) + timedelta(minutes=16))
    world.cards.sweep()
    [task] = world.cards.stewards("veille").stewards[0].agents
    assert world.cards.stewards("veille").at_work == ["gardien"]  # the steward works on the card…
    activity = world.cards.get(str(card.id)).activity
    assert activity.kept_by  # …and keeps its own signal
    assert activity.at_work == []  # …without being one of its agents at work
    assert task.current is not None

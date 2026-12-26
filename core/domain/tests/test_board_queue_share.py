"""A board's share of the queue (ADR 0052), a setting of the ledger like its capacity (ADR 0034, D1): how many of the jobs its sessions ask
to run may run at once. The Director's to set, anyone reads; 0 lifts it."""

import sqlite3

import pytest
from pydantic import ValidationError

from debussy.board import SetQueueShare
from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.errors import DomainError, Kind


def test_a_board_has_no_share_until_the_director_sets_one(world):
    world.add_board("alpha", "todo", "shipped")
    assert world.boards.pace.queue_share("alpha") == 0
    view = world.boards.pace.set_queue_share("alpha", SetQueueShare(value=2), DIRECTOR)
    assert (view.board, view.share) == ("alpha", 2)
    assert world.boards.pace.queue_share("alpha") == 2
    assert world.boards.pace.queue_share("alpha") == 2
    assert world.boards.pace.set_queue_share("alpha", SetQueueShare(value=0), DIRECTOR).share == 0
    assert world.boards.pace.queue_share("alpha") == 0


def test_a_share_is_a_boards_own(world):
    world.add_board("alpha", "todo", "shipped")
    world.add_board("beta", "todo", "shipped")
    world.boards.pace.set_queue_share("alpha", SetQueueShare(value=3), DIRECTOR)
    assert (world.boards.pace.queue_share("alpha"), world.boards.pace.queue_share("beta")) == (3, 0)


def test_a_board_that_does_not_exist_has_no_share_to_read_or_set(world):
    for call in (
        lambda: world.boards.pace.queue_share("nope"),
        lambda: world.boards.pace.set_queue_share("nope", SetQueueShare(value=1), DIRECTOR),
    ):
        with pytest.raises(DomainError) as e:
            call()
        assert e.value.kind == Kind.NOT_FOUND


def test_only_the_director_sets_a_share_and_a_session_may_read_it(world):
    world.add_board("alpha", "todo", "shipped")
    with pytest.raises(DomainError) as e:
        world.boards.pace.set_queue_share("alpha", SetQueueShare(value=1), Caller("session", "ab12"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert world.boards.pace.queue_share("alpha") == 0
    assert world.boards.pace.set_queue_share("alpha", SetQueueShare(value=1), engine("sweep")).share == 1  # the engine is not a session


def test_a_share_is_bounded_like_a_capacity():
    for bad in (-1, 100):
        with pytest.raises(ValidationError):
            SetQueueShare(value=bad)
    assert SetQueueShare(value=99).value == 99


def test_the_table_is_the_hard_bound(world):
    world.add_board("alpha", "todo", "shipped")
    with pytest.raises(sqlite3.IntegrityError):
        world.ledger.db.execute("INSERT INTO board_queue_share (board, share) VALUES ('alpha', 0)")

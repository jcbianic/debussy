"""`Sessions.recast`: every session of a role takes another role, in the transaction its caller holds open (card 121).
Through `Sessions`, on a FakeAgent and an in-memory ledger."""

import pytest

from debussy.session import Start, Tell

OWNER = "ticket:12"


def tell(w, name, *, owner=OWNER, role="old"):
    return w.sessions.tell(Tell(name=name, text="salut", owner=owner, role=role, start=Start(cwd="/w")))


def recast(w, role, to):
    with w.ledger.lock, w.ledger.transaction():
        return w.sessions.recast(role, to)


def test_recast_moves_every_session_of_the_role_archived_ones_too_and_leaves_the_others(world):
    first = tell(world, "a-1")
    tell(world, "a-2", owner="ticket:13")
    other = tell(world, "b-1", role="other")
    world.sessions.archive("a-1")

    assert recast(world, "old", "new") == 2

    assert world.sessions.held(OWNER, "new").id == first.session
    assert world.sessions.held("ticket:13", "new") is not None
    assert world.sessions.held(OWNER, "old") is None
    assert world.sessions.held(OWNER, "other").id == other.session


def test_recast_of_a_role_nobody_holds_is_zero(world):
    tell(world, "a-1")
    assert recast(world, "ghost", "new") == 0
    assert world.sessions.held(OWNER, "old") is not None


def test_an_error_in_the_callers_transaction_undoes_the_recast(world):
    tell(world, "a-1")
    with pytest.raises(ValueError, match="boom"), world.ledger.lock, world.ledger.transaction():
        assert world.sessions.recast("old", "new") == 1
        raise ValueError("boom")
    assert world.sessions.held(OWNER, "old") is not None
    assert world.sessions.held(OWNER, "new") is None


def test_recast_outside_a_transaction_refuses(world):
    tell(world, "a-1")
    with pytest.raises(RuntimeError, match="transaction"):
        world.sessions.recast("old", "new")
    assert world.sessions.held(OWNER, "old") is not None

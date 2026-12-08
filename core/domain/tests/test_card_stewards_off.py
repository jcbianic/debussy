"""A steward switched off on this machine (card 56, ADR 0040 and 0046, amended): a post (`watch`, `stage:<state>`) can be switched off; the
pass tells it nothing meanwhile, what is due is told once when it is back on, and the board's file is not touched. Through the interface,
on an in-memory ledger and a clock a test sets (`world.at`)."""

from datetime import timedelta

import pytest

from conftest import World
from debussy.board.store import BoardStore
from debussy.card import Change, NewCard
from debussy.kernel.clock import instant, stamp
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import Archive
from debussy.schema import open_ledger

HEAD = """
[board]
name = "Veille"

[[types]]
id = "idea"
handler = "card-handler"

[watch]
steward = "gardien"
stalled = "15m"
pool = 5

[[states]]
id = "build"

[[states]]
id = "landing"
steward = "lander"

[[states]]
id = "done"
end = "success"
"""
T0 = "2026-11-19T10:00:00Z"


@pytest.fixture
def world(tmp_path):
    w = World(cap=40, folder=tmp_path / "boards")
    w.at = T0
    w.define("veille", HEAD)
    return w


def moved(at, seconds):
    return stamp(instant(at) + timedelta(seconds=seconds))


def stop(w):
    """A new card of `veille` whose handler rests now."""
    c = str(w.cards.create(NewCard(title="Une carte", board="veille")).id)
    w.agent.finish(w.sessions.get(w.cards.get(c).handler.name).runs[-1].id)
    w.sessions.sweep()
    return c


def post(w, key):
    return next(m for m in w.cards.stewards("veille").stewards if m.id == key)


def names(w):
    return {a.name for a in w.assignments.list(owner="board:veille").assignments}


def test_a_watch_switched_off_tells_no_one_and_tells_once_back_on(world):
    c = stop(world)
    out = world.boards.switch_steward("veille", "watch", False)
    assert next(m for m in out.stewards if m.id == "watch").status == "off"
    world.at = moved(T0, 16 * 60)
    world.cards.sweep()
    w = post(world, "watch")
    assert not any(n.startswith("task-") for n in names(world))  # no session was born
    assert (w.status, w.off_since) == ("off", T0) and w.cards[0].card == int(c) and not w.cards[0].told  # still stalled, still due
    world.boards.switch_steward("veille", "watch", True)
    world.cards.sweep()
    assert post(world, "watch").cards[0].told and "task-veille-1" in names(world)
    sessions = world.sessions.list().total
    world.cards.sweep()
    assert world.sessions.list().total == sessions and post(world, "watch").in_charge == 1  # once


def test_a_stage_steward_switched_off_is_told_once_back_on(world):
    c = world.cards.create(NewCard(title="Une", board="veille")).id
    world.boards.switch_steward("veille", "stage:landing", False)
    world.cards.set(str(c), Change.to_state("landing"))
    world.cards.sweep()
    assert "stage-veille-landing" not in names(world) and post(world, "stage:landing").status == "off"
    assert post(world, "watch").status == "unborn"  # the other posts are not concerned
    world.boards.switch_steward("veille", "stage:landing", True)
    world.cards.sweep()
    assert "stage-veille-landing" in names(world) and post(world, "stage:landing").cards[0].told
    world.cards.sweep()
    assert post(world, "stage:landing").in_charge == 1


def test_the_archivist_of_a_final_state_switched_off_waits(world):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "nadia.toml").write_text('instructions = "Tu archives."\n')
    world.archive = Archive(agent="nadia", after=0)
    c = world.cards.create(NewCard(title="Une", board="veille")).id
    world.boards.switch_steward("veille", "stage:done", False)
    world.cards.set(str(c), Change.to_state("done"))
    world.cards.sweep()
    assert "stage-veille-done" not in names(world) and not post(world, "stage:done").cards[0].told
    world.boards.switch_steward("veille", "stage:done", True)
    world.cards.sweep()
    assert "stage-veille-done" in names(world) and post(world, "stage:done").cards[0].told


def test_a_kept_card_that_ends_while_off_frees_its_place(world):
    c = stop(world)
    world.at = moved(T0, 16 * 60)
    world.cards.sweep()
    assert post(world, "watch").cards[0].kept_by == "task-veille-1"
    world.boards.switch_steward("veille", "watch", False)
    world.cards.set(c, Change.to_state("done"))
    world.cards.sweep()
    assert world.cards.get(c).activity.kept_by == ""


def test_the_switch_survives_a_reopened_ledger(tmp_path):
    path = tmp_path / "ledger.sqlite"
    first = open_ledger(path, migrate=True)
    with first.lock, first.transaction():
        BoardStore(first).set_post_off("veille", "watch", T0)
    first.db.close()
    again = BoardStore(open_ledger(path, migrate=True))
    assert again.posts_off("veille") == {"watch": T0} and again.posts_off("autre") == {}


def test_an_undeclared_post_is_not_found(world):
    for post_ in ("nowhere", "stage:nope", "stage:", "routine:x"):
        with pytest.raises(DomainError) as e:
            world.boards.switch_steward("veille", post_, False)
        assert e.value.kind == Kind.NOT_FOUND
    with pytest.raises(DomainError):
        world.boards.switch_steward("nowhere", "watch", False)


def test_switching_off_twice_keeps_the_first_time(world):
    world.boards.switch_steward("veille", "watch", False)
    world.at = moved(T0, 3600)
    out = world.boards.switch_steward("veille", "watch", False)
    assert next(m for m in out.stewards if m.id == "watch").off_since == T0
    out = world.boards.switch_steward("veille", "watch", True)
    assert next(m for m in out.stewards if m.id == "watch").status == "unborn"
    assert next(m for m in out.stewards if m.id == "watch").off_since == ""

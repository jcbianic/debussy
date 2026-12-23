"""Nobody takes the requests when the `debussy start` that launched the gateway is dead (card 567, T2): an update, a restart and a
publication are refused `NO_TAKER` before anything is written. A live `start`, or none named, changes nothing."""

import dataclasses

import pytest

from conftest import BOARD
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError
from debussy.runtime import Cycle


def lock(folder):
    (folder / "uv.lock").write_text("locked")


def named(r, pid="4242"):
    """The instance's settings for a gateway launched by the `start` of `pid`."""
    return dataclasses.replace(r.settings, env={**r.settings.env, "DEBUSSY_START_PID": pid})


def refused_as_no_taker(call):
    with pytest.raises(DomainError) as e:
        call()
    assert e.value.code == "NO_TAKER"


@pytest.mark.proves("567:C1")
def test_an_update_is_refused_when_start_is_dead_and_nothing_is_written(drafted_repo):
    r = drafted_repo
    r.world.published, r.world.start_alive = ["0.0.2"], False
    keeper, locked = r.world.keeper(named(r)), list[object]()
    refused_as_no_taker(lambda: keeper.update(DIRECTOR, "0.0.2", lock=locked.append))
    assert keeper.draft().subjects == [] and not keeper.draft().asked and locked == []


@pytest.mark.proves("567:C1")
def test_a_publication_is_refused_when_start_is_dead(drafted_repo):
    r = drafted_repo
    # a session's edit asks nothing: only `ask_publication` could
    r.world.boards.edit("x", BOARD.format(name="Deux"), Caller(kind="session", ref="s"))
    r.world.start_alive = False
    keeper = r.world.keeper(named(r))
    refused_as_no_taker(lambda: keeper.ask_publication(DIRECTOR))
    assert not keeper.draft().asked


@pytest.mark.proves("567:C1")
def test_a_restart_is_refused_when_start_is_dead(drafted_repo):
    r = drafted_repo
    r.world.start_alive = False
    refused_as_no_taker(lambda: r.world.keeper(named(r)).restart(DIRECTOR))
    assert Cycle(r.state).phase().state == "nothing"


@pytest.mark.parametrize("pid", ["4242", ""], ids=["alive", "unnamed"])
def test_with_a_live_start_or_none_named_the_three_pass(drafted_repo, pid):
    r = drafted_repo
    r.world.published, r.world.start_alive = ["0.0.2"], bool(pid)  # unnamed: dead or alive means nothing
    keeper = r.world.keeper(named(r, pid) if pid else r.settings)
    keeper.update(DIRECTOR, "0.0.2", lock=lock)
    assert keeper.ask_publication(DIRECTOR).asked
    assert keeper.restart(DIRECTOR).asked_at
    assert Cycle(r.state).phase().state == "asked"


@pytest.mark.proves("652:C6")
def test_an_alignment_that_asks_is_refused_when_start_is_dead_before_the_root_moves(instance_repo):
    r = instance_repo
    r.land({"uv.lock": "version = 1\n"}, "lock")
    r.world.start_alive = False
    head, keeper = r.head(), r.world.keeper(named(r))
    refused_as_no_taker(lambda: keeper.align(DIRECTOR))
    assert r.head() == head
    assert keeper.align(DIRECTOR, lambda version: "moved").following == "moved"  # the CLI's own follow needs no `start`


def kinds(keeper):
    return [a.kind for a in keeper.state().attention]


@pytest.mark.proves("567:C1")
def test_a_dead_start_is_the_first_attention_with_the_gestures_asked(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), Caller(kind="session", ref="s"))
    r.world.start_alive = True
    keeper = r.world.keeper(named(r))
    keeper.ask_publication(DIRECTOR)
    r.world.start_alive = False
    first = keeper.state().attention[0]
    assert (first.kind, first.tone, first.command, first.count) == ("no_taker", "bad", "debussy start", len(keeper.draft().subjects))
    assert first.count > 0


@pytest.mark.proves("567:C2")
def test_the_alert_goes_when_start_is_relaunched(drafted_repo):
    r = drafted_repo
    r.world.start_alive = False
    keeper = r.world.keeper(named(r))
    assert "no_taker" in kinds(keeper)
    r.world.start_alive = True
    assert "no_taker" not in kinds(keeper)

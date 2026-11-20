"""The jobs of the queue as a card's waits (card 50): a live job a card's session asked for is the card's wait, `job`, running when it
goes and queued when it waits its place, whatever its orchestrator did. Card reads the queue through a seam `build.py` hands it, with
the ledger's lock released. On the World, with a fake executor and a cap of one."""

import pytest

from conftest import FAULTS
from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.queue import SetQueueCeilings

BOARD = """
[board]
name = "Jobs"

[[types]]
id = "idea"
orchestrator = "card-orchestrator"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""


@pytest.fixture
def jobs(world):
    world.define("jobs", BOARD)
    world.executor.stay = True  # a job runs until a test finishes it
    world.queue.set_ceilings(SetQueueCeilings(cap=1))
    return world


def card(w):
    c = w.cards.create(NewCard(title="Un tableau", board="jobs"))
    w.agent.finish(w.sessions.get("card-1").runs[-1].id, cost=0.1)  # its orchestrator is done
    w.sessions.sweep()
    return str(c.id)


def seen(w, c):
    """What the card and its board say of it, which are the same."""
    on = w.cards.on_board("jobs")
    board = next(p for col in on.columns for s in col.states for p in s.cards if str(p.card.id) == c).activity
    a = w.cards.get(c).activity
    assert (board.word, board.waits_for, board.waits_on, board.since) == (a.word, a.waits_for, a.waits_on, a.since)
    return a


def test_a_job_of_the_card_waits_in_line_then_runs_then_ends_and_the_card_follows_it(jobs):
    c = card(jobs)
    mine = Caller("session", jobs.sessions.get("card-1").session.id)
    ahead = jobs.queue.submit(["sleep"], "/w", DIRECTOR)  # another party's job takes the one place
    asked = jobs.queue.submit(["debussy", "test"], "/w", mine)
    a = seen(jobs, c)
    assert (a.word, a.waits_for, a.waits_on, a.since) == ("queued", "job", f"{asked.id} « debussy test », en file n° 1", asked.requested_at)
    assert not a.stalled
    jobs.executor.finish(ahead.id, 0)
    jobs.queue.sweep()  # a place frees up: the card's job goes
    started = jobs.queue.get(asked.id)
    a = seen(jobs, c)
    assert (a.word, a.waits_for, a.waits_on, a.since) == ("running", "job", f"{asked.id} « debussy test », en cours", started.started_at)
    jobs.executor.finish(asked.id, 0)
    jobs.queue.sweep()
    assert seen(jobs, c).word == "idle"
    assert FAULTS == []  # the queue was never read with the ledger's lock held


def test_the_job_of_a_delegation_is_its_card_s_wait(jobs):
    c = card(jobs)
    key = jobs.assignments.owned(f"card:{c}").assignments[0].key
    jobs.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    jobs.agent.finish(jobs.sessions.get("relecture").runs[-1].id)
    jobs.sessions.sweep()
    asked = jobs.queue.submit(["debussy", "test"], "/w", Caller("session", jobs.sessions.get("relecture").session.id))
    a = seen(jobs, c)
    assert (a.word, a.waits_for, a.waits_on) == ("running", "job", f"{asked.id} « debussy test », en cours")


def test_a_long_command_is_cut_and_a_job_of_no_card_is_no_card_s_wait(jobs):
    c = card(jobs)
    long = jobs.queue.submit(["x" * 80], "/w", Caller("session", jobs.sessions.get("card-1").session.id))
    command = f"{'x' * 59}…"  # cut at 60 characters
    assert seen(jobs, c).waits_on == f"{long.id} « {command} », en cours"
    jobs.executor.finish(long.id, 0)
    jobs.queue.sweep()
    jobs.queue.submit(["sleep"], "/w", DIRECTOR)
    jobs.queue.submit(["sleep"], "/w", Caller("session", "id-0099"))  # a session the ledger does not know
    assert seen(jobs, c).word == "idle"

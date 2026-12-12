"""The jobs of the queue as a card's waits (card 50): a live job a card's session asked for is the card's wait, `job`, running when it
goes and queued when it waits its place, whatever its handler did. Card reads the queue through a seam `build.py` hands it, with
the ledger's lock released. On the World, with a fake executor and a cap of one."""

import pytest

from conftest import FAULTS
from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import shifted
from debussy.queue import SetQueueCeilings
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Jobs"

[[types]]
id = "idea"
handler = "card-handler"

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


def card(w, handled=False):
    c = w.cards.create(NewCard(title="Un tableau", board="jobs"))
    if not handled:
        w.agent.finish(w.sessions.get("card-1").runs[-1].id, cost=0.1)  # its handler is done
        w.sessions.sweep()
    return str(c.id)


def seen(w, c):
    """What the card and its board say of it, which are the same."""
    on = w.cards.reads.on_board("jobs")
    board = next(p for col in on.columns for s in col.states for p in s.cards if str(p.card.id) == c).activity
    a = w.cards.get(c).activity
    assert (board.word, board.waits_for, board.waits_on, board.since) == (a.word, a.waits_for, a.waits_on, a.since)
    assert board.jobs == a.jobs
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
    key = jobs.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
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


def mine_of(w, name="card-1"):
    return Caller("session", w.sessions.get(name).session.id)


def test_a_live_job_is_on_the_card_s_activity_even_while_its_handler_runs(jobs):
    c = card(jobs, handled=True)  # the handler's run goes on
    ahead = jobs.queue.submit(["sleep"], "/w", DIRECTOR)
    asked = jobs.queue.submit(["debussy", "test"], "/w", mine_of(jobs))
    a = seen(jobs, c)
    assert a.word == "running"
    assert [j.model_dump() for j in a.jobs] == [
        {
            "id": asked.id,
            "command": "debussy test",
            "running": False,
            "place": 1,
            "requested_at": asked.requested_at,
            "started_at": "",
            "long_at": shifted(asked.requested_at, 20 * 60),
        }
    ]
    assert ahead.id != asked.id


def test_a_job_gives_its_two_stamps_never_a_sum(jobs):
    c = card(jobs)
    ahead = jobs.queue.submit(["sleep"], "/w", DIRECTOR)
    asked = jobs.queue.submit(["debussy", "test"], "/w", mine_of(jobs))
    queued = seen(jobs, c).jobs[0]
    assert (queued.requested_at, queued.started_at) == (asked.requested_at, "")
    jobs.executor.finish(ahead.id, 0)
    jobs.queue.sweep()
    started = jobs.queue.get(asked.id)
    went = seen(jobs, c).jobs[0]
    assert (went.running, went.place, went.requested_at, went.started_at) == (True, 0, asked.requested_at, started.started_at)
    assert went.started_at


def test_the_live_jobs_are_ordered_running_first_then_by_place(jobs):
    jobs.queue.set_ceilings(SetQueueCeilings(cap=2))
    c = card(jobs)
    me = mine_of(jobs)
    first = jobs.queue.submit(["a"], "/w", me)
    second = jobs.queue.submit(["b"], "/w", me)
    third = jobs.queue.submit(["c"], "/w", me)
    fourth = jobs.queue.submit(["d"], "/w", me)
    assert [(j.id, j.running, j.place) for j in seen(jobs, c).jobs] == [
        (first.id, True, 0),
        (second.id, True, 0),
        (third.id, False, 1),
        (fourth.id, False, 2),
    ]
    jobs.executor.finish(first.id, 0)
    jobs.queue.sweep()  # the third goes: running first, the oldest asked first
    assert [(j.id, j.running, j.place) for j in seen(jobs, c).jobs] == [(second.id, True, 0), (third.id, True, 0), (fourth.id, False, 1)]


def test_the_job_leaves_the_activity_when_it_ends(jobs):
    c = card(jobs)
    asked = jobs.queue.submit(["debussy", "test"], "/w", mine_of(jobs))
    assert [j.id for j in seen(jobs, c).jobs] == [asked.id]
    jobs.executor.finish(asked.id, 0)
    jobs.queue.sweep()
    assert seen(jobs, c).jobs == []


def test_a_delegation_s_job_is_on_its_card_and_another_card_s_is_not(jobs):
    c = card(jobs)
    key = jobs.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    jobs.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    jobs.agent.finish(jobs.sessions.get("relecture").runs[-1].id)
    jobs.sessions.sweep()
    other = jobs.cards.create(NewCard(title="Un autre", board="jobs"))
    jobs.agent.finish(jobs.sessions.get(f"card-{other.id}").runs[-1].id, cost=0.1)
    jobs.sessions.sweep()
    mine = jobs.queue.submit(["debussy", "test"], "/w", mine_of(jobs, "relecture"))
    theirs = jobs.queue.submit(["sleep"], "/w", mine_of(jobs, f"card-{other.id}"))
    assert [j.id for j in seen(jobs, c).jobs] == [mine.id]
    assert [j.id for j in jobs.cards.get(str(other.id)).activity.jobs] == [theirs.id]


def job_rows(w, c):
    return [r for p in w.cards.timeline(c).phases for r in p.rows if r.kind == "job"]


def test_the_timeline_keeps_a_job_that_ended(jobs):
    c = card(jobs)
    asked = jobs.queue.submit(["debussy", "test"], "/w", mine_of(jobs))
    (row,) = job_rows(jobs, c)
    assert (row.job, row.text, row.status, row.code, row.open, row.friction) == (asked.id, "debussy test", "running", None, True, False)
    jobs.executor.finish(asked.id, 1)
    jobs.queue.sweep()
    assert seen(jobs, c).jobs == []  # gone from the activity
    (row,) = job_rows(jobs, c)  # and still on the timeline
    assert (row.job, row.status, row.code, row.open, row.friction, row.long_queue) == (asked.id, "failed", 1, False, True, False)
    assert row.at == asked.requested_at
    assert jobs.cards.timeline(c).friction[0].kind == "job_failed"
    assert FAULTS == []  # the history was read with the ledger's lock released


def test_a_job_row_says_whether_it_was_asked_detached(jobs):
    c = card(jobs)
    jobs.queue.submit(["debussy", "test"], "/w", mine_of(jobs))
    jobs.queue.submit(["debussy", "run", "slow"], "/w", mine_of(jobs), detached=True)
    assert [r.detached for r in job_rows(jobs, c)] == [False, True]


def test_a_delegation_s_jobs_are_on_its_card_s_timeline_and_another_card_s_are_not(jobs):
    c = card(jobs)
    key = jobs.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    jobs.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    jobs.agent.finish(jobs.sessions.get("relecture").runs[-1].id)
    jobs.sessions.sweep()
    other = jobs.cards.create(NewCard(title="Un autre", board="jobs"))
    jobs.agent.finish(jobs.sessions.get(f"card-{other.id}").runs[-1].id, cost=0.1)
    jobs.sessions.sweep()
    mine = jobs.queue.submit(["debussy", "test"], "/w", mine_of(jobs, "relecture"))
    theirs = jobs.queue.submit(["sleep"], "/w", mine_of(jobs, f"card-{other.id}"))
    jobs.executor.finish(mine.id, 0)
    jobs.queue.sweep()  # the other card's job goes, in its turn
    jobs.executor.finish(theirs.id, 0)
    jobs.queue.sweep()
    assert [r.job for r in job_rows(jobs, c)] == [mine.id]
    assert [r.job for r in job_rows(jobs, str(other.id))] == [theirs.id]


def test_placing_ten_jobs_of_sub_sessions_reads_the_ledger_no_more_than_placing_one(jobs):
    c = card(jobs)
    owners = []
    for n in range(10):  # sub-sessions of the handler: none is a session the card's reach knows
        jobs.sessions.tell(Tell(name=f"aide-{n}", text="x", start=Start(owner="session:card-1", cwd="/w")), DIRECTOR)
        owners.append(mine_of(jobs, f"aide-{n}"))
    first = jobs.queue.submit(["debussy", "test"], "/w", owners[0])
    with jobs.ledger.metered() as one:
        assert [j.id for j in jobs.cards.get(c).activity.jobs] == [first.id]
    rest = [jobs.queue.submit(["debussy", "test"], "/w", o).id for o in owners[1:]]
    with jobs.ledger.metered() as ten:
        assert [j.id for j in jobs.cards.get(c).activity.jobs] == [first.id, *rest]
    assert ten.statements == one.statements

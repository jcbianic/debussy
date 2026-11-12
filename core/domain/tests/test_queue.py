"""The Queue brick through its interface, on a fake executor: a job is queued, started when a place is free, ends with its return code,
and is lost when its process vanishes. The real executor is in test_queue_runner.py."""

import sqlite3

import pytest

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.queue import FakeExecutor, Queue
from debussy.queue.model import STATES
from debussy.schema import open_ledger


def ids(jobs):
    return [j.id for j in jobs]


def test_a_new_ledger_has_no_job(world):
    assert world.queue.list() == []


def test_a_job_that_finds_a_place_runs_at_once_and_ends_with_the_return_code_it_wrote(world):
    world.executor.answers["make"] = ("built\n", 2)
    job = world.queue.submit(["make"], "/work", DIRECTOR)
    assert (job.id, job.state, job.owner, job.owner_name, job.command, job.cwd) == (1, "running", "director", "director", "make", "/work")
    swept = world.queue.sweep()
    assert (swept.ended, swept.lost) == (1, 0)
    done = world.queue.get(job.id)
    assert (done.state, done.returncode, done.lost, done.place, done.held_by) == ("done", 2, False, None, "")
    assert done.started_at and done.ended_at and done.timeout_s == 1800
    assert world.queue.output(job.id).text == "built\n"


def test_the_command_is_kept_as_it_was_given_and_the_owner_is_the_caller(world):
    world.executor.stay = True
    job = world.queue.submit(["sh", "-c", "echo 'a b'"], "/w", Caller("session", "ab12"))
    assert (job.command, job.owner) == ("sh -c 'echo '\"'\"'a b'\"'\"''", "ab12")
    assert world.queue.submit(["x"], "/w", DIRECTOR, timeout_s=60).timeout_s == 60


def test_with_a_cap_of_one_the_second_job_waits_its_turn_and_starts_when_the_first_ends(world):
    world.executor.stay = True
    first = world.queue.submit(["sleep", "5"], "/w", DIRECTOR)
    second = world.queue.submit(["sleep", "5"], "/w", DIRECTOR)
    third = world.queue.submit(["sleep", "5"], "/w", DIRECTOR)
    assert (first.state, second.state, third.state) == ("running", "queued", "queued")
    assert (second.place, third.place) == (1, 2)
    assert second.held_by == "1 job en cours sur 1 : en attente d'une place"
    assert world.executor.started == [1]
    world.executor.finish(1, 0)
    swept = world.queue.sweep()
    assert (swept.ended, swept.started) == (1, 1)
    assert [world.queue.get(i).state for i in (1, 2, 3)] == ["done", "running", "queued"]
    assert world.queue.get(3).place == 1
    assert world.executor.started == [1, 2]  # in the order they were asked


def test_with_a_cap_of_two_two_run_and_the_third_waits(world):
    queue = Queue(world.ledger, world.executor, cap=2)
    world.executor.stay = True
    states = [queue.submit(["x"], "/w", DIRECTOR).state for _ in range(3)]
    assert states == ["running", "running", "queued"]
    assert queue.get(3).held_by == "2 jobs en cours sur 2 : en attente d'une place"


def test_a_job_whose_process_vanishes_with_no_return_code_is_lost(world):
    world.executor.stay = True
    job = world.queue.submit(["x"], "/w", DIRECTOR)
    world.executor.vanish(job.id)
    assert world.queue.sweep().lost == 1
    lost = world.queue.get(job.id)
    assert (lost.state, lost.returncode, lost.lost) == ("done", None, True)


def test_a_command_that_cannot_be_started_ends_with_127_and_does_not_hold_the_line(world):
    world.executor.refuse = "no such file"
    first = world.queue.submit(["nope"], "/w", DIRECTOR)
    assert (first.state, first.returncode) == ("done", 127)
    world.executor.refuse = ""
    ok = world.queue.submit(["ok"], "/w", DIRECTOR)  # the line is free: it starts
    assert ok.state == "running"


def test_the_pause_refuses_a_new_job_and_holds_the_queued_ones(world):
    world.executor.stay = True
    world.queue.submit(["a"], "/w", DIRECTOR)
    waiting = world.queue.submit(["b"], "/w", DIRECTOR)
    world.paused = True
    with pytest.raises(DomainError) as e:
        world.queue.submit(["c"], "/w", DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "PAUSE")
    world.executor.finish(1, 0)
    assert world.queue.sweep().started == 0  # a place is free, but the pause holds what waits
    assert world.queue.get(waiting.id).state == "queued"
    world.paused = False
    assert world.queue.sweep().started == 1


def test_wait_runs_the_pass_until_the_job_ends_or_the_time_is_up(world):
    world.executor.stay = True
    first = world.queue.submit(["a"], "/w", DIRECTOR)
    second = world.queue.submit(["b"], "/w", DIRECTOR)
    assert world.queue.wait(second.id, timeout=0).state == "queued"  # time is up at once
    queue = Queue(world.ledger, world.executor, sleep=lambda s: world.executor.finish(world.queue.get(1).id, 0))
    queue.wait(first.id)
    assert world.queue.get(first.id).state == "done"
    queue = Queue(world.ledger, world.executor, sleep=lambda s: world.executor.finish(2, 7))
    assert queue.wait(second.id).returncode == 7  # the first's end let the second start, which the sleep then ended


def test_output_is_read_from_an_offset_while_the_job_runs(world):
    world.executor.stay = True
    job = world.queue.submit(["x"], "/w", DIRECTOR)
    assert world.queue.output(job.id).offset == 0
    world.executor.say(job.id, "one\n")
    first = world.queue.output(job.id)
    world.executor.say(job.id, "two\n")
    rest = world.queue.output(job.id, first.offset)
    assert (first.text, rest.text) == ("one\n", "two\n")
    assert world.queue.output(job.id, rest.offset).text == ""


def test_what_is_asked_badly_or_of_a_job_that_does_not_exist_is_refused_in_words(world):
    for call, kind in (
        (lambda: world.queue.submit([], "/w", DIRECTOR), Kind.INVALID),
        (lambda: world.queue.submit([""], "/w", DIRECTOR), Kind.INVALID),
        (lambda: world.queue.submit(["x"], "/w", DIRECTOR, timeout_s=0), Kind.INVALID),
        (lambda: world.queue.get(99), Kind.NOT_FOUND),
        (lambda: world.queue.output(99), Kind.NOT_FOUND),
    ):
        with pytest.raises(DomainError) as e:
            call()
        assert e.value.kind == kind


def test_two_passes_never_start_the_same_job(world):
    world.executor.stay = True
    first = world.queue.submit(["x"], "/w", DIRECTOR)
    assert world.queue.sweep().started == 0 and world.queue.sweep().started == 0
    assert world.executor.started == [first.id]


@pytest.mark.parametrize("state", STATES)
def test_every_state_the_model_names_is_one_the_table_accepts(state):
    ledger = open_ledger(":memory:")
    ledger.db.execute(
        "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s) VALUES ('director', 'x', '/w', ?, '2026-11-11T10:00:00Z', 1)",
        (state,),
    )
    assert Queue(ledger, FakeExecutor()).list()[0].state == state


def test_a_state_the_model_does_not_name_is_refused_by_the_table():
    ledger = open_ledger(":memory:")
    with pytest.raises(sqlite3.IntegrityError):
        ledger.db.execute(
            "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s) VALUES ('d', 'x', '/w', 'lost', '2026-11-11T10:00:00Z', 1)"
        )

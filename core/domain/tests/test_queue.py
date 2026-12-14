"""The Queue brick through its interface, on a fake executor: a job is queued, started when a place is free, ends with its return code,
and is lost when its process vanishes. The real executor is in test_queue_runner.py."""

import sqlite3

import pytest

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.queue import FakeExecutor, JobView, Queue
from debussy.queue.model import STATES, Pressure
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
    queue = Queue(world.ledger, world.executor, env={"DEBUSSY_QUEUE_CAP": "2"})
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
    queue = Queue(world.ledger, world.executor, clock=world.clock, sleep=lambda s: world.executor.finish(world.queue.get(1).id, 0))
    queue.wait(first.id)
    assert world.queue.get(first.id).state == "done"
    queue = Queue(world.ledger, world.executor, clock=world.clock, sleep=lambda s: world.executor.finish(2, 7))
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


# --- cancelling, the timeout, and a start that never ended (ADR 0052, D6)


def test_a_job_that_waits_and_is_cancelled_never_starts(world):
    world.executor.stay = True
    first = world.queue.submit(["a"], "/w", DIRECTOR)
    waiting = world.queue.submit(["b"], "/w", DIRECTOR)
    cancelled = world.queue.cancel(waiting.id)
    assert (cancelled.state, cancelled.place, cancelled.held_by, cancelled.started_at) == ("cancelled", None, "", None)
    assert cancelled.ended_at
    world.executor.finish(first.id, 0)
    world.queue.sweep()
    assert world.executor.started == [first.id] and world.executor.stopped == []  # no process was ever touched


def test_a_running_job_that_is_cancelled_has_its_process_group_stopped(world):
    world.executor.stay = True
    job = world.queue.submit(["a"], "/w", DIRECTOR)
    pid = job.pid
    cancelled = world.queue.cancel(job.id)
    assert (cancelled.state, cancelled.returncode, cancelled.lost) == ("cancelled", None, False)
    assert world.executor.stopped == [pid]
    assert world.queue.sweep().ended == 0  # a cancelled job is not reaped as a lost one
    assert world.queue.submit(["b"], "/w", DIRECTOR).state == "running"  # its place is free


def test_a_group_that_survives_the_stop_is_said_and_the_job_stays_cancelled(world):
    world.executor.stay = True
    world.executor.stubborn = True
    job = world.queue.submit(["a"], "/w", DIRECTOR)
    with pytest.raises(DomainError, match="n'a pas disparu") as e:
        world.queue.cancel(job.id)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "SURVIVORS")
    assert world.queue.get(job.id).state == "cancelled"


def test_a_job_that_ended_or_does_not_exist_cannot_be_cancelled(world):
    done = world.queue.submit(["a"], "/w", DIRECTOR)
    world.queue.sweep()
    with pytest.raises(DomainError, match="déjà terminé") as e:
        world.queue.cancel(done.id)
    assert e.value.kind == Kind.REFUSED
    with pytest.raises(DomainError) as e:
        world.queue.cancel(99)
    assert e.value.kind == Kind.NOT_FOUND


def test_a_job_that_runs_past_its_timeout_expires_and_its_group_is_stopped(world):
    world.executor.stay = True
    world.at = "2026-11-11T10:00:00Z"
    job = world.queue.submit(["a"], "/w", DIRECTOR, timeout_s=60)
    world.at = "2026-11-11T10:00:59Z"
    assert world.queue.sweep().expired == 0 and world.queue.get(job.id).state == "running"
    world.at = "2026-11-11T10:01:00Z"
    assert world.queue.sweep().expired == 1
    expired = world.queue.get(job.id)
    assert (expired.state, expired.returncode, expired.lost, expired.ended_at) == ("expired", None, False, "2026-11-11T10:01:00Z")
    assert world.executor.stopped == [job.pid]


def test_the_timeout_is_the_jobs_own_and_defaults_to_thirty_minutes(world):
    world.executor.stay = True
    world.at = "2026-11-11T10:00:00Z"
    short = world.queue.submit(["a"], "/w", DIRECTOR, timeout_s=10)
    world.at = "2026-11-11T10:29:59Z"
    world.queue.sweep()
    assert world.queue.get(short.id).state == "expired"
    queue = Queue(world.ledger, world.executor, env={"DEBUSSY_QUEUE_CAP": "2"}, clock=lambda: world.at)
    world.at = "2026-11-11T11:00:00Z"
    default = queue.submit(["b"], "/w", DIRECTOR)
    world.at = "2026-11-11T11:29:59Z"
    queue.sweep()
    assert queue.get(default.id).state == "running"
    world.at = "2026-11-11T11:30:00Z"
    queue.sweep()
    assert queue.get(default.id).state == "expired"


def test_an_expired_job_frees_its_place_in_the_same_pass(world):
    world.executor.stay = True
    world.at = "2026-11-11T10:00:00Z"
    world.queue.submit(["a"], "/w", DIRECTOR, timeout_s=5)
    waiting = world.queue.submit(["b"], "/w", DIRECTOR)
    world.at = "2026-11-11T10:00:05Z"
    swept = world.queue.sweep()
    assert (swept.expired, swept.started) == (1, 1)
    assert world.queue.get(waiting.id).state == "running"


def test_a_job_claimed_but_never_started_is_lost_after_a_minute(world):
    world.at = "2026-11-11T10:00:00Z"
    world.ledger.db.execute(
        "INSERT INTO jobs (owner, command, cwd, state, requested_at, started_at, timeout_s)"
        " VALUES ('director', 'x', '/w', 'running', '2026-11-11T10:00:00Z', '2026-11-11T10:00:00Z', 1800)"
    )  # a pass claimed it, then died before the process started: no pid
    world.at = "2026-11-11T10:00:59Z"
    assert world.queue.sweep().lost == 0
    world.at = "2026-11-11T10:01:00Z"
    assert world.queue.sweep().lost == 1
    lost = world.queue.get(1)
    assert (lost.state, lost.lost, lost.ended_at) == ("done", True, "2026-11-11T10:01:00Z")
    assert world.queue.submit(["y"], "/w", DIRECTOR).state == "running"


def test_a_job_cancelled_while_it_starts_is_stopped_the_moment_its_process_exists(world):
    class Racing(FakeExecutor):
        def start(self, job, command, cwd, env, mem_mib=0):
            world.queue.cancel(job)  # someone cancels between the claim and the start
            return super().start(job, command, cwd, env, mem_mib)

    racing = Racing()
    racing.stay = True
    queue = Queue(world.ledger, racing)
    job = queue.submit(["a"], "/w", DIRECTOR)
    assert queue.get(job.id).state == "cancelled" and racing.stopped == [5001]


# --- the environment a job runs in is its caller's, not the process that sweeps (ADR 0052)


def test_a_job_started_by_the_pass_of_another_process_runs_in_the_environment_of_its_caller(world):
    world.executor.stay = True
    world.queue.submit(["first"], "/w", DIRECTOR)
    waiting = world.queue.submit(["second"], "/w", DIRECTOR, env={"PATH": "/session/bin", "FOO": "1"})
    assert world.executor.envs == {1: None}  # the first came with no environment: the executor's own
    world.executor.finish(1, 0)
    other = Queue(world.ledger, world.executor, clock=world.clock)  # the gateway's pass, a process that never saw the caller's environment
    assert other.sweep().started == 1
    assert world.executor.envs[waiting.id] == {"PATH": "/session/bin", "FOO": "1"}


def test_the_environment_of_a_job_is_kept_by_the_ledger_and_never_shown(world):
    world.executor.stay = True
    job = world.queue.submit(["x"], "/w", DIRECTOR, env={"TOKEN": "secret"})
    assert "env" not in type(job).model_fields
    assert "secret" not in job.model_dump_json() and "secret" not in world.queue.list()[0].model_dump_json()


def test_a_job_asked_with_an_empty_environment_runs_in_the_executors(world):
    world.executor.stay = True
    job = world.queue.submit(["x"], "/w", DIRECTOR, env={})
    assert world.executor.envs[job.id] is None


# --- who may cancel a job: its owner, or the Director (declared, never proven: ADR 0018)


def test_a_job_is_cancelled_by_its_owner_or_the_director_and_by_no_other_session(world):
    world.executor.stay = True
    mine = Caller("session", "ab12")
    job = world.queue.submit(["a"], "/w", mine)
    with pytest.raises(DomainError) as e:
        world.queue.cancel(job.id, Caller("session", "other"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NOT_YOURS")
    assert world.queue.get(job.id).state == "running"  # nothing was stopped
    assert world.queue.cancel(job.id, mine).state == "cancelled"
    second = world.queue.submit(["b"], "/w", mine)
    assert world.queue.cancel(second.id, DIRECTOR).state == "cancelled"  # the Director's, whoever owns it
    third = world.queue.submit(["c"], "/w", DIRECTOR)
    assert world.queue.cancel(third.id, Caller("engine", "sweep")).state == "cancelled"  # the engine is no session


def test_the_list_keeps_the_jobs_that_wait_or_run_and_the_last_few_that_ended(world):
    for _ in range(4):
        world.queue.submit(["x"], "/w", DIRECTOR)  # each ends at once: four done
        world.queue.sweep()
    world.executor.stay = True
    running = world.queue.submit(["r"], "/w", DIRECTOR)
    waiting = world.queue.submit(["w"], "/w", DIRECTOR)
    assert [j.id for j in world.queue.list(history=2)] == [3, 4, running.id, waiting.id]
    assert [j.id for j in world.queue.list(history=0)] == [running.id, waiting.id]
    assert len(world.queue.list()) == 6 and len(world.queue.list(history=99)) == 6


def _reported(world):
    """Run the owner's telling of the pass: the jobs said, each a `JobView`."""
    said: list[JobView] = []

    def tell(job):
        said.append(job)
        return True

    return world.queue.report(tell), said


def test_a_detached_job_that_ended_is_told_once(world):
    world.executor.answers["make"] = ("", 3)
    job = world.queue.submit(["make"], "/w", DIRECTOR, detached=True)
    world.queue.sweep()
    count, said = _reported(world)
    assert (count, ids(said), said[0].returncode) == (1, [job.id], 3)
    assert _reported(world) == (0, [])  # idempotent: a second pass says nothing


def test_a_job_that_runs_in_line_is_never_told(world):
    world.queue.submit(["make"], "/w", DIRECTOR)
    world.queue.sweep()
    assert _reported(world) == (0, [])


def test_a_detached_job_that_still_runs_is_not_told_yet(world):
    world.executor.stay = True
    job = world.queue.submit(["make"], "/w", DIRECTOR, detached=True)
    assert _reported(world) == (0, [])
    world.executor.finish(job.id, 0)
    world.queue.sweep()
    assert _reported(world)[0] == 1


def test_a_refused_telling_is_made_again_by_the_next_pass(world):
    world.queue.submit(["make"], "/w", DIRECTOR, detached=True)
    world.queue.sweep()
    assert world.queue.report(lambda job: False) == 0
    assert _reported(world)[0] == 1
    assert _reported(world)[0] == 0


@pytest.mark.parametrize("n", [1, 10])
def test_at_rest_the_owners_telling_reads_the_ledger_s_mark_alone(world, n):
    for _ in range(n):
        world.queue.submit(["make"], "/w", DIRECTOR, detached=True)
    world.queue.sweep()
    assert _reported(world)[0] == n
    _reported(world)  # the tellings above wrote: read once more, nothing found, settled
    with world.ledger.metered() as took:
        assert _reported(world) == (0, [])
    assert took.statements <= 1  # the mark: a job's end is written by `sweep` (ADR 0087, D7); before, the untold jobs were read again


def test_an_expired_and_a_lost_detached_job_are_told_and_a_cancelled_one_is_not(world):
    world.executor.stay = True
    at = ["2026-01-01T00:00:00Z"]
    queue = Queue(world.ledger, world.executor, env={"DEBUSSY_QUEUE_CAP": "3"}, clock=lambda: at[0])
    lost = queue.submit(["a"], "/w", DIRECTOR, detached=True)
    expired = queue.submit(["b"], "/w", DIRECTOR, timeout_s=60, detached=True)
    cancelled = queue.submit(["c"], "/w", DIRECTOR, detached=True)
    world.executor.vanish(lost.id)
    queue.cancel(cancelled.id)
    at[0] = "2026-01-01T00:05:00Z"
    queue.sweep()
    said = []

    def tell(job):
        said.append((job.id, job.state, job.lost))
        return True

    queue.report(tell)
    assert sorted(said) == [(lost.id, "done", True), (expired.id, "expired", False)]


# --- the memory limit, the peak and the cause (ADR 0052, D9)


def test_a_job_is_born_with_the_memory_limit_of_its_submit(world):
    world.executor.stay = True
    ram = 16 << 30
    first = Queue(world.ledger, world.executor, ram=ram).submit(["a"], "/w", DIRECTOR)
    assert (first.mem_limit_mib, world.executor.limits[first.id]) == (4096, 4096)  # a quarter of the RAM
    queue = Queue(world.ledger, world.executor, env={"DEBUSSY_QUEUE_MEM": "8G", "DEBUSSY_QUEUE_CAP": "2"}, ram=ram)
    second = queue.submit(["b"], "/w", DIRECTOR)
    assert (second.mem_limit_mib, world.executor.limits[second.id]) == (8192, 8192)
    assert queue.get(first.id).mem_limit_mib == 4096  # a job keeps the limit it was born with


def test_a_job_killed_for_memory_is_done_with_its_peak_and_its_cause(world):
    world.executor.stay = True
    job = world.queue.submit(["a"], "/w", DIRECTOR)
    world.executor.finish(job.id, 137, peak_mib=300, stopped_by="memory")
    assert world.queue.sweep().ended == 1
    killed = world.queue.get(job.id)
    assert (killed.state, killed.returncode, killed.lost, killed.peak_mib, killed.stopped_by) == ("done", 137, False, 300, "memory")


def test_a_job_that_ends_on_its_own_has_its_peak_and_no_cause(world):
    world.executor.stay = True
    job = world.queue.submit(["a"], "/w", DIRECTOR)
    world.executor.finish(job.id, 0, peak_mib=42)
    world.queue.sweep()
    assert (world.queue.get(job.id).peak_mib, world.queue.get(job.id).stopped_by) == (42, "")


def test_a_cancelled_or_expired_job_keeps_the_peak_it_had(world):
    world.executor.stay = True
    world.at = "2026-11-11T10:00:00Z"
    queue = Queue(world.ledger, world.executor, env={"DEBUSSY_QUEUE_CAP": "2"}, clock=lambda: world.at)
    cancelled, expired = queue.submit(["a"], "/w", DIRECTOR), queue.submit(["b"], "/w", DIRECTOR, timeout_s=60)
    world.executor.weigh(cancelled.id, 111)
    world.executor.weigh(expired.id, 222)
    assert queue.cancel(cancelled.id).peak_mib == 111
    world.at = "2026-11-11T10:01:00Z"
    queue.sweep()
    assert (queue.get(expired.id).state, queue.get(expired.id).peak_mib, queue.get(expired.id).stopped_by) == ("expired", 222, "")


def test_a_job_from_before_the_peak_has_none(world):
    world.ledger.db.execute(
        "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s) VALUES ('director', 'x', '/w', 'done', '2026-11-11T10:00:00Z', 1)"
    )
    old = world.queue.list()[0]
    assert (old.mem_limit_mib, old.peak_mib, old.stopped_by) == (0, None, "")


def test_reading_the_end_of_an_output_says_where_it_starts_and_how_big_the_file_is(world):
    world.executor.stay = True
    job = world.queue.submit(["x"], "/w", DIRECTOR)
    world.executor.say(job.id, "0123456789")
    end = world.queue.output(job.id, None, 4)
    assert (end.text, end.start, end.offset, end.size) == ("6789", 6, 10, 10)
    whole = world.queue.output(job.id)
    assert (whole.text, whole.start, whole.offset, whole.size) == ("0123456789", 0, 10, 10)  # no limit: all of it, as before
    assert world.queue.output(job.id, None).text == "0123456789"


def test_the_end_of_an_accented_output_is_cut_on_a_character_and_the_next_read_goes_on_from_there(world):
    world.executor.stay = True
    job = world.queue.submit(["x"], "/w", DIRECTOR)
    world.executor.say(job.id, "été à Paris €")  # 'é' and '€' are several bytes
    text = world.executor.output(job.id, 0, None)[0].decode()
    for limit in range(1, 17):
        end = world.queue.output(job.id, None, limit)
        assert "\ufffd" not in end.text
        assert text.endswith(end.text) and end.offset == end.start + len(end.text.encode())
    first = world.queue.output(job.id, 0, 1)  # the window ends inside the 2 bytes of 'é': nothing broken, the offset on its start
    assert (first.text, first.offset) == ("", 0)
    first = world.queue.output(job.id, 0, 4)  # 'é' (2 bytes), 't', then the first byte of the next 'é'
    assert (first.text, first.offset) == ("ét", 3)
    assert world.queue.output(job.id, first.offset).text == text[2:]


def test_the_output_of_a_job_is_read_without_reading_the_machine(world):
    watching: list[bool] = []

    def pressure():
        if watching:
            raise AssertionError("the machine was read to read a file")
        return Pressure()

    world.executor.stay = True
    queue = Queue(world.ledger, world.executor, clock=world.clock, pressure=pressure)
    job = queue.submit(["x"], "/w", DIRECTOR)
    watching.append(True)
    assert queue.output(job.id, None, 10).text == ""
    with pytest.raises(DomainError) as e:
        queue.output(99, None, 10)
    assert e.value.kind == Kind.NOT_FOUND


def test_of_gives_every_job_of_these_owners_live_or_ended_in_the_order_asked(world):
    world.executor.stay = True
    mine, yours, other = Caller("session", "ab12"), Caller("session", "cd34"), Caller("session", "ef56")
    first = world.queue.submit(["a"], "/w", mine)  # runs, then ends
    second = world.queue.submit(["b"], "/w", yours)  # waits
    world.queue.submit(["c"], "/w", other)  # not asked for
    third = world.queue.submit(["d"], "/w", mine)  # waits
    world.executor.finish(first.id, 0)
    world.queue.sweep()
    jobs = world.queue.of(["ab12", "cd34"])
    assert ids(jobs) == [first.id, second.id, third.id]
    assert {j.owner for j in jobs} == {"ab12", "cd34"}
    assert [j.ending for j in jobs] == ["ok", "", ""]
    assert world.queue.of([]) == []


def test_a_job_says_whether_it_was_detached(world):
    world.executor.stay = True
    caller = Caller("session", "ab12")
    held = world.queue.submit(["a"], "/w", caller, detached=True)
    front = world.queue.submit(["b"], "/w", caller)
    assert [(j.id, j.detached) for j in world.queue.of(["ab12"])] == [(held.id, True), (front.id, False)]

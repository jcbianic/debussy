"""The Queue brick's ceilings (ADR 0052): the cap on the jobs running at once, the timeout a job gets when it asks for none, and the level
of the machine that holds the line. The ledger's value, else the environment's, else the code's; the Director sets, anyone reads."""

import sqlite3

import pytest

from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.errors import DomainError, Kind
from debussy.queue import Queue, SetQueueCeilings


def queue(world, **env):
    return Queue(world.ledger, world.executor, clock=world.clock, env=env)


def test_the_ceilings_are_the_codes_until_something_is_set(world):
    c = world.queue.ceilings()
    assert (c.cap, c.cap_source, c.timeout_s, c.timeout_source, c.hold_at, c.hold_at_source) == (
        1,
        "default",
        1800,
        "default",
        "bad",
        "default",
    )
    assert (c.cap_min, c.cap_max, c.timeout_min, c.timeout_max) == (1, 8, 60, 86400)


def test_the_environment_gives_the_starting_values_and_the_ledger_overrides_them(world):
    q = queue(world, DEBUSSY_QUEUE_CAP="2", DEBUSSY_QUEUE_TIMEOUT="10m", DEBUSSY_QUEUE_HOLD_AT="warn")
    c = q.ceilings()
    assert (c.cap, c.cap_source, c.timeout_s, c.timeout_source, c.hold_at, c.hold_at_source) == (2, "env", 600, "env", "warn", "env")
    c = q.set_ceilings(SetQueueCeilings(cap=5, timeout_s=3600, hold_at="bad"), DIRECTOR)
    assert (c.cap, c.cap_source, c.timeout_s, c.timeout_source, c.hold_at, c.hold_at_source) == (
        5,
        "ledger",
        3600,
        "ledger",
        "bad",
        "ledger",
    )
    c = q.set_ceilings(SetQueueCeilings(reset=["cap", "hold_at"]), DIRECTOR)  # handed back: the environment's again, the timeout stays
    assert (c.cap, c.cap_source, c.timeout_s, c.timeout_source, c.hold_at, c.hold_at_source) == (2, "env", 3600, "ledger", "warn", "env")


def test_the_ceilings_set_on_one_queue_are_read_by_another_on_the_same_ledger(world):
    world.queue.set_ceilings(SetQueueCeilings(cap=3), DIRECTOR)
    assert queue(world).ceilings().cap == 3  # the gateway sets, the CLI reads: no restart


def test_the_cap_the_director_sets_is_the_one_the_pass_reads(world):
    world.executor.stay = True
    world.queue.set_ceilings(SetQueueCeilings(cap=2), DIRECTOR)
    states = [world.queue.submit(["x"], "/w", DIRECTOR).state for _ in range(3)]
    assert states == ["running", "running", "queued"]
    assert world.queue.get(3).held_by == "2 jobs en cours sur 2 : en attente d'une place"
    world.queue.set_ceilings(SetQueueCeilings(cap=1), DIRECTOR)  # lowering stops no job: it holds what would start
    assert [j.state for j in world.queue.list()] == ["running", "running", "queued"]
    world.executor.finish(1, 0)
    assert world.queue.sweep().started == 0  # one runs, the cap is one
    world.executor.finish(2, 0)
    assert world.queue.sweep().started == 1
    world.queue.set_ceilings(SetQueueCeilings(cap=3), DIRECTOR)
    world.queue.submit(["y"], "/w", DIRECTOR)
    world.queue.submit(["z"], "/w", DIRECTOR)
    assert [j.state for j in world.queue.list()][2:] == ["running", "running", "running"]


def test_a_job_that_asks_for_no_timeout_gets_the_ceilings_and_keeps_it(world):
    world.executor.stay = True
    world.queue.set_ceilings(SetQueueCeilings(cap=3, timeout_s=600), DIRECTOR)
    first = world.queue.submit(["a"], "/w", DIRECTOR)
    own = world.queue.submit(["b"], "/w", DIRECTOR, timeout_s=90)
    world.queue.set_ceilings(SetQueueCeilings(timeout_s=7200), DIRECTOR)
    assert (first.timeout_s, own.timeout_s) == (600, 90)
    assert world.queue.get(first.id).timeout_s == 600  # the job keeps what it was born with
    assert world.queue.submit(["c"], "/w", DIRECTOR).timeout_s == 7200
    world.queue.set_ceilings(SetQueueCeilings(reset=["timeout"]), DIRECTOR)
    assert world.queue.submit(["d"], "/w", DIRECTOR).timeout_s == 1800


def test_the_level_that_holds_the_line_is_stored_and_read_and_holds_nothing_yet(world):
    world.queue.set_ceilings(SetQueueCeilings(hold_at="warn"), DIRECTOR)
    assert world.queue.ceilings().hold_at == "warn"
    assert world.queue.submit(["x"], "/w", DIRECTOR).state == "running"  # the barrier on the machine's level is the next slice


@pytest.mark.parametrize("caller", [Caller("session", "ab12")])
def test_only_the_director_sets_and_a_refusal_writes_nothing(world, caller):
    with pytest.raises(DomainError) as e:
        world.queue.set_ceilings(SetQueueCeilings(cap=4), caller)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert world.queue.ceilings().cap_source == "default"
    assert world.queue.set_ceilings(SetQueueCeilings(cap=4), engine("sweep")).cap == 4  # the engine is not a session


@pytest.mark.parametrize(
    ("req", "code"),
    [
        (SetQueueCeilings(), "CEILINGS"),  # nothing to set
        (SetQueueCeilings(cap=0), "CAP"),
        (SetQueueCeilings(cap=9), "CAP"),
        (SetQueueCeilings(timeout_s=59), "TIMEOUT"),
        (SetQueueCeilings(timeout_s=86401), "TIMEOUT"),
        (SetQueueCeilings(hold_at="hot"), "HOLD_AT"),
        (SetQueueCeilings(cap=2, reset=["cap"]), "CEILINGS"),  # set and handed back
        (SetQueueCeilings(reset=["speed"]), "CEILINGS"),
    ],
)
def test_what_is_set_badly_is_refused_in_words_and_writes_nothing(world, req, code):
    with pytest.raises(DomainError) as e:
        world.queue.set_ceilings(req, DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, code)
    assert world.queue.ceilings().cap_source == "default"


def test_a_set_that_fails_halfway_writes_nothing(world):
    with pytest.raises(DomainError):
        world.queue.set_ceilings(SetQueueCeilings(cap=3, hold_at="hot"), DIRECTOR)
    assert world.queue.ceilings().cap == 1


def test_the_table_is_the_hard_bound(world):
    for column, bad in (
        ("cap", 9),
        ("cap", 0),
        ("timeout_s", 59),
        ("timeout_s", 86401),
        ("hold_at", "'hot'"),
        ("mem_mib", 1),
        ("mem_mib", 63),
        ("mem_mib", (1 << 20) + 1),
    ):
        with pytest.raises(sqlite3.IntegrityError):
            world.ledger.db.execute(f"INSERT INTO queue_ceilings (id, {column}) VALUES (1, {bad})")


def test_the_memory_ceiling_follows_the_ledger_then_the_environment_then_a_quarter_of_the_ram(world):
    ram = 16 << 30
    q = Queue(world.ledger, world.executor, clock=world.clock, env={"DEBUSSY_QUEUE_MEM": "8G"}, ram=ram)
    c = q.ceilings()
    assert (c.mem_mib, c.mem_source, c.mem_min_mib, c.mem_max_mib) == (8192, "env", 64, 1 << 20)
    c = q.set_ceilings(SetQueueCeilings(mem_mib=2048), DIRECTOR)
    assert (c.mem_mib, c.mem_source) == (2048, "ledger")
    c = q.set_ceilings(SetQueueCeilings(reset=["mem"]), DIRECTOR)  # handed back: the environment's again
    assert (c.mem_mib, c.mem_source) == (8192, "env")
    c = Queue(world.ledger, world.executor, clock=world.clock, ram=ram).set_ceilings(SetQueueCeilings(reset=["mem"]), DIRECTOR)
    assert (c.mem_mib, c.mem_source) == (4096, "default")  # no environment: a quarter of the RAM


def test_a_memory_ceiling_of_zero_is_a_limit_the_director_set_and_means_none(world):
    c = world.queue.set_ceilings(SetQueueCeilings(mem_mib=0), DIRECTOR)
    assert (c.mem_mib, c.mem_source) == (0, "ledger")
    world.executor.stay = True
    assert world.queue.submit(["x"], "/w", DIRECTOR).mem_limit_mib == 0


def test_a_job_keeps_the_memory_limit_it_was_born_with_and_the_next_one_gets_the_ceiling(world):
    world.executor.stay = True
    world.queue.set_ceilings(SetQueueCeilings(cap=3, mem_mib=8192), DIRECTOR)
    first = world.queue.submit(["a"], "/w", DIRECTOR)
    world.queue.set_ceilings(SetQueueCeilings(mem_mib=512), DIRECTOR)
    assert world.queue.get(first.id).mem_limit_mib == 8192
    assert world.queue.submit(["b"], "/w", DIRECTOR).mem_limit_mib == 512
    assert world.executor.limits == {1: 8192, 2: 512}


@pytest.mark.parametrize("mib", [1, 63, (1 << 20) + 1])
def test_a_memory_ceiling_out_of_its_bounds_is_refused_and_writes_nothing(world, mib):
    with pytest.raises(DomainError) as e:
        world.queue.set_ceilings(SetQueueCeilings(cap=3, mem_mib=mib), DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "MEM")
    assert (world.queue.ceilings().mem_source, world.queue.ceilings().cap) == ("default", 1)


def test_only_the_director_sets_the_memory_ceiling(world):
    with pytest.raises(DomainError) as e:
        world.queue.set_ceilings(SetQueueCeilings(mem_mib=1024), Caller("session", "ab12"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert world.queue.ceilings().mem_source == "default"


def test_an_old_ledger_is_migrated_to_the_label_and_keeps_its_jobs(tmp_path):
    from debussy import queue as queue_brick
    from debussy.kernel.sqlite import Ledger
    from debussy.schema import MIGRATIONS, open_ledger

    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(queue_brick.SCHEMA_V8)], migrate=True)
    old.db.execute(
        "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s) VALUES ('ticket:1', 'make', '/w', 'queued', 't', 60)"
    )
    old.db.commit()
    del old
    ledger = open_ledger(path, migrate=True)
    db = ledger.db
    assert [tuple(r) for r in db.execute("SELECT owner, command, label FROM jobs")] == [("ticket:1", "make", None)]


# --- the pause of the line: what is asked waits, nothing stops, and only the Director lifts it


def test_a_paused_line_accepts_a_job_and_keeps_it_queued_with_the_reason(world):
    world.queue.pause(DIRECTOR)
    job = world.queue.submit(["x"], "/w", DIRECTOR)
    assert (job.state, job.held_by) == ("queued", "file en pause")
    assert world.executor.started == []
    assert world.queue.sweep().started == 0


def test_resume_starts_the_waiting_job_in_its_own_pass(world):
    world.queue.pause(DIRECTOR)
    world.queue.submit(["x"], "/w", DIRECTOR)
    assert world.queue.resume(DIRECTOR).paused_at is None
    assert [j.state for j in world.queue.list()] == ["running"]


def test_the_pause_stops_no_running_job(world):
    world.executor.stay = True
    world.queue.submit(["x"], "/w", DIRECTOR)
    assert world.queue.pause(DIRECTOR).paused_at is not None
    assert [j.state for j in world.queue.list()] == ["running"] and not world.executor.stopped


def test_pausing_twice_keeps_the_first_stamp_and_resuming_with_no_pause_does_nothing(world):
    assert world.queue.resume(DIRECTOR).paused_at is None
    first = world.queue.pause(DIRECTOR).paused_at
    assert world.queue.pause(DIRECTOR).paused_at == first
    assert world.queue.ceilings().paused_at == first


@pytest.mark.parametrize("verb", ["pause", "resume"])
def test_only_the_director_pauses_and_resumes(world, verb):
    with pytest.raises(DomainError) as e:
        getattr(world.queue, verb)(Caller("session", "ab12"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_ONLY")


def test_the_pause_survives_a_new_queue_on_the_same_ledger(world):
    world.queue.pause(DIRECTOR)
    again = queue(world)
    assert again.ceilings().paused_at is not None
    assert again.submit(["x"], "/w", DIRECTOR).held_by == "file en pause"


def test_the_pause_is_not_a_ceiling_and_reset_leaves_it(world):
    world.queue.pause(DIRECTOR)
    world.queue.set_ceilings(SetQueueCeilings(cap=2), DIRECTOR)
    world.queue.set_ceilings(SetQueueCeilings(reset=["cap", "timeout", "hold_at", "mem"]), DIRECTOR)
    assert world.queue.ceilings().paused_at is not None


def test_under_the_global_pause_a_submit_is_still_refused(world):
    paused = Queue(world.ledger, world.executor, clock=world.clock, paused=lambda: True)
    with pytest.raises(DomainError) as e:
        paused.submit(["x"], "/w", DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "PAUSE")


def test_a_paused_line_is_held_with_or_without_a_job_waiting_and_the_machines_reason_comes_back_with_the_lift(world):
    world.queue.pause(DIRECTOR)
    assert world.queue.held() == "file en pause"  # nothing waits: the Director is still told
    world.queue.submit(["x"], "/w", DIRECTOR)
    assert world.queue.held() == "file en pause"
    world.queue.resume(DIRECTOR)
    assert world.queue.held() == ""

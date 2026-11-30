"""The Queue's barrier on the machine's level (ADR 0051, D4): a job waits while the machine is as loaded as the line holds at, never one that
runs is touched, and at `warn` (the line holding at `bad`) one job starts per pass. The level is a callback `build.py` hands over."""

from conftest import held
from debussy.build import queue_pressure
from debussy.host import Reading, Sensor
from debussy.kernel.caller import DIRECTOR
from debussy.queue import Pressure, Queue

BAD = Pressure("bad", "cpu 91 %")
WARN = Pressure("warn", "cpu 60 %")
OK = Pressure("ok")


class Machine:
    """The level the queue's callback says, which a test sets; `reads` counts how often it was read."""

    def __init__(self) -> None:
        self.now, self.reads = OK, 0

    def __call__(self) -> Pressure:
        self.reads += 1
        return self.now


def queue(world, machine, **env):
    world.executor.stay = True
    return Queue(world.ledger, world.executor, clock=world.clock, env={"DEBUSSY_QUEUE_CAP": "4", **env}, pressure=machine)


def test_a_machine_at_bad_holds_the_job_and_show_says_why_and_a_running_job_is_untouched(world):
    machine = Machine()
    q = queue(world, machine)
    running = q.submit(["a"], "/w", DIRECTOR)
    machine.now = BAD
    waiting = q.submit(["b"], "/w", DIRECTOR)
    assert (waiting.state, waiting.place, waiting.held_by) == ("queued", 1, "machine saturée : cpu 91 % : en attente")
    assert q.sweep().started == 0
    assert (q.get(running.id).state, world.executor.stopped) == ("running", [])  # what runs is never interrupted
    machine.now = OK
    assert q.sweep().started == 1
    assert q.get(waiting.id).state == "running"


def test_a_machine_at_warn_holds_when_the_line_holds_at_warn(world):
    machine = Machine()
    machine.now = WARN
    q = queue(world, machine, DEBUSSY_QUEUE_HOLD_AT="warn")
    assert q.submit(["a"], "/w", DIRECTOR).state == "queued"
    machine.now = OK
    assert q.sweep().started == 1


def test_a_machine_at_warn_starts_one_job_per_pass_when_the_line_holds_at_bad(world):
    machine = Machine()
    machine.now = BAD
    q = queue(world, machine)
    for _ in range(3):
        q.submit(["x"], "/w", DIRECTOR)
    assert [j.state for j in q.list()] == ["queued"] * 3
    machine.now = WARN
    assert [q.sweep().started for _ in range(4)] == [1, 1, 1, 0]  # the next pass takes the next job: the reading is not trusted for two
    assert [j.state for j in q.list()] == ["running"] * 3


def test_a_machine_that_is_ok_starts_every_job_a_free_place_allows(world):
    machine = Machine()
    machine.now = BAD
    q = queue(world, machine)
    for _ in range(3):
        q.submit(["x"], "/w", DIRECTOR)
    machine.now = OK
    assert q.sweep().started == 3


def test_the_level_is_read_once_per_pass_and_never_with_the_ledgers_lock(world):
    seen = []

    def reads() -> Pressure:
        seen.append(held(world.ledger.lock))
        return OK

    world.executor.stay = True
    q = Queue(world.ledger, world.executor, clock=world.clock, pressure=reads)
    q.submit(["x"], "/w", DIRECTOR)
    q.sweep()
    assert seen and not any(seen)


def test_the_console_polls_the_list_without_reading_the_machine(world):
    machine = Machine()
    machine.now = BAD
    q = queue(world, machine)
    q.submit(["a"], "/w", DIRECTOR)
    q.submit(["b"], "/w", DIRECTOR)
    reads = machine.reads
    assert [j.held_by for j in q.list()][
        1
    ] == "machine saturée : cpu 91 % : en attente"  # list: the ledger and what the pass saw, no reading
    assert machine.reads == reads
    machine.now = Pressure("bad", "cpu 95 %")
    assert q.get(2).held_by == "machine saturée : cpu 95 % : en attente"  # show reads it now


def test_the_machine_is_read_from_host_the_worst_of_the_cpu_and_the_memory_and_nothing_else(world):
    pressure = queue_pressure(world.host)
    GIB = 2**30
    world.machine = Reading(at="", cores=4, load=3.6, mem_total=10 * GIB, mem_available=9 * GIB)  # cpu 90 %, memory 10 %
    assert pressure() == Pressure("bad", "cpu 90 %")
    world.machine = Reading(at="", cores=4, load=1.0, mem_total=10 * GIB, mem_available=GIB)  # cpu 25 %, memory 90 %
    assert pressure() == Pressure("warn", "mémoire 90 %")
    world.machine = Reading(at="", cores=4, load=1.0, swap_total=10 * GIB, swap_used=9 * GIB, disk_used=95, disk_free=5)
    assert pressure() == Pressure("ok", "")  # the swap at warn and a full disk alone hold nothing: waiting frees neither
    world.machine = Reading(at="", cores=4)
    assert pressure() == Pressure("ok", "")  # nothing could be read


def test_a_world_whose_queue_reads_the_hosts_measures_holds_a_job_while_the_cpu_is_bad(world):
    q = Queue(world.ledger, world.executor, clock=world.clock, pressure=queue_pressure(world.host))
    world.executor.stay = True
    world.machine = Reading(at="", cores=4, load=3.6)
    assert q.submit(["a"], "/w", DIRECTOR).held_by == "machine saturée : cpu 90 % : en attente"
    world.machine = Reading(at="", cores=4, load=0.4)
    assert q.sweep().started == 1


def test_the_polled_list_says_what_the_last_pass_saw_of_the_machine_without_reading_it(world):
    machine = Machine()
    q = queue(world, machine)
    machine.now = BAD
    q.submit(["a"], "/w", DIRECTOR)  # the pass read the machine, bad: the job waits
    reads = machine.reads
    assert q.list()[0].held_by == "machine saturée : cpu 91 % : en attente"  # the pass's reading, kept: the console polls this
    assert machine.reads == reads
    machine.now = OK
    q.sweep()  # the next pass sees it ok: the job starts, and nothing says the machine holds it any more
    assert q.list()[0].state == "running" and q.list()[0].held_by == ""


def test_the_line_says_when_the_machine_holds_it_from_the_last_pass_and_only_while_a_job_waits(world):
    machine = Machine()
    q = queue(world, machine)
    assert q.held() == ""  # nothing waits
    machine.now = BAD
    q.submit(["a"], "/w", DIRECTOR)
    assert q.held() == "machine saturée : cpu 91 % : en attente"
    machine.now = Pressure("warn", "cpu 60 %")
    q.sweep()
    assert q.held() == ""  # at warn the line holds at bad: the job started, and nothing is held
    reads = machine.reads
    q.held()
    assert machine.reads == reads  # it reads no machine: the instance's page polls it


def test_a_line_that_holds_at_warn_is_held_at_warn(world):
    machine = Machine()
    machine.now = WARN
    q = queue(world, machine, DEBUSSY_QUEUE_HOLD_AT="warn")
    q.submit(["a"], "/w", DIRECTOR)
    assert q.held() == "machine saturée : cpu 60 % : en attente"


def test_a_machine_hot_but_not_strained_holds_nothing(world):
    world.machine = Reading(at="", cores=4, load=0.4, sensors=(Sensor("cpu", "Tdie", 97.0),))
    assert world.host.now().level == "bad"
    assert queue_pressure(world.host)() == Pressure("ok", "")  # the temperature never touches the queue

"""The Queue brick on the real executor: a job is a command in a process group of its own, whose output and return code are files."""

import contextlib
import json
import os
import signal
import subprocess
import sys
import time

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.settings import Settings
from debussy.kernel.work import CONTEXT, Work
from debussy.queue import Queue, wire
from debussy.queue.runner import SUPERVISOR, Local
from debussy.schema import open_ledger


def queue(tmp_path):
    return wire(open_ledger(":memory:"), Settings(home=None, runtime=tmp_path))


def test_a_command_runs_with_its_output_and_errors_and_the_exact_return_code(tmp_path):
    q = queue(tmp_path)
    job = q.submit([sys.executable, "-c", "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"], str(tmp_path), DIRECTOR)
    done = q.wait(job.id, timeout=30)
    assert (done.state, done.returncode) == ("done", 3)
    assert sorted(q.output(job.id).text.split()) == ["err", "out"]
    assert (tmp_path / "jobs" / f"{job.id}.rc").read_text() == "3"


def test_a_command_that_does_not_exist_ends_with_127(tmp_path):
    q = queue(tmp_path)
    job = q.wait(q.submit(["a-command-that-does-not-exist"], str(tmp_path), DIRECTOR).id, timeout=30)
    assert (job.state, job.returncode) == ("done", 127)
    assert "a-command-that-does-not-exist" in q.output(job.id).text


def test_a_job_runs_where_it_was_asked_with_its_id_in_its_environment(tmp_path):
    q = queue(tmp_path)
    job = q.submit([sys.executable, "-c", "import os; print(os.getcwd(), os.environ['DEBUSSY_JOB_ID'])"], str(tmp_path), DIRECTOR)
    q.wait(job.id, timeout=30)
    assert q.output(job.id).text.split() == [str(tmp_path.resolve()), str(job.id)]


def test_a_job_is_a_process_group_of_its_own_and_one_killed_with_no_return_code_is_lost(tmp_path):
    q = queue(tmp_path)
    job = q.submit(["sleep", "30"], str(tmp_path), DIRECTOR)
    running = q.get(job.id)
    assert running.state == "running" and running.pid is not None and os.getpgid(running.pid) == running.pid
    os.killpg(running.pid, signal.SIGKILL)
    deadline = time.monotonic() + 30
    while q.get(job.id).state == "running" and time.monotonic() < deadline:
        q.sweep()
        time.sleep(0.05)
    lost = q.get(job.id)
    assert (lost.state, lost.returncode, lost.lost) == ("done", None, True)


def test_a_job_started_by_another_queue_runs_in_the_environment_its_caller_had(tmp_path):
    ledger = open_ledger(":memory:")
    q = wire(ledger, Settings(home=None, runtime=tmp_path))
    blocker = q.submit(["sleep", "30"], str(tmp_path), DIRECTOR)  # holds the only place
    env = {"PATH": os.environ["PATH"], "FROM_THE_CALLER": "yes"}
    job = q.submit(
        [sys.executable, "-c", "import os; print(os.environ['FROM_THE_CALLER'], os.environ['DEBUSSY_JOB_ID'])"],
        str(tmp_path),
        DIRECTOR,
        env=env,
    )
    assert q.get(job.id).state == "queued"
    q.cancel(blocker.id)
    other = wire(ledger, Settings(home=None, runtime=tmp_path))  # the pass of another process: its own environment has no FROM_THE_CALLER
    assert "FROM_THE_CALLER" not in os.environ
    done = other.wait(job.id, timeout=30)
    assert (done.state, done.returncode) == ("done", 0)
    assert other.output(job.id).text.split() == ["yes", str(job.id)]


def test_a_job_carries_its_token_and_its_job_and_nothing_else_of_debussy_and_finds_its_launcher_first(tmp_path):
    """ADR 0075, card 221: the caller's environment, which a command the gateway ran filled with the instance's context and who asks,
    reaches the job with its token and nothing else of Debussy."""
    q = queue(tmp_path)
    env = {
        "PATH": f"/the/instance/.venv/bin{os.pathsep}{os.environ['PATH']}",
        **dict.fromkeys(CONTEXT, "/the/instance"),
        "VIRTUAL_ENV": "/the/instance/.venv",
        "DEBUSSY_SESSION_ID": "s-1",
        "DEBUSSY_TOKEN": "tok",
    }
    job = q.submit([sys.executable, "-c", "import os, json; print(json.dumps(dict(os.environ)))"], str(tmp_path), DIRECTOR, env=env)
    assert q.wait(job.id, timeout=30).returncode == 0
    seen = json.loads(q.output(job.id).text)
    assert not set(CONTEXT) & seen.keys()
    assert {k: v for k, v in seen.items() if k.startswith("DEBUSSY_")} == {"DEBUSSY_TOKEN": "tok", "DEBUSSY_JOB_ID": str(job.id)}
    assert seen["PATH"].split(os.pathsep)[0] == str(Work.of(Settings(home=None, runtime=tmp_path)).bin)
    assert "/the/instance/.venv/bin" not in seen["PATH"].split(os.pathsep)  # nor the instance's virtualenv


# --- a real tree: a parent, a child that ignores SIGTERM, and a grandchild, all in the job's group

TREE = """
import signal, subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", '''
import signal, subprocess, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
grandchild = subprocess.Popen(["sleep", "60"])
print("child", __import__("os").getpid(), "grandchild", grandchild.pid, flush=True)
time.sleep(60)
'''])
print("parent", __import__("os").getpid(), flush=True)
time.sleep(60)
"""


def pids_of(q, job):
    """The pids the tree says it has, read from the job's output once the three of them are there."""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        words = q.output(job.id).text.split()
        if "parent" in words and "grandchild" in words:
            return [int(words[words.index(w) + 1]) for w in ("parent", "child", "grandchild")]
        time.sleep(0.05)
    raise AssertionError(f"the tree never said its pids: {q.output(job.id).text!r}")


def gone(pid):
    """The process is gone, a zombie not yet reaped by init aside (it runs nothing): `ps` says nothing of it, or `Z`."""
    stat = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return not stat or stat.startswith("Z")


def survivors(pids):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and not all(gone(p) for p in pids):
        time.sleep(0.05)
    return [p for p in pids if not gone(p)]


def stopped(tmp_path, how, script=TREE, names=("parent", "child", "grandchild"), settle=0.5):
    """Cancel (or let expire) a job running `script`; the ended job, and the pids of `names` still alive. `settle`: seconds for the supervisor to have read the tree."""
    q = Queue(
        open_ledger(":memory:"),
        Local(tmp_path / "jobs", work=Work.of(Settings(home=None, runtime=tmp_path)), grace=0.5, every=0.1),
        poll=0.05,
    )
    job = q.submit([sys.executable, "-c", script], str(tmp_path), DIRECTOR, timeout_s=3 if how == "expire" else None)
    pids = pids_said(q, job, *names)
    try:
        if how == "cancel":
            assert all(not gone(p) for p in pids)
            time.sleep(settle)
            ended = q.cancel(job.id)
        else:
            ended = q.wait(job.id, timeout=30)
        return ended, survivors(pids)
    finally:
        for p in pids:  # whatever the test failed to stop, by pid
            with contextlib.suppress(ProcessLookupError):
                os.kill(p, signal.SIGKILL)


@pytest.mark.slow
def test_a_cancelled_job_leaves_no_survivor_not_even_the_one_that_ignores_sigterm(tmp_path):
    ended, left = stopped(tmp_path, "cancel")
    assert (ended.state, left) == ("cancelled", [])


@pytest.mark.slow
def test_a_job_past_its_timeout_expires_with_its_whole_tree_gone(tmp_path):
    ended, left = stopped(tmp_path, "expire")
    assert (ended.state, left) == ("expired", [])


# The Playwright case: a child in a session of its own (outside the job's group) that ignores SIGTERM, with a grandchild
OUTSIDE = TREE.replace(
    "child = subprocess.Popen([sys.executable, \"-c\", '''",
    "child = subprocess.Popen(start_new_session=True, args=[sys.executable, \"-c\", '''",
)


@pytest.mark.slow
def test_a_cancelled_job_leaves_no_survivor_even_outside_its_group(tmp_path):
    ended, left = stopped(tmp_path, "cancel", OUTSIDE)
    assert (ended.state, left) == ("cancelled", [])


@pytest.mark.slow
def test_an_expired_job_leaves_no_survivor_even_outside_its_group(tmp_path):
    ended, left = stopped(tmp_path, "expire", OUTSIDE)
    assert (ended.state, left) == ("expired", [])


@pytest.mark.slow
def test_an_orphan_seen_once_is_stopped_with_its_job(tmp_path):
    """The command starts B in a session of its own; B starts C (deaf to SIGTERM) in another and dies; C is init's, but was seen."""
    deaf = (
        "import os, signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\nprint('orphan', os.getpid(), flush=True)\ntime.sleep(60)\n"
    )
    middle = f"""
import subprocess, sys, time
subprocess.Popen([sys.executable, "-c", {deaf!r}], start_new_session=True)
time.sleep(1)
"""
    script = f"""
import os, subprocess, sys, time
subprocess.Popen([sys.executable, "-c", {middle!r}], start_new_session=True)
print('job', os.getpid(), flush=True)
time.sleep(60)
"""
    ended, left = stopped(tmp_path, "cancel", script, ("job", "orphan"), settle=1.5)
    assert (ended.state, left) == ("cancelled", [])


# --- the memory of a job's tree (ADR 0052, D9): weighed by its supervisor, killed whole past the limit. Sober: 256 MiB at most, under a 64 MiB limit

# It says its pid before it grows: the supervisor may kill it at 64 MiB, before it is done touching its 256.
HEAVY = "print('heavy', os.getpid(), flush=True)\nb = bytearray(256 << 20)\nfor i in range(0, len(b), 4096): b[i] = 1\ntime.sleep(60)\n"


def guarded(tmp_path, mem="64"):
    """A queue on the real executor reading every tenth of a second, its memory ceiling from the environment."""
    return Queue(
        open_ledger(":memory:"),
        Local(tmp_path / "jobs", work=Work.of(Settings(home=None, runtime=tmp_path)), grace=0.5, every=0.1),
        env={"DEBUSSY_QUEUE_MEM": mem},
        poll=0.05,  # `wait` reads again every twentieth of a second, not every half
    )


def command(tmp_path, name, body):
    path = tmp_path / f"{name}.py"
    path.write_text("import os, subprocess, sys, time\n" + body)
    return [sys.executable, str(path)]


def pids_said(q, job, *names):
    """The pids a tree says it has (`name pid` words in the job's output), once every one of `names` is there."""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        words = q.output(job.id).text.split()
        if all(n in words for n in names):
            return [int(words[words.index(n) + 1]) for n in names]
        time.sleep(0.05)
    raise AssertionError(f"the tree never said {names}: {q.output(job.id).text!r}")


def run_to_the_end(q, tmp_path, name, body, names):
    """Submit the script, wait for the job to end; its view, and the pids it said. Every one is killed by pid at the end, whatever happened."""
    job = q.submit(command(tmp_path, name, body), str(tmp_path), DIRECTOR)
    pids = []
    try:
        ended = q.wait(job.id, timeout=30)
        pids = pids_said(q, job, *names)
        return ended, pids, survivors(pids)
    finally:
        for p in [job.pid, *pids]:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.kill(p, signal.SIGKILL)


def assert_killed_for_memory(ended):
    assert (ended.state, ended.returncode, ended.stopped_by, ended.mem_limit_mib) == ("done", 137, "memory", 64)
    assert ended.peak_mib is not None and ended.peak_mib >= 64


@pytest.mark.slow
def test_a_job_over_its_memory_limit_is_killed_whole_with_137_and_its_cause(tmp_path):
    q, started = guarded(tmp_path), time.monotonic()
    ended, _pids, left = run_to_the_end(q, tmp_path, "over", HEAVY, ["heavy"])
    assert_killed_for_memory(ended)
    assert (left, time.monotonic() - started < 5) == ([], True)


@pytest.mark.slow
def test_a_process_that_left_the_group_still_weighs_and_is_killed_with_the_job(tmp_path):
    body = f"""
child = subprocess.Popen([sys.executable, "-c", "import os, time\\n" + {HEAVY!r}], start_new_session=True)
print('parent', os.getpid(), flush=True)
child.wait()
"""
    ended, _pids, left = run_to_the_end(guarded(tmp_path), tmp_path, "left", body, ["parent", "heavy"])
    assert_killed_for_memory(ended)
    assert left == []


@pytest.mark.slow
def test_an_orphan_seen_once_still_weighs_and_is_killed_with_the_job(tmp_path):
    """The job's command starts B in a session of its own; B starts C in another and dies; C, now init's, grows later."""
    heavy_later = "time.sleep(1.5)\n" + HEAVY
    middle = f"""
import subprocess, sys, time
subprocess.Popen([sys.executable, "-c", "import os, time\\n" + {heavy_later!r}], start_new_session=True)
time.sleep(1)
"""
    body = f"""
subprocess.Popen([sys.executable, "-c", {middle!r}], start_new_session=True)
print('job', os.getpid(), flush=True)
time.sleep(60)
"""
    ended, _pids, left = run_to_the_end(guarded(tmp_path), tmp_path, "orphan", body, ["job", "heavy"])
    assert_killed_for_memory(ended)
    assert left == []


@pytest.mark.slow
def test_a_job_under_its_limit_ends_with_its_own_code_and_its_peak(tmp_path):
    q = guarded(tmp_path, mem="1G")
    body = "b = bytearray(32 << 20)\nfor i in range(0, len(b), 4096): b[i] = 1\ntime.sleep(1)\nsys.exit(3)\n"
    ended = q.wait(q.submit(command(tmp_path, "under", body), str(tmp_path), DIRECTOR).id, timeout=30)
    assert (ended.state, ended.returncode, ended.stopped_by, ended.mem_limit_mib) == ("done", 3, "", 1024)
    assert ended.peak_mib is not None and ended.peak_mib > 0
    assert (tmp_path / "jobs" / f"{ended.id}.rc").read_text() == "3"


@pytest.mark.slow
def test_a_limit_of_zero_kills_nothing(tmp_path):
    q = guarded(tmp_path, mem="0")
    body = "b = bytearray(128 << 20)\nfor i in range(0, len(b), 4096): b[i] = 1\ntime.sleep(1)\n"
    ended = q.wait(q.submit(command(tmp_path, "free", body), str(tmp_path), DIRECTOR).id, timeout=30)
    assert (ended.state, ended.returncode, ended.stopped_by, ended.mem_limit_mib) == ("done", 0, "", 0)
    assert ended.peak_mib is not None and ended.peak_mib > 0


NICE_BODY = "print('job', os.nice(0), flush=True)\nsubprocess.run([sys.executable, '-c', \"import os; print('child', os.nice(0))\"])\nprint('pid', os.getpid(), flush=True)\n"


def test_a_job_and_its_children_run_ten_steps_nicer_than_who_queued_it(tmp_path):
    q = guarded(tmp_path, mem="0")
    ended = q.wait(q.submit(command(tmp_path, "nicer", NICE_BODY), str(tmp_path), DIRECTOR).id, timeout=30)
    words = q.output(ended.id).text.split()
    ours = os.nice(0)
    want = min(
        ours + 10, 19
    )  # the kernel caps a nice at 19 (macOS too: measured), which a caller already niced under `debussy test` reaches
    assert (ended.returncode, int(words[words.index("job") + 1]), int(words[words.index("child") + 1])) == (0, want, want)


def test_the_supervisor_keeps_its_priority(tmp_path):
    q = guarded(tmp_path, mem="0")
    job = q.submit(command(tmp_path, "slow", "print('up', flush=True)\ntime.sleep(60)\n"), str(tmp_path), DIRECTOR)
    try:
        deadline = time.monotonic() + 30
        while "up" not in q.output(job.id).text and time.monotonic() < deadline:
            time.sleep(0.05)
        shown = subprocess.run(["ps", "-o", "nice=", "-p", str(job.pid)], capture_output=True, text=True).stdout
        assert int(shown) == os.nice(0)
    finally:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(job.pid, signal.SIGKILL)


MIB = 1 << 20


def test_the_supervisor_of_a_job_imports_no_pathlib_nor_typing(tmp_path):
    """One supervisor lives as long as its job: it imports what reading `ps` and waiting take, not a megabyte more."""
    files = {k: str(tmp_path / k) for k in ("out", "mem", "rc")}
    cfg = {"command": "true", "cwd": "", "every": 1, "mem_mib": 0, "nice": 0, "grace": 1, **files}
    done = subprocess.run([sys.executable, "-X", "importtime", str(SUPERVISOR), json.dumps(cfg)], capture_output=True, text=True)
    imported = {line.rsplit("|", 1)[-1].strip() for line in done.stderr.splitlines() if line.startswith("import time:")}
    assert done.returncode == 0 and "subprocess" in imported and not imported & {"pathlib", "typing"}


def test_the_end_of_a_big_output_is_read_alone_with_where_it_starts_and_how_big_the_file_is(tmp_path):
    jobs = tmp_path / "jobs"
    jobs.mkdir()
    (jobs / "1.out").write_bytes(b"a" * MIB + b"b" * MIB + b"c" * MIB)
    local = Local(jobs, work=Work.of(Settings(home=None, runtime=tmp_path)))
    data, start, size = local.output(1, None, MIB)
    assert (data, start, size) == (b"c" * MIB, 2 * MIB, 3 * MIB)
    assert local.output(1, None, None)[1:] == (0, 3 * MIB)  # no limit from the end: all of it


def test_an_output_is_read_from_an_offset_by_at_most_a_limit(tmp_path):
    jobs = tmp_path / "jobs"
    jobs.mkdir()
    (jobs / "1.out").write_bytes(b"0123456789")
    local = Local(jobs, work=Work.of(Settings(home=None, runtime=tmp_path)))
    assert local.output(1, 4, 3) == (b"456", 4, 10)
    assert local.output(1, 4, None) == (b"456789", 4, 10)
    assert local.output(1, 12, 3) == (b"", 12, 10)  # past the end


def test_an_output_that_is_not_there_is_empty(tmp_path):
    local = Local(tmp_path / "jobs", work=Work.of(Settings(home=None, runtime=tmp_path)))
    assert local.output(1, None, 10) == (b"", 0, 0)
    assert local.output(1, 7, 10) == (b"", 7, 0)

"""The Queue brick on the real executor: a job is a command in a process group of its own, whose output and return code are files."""

import contextlib
import os
import signal
import sys
import time
from pathlib import Path

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.settings import Settings
from debussy.queue import Queue, wire
from debussy.queue.runner import Local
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
    """The process is gone, a zombie not yet reaped by init aside (it runs nothing)."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1][0] == "Z"
    except OSError:
        return True


def survivors(pids):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and not all(gone(p) for p in pids):
        time.sleep(0.05)
    return [p for p in pids if not gone(p)]


def stopped(tmp_path, how):
    q = Queue(open_ledger(":memory:"), Local(tmp_path / "jobs", grace=0.5))
    job = q.submit([sys.executable, "-c", TREE], str(tmp_path), DIRECTOR, timeout_s=1 if how == "expire" else None)
    pids = pids_of(q, job)
    try:
        if how == "cancel":
            assert all(not gone(p) for p in pids)
            ended = q.cancel(job.id)
        else:
            ended = q.wait(job.id, timeout=30)
        return ended, survivors(pids)
    finally:
        for p in pids:  # whatever the test failed to stop, by pid
            with contextlib.suppress(ProcessLookupError):
                os.kill(p, signal.SIGKILL)


@pytest.mark.skipif(sys.platform != "linux", reason="gone() reads /proc, which only Linux has")
def test_a_cancelled_job_leaves_no_survivor_not_even_the_one_that_ignores_sigterm(tmp_path):
    ended, left = stopped(tmp_path, "cancel")
    assert (ended.state, left) == ("cancelled", [])


def test_a_job_past_its_timeout_expires_with_its_whole_tree_gone(tmp_path):
    ended, left = stopped(tmp_path, "expire")
    assert (ended.state, left) == ("expired", [])

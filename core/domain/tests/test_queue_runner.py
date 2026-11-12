"""The Queue brick on the real executor: a job is a command in a process group of its own, whose output and return code are files."""

import os
import signal
import sys
import time

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.settings import Settings
from debussy.queue import wire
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

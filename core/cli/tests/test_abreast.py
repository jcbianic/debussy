"""`debussy_cli.abreast` through its interface, on real processes: what waits for what, what is said, and what is left when it ends."""

import os
import signal
import subprocess
import sys
import time

import pytest

from debussy_cli import checkout
from debussy_cli.abreast import Step, at_once, run

GIB = 1 << 30


@pytest.fixture
def go(tmp_path):
    """`go(steps, most)`: run `(id, shell script, after)` in `tmp_path`; why it failed, and what was said."""

    def _go(steps, most=4, **options):
        said: list[str] = []
        made = [Step(id, ("sh", "-c", script), tmp_path, heavy=True, after=tuple(after)) for id, script, after in steps]
        return run(made, dict(os.environ), most, said.append, **options), said

    return _go


# Each waits for the other's file: both pass only when they run together.
MEET = "touch {0}; for i in $(seq 200); do [ -e {1} ] && exit 0; sleep 0.05; done; exit 1"


def test_steps_run_together_and_one_that_comes_after_them_waits_for_both(go, tmp_path):
    late = "[ -e a ] && [ -e b ] && touch c"
    failed, said = go([("one", MEET.format("a", "b"), ()), ("two", MEET.format("b", "a"), ()), ("three", late, ("one", "two", "absent"))])
    assert failed == "" and (tmp_path / "c").exists()
    assert said[:2] == ["one…", "two…"] and said.index("three…") > 3  # `absent` is no step of this run: nothing waits for it


def test_one_at_a_time_they_keep_their_order_and_write_as_they_go(go, tmp_path, capfd):
    failed, said = go([(x, f"echo {x} | tee -a order", ()) for x in ("b", "a", "c")], most=1)
    assert failed == "" and (tmp_path / "order").read_text() == "b\na\nc\n" == capfd.readouterr().out
    assert [x for x in said if x.endswith("…")] == ["b…", "a…", "c…"]


def test_what_two_steps_write_side_by_side_is_said_apart_and_whole(go):
    noisy = "for i in 1 2 3; do echo {0}$i; sleep 0.05; done"
    _, said = go([("a", noisy.format("a"), ()), ("b", noisy.format("b"), ())])
    assert "── a\na1\na2\na3" in said and "── b\nb1\nb2\nb3" in said


def test_the_first_failure_is_named_says_what_it_wrote_ends_the_others_and_starts_no_more(go, tmp_path):
    long = f"trap 'touch away; exit 0' TERM; touch up; {sys.executable} -c 'import time; time.sleep(60)' & wait"
    began = time.monotonic()
    failed, said = go(
        [("long", long, ()), ("bad", "while [ ! -e up ]; do sleep 0.02; done; echo why; exit 3", ()), ("next", "touch next", ("bad",))]
    )
    assert failed == "bad failed (exit 3)" and "── bad\nwhy" in said and time.monotonic() - began < 30
    assert (tmp_path / "away").exists() and not (tmp_path / "next").exists()


def test_a_report_that_fails_fails_nothing_and_a_program_that_is_not_there_does(tmp_path):
    report, absent = Step("report", ("false",), tmp_path, report=tmp_path / "r"), Step("absent", ("no-such-program",), tmp_path)
    assert run([report], dict(os.environ), 2, lambda _: None) == ""
    assert run([absent], dict(os.environ), 2, lambda _: None).startswith("absent: ")


@pytest.mark.slow
def test_a_heavy_step_past_its_time_is_ended_killed_if_it_does_not_hear(go):
    failed, _ = go([("deaf", "trap '' TERM; while :; do sleep 0.05; done", ())], timeout=0.2, grace=0.2)
    assert failed == "deaf failed (exit 124)"


@pytest.mark.slow
@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT])
def test_killed_it_ends_what_runs(tmp_path, number):
    script = (
        "import os, pathlib; from debussy_cli.abreast import Step, run\n"
        "run([Step('long', ('sh', '-c', \"trap 'touch away; exit' TERM; touch up; sleep 60 & wait\"), pathlib.Path('.'))], dict(os.environ), 2, print)"
    )
    process = subprocess.Popen([sys.executable, "-c", script], cwd=tmp_path, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    while not (tmp_path / "up").exists():
        assert process.poll() is None
        time.sleep(0.02)
    process.send_signal(number)
    assert process.wait(30) != 0 and (tmp_path / "away").exists()


def test_as_many_at_once_as_the_cores_and_the_memory_hold_and_one_always():
    assert [at_once(*x) for x in ((4, 16 * GIB), (10, 16 * GIB), (8, 8 * GIB), (1, 64 * GIB), (4, GIB))] == [4, 5, 2, 1, 1]


def test_debussys_steps_can_run_side_by_side_but_those_that_read_what_another_writes(tmp_path):
    (tmp_path / "core" / "console").mkdir(parents=True)
    after = {x.id: set(x.after) for x in checkout.default_steps(tmp_path)}
    assert after.pop("types") == {"install"} and after.pop("e2e") == {*after, "types"} - {"report"} and after.pop("report") == {"e2e"}
    assert {x for x in after if after[x]} == {"lint", "typecheck", "test"} and after["lint"] == after["typecheck"] == after["test"] == {
        "types"
    }

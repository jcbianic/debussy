"""The restart and update cycle (`debussy.instance`, cycle.py): its verbs and its phase, on a temporary folder."""

from pathlib import Path

import pytest

from debussy.instance import Cycle, Phase


class Clock:
    def __init__(self) -> None:
        self.t = 0

    def __call__(self) -> str:
        self.t += 1
        return f"t{self.t}"


@pytest.fixture
def cycle(tmp_path: Path) -> Cycle:
    return Cycle(tmp_path / "state", clock=Clock())  # the folder does not exist yet: the cycle makes it


def test_nothing_asked_nothing_taken(cycle):
    assert cycle.phase() == Phase() and cycle.take() is None
    cycle.settle("0.1.0")
    cycle.fail("no cycle to fail")
    assert cycle.phase().state == "nothing"


def test_a_restart_goes_asked_going_done(cycle):
    assert cycle.ask("restart") == "t1"
    assert cycle.phase() == Phase(state="asked", kind="restart", asked_at="t1")
    assert cycle.take() == "restart"
    assert cycle.phase() == Phase(state="going", kind="restart", asked_at="t1")
    cycle.settle("0.2.0")
    assert cycle.phase() == Phase(state="done", kind="restart", asked_at="t1", done_at="t2", debussy="0.2.0")
    cycle.settle("9.9.9")  # a start that comes up again later does not rewrite it
    assert cycle.phase().debussy == "0.2.0"


def test_take_opens_the_record_and_removes_the_request_together(cycle, tmp_path):
    cycle.ask("update")
    assert (tmp_path / "state" / "UPDATE").read_text() == "t1"
    cycle.take()
    assert not (tmp_path / "state" / "UPDATE").exists() and (tmp_path / "state" / "RESTARTED").is_file()
    assert cycle.take() is None  # nothing left to take


def test_an_update_stays_going_until_it_is_settled(cycle):
    cycle.ask("update")
    cycle.take()
    for _ in range(3):  # the gateway answers on and on while it pulls, syncs and builds: still going
        assert (cycle.phase().state, cycle.phase().kind) == ("going", "update")
    cycle.settle("0.3.0")
    assert (cycle.phase().state, cycle.phase().debussy) == ("done", "0.3.0")


def test_a_step_that_failed_is_failed_once_settled(cycle):
    cycle.ask("update")
    cycle.take()
    cycle.fail("git pull --ff-only: not a fast-forward")
    assert cycle.phase().state == "going" and cycle.phase().why  # until everything is up again
    cycle.settle("0.1.0")
    p = cycle.phase()
    assert (p.state, p.kind, p.why) == ("failed", "update", "git pull --ff-only: not a fast-forward")
    cycle.fail("too late")  # once settled, nothing changes it
    assert cycle.phase() == p


def test_a_restart_asked_of_a_start_that_is_not_running_stays_asked(cycle, tmp_path):
    cycle.ask("restart")
    assert cycle.phase().state == "asked"
    assert Cycle(tmp_path / "state").phase().state == "asked"  # a start that comes later finds it


def test_a_start_that_comes_up_drops_a_restart_asked_of_one_that_was_gone(cycle):
    cycle.ask("restart")
    cycle.settle("0.1.0")
    assert cycle.phase().state == "nothing"


def test_an_update_is_taken_before_a_restart(cycle):
    cycle.ask("restart")
    cycle.ask("update")
    assert cycle.phase().kind == "update" and cycle.take() == "update" and cycle.phase().state == "asked"
    assert cycle.take() == "restart"


def test_a_new_request_shows_over_a_record_left_going(cycle):
    cycle.ask("restart")
    cycle.take()  # a start killed here leaves it going for good
    cycle.ask("update")
    assert (cycle.phase().state, cycle.phase().kind) == ("asked", "update")


def test_the_record_of_the_former_code_is_read_as_it_was_written(cycle, tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "RESTARTED").write_text('{"kind":"restart","asked_at":"a","done_at":"d","ok":true,"why":"","debussy":"0.2.0"}')
    assert cycle.phase() == Phase(state="done", kind="restart", asked_at="a", done_at="d", debussy="0.2.0")
    (tmp_path / "state" / "RESTARTED").write_text("{not json")
    assert cycle.phase() == Phase()  # a record that does not read is none
    (tmp_path / "state" / "RESTART").write_text("")  # a request without a time is asked now
    assert cycle.take() == "restart" and cycle.phase().asked_at == "t1"


def test_settle_says_which_cycle_went_through(cycle):
    assert cycle.settle("0.1.0") is None  # nothing taken
    cycle.ask("update")
    cycle.take()
    assert cycle.settle("0.2.0") == "update"
    cycle.ask("restart")
    cycle.take()
    cycle.fail("BAD_INSTANCE")
    assert cycle.settle("0.2.0") is None  # a step failed: it did not go through

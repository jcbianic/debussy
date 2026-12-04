"""The restart and update cycle (`debussy.runtime`, cycle.py): its verbs and its phase, on a temporary folder."""

from pathlib import Path

import pytest

from debussy.runtime import Cycle, Phase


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
    assert cycle._ask("restart") == "t1"
    assert cycle.phase() == Phase(state="asked", kind="restart", asked_at="t1")
    assert cycle.take() == "restart"
    assert cycle.phase() == Phase(state="going", kind="restart", asked_at="t1")
    cycle.settle("0.2.0")
    assert cycle.phase() == Phase(state="done", kind="restart", asked_at="t1", done_at="t2", debussy="0.2.0")
    cycle.settle("9.9.9")  # a start that comes up again later does not rewrite it
    assert cycle.phase().debussy == "0.2.0"


def test_take_opens_the_record_and_removes_the_request_together(cycle, tmp_path):
    cycle._ask("update")
    assert (tmp_path / "state" / "UPDATE").read_text() == "t1"
    cycle.take()
    assert not (tmp_path / "state" / "UPDATE").exists() and (tmp_path / "state" / "RESTARTED").is_file()
    assert cycle.take() is None  # nothing left to take


def test_an_update_stays_going_until_it_is_settled(cycle):
    cycle._ask("update")
    cycle.take()
    for _ in range(3):  # the gateway answers on and on while it pulls, syncs and builds: still going
        assert (cycle.phase().state, cycle.phase().kind) == ("going", "update")
    cycle.settle("0.3.0")
    assert (cycle.phase().state, cycle.phase().debussy) == ("done", "0.3.0")


def test_a_step_that_failed_is_failed_once_settled(cycle):
    cycle._ask("update")
    cycle.take()
    cycle.fail("git pull --ff-only: not a fast-forward")
    assert cycle.phase().state == "going" and cycle.phase().why  # until everything is up again
    cycle.settle("0.1.0")
    p = cycle.phase()
    assert (p.state, p.kind, p.why) == ("failed", "update", "git pull --ff-only: not a fast-forward")
    cycle.fail("too late")  # once settled, nothing changes it
    assert cycle.phase() == p


def test_a_restart_asked_of_a_start_that_is_not_running_stays_asked(cycle, tmp_path):
    cycle._ask("restart")
    assert cycle.phase().state == "asked"
    assert Cycle(tmp_path / "state").phase().state == "asked"  # a start that comes later finds it


def test_a_start_that_comes_up_drops_a_restart_asked_of_one_that_was_gone(cycle):
    cycle._ask("restart")
    cycle.settle("0.1.0")
    assert cycle.phase().state == "nothing"


def test_an_update_is_taken_before_a_restart(cycle):
    cycle._ask("restart")
    cycle._ask("update")
    assert cycle.phase().kind == "update" and cycle.take() == "update" and cycle.phase().state == "asked"
    assert cycle.take() == "restart"


def test_a_new_request_shows_over_a_record_left_going(cycle):
    cycle._ask("restart")
    cycle.take()  # a start killed here leaves it going for good
    cycle._ask("update")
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
    cycle._ask("update")
    cycle.take()
    assert cycle.settle("0.2.0") == "update"
    cycle._ask("restart")
    cycle.take()
    cycle.fail("BAD_INSTANCE")
    assert cycle.settle("0.2.0") is None  # a step failed: it did not go through


# ---- an update's target and its stages (card 12): what the console follows


def test_an_update_asked_with_a_version_keeps_it_through_the_record(cycle, tmp_path):
    cycle._ask("update", "0.4.0")
    assert cycle.phase() == Phase(state="asked", kind="update", asked_at="t1", target="0.4.0")
    assert (tmp_path / "state" / "UPDATE").read_text().splitlines() == ["t1", "0.4.0"]  # the time first: the former code reads it
    assert cycle.take() == "update"
    assert cycle.phase() == Phase(state="going", kind="update", asked_at="t1", target="0.4.0", stage="preparing")


def test_an_update_goes_through_its_stages_then_settles_with_none(cycle):
    cycle._ask("update", "0.4.0")
    cycle.take()
    for stage in ("ready", "switching"):
        cycle.advance(stage)
        assert (cycle.phase().state, cycle.phase().stage) == ("going", stage)
    cycle.settle("0.4.0")
    assert cycle.phase() == Phase(state="done", kind="update", asked_at="t1", done_at="t2", debussy="0.4.0", target="0.4.0")


def test_a_restart_has_no_stage_and_a_stage_asked_of_no_cycle_changes_nothing(cycle):
    cycle.advance("ready")
    assert cycle.phase() == Phase()
    cycle._ask("restart")
    cycle.take()
    assert cycle.phase().stage == ""


def test_a_failed_step_ends_the_stages_and_a_settled_cycle_keeps_its_last(cycle):
    cycle._ask("update", "0.4.0")
    cycle.take()
    cycle.fail("uv sync: no such tag")
    assert cycle.phase().stage == ""
    cycle.advance("ready")  # a failed cycle goes no further
    assert cycle.phase().stage == ""
    cycle.settle("0.3.0")
    cycle.advance("switching")  # nor one that is settled
    assert (cycle.phase().state, cycle.phase().stage) == ("failed", "")


def test_a_record_the_former_code_wrote_with_its_pinning_stage_and_pin_still_reads(cycle, tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "RESTARTED").write_text(
        '{"kind":"update","asked_at":"a","done_at":"d","ok":true,"why":"","debussy":"0.4.0","target":"0.4.0","stage":"pinning","pin":"le distant a avancé"}'
    )
    p = cycle.phase()
    assert (p.state, p.stage, p.pin) == ("done", "pinning", "le distant a avancé")
    cycle.advance("ready")  # nothing of the new code writes either of them
    assert cycle.phase() == p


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
    cycle._ask("update")
    cycle.take()
    assert cycle.settle("0.2.0") == "update"
    cycle._ask("restart")
    cycle.take()
    cycle.fail("BAD_INSTANCE")
    assert cycle.settle("0.2.0") is None  # a step failed: it did not go through


# ---- an update's target and its stages (card 12): what the console follows


def test_an_update_asked_with_a_version_keeps_it_through_the_record(cycle, tmp_path):
    cycle._ask("update", "0.4.0")
    assert cycle.phase() == Phase(state="asked", kind="update", asked_at="t1", target="0.4.0")
    assert (tmp_path / "state" / "UPDATE").read_text().splitlines() == ["t1", "0.4.0"]  # the time first: the former code reads it
    assert cycle.take() == "update"
    assert cycle.phase() == Phase(state="going", kind="update", asked_at="t1", target="0.4.0", stage="preparing")


def test_an_update_goes_through_its_stages_then_settles_with_none(cycle):
    cycle._ask("update", "0.4.0")
    cycle.take()
    for stage in ("ready", "switching"):
        cycle.advance(stage)
        assert (cycle.phase().state, cycle.phase().stage) == ("going", stage)
    cycle.settle("0.4.0")
    assert cycle.phase() == Phase(state="done", kind="update", asked_at="t1", done_at="t2", debussy="0.4.0", target="0.4.0")


def test_a_restart_has_no_stage_and_a_stage_asked_of_no_cycle_changes_nothing(cycle):
    cycle.advance("ready")
    assert cycle.phase() == Phase()
    cycle._ask("restart")
    cycle.take()
    assert cycle.phase().stage == ""


def test_a_failed_step_ends_the_stages_and_a_settled_cycle_keeps_its_last(cycle):
    cycle._ask("update", "0.4.0")
    cycle.take()
    cycle.fail("uv sync: no such tag")
    assert cycle.phase().stage == ""
    cycle.advance("ready")  # a failed cycle goes no further
    assert cycle.phase().stage == ""
    cycle.settle("0.3.0")
    cycle.advance("switching")  # nor one that is settled
    assert (cycle.phase().state, cycle.phase().stage) == ("failed", "")


def test_a_pin_that_could_not_be_pushed_is_said_on_a_cycle_that_went_through(cycle):
    cycle._ask("update", "0.4.0")
    cycle.take()
    cycle.pin_failed("le distant a avancé")
    cycle.settle("0.4.0")
    p = cycle.phase()
    assert (p.state, p.pin, p.why) == ("done", "le distant a avancé", "")
    cycle.pin_failed("too late")  # once settled, nothing changes it
    assert cycle.phase() == p


def test_the_record_of_the_former_code_has_no_target_stage_nor_pin(cycle, tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "RESTARTED").write_text('{"kind":"update","asked_at":"a","done_at":null,"ok":null,"why":"","debussy":""}')
    assert cycle.phase() == Phase(state="going", kind="update", asked_at="a")
    (tmp_path / "state" / "UPDATE").write_text("t0")  # a request of the former code: the time alone
    assert cycle.phase() == Phase(state="asked", kind="update", asked_at="t0")
    # and the former code reads what this one writes: the fields it does not know are ignored
    cycle.take()
    assert '"stage"' in (tmp_path / "state" / "RESTARTED").read_text()

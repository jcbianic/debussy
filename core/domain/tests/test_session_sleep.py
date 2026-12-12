"""A run Claude Code says the machine's sleep cut is a wait, not a failure (ADR 0094 D4 as precedent): the session is `held`,
its owner is told nothing, and the pass re-arms it with a note a minute after, three times in a row at most."""

from dataclasses import replace
from pathlib import Path

import pytest

from debussy.kernel.clock import shifted
from debussy.schema import open_ledger
from debussy.session import FakeAgent, Start, Tell
from debussy.session import Sessions as Brick
from debussy.session.model import SLEEP_NOTE, Run, cut, sleep_cut

T0 = "2026-12-12T01:00:00Z"
ASLEEP = "API Error: Connection lost while your computer was asleep"
WENT = "API Error: Your computer went to sleep mid-response"


class World:
    def __init__(self, tmp_path: Path):
        self.at = T0
        self.agent = FakeAgent()
        self.ledger = open_ledger(":memory:")
        self.sessions = Brick(self.ledger, self.agent, media=tmp_path, clock=lambda: self.at)

    def later(self, s: float) -> None:
        self.at = shifted(self.at, s)

    def start(self, name: str, owner: str = ""):
        return self.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w", model="sonnet", owner=owner, role="r")))

    def end(self, run: str, result: str, rc: int = 1, error: bool = True) -> None:
        self.agent.finish(run, result=result, rc=rc, error=error)
        self.sessions.sweep()

    def latest(self, name: str) -> str:
        return self.sessions.get(name).runs[-1].id

    def notes(self, name: str) -> list[str]:
        return [m.body for m in self.sessions.get(name).messages if m.sender == "engine:sweep"]

    def told(self, name: str) -> list[str]:
        return [m.body for m in self.sessions.get(name).messages if m.sender != "director" and m.sender != "engine:sweep"]


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def settle_detail(w: World, name: str) -> list[str]:
    return [x.detail for x in w.sessions.trail(name) if x.verb == "settle"][::-1]


@pytest.mark.parametrize("said", [WENT, ASLEEP])
def test_a_run_claude_code_says_the_sleep_cut_holds_its_session_and_tells_no_one(w, said):
    boss = w.start("boss").session
    run = w.start("sub", owner=f"session:{boss}").run
    w.end(run, said)
    got = w.sessions.get("sub")
    assert (got.session.status, got.session.ended_at) == ("held", None)
    assert got.runs[0].status == "failed"  # the fact stays on the run
    assert settle_detail(w, "sub") == ["coupé par la veille : retenu"]
    assert w.told("boss") == [] and w.sessions.ended(0).runs == []


def test_the_pass_resumes_a_sleep_cut_session_with_the_note_a_minute_after(w):
    run = w.start("a").run
    w.end(run, WENT)
    w.later(10)
    w.sessions.sweep()
    got = w.sessions.get("a")
    assert (got.session.status, len(got.runs)) == ("held", 1)
    w.later(51)
    w.sessions.sweep()
    got = w.sessions.get("a")
    assert (got.session.status, len(got.runs), w.notes("a")) == ("starting", 2, [SLEEP_NOTE])
    assert w.agent.launches[-1][1]  # a resume of the native session, not a birth
    w.sessions.sweep()
    assert w.notes("a") == [SLEEP_NOTE]  # once


def cut_again(w: World, name: str, times: int) -> None:
    for _ in range(times):
        w.end(w.latest(name), WENT)
        w.later(61)
        w.sessions.sweep()


def test_the_fourth_sleep_cut_in_a_row_fails_and_tells_the_owner(w):
    boss = w.start("boss").session
    w.start("sub", owner=f"session:{boss}")
    cut_again(w, "sub", 3)
    assert (w.sessions.get("sub").session.status, len(w.sessions.get("sub").runs), w.told("boss")) == ("starting", 4, [])
    w.end(w.latest("sub"), WENT)
    got = w.sessions.get("sub")
    assert got.session.status == "failed"
    assert "4 fois de suite" in settle_detail(w, "sub")[-1]
    assert "a fini son run 4 : failed" in w.told("boss")[-1]
    assert [r.n for r in w.sessions.ended(0).runs] == [4]


def test_a_run_that_ends_well_starts_the_count_again(w):
    w.start("a")
    cut_again(w, "a", 2)
    w.end(w.latest("a"), "fini", rc=0, error=False)
    w.tell = w.sessions.tell(Tell(name="a", text="encore"))
    w.sessions.sweep()
    cut_again(w, "a", 1)
    assert w.sessions.get("a").session.status == "starting"


def test_an_ordinary_failure_stays_a_failure(w):
    boss = w.start("boss").session
    run = w.start("sub", owner=f"session:{boss}").run
    w.end(run, "boom")
    assert w.sessions.get("sub").session.status == "failed"
    assert "a fini son run 1 : failed" in w.told("boss")[-1]


def test_a_sleep_cut_recorded_before_the_column_stays_a_failure(w):
    run = w.start("a").run
    w.end(run, WENT)
    with w.ledger.lock:
        w.ledger.db.execute("UPDATE runs SET sleep_cut=0")
        w.ledger.db.execute("UPDATE sessions SET status='failed', ended_at=? WHERE name='a'", (w.at,))  # as it was recorded
    w.later(120)
    w.sessions.sweep()
    got = w.sessions.get("a")
    assert (got.session.status, len(got.runs), w.notes("a")) == ("failed", 1, [])


def run_of(result: str, *, status="failed", exit_code=1, missing="", flagged=False, n=1) -> Run:
    return Run("r", "s", n, status, T0, result=result, exit_code=exit_code, missing=missing, sleep_cut=flagged)


def test_cut_says_why_a_run_is_a_wait():
    assert cut(run_of("x", flagged=True)) == "sleep"
    assert cut(run_of("x")) == ""
    quota = Run("r", "s", 1, "failed", T0, rate_limits='[{"status":"rejected"}]')
    assert cut(quota) == "quota"


def test_sleep_cut_judges_the_ended_run_and_the_count_before_it():
    assert sleep_cut(run_of(WENT), None, []) is True
    assert sleep_cut(run_of(ASLEEP.upper()), None, []) is True
    assert sleep_cut(run_of("boom"), None, []) is None
    assert sleep_cut(run_of(WENT, exit_code=2), None, []) is None
    assert sleep_cut(run_of(WENT, status="done"), None, []) is None
    assert sleep_cut(run_of(WENT, missing='["Bash"]'), None, []) is None  # a missing tool comes first

    def chain(*runs: Run) -> list[Run]:
        return [replace(r, n=n) for n, r in enumerate(runs, 1)]

    flagged, ok, quota = run_of(WENT, flagged=True), run_of("ok", status="done"), run_of("limit")
    assert sleep_cut(run_of(WENT), None, chain(flagged, flagged)) is True
    assert sleep_cut(run_of(WENT), None, chain(flagged, flagged, flagged)) is False
    assert sleep_cut(run_of(WENT), None, chain(flagged, flagged, ok, flagged)) is True
    assert sleep_cut(run_of(WENT), None, chain(flagged, flagged, flagged, quota)) is True


def test_a_timeout_is_a_sleep_cut_only_if_the_machine_slept():
    timed_out = run_of("Request timed out.")
    assert sleep_cut(timed_out, None, []) is None
    assert sleep_cut(timed_out, 0.2, []) is None
    assert sleep_cut(timed_out, 3600, []) is True


@pytest.mark.parametrize(("slept", "state"), [(None, "failed"), (0.2, "failed"), (3600.0, "held")])
def test_the_pass_reads_the_sleep_the_runner_measured(w, slept, state):
    w.start("a")
    w.agent.finish(w.latest("a"), result="Request timed out.", rc=1, error=True, slept_s=slept)
    w.sessions.sweep()
    assert w.sessions.get("a").session.status == state

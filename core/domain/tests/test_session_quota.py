"""A run the quota cut is a wait, not a failure (ADR 0094, D4, D5): the session is `held`, its owner is told nothing, and the pass
re-arms it with a note once the barrier is open, within CAPACITY, unless its owner is put aside. Any other failure stays a failure."""

import json
from pathlib import Path

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.sqlite import Ledger
from debussy.schema import open_ledger
from debussy.session import FakeAgent, LaunchTerms, RateWindowView, SetCeilings, Start, Tell
from debussy.session import Sessions as Brick

REJECTED = RateWindowView(kind="seven_day", used=1.0, resets_at="2026-11-30T16:00:00Z", status="rejected")
ALLOWED = RateWindowView(kind="seven_day", used=0.4, resets_at="2026-11-30T16:00:00Z", status="allowed")
NOTE = "Ton run a été interrompu par le quota, reprends."


class Quota:
    """What the test's callbacks say: the quota's reason (empty: open), and the owners put aside."""

    def __init__(self, ledger: Ledger, tmp_path: Path):
        self.why, self.aside = "", set[str]()
        self.ledger, self.agent = ledger, FakeAgent()
        self.sessions = Brick(ledger, self.agent, media=tmp_path, pace=lambda runner: self.why, terms=self.terms)

    def terms(self, owner, role):
        return LaunchTerms(at=1.0, paused=owner in self.aside)


@pytest.fixture
def q(tmp_path):
    return Quota(open_ledger(":memory:"), tmp_path)


def start(q, name, owner="", role="r"):
    return q.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w", model="sonnet", owner=owner, role=role)))


def cut(q, name, owner="", *windows):
    """A session whose first run the quota cut: failed, with a refused window on its last reading."""
    why, q.why = q.why, ""  # it started while the barrier was open
    run = start(q, name, owner).run
    q.why = why
    q.agent.rate_limits(run, *(windows or (REJECTED,)))
    q.agent.finish(run, result="You've hit your limit", rc=1, error=True)
    q.sessions.sweep()
    return run


def notes(q, name):
    return [m.body for m in q.sessions.get(name).messages if m.sender == "engine:sweep"]


def test_a_run_cut_by_the_quota_holds_its_session_and_ends_nothing(q):
    q.why = "quota atteint (7 j) : repart à 16:00 UTC"
    cut(q, "a")
    s = q.sessions.get("a").session
    assert (s.status, s.ended_at, s.cut_at != "") == ("held", None, True)
    assert q.sessions.ended(0).runs == []
    assert q.sessions.get("a").runs[0].status == "failed"  # the fact stays on the run: no status of its own


def test_the_owner_of_a_session_the_quota_cut_is_told_nothing(q):
    boss = start(q, "boss").session
    cut(q, "sub", owner=f"session:{boss}")
    q.why = "quota atteint"
    q.sessions.sweep()
    assert [m.body for m in q.sessions.get("boss").messages if m.sender != "director"] == []


def test_a_failure_with_every_window_allowed_stays_a_failure_and_tells_its_owner(q):
    boss = start(q, "boss").session
    run = start(q, "sub", owner=f"session:{boss}").run
    q.agent.rate_limits(run, ALLOWED)
    q.agent.finish(run, result="boom", rc=1, error=True)
    q.sessions.sweep()
    s = q.sessions.get("sub").session
    assert (s.status, s.cut_at) == ("failed", "")
    assert [r.name for r in q.sessions.ended(0).runs] == ["sub"]
    assert any("sub" in m.body for m in q.sessions.get("boss").messages if m.sender != "director")


def test_a_failure_with_no_reading_of_the_limits_stays_a_failure(q):
    run = start(q, "a").run
    q.agent.finish(run, result="boom", rc=1, error=True)
    q.sessions.sweep()
    assert q.sessions.get("a").session.status == "failed"


def test_the_pass_re_arms_a_cut_session_with_the_note_once_the_gate_is_open(q):
    q.why = "quota atteint"
    cut(q, "a")
    q.sessions.sweep()
    assert q.sessions.get("a").session.status == "held" and len(q.sessions.get("a").runs) == 1  # closed: nothing starts
    q.why = ""
    q.sessions.sweep()
    got = q.sessions.get("a")
    assert (got.session.status, len(got.runs), notes(q, "a")) == ("starting", 2, [NOTE])
    q.sessions.sweep()
    assert len(q.sessions.get("a").runs) == 2 and notes(q, "a") == [NOTE]  # once, not at every pass


def test_the_pass_re_arms_by_batches_the_capacity_allows(q):
    q.why = "quota atteint"
    for n in range(6):
        cut(q, f"s{n}")
    q.sessions.set_ceilings(SetCeilings(cap=4), DIRECTOR)
    q.why = ""
    assert q.sessions.sweep().delivered == 4
    states = [q.sessions.get(f"s{n}") for n in range(6)]
    assert sorted(s.session.status for s in states) == ["held", "held", "starting", "starting", "starting", "starting"]
    assert all(notes(q, s.session.name) == [NOTE] for s in states if s.session.status == "starting")
    assert all(notes(q, s.session.name) == [] for s in states if s.session.status == "held")
    for s in states:  # the first four go on: the others take their place next
        if s.session.status == "starting":
            q.agent.finish(s.runs[-1].id, result="fait")
    assert q.sessions.sweep().delivered == 2
    assert [q.sessions.get(f"s{n}").session.status for n in range(6)].count("starting") == 2


def test_a_session_cut_before_the_status_existed_is_seen_held_then_re_armed(q):
    q.why = "quota atteint"
    run = cut(q, "old")
    with q.ledger.lock:
        q.ledger.db.execute("UPDATE sessions SET status='failed', ended_at='2026-11-01T00:00:00Z' WHERE name='old'")  # as it was recorded
    assert q.sessions.get("old").session.status == "failed"
    q.sessions.sweep()
    assert q.sessions.get("old").session.status == "held"
    q.why = ""
    q.sessions.sweep()
    assert (q.sessions.get("old").session.status, notes(q, "old")) == ("starting", [NOTE])
    assert q.sessions.get("old").runs[0].id == run


def test_a_session_of_a_card_put_aside_is_not_re_armed_until_it_is_resumed(q):
    q.why = "quota atteint"
    cut(q, "a", owner="ticket:7")
    q.aside.add("ticket:7")
    q.why = ""  # the hour came, or a forced probe reopened the barrier
    q.sessions.sweep()
    assert (q.sessions.get("a").session.status, notes(q, "a")) == ("held", [])
    q.aside.clear()  # « reprendre »
    q.sessions.sweep()
    assert (q.sessions.get("a").session.status, notes(q, "a")) == ("starting", [NOTE])


def test_a_session_the_quota_cut_wakes_with_what_was_told_while_it_waited(q):
    q.why = "quota atteint"
    cut(q, "a")
    q.sessions.tell(Tell(name="a", text="encore un mot"))
    q.why = ""
    q.sessions.sweep()
    got = q.sessions.get("a")
    assert len(got.runs) == 2 and [m.state for m in got.messages].count("pending") == 0  # one run reads the note and the word


def test_a_failure_the_engine_gave_for_a_missing_tool_is_never_a_quota_cut():
    from debussy.session.model import cut_by_quota

    seen = json.dumps([{"kind": "seven_day", "used": 1.0, "resets_at": "", "status": "rejected"}])
    assert cut_by_quota("failed", seen) and not cut_by_quota("failed", seen, missing='["Bash"]')
    assert not cut_by_quota("done", seen) and not cut_by_quota("failed", "") and not cut_by_quota("failed", "not json")

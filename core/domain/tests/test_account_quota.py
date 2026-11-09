"""The account's quota (`Accounts.quota`, `Accounts.probe`): the newest reading, a run's (kept by Session) or the probe's, and the probe
that reads it again when it is stale and a person looks, at most once per 30 min. Claude Code is played by fake-claude-auth.py."""

import json

import pytest

from debussy.account import Quota, wire
from debussy.account.model import STALE_S, probe_due, quota_of, seconds
from debussy.kernel.settings import Settings
from debussy.session import Start, Tell
from debussy.session.model import RateWindow

WEEK = {"status": "allowed_warning", "rateLimitType": "seven_day", "utilization": 0.76, "resetsAt": 1794236400}  # 2026-11-09T15:00:00Z


class Clock:
    def __init__(self, at="2026-11-09T09:00:00Z"):
        self.at = at

    def __call__(self):
        return self.at


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def accounts(world, tmp_path, clock):
    """The world's account module with a clock the test moves; the world's runs read at 2026-11-08T10:…"""
    return world._accounts(tmp_path / "claude", clock=clock)


def probes(world):
    return world.claude_said().get("probes", 0)


def test_never_read_is_an_empty_stale_quota(accounts):
    q = accounts.quota()
    assert q == Quota() and not q.fresh


def test_a_run_s_reading_is_the_quota(world, accounts, clock):
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindow("seven_day", 0.5, "2026-11-12T00:00:00Z", "allowed"))
    world.sessions.sweep()
    clock.at = "2026-11-08T10:10:00Z"
    q = accounts.quota()
    assert q.reading is not None and q.reading.source == "run" and q.reading.session_name == "alpha" and q.fresh
    assert [(w.kind, w.used, w.reset) for w in q.reading.windows] == [("seven_day", 0.5, False)]


def test_a_window_whose_reset_has_passed_is_marked_reset(world, accounts, clock):
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindow("five_hour", 0.9, "2026-11-08T12:00:00Z", "allowed_warning"))
    world.sessions.sweep()
    clock.at = "2026-11-08T13:00:00Z"
    q = accounts.quota()
    assert q.reading is not None and q.reading.windows[0].reset and not q.fresh


def test_a_stale_quota_is_read_again_by_the_probe_once_per_half_hour(world, accounts, clock):
    world.claude(quota=WEEK)
    q = accounts.probe()
    assert probes(world) == 1 and q.fresh and q.reading is not None and q.reading.source == "probe" and q.probed_at == clock.at
    assert [(w.kind, w.used, w.resets_at, w.status) for w in q.reading.windows] == [
        ("seven_day", 0.76, "2026-11-09T15:00:00Z", "allowed_warning")
    ]
    clock.at = "2026-11-09T09:20:00Z"
    accounts.probe()  # fresh: nothing to do
    clock.at = "2026-11-09T09:40:00Z"
    assert not accounts.quota().fresh
    accounts.probe()  # stale, and the probe tried more than 30 min ago
    assert probes(world) == 2


def test_force_probes_now(world, accounts):
    world.claude(quota=WEEK)
    accounts.probe()
    accounts.probe(force=True)
    assert probes(world) == 2


def test_a_failed_probe_says_why_and_is_not_tried_again_at_once(world, accounts, clock):
    world.claude(probe_fails=True)
    q = accounts.probe()
    assert q.reading is None and "Claude Code n'a pas dit le quota" in q.problem and "not logged in" in q.problem
    clock.at = "2026-11-09T09:10:00Z"
    accounts.probe()
    assert probes(world) == 1
    world.claude(probe_fails=False, quota=WEEK)
    clock.at = "2026-11-09T09:31:00Z"
    q = accounts.probe()
    assert q.problem == "" and q.reading is not None and probes(world) == 2


def test_a_probe_that_reports_nothing_keeps_the_former_reading(world, accounts, clock):
    world.claude(quota=WEEK)
    accounts.probe()
    world.claude(quota=None)
    clock.at = "2026-11-09T10:00:00Z"
    q = accounts.probe()
    assert q.reading is not None and q.reading.seen_at == "2026-11-09T09:00:00Z" and q.problem and not q.fresh


def test_the_newest_reading_wins_a_run_s_or_the_probe_s(world, accounts, clock):
    world.claude(quota=WEEK)
    accounts.probe()  # 2026-11-09T09:00
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindow("seven_day", 0.8, "2026-11-09T15:00:00Z", "allowed_warning"))
    world.sessions.sweep()  # the world's runs read on 2026-11-08: older
    reading = accounts.quota().reading
    assert reading is not None and reading.source == "probe"


def test_a_missing_claude_is_a_problem_not_an_error(world, tmp_path):
    accounts = wire(Settings(home=None, runtime=tmp_path, env={"DEBUSSY_CLAUDE": str(tmp_path / "nowhere")}), world.sessions)
    q = accounts.probe()
    assert q.reading is None and "nowhere" in q.problem


def test_a_kept_file_that_does_not_read_is_as_if_nothing_was_probed(accounts, tmp_path):
    (tmp_path / "claude" / "quota.json").write_text("{nope")
    assert accounts.quota() == Quota()
    (tmp_path / "claude" / "quota.json").write_text(json.dumps({"reading": {"seen_at": 3}, "probed_at": "2026-11-09T08:00:00Z"}))
    assert accounts.quota().reading is None and accounts.quota().probed_at == "2026-11-09T08:00:00Z"
    (tmp_path / "claude" / "quota.json").write_text("[]")
    assert accounts.quota() == Quota()


def test_the_rules_of_staleness():
    now = "2026-11-09T10:00:00Z"
    assert seconds("2026-11-09T09:30:00Z", now) == STALE_S
    assert quota_of([None, None], None, "", now) == Quota()
    assert probe_due(Quota(), now) and not probe_due(Quota(probed_at="2026-11-09T09:45:00Z"), now)

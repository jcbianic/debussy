"""The account's quota (`Accounts.quota`, `Accounts.probe`): the newest reading, a run's (kept by Session) or the probe's, and the probe
that reads it again when it is stale and a person looks, at most once per 30 min; its history (`Accounts.sample`, `Accounts.history`):
the newest reading kept by the pass, one per slot of 5 minutes, and the period's series. Claude Code is played by fake-claude-auth.py."""

import time

import pytest

from conftest import touching
from debussy.account import Quota, QuotaSampled, wire
from debussy.account.model import STALE_S, QuotaWindow, Reading, Sample, history, probe_due, quota_of, seconds
from debussy.kernel.errors import DomainError
from debussy.kernel.settings import Settings
from debussy.session import RateWindowView, Start, Tell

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
    world.agent.rate_limits(run, RateWindowView(kind="seven_day", used=0.5, resets_at="2026-11-12T00:00:00Z", status="allowed"))
    world.sessions.sweep()
    clock.at = "2026-11-08T10:10:00Z"
    q = accounts.quota()
    assert q.reading is not None and q.reading.source == "run" and q.reading.session_name == "alpha" and q.fresh
    assert [(w.kind, w.used, w.reset) for w in q.reading.windows] == [("seven_day", 0.5, False)]


def test_a_window_whose_reset_has_passed_is_marked_reset(world, accounts, clock):
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindowView(kind="five_hour", used=0.9, resets_at="2026-11-08T12:00:00Z", status="allowed_warning"))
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
    world.agent.rate_limits(run, RateWindowView(kind="seven_day", used=0.8, resets_at="2026-11-09T15:00:00Z", status="allowed_warning"))
    world.sessions.sweep()  # the world's runs read on 2026-11-08: older
    reading = accounts.quota().reading
    assert reading is not None and reading.source == "probe"


def test_a_missing_claude_is_a_problem_not_an_error(world, tmp_path):
    accounts = wire(world.ledger, Settings(home=None, runtime=tmp_path, env={"DEBUSSY_CLAUDE": str(tmp_path / "nowhere")}), world.sessions)
    accounts.add("claude")
    q = accounts.probe()
    assert q.reading is None and "nowhere" in q.problem


def test_the_probe_s_reading_is_the_ledger_s_every_process_reads_it(world, accounts, clock, tmp_path):
    world.claude(quota=WEEK)
    accounts.probe()
    other = world._accounts(tmp_path / "other", clock=clock)  # another process: the CLI beside the gateway, its own runtime folder
    q = other.quota()
    assert (
        q.reading is not None
        and q.reading.source == "probe"
        and q.probed_at == clock.at
        and not (tmp_path / "claude" / "quota.json").exists()
    )


def test_reading_the_quota_touches_nothing_outside_the_ledger(world, accounts, clock):
    world.claude(quota=WEEK)
    accounts.probe()
    accounts.expect("jean.dupont@example.org")
    clock.at = "2026-11-09T12:00:00Z"  # stale, and who is logged in is due: the quota still asks no one
    with touching() as touched:
        q = accounts.quota()
    assert touched == [] and q.reading is not None and not q.fresh and probes(world) == 1


def test_a_reading_written_by_another_version_is_as_if_nothing_was_probed(world, accounts):
    world.ledger.db.execute("INSERT INTO quota_probe (id, reading, probed_at) VALUES (1, '{\"seen_at\": 3}', '2026-11-09T08:00:00Z')")
    q = accounts.quota()
    assert q.reading is None and q.probed_at == "2026-11-09T08:00:00Z"


def test_the_rules_of_staleness():
    now = "2026-11-09T10:00:00Z"
    assert seconds("2026-11-09T09:30:00Z", now) == STALE_S
    assert quota_of([None, None], None, "", now) == Quota()
    assert probe_due(Quota(), now) and not probe_due(Quota(probed_at="2026-11-09T09:45:00Z"), now)


# ------------------------------------------------------------------------------------------------------------------ the history


def week(used, at="2026-11-12T00:00:00Z"):
    """What the probe reports: the window of 7 days at `used`, starting again at `at`."""
    return {"status": "allowed", "rateLimitType": "seven_day", "utilization": used, "resetsAt": seconds("1970-01-01T00:00:00Z", at)}


def measured(world, accounts, clock, at, used):
    """The probe reads the quota at `at`, then the pass runs."""
    clock.at = at
    world.claude(quota=week(used))
    accounts.probe(force=True)
    return accounts.sample()


def points(h, kind="seven_day"):
    [series] = [s for s in h.series if s.kind == kind]
    return [(p.at, p.used, p.restarted) for p in series.points]


def test_nothing_read_nothing_kept(accounts):
    assert accounts.sample() == QuotaSampled()
    h = accounts.history("24h")
    assert h.series == [] and h.since is None and (h.start, h.end, h.step) == ("2026-11-08T09:00:00Z", "2026-11-09T09:00:00Z", 300)


def test_the_pass_keeps_the_newest_reading_once_and_one_per_slot_of_5_minutes(world, accounts, clock):
    assert measured(world, accounts, clock, "2026-11-09T09:00:00Z", 0.40).at == "2026-11-09T09:00:00Z"
    assert accounts.sample() == QuotaSampled()  # nothing newer
    measured(world, accounts, clock, "2026-11-09T09:03:00Z", 0.41)  # the same slot: the newest of the slot replaces it
    measured(world, accounts, clock, "2026-11-09T09:06:00Z", 0.43)
    h = accounts.history("24h")
    assert points(h) == [("2026-11-09T09:03:00Z", 0.41, False), ("2026-11-09T09:06:00Z", 0.43, False)]
    assert h.since == "2026-11-09T09:03:00Z"


def test_the_pass_keeps_what_the_runs_read(world, accounts, clock):
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindowView(kind="five_hour", used=0.2, resets_at="2026-11-08T14:00:00Z", status="allowed"))
    world.debussy.sweep()  # the world's pass: the account's comes first (the PACE barrier judges a fresh reading), Session then reads the run
    world.debussy.sweep()  # and the next pass keeps what it read
    assert accounts.sample() == QuotaSampled()
    clock.at = "2026-11-08T11:00:00Z"
    [series] = accounts.history("24h").series
    assert series.kind == "five_hour" and [p.used for p in series.points] == [0.2]


def test_the_pass_drops_the_samples_older_than_31_days(world, accounts, clock):
    measured(world, accounts, clock, "2026-10-01T09:00:00Z", 0.1)
    assert measured(world, accounts, clock, "2026-11-01T08:55:00Z", 0.2).pruned == 0
    assert measured(world, accounts, clock, "2026-11-01T09:05:00Z", 0.3).pruned == 1


def test_an_unknown_period_is_invalid(accounts):
    with pytest.raises(DomainError) as e:
        accounts.history("1y")
    assert e.value.kind == "invalid" and e.value.code == "PERIOD"


def test_the_history_s_rules():
    now = "2026-11-09T12:00:00Z"
    samples = [
        Sample("2026-11-02T11:00:00Z", "seven_day", 0.9, "2026-11-03T00:00:00Z"),  # before the period: left out
        Sample("2026-11-08T09:00:00Z", "five_hour", 0.5, "2026-11-08T10:00:00Z"),
        Sample("2026-11-08T09:10:00Z", "five_hour", 0.6, "2026-11-08T10:00:00Z"),  # the newest of its bucket of 30 min
        Sample("2026-11-08T09:10:00Z", "seven_day", 0.3, "2026-11-12T00:00:00Z"),
        Sample("2026-11-09T11:00:00Z", "five_hour", 0.1, "2026-11-09T15:00:00Z"),  # the window started again since
        Sample("2026-11-09T11:00:00Z", "seven_day", 0.4, "2026-11-12T00:00:00Z"),
        Sample("2026-11-09T11:40:00Z", "seven_day", 0.45, ""),
        Sample("2026-11-09T11:50:00Z", "seven_day", 0.46, "2026-11-12T00:00:00Z"),  # an unknown reset is not a restart
    ]
    h = history(samples, "7d", now)
    assert (h.period, h.step, h.start, h.end, h.since) == ("7d", 1800, "2026-11-02T12:00:00Z", now, "2026-11-08T09:00:00Z")
    assert [s.kind for s in h.series] == ["five_hour", "seven_day"]
    assert points(h, "five_hour") == [("2026-11-08T09:10:00Z", 0.6, False), ("2026-11-09T11:00:00Z", 0.1, True)]
    assert points(h, "seven_day") == [
        ("2026-11-08T09:10:00Z", 0.3, False),
        ("2026-11-09T11:00:00Z", 0.4, False),
        ("2026-11-09T11:50:00Z", 0.46, False),
    ]


# ------------------------------------------------------------------------------------------------------------------- the level


def window(used=0.5, status="allowed", resets_at=""):
    return QuotaWindow(kind="seven_day", used=used, resets_at=resets_at, status=status)


def reading(*windows):
    return Reading(seen_at="2026-11-09T09:00:00Z", windows=list(windows), source="probe")


def levels(*windows, now="2026-11-09T09:30:00Z"):
    q = quota_of([reading(*windows)], None, "", now)
    assert q.reading is not None
    return [w.level for w in q.reading.windows], q.level


def test_a_window_is_judged_by_its_share_and_by_claude_code_s_word():
    assert levels(window(0.74)) == (["ok"], "ok")
    assert levels(window(0.75)) == (["warn"], "warn")
    assert levels(window(0.89)) == (["warn"], "warn")
    assert levels(window(0.9)) == (["bad"], "bad")
    assert levels(window(0.1, "allowed_warning")) == (["warn"], "warn")
    assert levels(window(0.1, "rejected")) == (["bad"], "bad")


def test_a_window_that_started_again_is_neutral_whatever_it_held():
    assert levels(window(0.99, "rejected", resets_at="2026-11-09T09:10:00Z")) == (["neutral"], "neutral")


def test_the_quota_s_level_is_its_worst_window_s_and_neutral_without_any():
    assert levels(window(0.2), window(0.8), window(0.3)) == (["ok", "warn", "ok"], "warn")
    assert levels(window(0.95), window(0.8)) == (["bad", "warn"], "bad")
    assert levels(window(0.2), window(0.99, resets_at="2026-11-09T09:10:00Z"))[1] == "ok"
    assert levels() == ([], "neutral")
    assert quota_of([None], None, "", "2026-11-09T09:30:00Z").level == "neutral"


# ------------------------------------------------------------------------------------------------------------------------ target


def spent(kind, used, resets_at, status="allowed"):
    return QuotaWindow(kind=kind, used=used, resets_at=resets_at, status=status)


def judged(w, now="2026-11-09T12:00:00Z", seen=None):
    reading = quota_of([Reading(seen_at=seen or now, windows=[w], source="probe")], None, "", now).reading
    assert reading is not None
    [out] = reading.windows
    return out


@pytest.mark.parametrize(
    ("kind", "resets_at", "target"),
    [
        ("five_hour", "2026-11-09T14:30:00Z", 0.5),  # 2h30 gone of 5h
        ("seven_day", "2026-11-13T00:00:00Z", 0.5),  # 3d12h gone of 7d
        ("seven_day_opus", "2026-11-13T00:00:00Z", 0.5),
        ("five_hour", "2026-11-09T17:00:00Z", 0.0),  # starts now
        ("five_hour", "2026-11-09T20:00:00Z", 0.0),  # more than a window left: not yet started, held at 0
    ],
)
def test_the_target_is_the_share_of_the_window_gone_by(kind, resets_at, target):
    assert judged(spent(kind, 0.5, resets_at)).target == pytest.approx(target)


@pytest.mark.parametrize(
    ("used", "pace"),
    [(0.56, "above"), (0.55, "on"), (0.5, "on"), (0.45, "on"), (0.44, "below")],
)
def test_the_pace_is_the_share_used_against_the_target_within_the_tolerance(used, pace):
    assert judged(spent("seven_day", used, "2026-11-13T00:00:00Z")).pace == pace


def test_a_window_with_no_target_has_an_unknown_pace():
    for w, seen in (
        (spent("monthly", 0.5, "2026-11-13T00:00:00Z"), None),  # its length is not known
        (spent("five_hour", 0.5, ""), None),  # nor when it resets
        (spent("five_hour", 0.5, "2026-11-09T11:00:00Z"), "2026-11-09T10:00:00Z"),  # it started again since it was read: not known
    ):
        out = judged(w, seen=seen)
        assert out.target is None and out.pace == "unknown"


def test_the_quota_is_within_a_level_when_its_worst_window_is_no_worse_and_an_unknown_one_is_within_any(world, accounts, clock):
    assert accounts.within("ok") and accounts.within("warn")  # never read: neutral
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindowView(kind="seven_day", used=0.8, resets_at="2026-11-12T00:00:00Z", status="allowed"))
    world.sessions.sweep()
    clock.at = "2026-11-08T10:10:00Z"
    assert accounts.quota().level == "warn"
    assert (accounts.within("ok"), accounts.within("warn")) == (False, True)


# ------------------------------------------------------------------------------------------------- the quota closed (card 129, ADR 0094)

SEEN_AT = "2026-11-09T09:00:00Z"
LATER = "2026-11-09T16:00:00Z"


def rejected(kind="seven_day", resets_at="2026-11-09T16:00:00Z"):
    return QuotaWindow(kind=kind, used=1.0, resets_at=resets_at, status="rejected")


def closed_at(window, now):
    return quota_of([Reading(seen_at=SEEN_AT, windows=[window], source="run")], None, "", now)


def test_a_rejected_window_whose_reset_is_to_come_closes_the_quota_until_then():
    q = closed_at(rejected(), "2026-11-09T09:30:00Z")
    assert q.closed is not None and (q.closed.kind, q.closed.until) == ("seven_day", "2026-11-09T16:00:00Z")


def test_the_quota_stays_closed_on_a_stale_reading():
    q = closed_at(rejected(), "2026-11-09T12:00:00Z")
    assert not q.fresh and q.closed is not None


def test_at_the_reset_the_window_is_reset_and_the_quota_opens():
    q = closed_at(rejected(), LATER)
    assert q.reading is not None and q.reading.windows[0].reset and q.closed is None


def test_a_rejected_window_whose_reset_was_already_past_when_read_is_neither_reset_nor_given_an_end():
    q = closed_at(rejected(resets_at="2026-11-09T08:00:00Z"), "2026-11-09T12:00:00Z")
    assert q.reading is not None and not q.reading.windows[0].reset
    assert q.closed is not None and q.closed.until == ""


def test_the_quota_is_closed_until_the_last_rejected_window_reopens():
    both = Reading(seen_at=SEEN_AT, windows=[rejected("five_hour", "2026-11-09T12:00:00Z"), rejected()], source="run")
    q = quota_of([both], None, "", "2026-11-09T13:00:00Z")
    assert q.closed is not None and (q.closed.kind, q.closed.until) == ("seven_day", "2026-11-09T16:00:00Z")


def test_an_allowed_window_does_not_close_the_quota():
    ok = QuotaWindow(kind="seven_day", used=0.99, resets_at=LATER, status="allowed_warning")
    assert closed_at(ok, "2026-11-09T09:30:00Z").closed is None


# ---------------------------------------------------------------------------------------------------------------------- a login forgets the probe's failure

LOGGED_OUT = {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}
MARIE = {"loggedIn": True, "authMethod": "claude.ai", "email": "marie@example.org", "orgName": "Marie", "subscriptionType": "pro"}


def failed_before_login(world, accounts, **state):
    """A probe that failed while Claude Code was logged out, and a login about to start."""
    world.claude(account=LOGGED_OUT, next=MARIE, probe_fails=True, **state)
    assert "Claude Code n'a pas dit le quota" in accounts.probe(force=True).problem


@pytest.mark.proves("463:C3")
def test_a_code_that_logs_in_forgets_the_failed_probe(world, accounts):
    failed_before_login(world, accounts)
    accounts.login()
    accounts.code("bon")
    assert accounts.quota().problem == ""


@pytest.mark.proves("463:C3")
def test_a_login_that_ends_on_its_own_forgets_the_failed_probe_once_shown(world, accounts):
    failed_before_login(world, accounts, by_itself=True)
    accounts.login()
    for _ in range(100):
        if accounts.show().login is None:
            break
        time.sleep(0.02)
    assert accounts.quota().problem == ""


@pytest.mark.proves("463:C3")
def test_forgetting_keeps_the_history_and_probes_again(world, accounts, clock):
    world.claude(quota=WEEK)
    accounts.probe()
    accounts.sample()
    failed_before_login(world, accounts)
    accounts.login()
    accounts.code("bon")
    world.claude(probe_fails=False)
    assert accounts.history("24h").series != [] and accounts.probe().problem == ""


@pytest.mark.proves("463:C3")
def test_an_mcp_login_forgets_nothing(world, accounts):
    (world.folder.parent / "mcp.toml").write_text('[notion]\nurl = "https://mcp.notion.com/mcp"\n')
    failed_before_login(world, accounts)
    accounts.connect("notion")
    accounts.code("http://localhost:3118/callback?code=abc&state=x", mcp="notion")
    assert "Claude Code n'a pas dit le quota" in accounts.quota().problem

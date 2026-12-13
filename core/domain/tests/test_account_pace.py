"""The pace the Director asks of the quota (`Accounts.set_pace`, card 109): a mode (burn or target) on a window (five_hour or seven_day),
one row of the account's tables, read back as `Quota.pacing`. Nothing barriers a run yet."""

import pytest

from debussy import account, session
from debussy.account import Pacing
from debussy.account.model import QuotaWindow, Reading, pacing_holds, quota_holds, quota_of
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import SetCeilings, Start, Tell


@pytest.fixture
def accounts(world, tmp_path):
    return world._accounts(tmp_path / "claude")


def test_without_a_row_the_pace_is_burn_on_the_seven_day_window(accounts):
    assert accounts.quota().pacing == Pacing(mode="burn", kind="seven_day", set_at=None, held="")


def test_a_pace_set_is_read_back_in_the_quota(accounts, world):
    world.at = "2026-11-09T09:00:00Z"
    q = accounts.set_pace("target", "five_hour")
    assert (q.pacing.mode, q.pacing.kind, q.pacing.set_at) == ("target", "five_hour", "2026-11-09T09:00:00Z")
    assert accounts.quota().pacing == q.pacing


def test_a_session_may_not_set_the_pace_and_nothing_is_written(accounts):
    with pytest.raises(DomainError) as e:
        accounts.set_pace("target", "five_hour", Caller("session", "x"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert accounts.quota().pacing.set_at is None


@pytest.mark.parametrize(("mode", "kind"), [("sprint", "five_hour"), ("burn", "hourly"), ("", "")])
def test_an_unknown_mode_or_window_is_refused_and_nothing_is_written(accounts, mode, kind):
    with pytest.raises(DomainError) as e:
        accounts.set_pace(mode, kind)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "PACING")
    assert accounts.quota().pacing.set_at is None


def test_a_ledger_migrated_from_v89_stays_on_burn(tmp_path):
    path = tmp_path / "debussy.sqlite"
    Ledger(path, MIGRATIONS[:89], migrate=True)
    ledger = open_ledger(path, migrate=True)
    settings = Settings(home=None, runtime=tmp_path, env={})
    accounts = account.wire(ledger, settings, session.wire(ledger, settings))
    accounts.add("claude")
    assert accounts.quota().pacing == Pacing(mode="burn", kind="seven_day", set_at=None, held="")


# -------------------------------------------------------------------------------------------------------------------- the barrier's rule

NOW = "2026-11-05T15:00:00Z"  # 3 days into the window that resets at 2026-11-09T15:00:00Z (seven_day): its target is 43 %
SEEN = "2026-11-05T14:50:00Z"
WEEK = "2026-11-09T15:00:00Z"
FIVE = "2026-11-05T17:30:00Z"  # 2 h 30 into a five-hour window: its target is 50 %


def quota(*windows, seen=SEEN):
    reading = Reading(seen_at=seen, windows=list(windows), source="run") if windows else None
    return quota_of([reading], None, "", NOW)


def w(kind, used, resets):
    return QuotaWindow(kind=kind, used=used, resets_at=resets, status="allowed")


SEVEN, FIVE_H = Pacing(mode="target", kind="seven_day"), Pacing(mode="target", kind="five_hour")


@pytest.mark.parametrize(
    ("pacing", "q", "held"),
    [
        (SEVEN, quota(w("seven_day", 0.62, WEEK)), "rythme dépassé : 7 j à 62 % pour une cible de 43 % : en attente"),
        (FIVE_H, quota(w("five_hour", 0.8, FIVE)), "rythme dépassé : 5 h à 80 % pour une cible de 50 % : en attente"),
        (
            SEVEN,
            quota(w("five_hour", 0.8, FIVE), w("seven_day", 0.62, WEEK)),
            "rythme dépassé : 7 j à 62 % pour une cible de 43 % : en attente",
        ),
        (Pacing(mode="burn", kind="seven_day"), quota(w("seven_day", 0.9, WEEK)), ""),  # burn: nothing to say
        (SEVEN, quota(), ""),  # never read
        (SEVEN, quota(w("seven_day", 0.9, WEEK), seen="2026-11-05T13:00:00Z"), ""),  # stale: let it pass
        (SEVEN, quota(w("seven_day_opus", 0.9, WEEK)), ""),  # not the window asked for
        (SEVEN, quota(w("seven_day", 0.9, "2026-11-05T14:00:00Z")), ""),  # started again since
        (SEVEN, quota(w("seven_day", 0.45, WEEK)), ""),  # on
        (SEVEN, quota(w("seven_day", 0.1, WEEK)), ""),  # below
    ],
)
def test_the_pace_holds_only_a_fresh_reading_of_the_window_asked_which_is_above_its_target(pacing, q, held):
    assert pacing_holds(pacing, q) == held


# ------------------------------------------------------------------------------------------------------------- the ledger, the probe


def probes(world):
    return world.claude_said().get("probes", 0)


def waiting(world, name="b"):
    """A message held by the budget: it waits for a pass. The run that spent is `a`'s."""
    world.at = "2026-11-05T10:00:00Z"
    run = world.sessions.tell(Tell(name="a", text="x", start=Start(cwd="/w", model="sonnet"))).run
    world.agent.finish(run, cost=5.0)
    world.sessions.sweep()
    world.sessions.set_ceilings(SetCeilings(budget_usd=1), DIRECTOR)
    assert world.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w", model="sonnet"))).outcome == "held"


def test_holds_reads_the_ledger_and_never_starts_the_probe(world, accounts):
    accounts.set_pace("target", "seven_day")
    world.claude(quota=WEEK_REPORT)
    waiting(world)
    world.at = "2026-11-05T15:00:00Z"  # nothing was ever read: stale
    assert accounts.holds() == ""
    assert probes(world) == 0


def test_holds_is_the_reason_the_quota_carries(world, accounts):
    accounts.set_pace("target", "seven_day")
    world.claude(quota=WEEK_REPORT)
    world.at = NOW
    accounts.probe()
    assert accounts.holds() == accounts.quota().pacing.held != ""


WEEK_REPORT = {"status": "allowed", "rateLimitType": "seven_day", "utilization": 0.9, "resetsAt": 1794236400}  # 2026-11-09T15:00:00Z


def test_the_pass_probes_once_in_target_mode_with_a_stale_reading_and_a_message_waiting(world, accounts):
    accounts.set_pace("target", "seven_day")
    world.claude(quota=WEEK_REPORT)
    waiting(world)
    world.at = NOW
    accounts.sample()
    assert probes(world) == 1
    assert accounts.holds() != ""  # the probe read it above
    world.at = "2026-11-05T15:20:00Z"  # stale again (not 30 min since the probe, though)
    accounts.sample()
    assert probes(world) == 1
    world.at = "2026-11-05T15:31:00Z"
    accounts.sample()
    assert probes(world) == 2


def test_the_pass_does_not_probe_in_burn_mode(world, accounts):
    world.claude(quota=WEEK_REPORT)
    waiting(world)
    world.at = NOW
    accounts.sample()
    assert probes(world) == 0


def test_the_pass_does_not_probe_when_nothing_waits(world, accounts):
    accounts.set_pace("target", "seven_day")
    world.claude(quota=WEEK_REPORT)
    world.at = NOW
    accounts.sample()
    assert probes(world) == 0


# ------------------------------------------------------------------------------------------- the quota's barrier (card 129, ADR 0094)

CLOSED_SEEN = "2026-11-05T14:50:00Z"
REOPENS = "2026-11-05T16:00:00Z"


def closed_quota(mode="burn", seen=CLOSED_SEEN, resets=REOPENS, kind="seven_day"):
    r = Reading(seen_at=seen, windows=[QuotaWindow(kind=kind, used=1.0, resets_at=resets, status="rejected")], source="run")
    q = quota_of([r], None, "", NOW)
    return q.model_copy(update={"pacing": Pacing(mode=mode, kind="seven_day")})


def test_a_closed_quota_holds_in_burn_mode_too():
    assert quota_holds(closed_quota("burn")) == "quota atteint (7 j) : repart à 16:00 UTC"


def test_a_closed_quota_holds_on_a_stale_reading():
    assert quota_holds(closed_quota(seen="2026-11-05T10:00:00Z")) != ""


def test_a_closed_quota_without_a_known_end_still_holds():
    assert quota_holds(closed_quota(resets="2026-11-05T14:00:00Z")) == "quota atteint (7 j) : reprise inconnue"


def test_an_unknown_or_stale_quota_that_is_not_rejected_lets_it_pass():
    assert quota_holds(quota()) == ""
    assert quota_holds(quota(w("seven_day", 0.9, WEEK), seen="2026-11-05T13:00:00Z")) == ""


def test_a_reopened_quota_holds_nothing():
    q = closed_quota(resets="2026-11-05T14:55:00Z", seen="2026-11-05T14:00:00Z")
    assert q.closed is None and quota_holds(q) == ""


def test_the_quota_s_reason_comes_before_the_pace_s():
    r = Reading(
        seen_at=SEEN,
        windows=[QuotaWindow(kind="five_hour", used=1.0, resets_at=FIVE, status="rejected"), w("seven_day", 0.62, WEEK)],
        source="run",
    )
    q = quota_of([r], None, "", NOW).model_copy(update={"pacing": SEVEN})
    assert pacing_holds(SEVEN, q) != ""
    assert quota_holds(q).startswith("quota atteint (5 h)")


def report(resets_at):
    return {"status": "rejected", "rateLimitType": "seven_day", "utilization": 1.0, "resetsAt": resets_at}


FUTURE = 1794243600  # 2026-11-09T17:00:00Z
PAST = 1762300800  # 2025-11-05T00:00:00Z


def test_a_tell_is_held_while_the_quota_is_closed_and_nothing_runs_then_the_pass_delivers_once_it_reopens(world, accounts):
    world.claude(quota=report(FUTURE))
    world.at = "2026-11-09T09:00:00Z"
    accounts.probe(force=True)
    start = Start(cwd="/w", model="sonnet")
    told = world.sessions.tell(Tell(name="b", text="x", start=start))
    assert (told.outcome, told.run) == ("held", "")
    world.sessions.sweep()
    assert world.sessions.capacity().running == 0
    world.at = "2026-11-09T17:00:01Z"  # the window started again
    assert accounts.holds() == ""
    world.sessions.sweep()
    assert world.sessions.capacity().running == 1


def test_a_refused_reading_whose_reset_is_past_runs_nothing_in_a_loop_and_probes_once_per_half_hour(world, accounts):
    world.claude(quota=report(PAST))
    world.at = NOW
    accounts.probe(force=True)
    assert probes(world) == 1
    start = Start(cwd="/w", model="sonnet")
    assert world.sessions.tell(Tell(name="b", text="x", start=start)).outcome == "held"
    for minute in range(0, 29):  # fresh: the barrier holds, the pass does not probe
        world.at = f"2026-11-05T15:{minute:02d}:30Z"
        accounts.sample()
        world.sessions.sweep()
        assert world.sessions.capacity().running == 0
    assert probes(world) == 1
    world.at = "2026-11-05T15:31:00Z"
    for _ in range(5):
        accounts.sample()
        world.sessions.sweep()
    assert probes(world) == 2
    assert world.sessions.capacity().running == 0

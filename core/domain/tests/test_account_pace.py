"""The pace the Director asks of the quota (`Accounts.set_pace`, card 109): a mode (burn or target) on a window (five_hour or seven_day),
one row of the account's tables, read back as `Quota.pacing`. Nothing gates a run yet."""

import pytest

from debussy import account, session
from debussy.account import Pacing
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger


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
    assert accounts.quota().pacing == Pacing(mode="burn", kind="seven_day", set_at=None, held="")

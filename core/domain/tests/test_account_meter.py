"""A harness's quota behind `Meter` (card 286, T2): `Quotas` keeps what a meter measures whatever it says, the store keeps a harness's
readings apart from another's, and the V5 migration hands what a ledger held to Claude."""

import pytest

from debussy.account import SCHEMA_V5
from debussy.account.model import QuotaWindow, Sample
from debussy.account.provider import Measure
from debussy.account.quota import Quotas
from debussy.account.store import QuotaStore
from debussy.kernel.errors import DomainError, not_found
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger

NOW = "2026-11-09T09:00:00Z"
READING = '{"seen_at": "2026-11-09T08:00:00Z", "windows": [{"kind": "seven_day", "used": 0.5, "resets_at": "2026-11-12T00:00:00Z", "status": "allowed"}], "source": "probe"}'


class FakeMeter:
    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.measured = 0

    def measure(self):
        self.measured += 1
        out = self.outcomes.pop(0)
        if isinstance(out, DomainError):
            raise out
        return out


def quotas(meter, ledger, harness="fake"):
    return Quotas(meter, harness, ledger, clock=lambda: NOW)


def month(used):
    return QuotaWindow(kind="month", used=used, resets_at="2026-12-01T00:00:00Z", status="allowed")


# ---------------------------------------------------------------------------------------------------------------------- Quotas


def test_a_measure_with_windows_is_the_reading():
    q = quotas(FakeMeter(Measure(windows=(month(0.42),), source="provider")), open_ledger(":memory:")).probe(True)
    assert q.reading is not None and q.reading.source == "provider"
    assert [(w.kind, w.used) for w in q.reading.windows] == [("month", 0.42)] and q.problem == ""


def test_an_empty_measure_is_kept_as_the_reading():
    q = quotas(FakeMeter(Measure()), open_ledger(":memory:")).probe(True)
    assert q.reading is not None and q.reading.windows == [] and q.problem == "" and q.probed_at == NOW


def test_an_error_keeps_the_reading_before_and_says_the_problem():
    meter = FakeMeter(Measure(windows=(month(0.42),), source="provider"), not_found("MISTRAL", "boom"))
    qs = quotas(meter, open_ledger(":memory:"))
    qs.probe(True)
    q = qs.probe(True)
    assert q.reading is not None and q.reading.windows[0].used == 0.42 and q.problem == "boom"


# ------------------------------------------------------------------------------------------------------------------------ store


def test_two_harnesses_do_not_see_each_other():
    led = open_ledger(":memory:")
    claude, vibe = QuotaStore(led, "claude"), QuotaStore(led, "vibe")
    with led.transaction():
        claude.keep_probe(READING, NOW, "")
        claude.add([Sample("2026-11-09T08:00:00Z", "seven_day", 0.5, "")])
    assert vibe.probed() == (None, None, "") and vibe.last() is None and vibe.since("") == []
    with led.transaction():
        vibe.keep_probe(None, NOW, "down")
        vibe.add([Sample("2026-11-09T08:05:00Z", "month", 0.1, "")])
    assert claude.probed() == (READING, NOW, "") and claude.last() == "2026-11-09T08:00:00Z"
    assert vibe.probed() == (None, NOW, "down") and [s.kind for s in vibe.since("")] == ["month"]
    with led.transaction():
        assert vibe.prune("9") == 1
    assert claude.last() == "2026-11-09T08:00:00Z"


# -------------------------------------------------------------------------------------------------------------------- migration


def test_the_migration_hands_the_old_rows_to_claude(tmp_path):
    at = MIGRATIONS.index(SCHEMA_V5)  # a migration of another brick may come after it: the ledger before it is the old one
    old = Ledger(tmp_path / "old.sqlite", MIGRATIONS[:at], migrate=True)
    old.db.execute("INSERT INTO quota_probe (id, reading, probed_at, problem) VALUES (1, ?, ?, 'late')", (READING, NOW))
    old.db.executemany(
        "INSERT INTO quota_samples (at, kind, used, resets_at) VALUES (?, ?, ?, ?)",
        [("2026-11-09T08:00:00Z", "seven_day", 0.5, "r"), ("2026-11-09T08:00:00Z", "five_hour", 0.1, "s")],
    )
    old.db.commit()
    before = QuotaStore(old, "claude")  # not yet migrated: the old tables answer to no harness
    old.db.close()
    del before
    led = open_ledger(tmp_path / "old.sqlite", migrate=True)
    claude = QuotaStore(led, "claude")
    assert claude.probed() == (READING, NOW, "late")
    assert [(s.kind, s.used) for s in claude.since("")] == [("five_hour", 0.1), ("seven_day", 0.5)]
    assert QuotaStore(led, "vibe").probed() == (None, None, "") and QuotaStore(led, "vibe").since("") == []
    rows = led.db.execute("SELECT harness FROM quota_samples UNION ALL SELECT harness FROM quota_probe").fetchall()
    assert {r[0] for r in rows} == {"claude"}


@pytest.mark.parametrize("table", ["quota_probe", "quota_samples"])
def test_a_row_inserted_without_a_harness_is_claude_s(table):
    led = open_ledger(":memory:")
    if table == "quota_probe":
        led.db.execute("INSERT INTO quota_probe (id, reading, probed_at) VALUES (1, NULL, ?)", (NOW,))
    else:
        led.db.execute("INSERT INTO quota_samples (at, kind, used) VALUES (?, 'k', 0.1)", (NOW,))
    assert led.db.execute(f"SELECT harness FROM {table}").fetchone()[0] == "claude"

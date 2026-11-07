"""Ledger.usage and bin/usage: the cache and when it is fetched again, the figures, the summary and the check codes."""
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.api.cli import usage as cli  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service._usage import QuotaSource  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
CONF = 'WEEKLY_HARD_PCT="95"\nFIVE_HOUR_HOLD_PCT="90"\nFIVE_HOUR_FRUGAL_PCT="40"\nUSAGE_TTL_S="300"\n'


def z(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


class Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        (self.home / "runtime/logs").mkdir(parents=True)
        self.fetches = 0
        self.fetched: dict | None = None

    def ledger(self, conf: str = CONF) -> Ledger:
        (self.home / "guildery.conf").write_text(conf)
        s = Settings.load(self.home, {"HOME": str(self.home)})
        return Ledger(StateStore(self.home), s, home=self.home, clock=lambda: NOW)

    def cache(self, used=40.0, five=10.0, age=60, week_left_h=96.0, **extra):
        doc = {"fetched_at": int(NOW.timestamp()) - age,
               "five_hour": {"utilization": five, "resets_at": z(NOW + timedelta(hours=3))},
               "seven_day": {"utilization": used, "resets_at": z(NOW + timedelta(hours=week_left_h))}, **extra}
        (self.home / "runtime/usage.json").write_text(json.dumps(doc))
        return doc

    def source(self, changed=False) -> QuotaSource:
        def fetch():
            self.fetches += 1
            return self.fetched
        return QuotaSource(fetch=fetch, changed_since=lambda e: changed)


class Fetching(Case):
    def test_a_fresh_cache_is_not_fetched_again(self):
        self.cache(age=60)
        r = self.ledger().usage(self.source())
        self.assertEqual((self.fetches, r.fetched), (0, False))

    def test_a_stale_cache_is_fetched_and_written(self):
        self.cache(age=600)
        self.fetched = {"five_hour": None, "seven_day": {"utilization": 12, "resets_at": z(NOW + timedelta(hours=100))}}
        r = self.ledger().usage(self.source())
        self.assertTrue(r.fetched)
        self.assertEqual(json.loads((self.home / "runtime/usage.json").read_text())["seven_day"]["utilization"], 12)
        self.assertEqual(r.data["week_used"], 12)

    def test_refresh_ignores_the_cache_and_reports_a_failure(self):
        self.cache(age=1)
        r = self.ledger().usage(self.source(), refresh=True)
        self.assertEqual((self.fetches, r.fetch_failed), (1, True))
        self.assertIsNotNone(r.data)   # the old reading stays

    def test_changed_credentials_or_a_passed_reset_make_it_stale(self):
        self.cache(age=1)
        self.ledger().usage(self.source(changed=True))
        self.cache(age=1, week_left_h=-1)
        self.ledger().usage(self.source())
        self.assertEqual(self.fetches, 2)

    def test_a_five_hour_window_with_no_reset_date_is_still_fresh(self):
        doc = self.cache(age=1)
        doc["five_hour"]["resets_at"] = None
        (self.home / "runtime/usage.json").write_text(json.dumps(doc))
        self.ledger().usage(self.source())
        self.assertEqual(self.fetches, 0)

    def test_no_source_fetches_nothing_and_no_cache_is_unknown(self):
        r = self.ledger().usage()
        self.assertEqual((r.data, r.rc), (None, 4))


class Figures(Case):
    def test_pace_figures_and_summary(self):
        self.cache(used=40.0, five=12.5)   # 72 h in, 96 h left: allowance (72+24)/168 = 57.1
        r = self.ledger().usage()
        d = r.data
        self.assertEqual((d["week_used"], d["allowance"], d["elapsed_h"], d["hours_left"], d["pace_h"], d["five_hour_used"]),
                         (40.0, 57.1, 72.0, 96.0, 168.0, 12.5))
        self.assertEqual((d["rate_pct_h"], d["lost_at_reset"], d["stale_s"]), (None, None, 60))
        self.assertEqual(r.summary, "40 % utilisés · 96 h avant le reset · ~? % perdus (rythme inconnu) · 57.1% allowed at +72h"
                                    " — on pace · 5h window 12.5% · resets " + z(NOW + timedelta(hours=96))[:16] + "Z")

    def test_rate_comes_from_the_ticks_log_on_the_current_window(self):
        self.cache(used=40.0)
        reset = z(NOW + timedelta(hours=96))[:16]
        old = NOW - timedelta(hours=10)
        stamp = lambda d: d.strftime("%Y-%m-%dT%H:%M:%S+00:00")
        (self.home / "runtime/logs/tick.log").write_text(
            f"{stamp(NOW - timedelta(hours=30))} idle (week 5.0% used · resets {reset}Z)\n"       # older than 24 h
            f"{stamp(old)} idle (week 30.0% used · resets {reset}Z)\n"
            f"{stamp(old)} idle (week 90.0% used · resets 2030-01-01T00:00Z)\n"                    # another reset
            "noise\n")
        d = self.ledger().usage().data
        # 30 % ten hours ago (the reading is 60 s old), 40 % at the probe: ~1 %/h, 96 h left
        self.assertAlmostEqual(d["rate_pct_h"], 1.0, delta=0.02)
        self.assertEqual(d["lost_at_reset"], 0.0)   # 40 + 96 > 100

    def test_pace_until_shortens_the_week(self):
        self.cache(used=10.0)
        until = z(NOW + timedelta(hours=36))
        d = self.ledger(CONF + f'PACE_UNTIL="{until}"\n').usage().data
        self.assertEqual(d["pace_h"], 108.0)   # 72 elapsed + 36
        self.assertEqual(d["allowance"], 88.9)
        self.assertIn("(paced over 108h)", self.ledger(CONF + f'PACE_UNTIL="{until}"\n').usage().summary)

    def test_director_budget_line(self):
        self.cache()
        until = z(NOW + timedelta(hours=5))
        r = self.ledger(CONF + f'BUDGET_WEEK="burn"\nBUDGET_WEEK_UNTIL="{until}"\n').usage()
        self.assertTrue(r.summary.endswith(" · Director budget: week burn until Tue 18:00 Paris"), r.summary)


class Check(Case):
    def rc(self, **kw):
        self.cache(**kw)
        return self.ledger().usage().rc

    def test_codes(self):
        self.assertEqual(self.rc(used=40), 0)
        self.assertEqual(self.rc(used=80), 1)      # ahead of the 57.1 allowance
        self.assertEqual(self.rc(used=40, five=95), 2)
        self.assertEqual(self.rc(used=96, five=95), 3)   # the hard cap wins over the 5-hour window
        self.assertEqual(self.rc(used=40, age=3600), 4)  # a reading over an hour old
        (self.home / "runtime/usage.json").unlink()
        self.assertEqual(self.ledger().usage().rc, 4)

    def test_budget_no_pace_lifts_only_the_pace(self):
        self.cache(used=80)
        until = z(NOW + timedelta(hours=5))
        conf = CONF + f'BUDGET_WEEK="burn"\nBUDGET_WEEK_UNTIL="{until}"\n'
        self.assertEqual(self.ledger(conf).usage().rc, 0)


class Cli(Case):
    def run_cli(self, *argv, source=None):
        out, err = io.StringIO(), io.StringIO()
        rc = cli.main(list(argv), home=self.home, out=out, err=err, ledger=self.ledger(), source=source)
        return rc, out.getvalue(), err.getvalue()

    def test_modes(self):
        self.cache(used=40)
        self.assertEqual(self.run_cli("check")[0], 0)
        rc, out, _ = self.run_cli("--json")
        self.assertEqual((rc, json.loads(out)["week_used"]), (0, 40))
        rc, out, _ = self.run_cli()
        self.assertEqual(rc, 0)
        self.assertIn("40 % utilisés", out)
        self.assertEqual(self.run_cli("nope")[0], 2)

    def test_unknown_and_failed_refresh(self):
        self.assertEqual(self.run_cli("--json"), (4, '{"error":"quota unknown"}\n', ""))
        self.assertEqual(self.run_cli()[:2], (4, "quota unknown (no credentials or endpoint unreachable)\n"))
        rc, _, err = self.run_cli("refresh", source=self.source())
        self.assertEqual((rc, err), (4, "quota fetch failed (no credentials or endpoint unreachable)\n"))


if __name__ == "__main__":
    unittest.main()

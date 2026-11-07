import json
from datetime import datetime, timedelta, timezone
import unittest
from unittest import mock

from tests.support import tmp_home
import ux

UTC = timezone.utc
NOW = datetime(2026, 10, 4, 23, 30, tzinfo=UTC)   # Paris: 2026-10-05 01:30, another day than UTC's


class FixedNow(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)


class Helpers(unittest.TestCase):
    def test_txt_masks_digits_one_line_truncates(self):
        self.assertEqual(ux._txt("PR #2041  v1.3.11\n ok", 40), "PR #N vN.N.N ok")
        self.assertEqual(ux._txt("abcdef", 3), "abc")
        self.assertEqual(ux._txt(None, 5), "")

    def test_ts_needs_a_zone(self):
        self.assertIsNone(ux._ts("2026-10-04T10:00:00"))
        self.assertEqual(ux._ts("2026-10-04T10:00:00Z"), datetime(2026, 10, 4, 10, tzinfo=UTC))
        self.assertIsNone(ux._ts("garbage"))
        self.assertIsNone(ux._ts(None))


class Record(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        p = mock.patch.object(ux, "datetime", FixedNow)
        p.start()
        self.addCleanup(p.stop)

    def rows(self) -> dict:
        return {f.name: [json.loads(line) for line in f.read_text().splitlines()]
                for f in sorted(ux.DIR.glob("*.jsonl"))}

    def test_not_a_list(self):
        with self.assertRaises(ValueError):
            ux.record({"k": "load"})

    def test_unknown_kinds_and_empty_clicks_dropped(self):
        n = ux.record([{"k": "load"}, {"k": "bogus"}, "x", {"k": "click", "label": " "}], device="mobile")
        self.assertEqual(n, 1)
        (rows,) = self.rows().values()
        self.assertEqual([(r["k"], r["dev"]) for r in rows], [("load", "mobile")])

    def test_view_ms_bounded(self):
        ux.record([{"k": "view", "tab": "a", "ms": -5}, {"k": "view", "tab": "b", "ms": 10 * 3600_000},
                   {"k": "view", "tab": "c", "ms": "x"}])
        (rows,) = self.rows().values()
        self.assertEqual([(r["tab"], r["ms"]) for r in rows], [("a", 0), ("b", 6 * 3600_000)])

    def test_batch_capped(self):
        self.assertEqual(ux.record([{"k": "load"}] * (ux.MAX_BATCH + 50)), ux.MAX_BATCH)

    def test_paris_day_and_clock_drift(self):
        ux.record([
            {"k": "load", "at": "2026-10-04T22:30:00Z"},   # Paris 2026-10-05 00:30: its own clock is kept
            {"k": "load", "at": "2026-10-02T00:00:00Z"},   # off by more than a day: dated now
        ], device="desktop")
        self.assertEqual(self.rows(), {"2026-10-05.jsonl": [
            {"ts": "2026-10-05T00:30:00.000+02:00", "k": "load", "dev": "desktop", "tab": ""},
            {"ts": "2026-10-05T01:30:00.000+02:00", "k": "load", "dev": "desktop", "tab": ""},
        ]})


class Stats(unittest.TestCase):
    DAY = "2026-10-01"

    def setUp(self):
        self.home = tmp_home(self)

    def write(self, events):
        (ux.DIR / f"{self.DAY}.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
        return ux.stats(self.DAY, 1)

    def at(self, secs: float) -> str:
        return (datetime(2026, 10, 1, 10, tzinfo=ux.PARIS) + timedelta(seconds=secs)).isoformat()

    def view(self, secs, tab, ms):
        return {"ts": self.at(secs), "k": "view", "tab": tab, "ms": ms}

    def click(self, secs, label="go"):
        return {"ts": self.at(secs), "k": "click", "tab": "x", "area": "y", "label": label}

    def test_bounce_under_4s(self):
        s = self.write([self.view(0, "a", ux.BOUNCE_MS - 1), self.view(10, "b", ux.BOUNCE_MS)])
        self.assertEqual(s["bounces"], {"a": 1})

    def test_rage_counted_once_per_burst(self):
        s = self.write([self.click(t) for t in (0, 0.5, 1.0, 1.5)]
                       + [self.click(t, "slow") for t in (10, 11.5, 13.0)])
        self.assertEqual(s["rage"], [{"tab": "x", "area": "y", "label": "go", "n": 1}])

    def test_back_and_forth_within_20s(self):
        s = self.write([self.view(60, "A", 60_000), self.view(80, "B", 20_000), self.view(90, "A", 10_000),
                        self.view(200, "C", 60_000), self.view(221, "D", 20_001), self.view(230, "C", 9_000)])
        self.assertEqual(s["back_and_forth"], [{"a": "A", "b": "B", "n": 1}])


class Minutes(unittest.TestCase):
    WIDE = (datetime(2026, 9, 1, tzinfo=UTC), datetime(2026, 11, 1, tzinfo=UTC))

    def test_across_midnight(self):
        v = [{"ts": "2026-10-02T00:30:00+02:00", "ms": 3600_000}]
        self.assertEqual(list(ux._minutes(v, *self.WIDE)), [("2026-10-01", 23, 30.0), ("2026-10-02", 0, 30.0)])

    def test_dst_end_2026_10_25(self):
        # 03:00 CEST → 02:00 CET: two hours viewed, the 2 o'clock hour seen twice, none lost.
        v = [{"ts": "2026-10-25T02:30:00+01:00", "ms": 2 * 3600_000}]
        self.assertEqual(list(ux._minutes(v, *self.WIDE)),
                         [("2026-10-25", 1, 30.0), ("2026-10-25", 2, 60.0), ("2026-10-25", 2, 30.0)])

    def test_clipped_to_window(self):
        v = [{"ts": "2026-10-02T00:30:00+02:00", "ms": 3600_000}]
        start = datetime(2026, 10, 2, tzinfo=ux.PARIS)
        self.assertEqual(list(ux._minutes(v, start, self.WIDE[1])), [("2026-10-02", 0, 30.0)])

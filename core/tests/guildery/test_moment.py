"""domain/moment.py: reading an instant and writing it as ISO, through its interface only."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import moment  # noqa: E402


class ParseTest(unittest.TestCase):
    def test_naive_is_paris(self):
        d = moment.parse("2026-11-03T10:00:00")
        self.assertEqual(d.utcoffset(), timedelta(hours=1))
        self.assertEqual(moment.parse("2026-07-03T10:00:00").utcoffset(), timedelta(hours=2))

    def test_zone_is_kept(self):
        self.assertEqual(moment.parse("2026-11-03T10:00:00Z").utcoffset(), timedelta(0))
        self.assertEqual(moment.parse("2026-11-03T10:00:00+05:00").utcoffset(), timedelta(hours=5))

    def test_not_an_instant(self):
        for bad in (None, "", "nope", 0, "2026-13-01"):
            self.assertIsNone(moment.parse(bad))


class WriteTest(unittest.TestCase):
    def test_paris_epoch_winter_and_summer(self):
        self.assertEqual(moment.paris_epoch(0), "1970-01-01T01:00:00+01:00")
        self.assertEqual(moment.paris_epoch(1783072800), "2026-07-03T12:00:00+02:00")

    def test_paris_epoch_follows_the_dst_switch(self):
        # 2026-03-29 01:00:00Z is the instant Paris goes from +01:00 to +02:00
        before = datetime(2026, 3, 29, 0, 59, 59, tzinfo=timezone.utc).timestamp()
        self.assertEqual(moment.paris_epoch(before), "2026-03-29T01:59:59+01:00")
        self.assertEqual(moment.paris_epoch(before + 1), "2026-03-29T03:00:00+02:00")

    def test_z_formats(self):
        d = datetime(2026, 11, 3, 10, 0, 0, 999999, tzinfo=timezone(timedelta(hours=1)))
        self.assertEqual(moment.z(d), "2026-11-03T09:00:00Z")
        self.assertEqual(moment.z_epoch(1783072800.9), "2026-07-03T10:00:00Z")

    def test_z_of(self):
        self.assertEqual(moment.z_of("2026-11-03T10:00:00"), "2026-11-03T09:00:00Z")
        self.assertEqual(moment.z_of("2026-07-03T10:00:00"), "2026-07-03T08:00:00Z")
        self.assertEqual(moment.z_of("2026-11-03T10:00:00+05:00"), "2026-11-03T05:00:00Z")
        self.assertEqual(moment.z_of("2026-11-03T09:00:00Z"), "2026-11-03T09:00:00Z")
        for bad in (None, "", "nope"):
            self.assertIsNone(moment.z_of(bad))


if __name__ == "__main__":
    unittest.main()

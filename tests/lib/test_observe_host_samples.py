"""bin/observe observe_host: a machine reading every 5 minutes in runtime/host-samples.jsonl (kept 7 days),
the hourly host.sample event unchanged; a failing write or read never fails a pass."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from tests.support import load_script

observe = load_script("observe")


class Fake:
    def __init__(self, fail=False):
        self.calls, self.fail = 0, fail

    def sample(self):
        self.calls += 1
        if self.fail:
            raise OSError("no reading")
        return {"load": 1.5, "cores": 4}


class HostSamples(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="observe-host-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.dir, True))
        p = mock.patch.object(observe, "RUNTIME", self.dir)
        p.start()
        self.addCleanup(p.stop)
        self.file = self.dir / "host-samples.jsonl"
        self.st, self.events = {}, []

    def run_at(self, now, host, workers=2):
        log = lambda ts, kind, **data: self.events.append((ts, kind, data))   # noqa: E731
        with mock.patch.dict(sys.modules, {"host": host}):
            observe.observe_host(self.st, log, now, workers)

    def lines(self):
        return [json.loads(x) for x in self.file.read_text().splitlines()]

    def test_one_line_per_five_minute_slot(self):
        h = Fake()
        self.run_at("2026-11-06T10:01:00+01:00", h)
        self.run_at("2026-11-06T10:04:00+01:00", h)
        self.assertEqual((len(self.lines()), h.calls), (1, 1))
        self.run_at("2026-11-06T10:06:00+01:00", h)
        self.assertEqual(self.lines()[1], {"ts": "2026-11-06T10:06:00+01:00", "load": 1.5, "cores": 4, "workers": 2})
        self.assertEqual([k for _, k, _ in self.events], ["host.sample"])   # one event for the hour

    def test_a_line_older_than_7_days_goes_after_a_write(self):
        now = datetime.fromisoformat("2026-11-06T10:00:00+01:00")
        old, recent = (now - timedelta(days=8)).isoformat(), (now - timedelta(days=6)).isoformat()
        self.file.write_text(json.dumps({"ts": old}) + "\n" + json.dumps({"ts": recent}) + "\n")
        self.run_at(now.isoformat(), Fake())
        self.assertEqual([x["ts"] for x in self.lines()], [recent, now.isoformat()])

    def test_an_unwritable_file_still_logs_the_hourly_event(self):
        self.file.mkdir()
        h = Fake()
        self.run_at("2026-11-06T10:01:00+01:00", h)
        self.run_at("2026-11-06T10:06:00+01:00", h)
        self.assertEqual([k for _, k, _ in self.events], ["host.sample"])

    def test_a_failing_sample_writes_nothing_and_keeps_the_slot_open(self):
        self.run_at("2026-11-06T10:01:00+01:00", Fake(fail=True))
        self.assertFalse(self.file.exists())
        self.assertEqual((self.events, self.st), ([], {}))
        self.run_at("2026-11-06T10:02:00+01:00", Fake())
        self.assertEqual(len(self.lines()), 1)


if __name__ == "__main__":
    unittest.main()

"""runtime/landing/<slug>: the marker a landing keeps while it waits for the lock and while it runs (a console says « landing » from it)."""
import io
import json
import os
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.support import ROOT, tmp_home

if str(ROOT / "core/src") not in sys.path:
    sys.path.insert(0, str(ROOT / "core/src"))

from guildery.service._land_marker import Marker, active
from guildery.service.land import Land


class MarkerCase(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)

    def test_queued_then_running_then_gone(self):
        with Marker(self.home, "improve-1") as m:
            self.assertEqual(active(self.home)["improve-1"]["phase"], "queued")
            m.running()
            self.assertEqual(active(self.home)["improve-1"]["phase"], "running")
        self.assertEqual(active(self.home), {})

    def test_gone_whatever_the_outcome(self):
        with self.assertRaises(RuntimeError):
            with Marker(self.home, "improve-1"):
                raise RuntimeError("boom")
        with self.assertRaises(SystemExit):
            with Marker(self.home, "improve-1"):
                raise SystemExit(3)
        self.assertEqual(active(self.home), {})

    def test_a_dead_pid_malformed_or_over_age_marker_is_ignored(self):
        p = subprocess.Popen(["true"])
        p.wait()
        d = self.home / "runtime/landing"
        d.mkdir(parents=True)
        ts = lambda age: (datetime.now(timezone.utc) - timedelta(seconds=age)).strftime("%Y-%m-%dT%H:%M:%SZ")
        (d / "dead").write_text(json.dumps({"slug": "dead", "pid": p.pid, "phase": "running", "since": ts(5)}))
        (d / "junk").write_text("{")
        (d / "old").write_text(json.dumps({"slug": "old", "pid": os.getpid(), "phase": "running", "since": ts(7 * 3600)}))
        (d / "odd").write_text(json.dumps({"slug": "odd", "pid": os.getpid(), "phase": "weird", "since": ts(5)}))
        (d / "live").write_text(json.dumps({"slug": "live", "pid": os.getpid(), "phase": "queued", "since": ts(5)}))
        self.assertEqual(list(active(self.home)), ["live"])

    def test_a_slug_with_a_slash_keeps_its_name(self):
        with Marker(self.home, "feat/x"):
            self.assertEqual(list(active(self.home)), ["feat/x"])

    def test_a_refused_landing_leaves_no_marker(self):
        out = io.StringIO()
        land = Land(self.home, git=_NoBranch(), out=out, err=out)
        land._landing = lambda slug: _Ld(slug, out)
        self.assertEqual(land.land("improve-9"), 1)
        self.assertEqual(active(self.home), {})


class _NoBranch:
    def ok(self, *a, **k):
        return False


class _Ld:
    def __init__(self, slug, out):
        self.slug, self.err = slug, out

    def refuse(self, code, reason, message):
        from guildery.service._land_ctx import Refused
        return Refused(code, reason, message)

    def event(self, *a, **k):
        pass


if __name__ == "__main__":
    unittest.main()

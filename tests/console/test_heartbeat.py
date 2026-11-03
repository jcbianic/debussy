"""bin/console heartbeat(): the tick's last run, the later of tick.log and
drive/state.json, and how to schedule it on this machine; the page warns when
it is older than stale_min (app.js beatStopped)."""
import os
import sys
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")


@ice
class Heartbeat(unittest.TestCase):
    def setUp(self):
        self.runtime = tmp_home(self) / "runtime"
        p = mock.patch.object(CONSOLE, "RUNTIME", self.runtime)
        p.start()
        self.addCleanup(p.stop)

    def test_never_ran(self):
        self.assertIsNone(CONSOLE.heartbeat()["last"])

    def test_the_later_of_the_two_files(self):
        for rel, ts in (("logs/tick.log", 1_700_000_000), ("drive/state.json", 1_700_000_600)):
            f = self.runtime / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x")
            os.utime(f, (ts, ts))
        b = CONSOLE.heartbeat()
        self.assertEqual(b["last"], CONSOLE.iso(1_700_000_600))
        self.assertEqual(b["stale_min"], CONSOLE.HEARTBEAT_STALE_MIN)

    def test_fix_per_platform(self):
        for platform, fix in (("darwin", "bin/launchd install tick"), ("linux", "guildery-tick.timer")):
            with mock.patch.object(sys, "platform", platform):
                self.assertIn(fix, CONSOLE.heartbeat()["fix"])


if __name__ == "__main__":
    unittest.main()

"""Directed auto lots (proposal 2026-10-08-d7): the lot each auto mail goes to
(bin/tick auto_lots: the open lot with the fewest auto chantiers running, ties
to the oldest), the objectives a directed lot holds and the default lot gets
the rest of. (Opening a directed lot was the console v1's lot_open, retired with it.)"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from tests.support import ROOT, tmp_home

TICK = ROOT / "bin/tick"
CATALOGUE = {"routines": [
    {"id": "flake", "title": "Tests instables", "goal": "g", "priority": "normale", "enabled": True},
    {"id": "coverage", "title": "Couverture", "goal": "g", "priority": "normale", "enabled": True},
    {"id": "old", "title": "Coupé", "goal": "g", "priority": "normale", "enabled": False}]}
RESET_IN_S = 3 * 86400


def reset_day(now: float) -> str:
    return datetime.fromtimestamp(now + RESET_IN_S, ZoneInfo("Europe/Paris")).date().isoformat()


class TickPicksTheLot(unittest.TestCase):
    """bin/tick --dry-run names the lot and the objective the next auto mail
    would take, gh aside (the merged-PR count it needs for the closing)."""

    def setUp(self):
        h = self.home = tmp_home(self)
        (h / "departments/roster.json").write_text('{"departments": [{"id": "product", "name": "Produit"}]}\n')
        (h / "core/prompts").mkdir(parents=True, exist_ok=True)
        (h / "core/prompts/governor.md").write_text("# governor\n")
        (h / "core/etc/routines.json").write_text(json.dumps(CATALOGUE))
        (h / "operating/workers.json").write_text(json.dumps({"pool": 5, "improve": 1, "auto": "on", "auto_max": 2}))
        (h / "instance.conf").write_text('MIN_FREE_GIB="0" DRIVE_LOAD_PER_CORE_MAX="1000" DRIVE_CPU_WAIT_MAX="100"\n')
        # The week at 10 % now, 9.9 % two hours ago, the reset in 72 h: most of it set to be lost.
        now = int(time.time())
        iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))   # noqa: E731
        (h / "runtime/usage.json").write_text(json.dumps({
            "fetched_at": now, "five_hour": {"utilization": 10, "resets_at": iso(now + 7200)},
            "seven_day": {"utilization": 10, "resets_at": iso(now + RESET_IN_S)}}))
        then = datetime.fromtimestamp(now - 7200).astimezone().isoformat(timespec="seconds")
        (h / "runtime/logs").mkdir(parents=True)
        (h / "runtime/logs/tick.log").write_text(f"{then} idle (9.9 % utilisés · resets {iso(now + RESET_IN_S)[:16]}Z)\n")
        self.day = reset_day(now)
        self.lots = h / "runtime/auto-lots"
        self.lots.mkdir()
        stubs = Path(tempfile.mkdtemp(prefix="guildery-lots-stubs-"))
        self.addCleanup(shutil.rmtree, stubs, True)
        self.calls = stubs / "calls.log"
        for name in ("gh", "curl", "systemctl", "flock"):   # never reached: the test fails if one is
            (stubs / name).write_text(f'#!/bin/sh\necho "{name} $*" >> "{self.calls}"\nexit 1\n')
            (stubs / name).chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if k not in ("TICK_DRY_RUN", "MODULES_OFF")}
        self.env.update(GUILDERY_HOME=str(h), PATH=f"{stubs}:{os.environ['PATH']}",
                        GUILDERY_CACHE=str(h / "absent/cache"), SECRETS_FILE=str(h / "absent.env"),
                        INKLYNE_DIR=str(h / "absent/inklyne"))

    def directed(self, lot: str, *routines: str, closed: bool = False):
        (self.lots / f"auto-{lot}.json").write_text(json.dumps(
            {"direction": "d", "routines": list(routines), "by": "director", "at": "x"}))
        if closed:
            (self.lots / f"auto-{lot}.closed").write_text('{"by": "director", "at": "x"}')

    def running_on(self, branch: str, sid: str = "s-auto"):
        (self.home / f"runtime/sessions/{sid}.json").write_text(json.dumps({
            "id": sid, "role": "build-9", "status": "running", "release": branch, "started_at": "2026-10-08T10:00:00+02:00"}))

    def choice(self) -> tuple[str, str]:
        """(the lot's branch, the objective) of the dry run's auto note."""
        r = subprocess.run([str(TICK), "--dry-run"], env=self.env, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.calls.exists(), "a dry run called gh, curl, systemctl or flock")
        drive = next(l for l in r.stdout.splitlines() if l.startswith("    drive: "))
        m = re.search(r"sinon (auto/\S+), objectif (\S+) ;", drive)
        self.assertIsNotNone(m, drive)
        return m[1], m[2]

    def test_ties_go_to_the_oldest_lot_and_the_default_lot_leaves_held_objectives(self):
        self.directed(f"{self.day}-2", "flake")
        self.assertEqual(self.choice(), (f"auto/{self.day}", "coverage"))

    def test_the_lot_with_fewest_chantiers_running_goes_first(self):
        self.directed(f"{self.day}-2", "flake")
        self.running_on(f"auto/{self.day}")
        self.assertEqual(self.choice(), (f"auto/{self.day}-2", "flake"))

    def test_a_closed_directed_lot_frees_its_objectives_for_the_default_lot(self):
        self.directed(f"{self.day}-2", "flake", closed=True)
        self.running_on(f"auto/{self.day}")
        self.assertEqual(self.choice(), (f"auto/{self.day}", "flake"))

    def test_a_lot_without_an_active_objective_is_skipped(self):
        self.directed(f"{self.day}-2", "old")
        self.running_on(f"auto/{self.day}")
        self.assertEqual(self.choice(), (f"auto/{self.day}", "flake"))

    def test_the_default_lot_is_the_first_with_neither_marker(self):
        (self.lots / f"auto-{self.day}.closed").write_text('{"by": "seuil", "at": "x"}')
        self.directed(f"{self.day}-2", "flake")
        self.running_on(f"auto/{self.day}-2")
        self.assertEqual(self.choice(), (f"auto/{self.day}-3", "coverage"))


if __name__ == "__main__":
    unittest.main()

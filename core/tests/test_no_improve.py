"""operating/NO_IMPROVE (Director, 2026-10-08): while it exists, no self-improvement
job runs. bin/guildery refuses every improve-* (and leaves no Go in
runtime/improve-queue/), bin/compact weekly and production run no session; each
says the file's first line as the motif. The console's side (a Go, a Recadrer and
a new idea refused, a « Pas maintenant » and a « Fermer » kept; the
« Auto-amélioration » switch writing and removing the file) is
tests/guildery/test_stage.py, test_switches.py and the gateway's test_commands.py
and test_release_cmd_switch.py. The tick's skipped steps are in tests/test_tick_dry.py."""
import json
import os
import shutil
import subprocess
import time
import unittest
from pathlib import Path

from tests.support import ROOT, tmp_home
from tests.test_doctor import farm, stub

MOTIF = "réécriture en cours"
FLAG = f"  {MOTIF}  \nposé à la main, cette ligne n'est pas le motif\n"   # the motif is the first line, trimmed
WORDING = f"auto-amélioration en pause (operating/NO_IMPROVE) : {MOTIF}"


class Spawn(unittest.TestCase):
    """bin/guildery spawn in a throwaway home, claude stubbed."""

    def setUp(self):
        self.home = tmp_home(self)
        self.env = {**os.environ, "GUILDERY_HOME": str(self.home), "SECRETS_FILE": str(self.home / "no-secrets.env"),
                    "GUILDERY_CACHE": str(self.home / "cache"), "CLAUDE_CREDENTIALS": str(self.home / "none.json"),
                    "PI_CODING_AGENT_DIR": str(self.home / "omp"), "TZ": "UTC"}
        self.path = farm(self.home / "path", {"omp", "claude", "curl", "gh"})
        stub(self.path, "claude")
        self.flag = self.home / "operating/NO_IMPROVE"

    def spawn(self, *args):
        r = subprocess.run([str(ROOT / "bin/guildery"), "spawn", *args], capture_output=True, text=True,
                           env={**self.env, "PATH": str(self.path)}, timeout=60)
        if r.returncode == 0:   # the runner finishes before the home goes
            rec = self.home / "runtime/sessions" / f"{r.stdout.strip()}.json"
            for _ in range(150):
                if json.loads(rec.read_text())["status"] != "running":
                    break
                time.sleep(0.1)
        return r

    def queue(self) -> list:
        return sorted(p.name for p in (self.home / "runtime/improve-queue").glob("*"))

    def test_improve_refused_force_included(self):
        self.flag.write_text(FLAG)
        r = self.spawn("improve-x", "--force", "--force-unknown", "--", "apply")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("refusing to spawn improve-x", r.stderr)
        self.assertIn(WORDING, r.stderr)
        self.assertIn("don't retry", r.stderr)
        self.assertEqual(self.queue(), [])
        self.assertEqual(list((self.home / "runtime/sessions").glob("*.json")), [])

    def test_improve_resume_refused(self):
        self.flag.write_text(FLAG)
        sid = "0123abcd-0000-4000-8000-0123456789ab"
        (self.home / "runtime/sessions" / f"{sid}.json").write_text(json.dumps(
            {"id": sid, "role": "improve-x", "status": "done", "cwd": str(self.home),
             "started_at": "2001-01-01T00:00:00+00:00"}))
        r = self.spawn("improve-x", "--force", "--force-unknown", "--resume", sid, "--", "again")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn(WORDING, r.stderr)
        self.assertEqual(self.queue(), [])

    def test_another_role_not_refused_for_it(self):
        self.flag.write_text(FLAG)
        r = self.spawn("doctor-check", "--force", "--force-unknown", "--", "nothing")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("NO_IMPROVE", r.stderr)

    def test_improve_starts_without_the_file(self):
        r = self.spawn("improve-x", "--force", "--force-unknown", "--", "apply")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("NO_IMPROVE", r.stderr)


class Compact(unittest.TestCase):
    """bin/compact: weekly and production write the improvement proposals, so under the directive they run no session."""

    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "operating/NO_IMPROVE").write_text(FLAG)
        self.path = farm(self.home / "path", {"omp", "claude", "curl", "gh"})
        self.calls = self.home / "claude.calls"
        stub(self.path, "claude", f'echo "$*" >> "{self.calls}"')
        self.env = {**os.environ, "GUILDERY_HOME": str(self.home), "GUILDERY_CACHE": str(self.home / "cache"),
                    "SECRETS_FILE": str(self.home / "no-secrets.env"), "PATH": str(self.path), "TZ": "UTC",
                    "PRODUCT_DIR": str(self.home / "absent/inklyne")}   # no worktree to reap, no gh
        (self.home / "runtime/logs").mkdir(parents=True)
        # A copy of bin/compact beside a stub bin/observe: the real observe writes into its own
        # tree (runtime/, memory/log/events/), never GUILDERY_HOME, so it must not run from ROOT.
        (self.home / "bin/lib").mkdir(parents=True, exist_ok=True)
        for lib in ("pyrun", "python312"):   # the launcher runs the package of this tree: src/, linked
            shutil.copy(ROOT / "bin/lib" / lib, self.home / "bin/lib" / lib)
        shutil.copy(ROOT / "core/.python-version", self.home / ".python-version")
        (self.home / "src").symlink_to(ROOT / "core/src")
        (self.home / "guildery.conf").write_text((ROOT / "guildery.conf").read_text())
        self.script = self.home / "bin/compact"
        self.script.write_text((ROOT / "bin/compact").read_text())
        self.script.chmod(0o755)
        stub(self.home / "bin", "observe")

    def compact(self, mode: str):
        return subprocess.run([str(self.script), mode, "2026-10-08"], capture_output=True, text=True,
                              env=self.env, timeout=120)

    def test_weekly_and_production_skip(self):
        for mode in ("weekly", "production"):
            with self.subTest(mode=mode):
                r = self.compact(mode)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("skipped: " + WORDING, r.stdout)
        self.assertFalse(self.calls.exists(), "a session ran")
        self.assertEqual(list((self.home / "memory/log/proposals").glob("*")), [])


if __name__ == "__main__":
    unittest.main()

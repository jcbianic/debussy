"""operating/RELEASE_OFF/<version> (proposal 2026-10-31-d17): a release en pause, one file per
version, its first line the motif. bin/guildery refuses every session of that release (the one
its record would carry: --release, its release-* thread, --resume, the ledger), --force
included, a conversation turn excepted and a session with no known release let through;
(the release train that also honoured it is gone)."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from tests.support import ROOT, load_script, tmp_home
from tests.test_doctor import farm, stub

sys.path.insert(0, str(ROOT / "core/src"))

V = "1.5.2"
MOTIF = "on revoit le périmètre"
WORDING = f"release {V} en pause (operating/RELEASE_OFF/{V}) : {MOTIF}"


class Spawn(unittest.TestCase):
    """bin/guildery spawn in a throwaway home, claude and omp stubbed: never a real session."""

    def setUp(self):
        self.home = tmp_home(self)
        self.env = {**os.environ, "GUILDERY_HOME": str(self.home), "SECRETS_FILE": str(self.home / "no-secrets.env"),
                    "GUILDERY_CACHE": str(self.home / "cache"), "CLAUDE_CREDENTIALS": str(self.home / "none.json"),
                    "PI_CODING_AGENT_DIR": str(self.home / "omp"), "TZ": "UTC"}
        self.path = farm(self.home / "path", {"omp", "claude", "curl", "gh"})
        stub(self.path, "omp")
        stub(self.path, "claude")
        self.flag = self.home / "operating/RELEASE_OFF" / V
        self.flag.parent.mkdir(parents=True)
        self.flag.write_text(f"  {MOTIF}  \nla seconde ligne n'est pas le motif\n")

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

    def files(self) -> list:
        return sorted(p.name for p in (self.home / "runtime/sessions").glob("*"))

    def test_refused_force_included_then_accepted_once_lifted(self):
        r = self.spawn("grill-x", "--release", f"release/{V}", "--force", "--force-unknown", "--", "grill it")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn(f"refusing to spawn grill-x: {WORDING}", r.stderr)
        self.assertEqual(self.files(), [], "no record, no prompt left")
        self.flag.unlink()
        r = self.spawn("grill-x", "--release", V, "--force", "--force-unknown", "--", "grill it")
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = json.loads((self.home / "runtime/sessions" / f"{r.stdout.strip()}.json").read_text())
        self.assertEqual(rec["release"], V)

    def test_release_from_the_ledger_refused(self):
        old = "0123abcd-0000-4000-8000-0123456789ab"
        (self.home / "runtime/sessions" / f"{old}.json").write_text(json.dumps(
            {"id": old, "role": "builder-y", "status": "done", "scope": {"items": ["pr-12"], "release": V},
             "started_at": "2001-01-01T00:00:00+00:00"}))
        r = self.spawn("builder-z", "--item", "pr-12", "--force", "--force-unknown", "--", "fix it")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn(WORDING, r.stderr)

    def test_conversation_turn_passes(self):
        r = self.spawn("converse-x", "--thread", f"release-{V}-20261101-000000", "--force", "--force-unknown", "--", "où en est-on ?")
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = json.loads((self.home / "runtime/sessions" / f"{r.stdout.strip()}.json").read_text())
        self.assertEqual(rec["release"], V)

    def test_session_without_a_known_release_passes(self):
        r = self.spawn("doctor-check", "--force", "--force-unknown", "--", "nothing")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("RELEASE_OFF", r.stderr)

    def test_another_release_not_refused(self):
        r = self.spawn("grill-x", "--release", "1.5.3", "--force", "--force-unknown", "--", "grill it")
        self.assertEqual(r.returncode, 0, r.stderr)





if __name__ == "__main__":
    unittest.main()

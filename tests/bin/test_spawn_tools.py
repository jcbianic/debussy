"""bin/guildery spawn --tools LIST (proposal 2026-10-22-2): omp gets --tools=LIST, so a
session runs with those tools only (bin/compact daily: read,write); without the option
omp's arguments carry no --tools and every tool stays enabled."""
import json
import os
import subprocess
import time
import unittest

from tests.support import ROOT, tmp_home
from tests.test_doctor import farm, stub


class SpawnTools(unittest.TestCase):
    """bin/guildery spawn in a throwaway home, omp stubbed to record its arguments."""

    def setUp(self):
        self.home = tmp_home(self)
        self.env = {**os.environ, "GUILDERY_HOME": str(self.home), "SECRETS_FILE": str(self.home / "no-secrets.env"),
                    "GUILDERY_CACHE": str(self.home / "cache"), "CLAUDE_CREDENTIALS": str(self.home / "none.json"),
                    "PI_CODING_AGENT_DIR": str(self.home / "omp"), "TZ": "UTC"}
        self.path = farm(self.home / "path", {"omp", "curl", "gh"})
        self.calls = self.home / "omp.args"
        stub(self.path, "omp", f'printf "%s\\n" "$@" > "{self.calls}"')

    def omp_args(self, *opts) -> list:
        r = subprocess.run([str(ROOT / "bin/guildery"), "spawn", "compact-daily", "--force", "--force-unknown",
                            *opts, "--", "Write the day."], capture_output=True, text=True,
                           env={**self.env, "PATH": str(self.path)}, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.home / "runtime/sessions" / f"{r.stdout.strip()}.json"
        for _ in range(150):   # the runner finishes before the home goes
            if json.loads(rec.read_text())["status"] != "running":
                break
            time.sleep(0.1)
        return self.calls.read_text().splitlines()

    def test_tools_given_to_omp(self):
        self.assertIn("--tools=read,write", self.omp_args("--tools", "read,write"))

    def test_no_tools_option_all_tools(self):
        self.assertEqual([a for a in self.omp_args() if a.startswith("--tools")], [])


if __name__ == "__main__":
    unittest.main()

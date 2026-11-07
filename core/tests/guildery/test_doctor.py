"""Doctor: the needs of the engine checked against a fake machine (a table of commands, a set of tools), no process."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.service.doctor import Doctor  # noqa: E402

GNU = {
    ("bash", "-c", 'echo "${BASH_VERSINFO[0]}"'): (0, "5\n"),
    ("date", "-d", "@0", "+%s"): (0, "0\n"),
    ("stat", "-c", "%Y", "."): (0, "1700000000\n"),
    ("find", "--version"): (0, "find (GNU findutils) 4.10\n"),
    ("sed", "--version"): (0, "sed (GNU sed) 4.9\n"),
    ("gh", "auth", "status"): (0, ""),
    ("python3", "-c", "import sys; sys.exit(sys.version_info < (3, 12))"): (0, ""),
}
TOOLS = {"nproc", "flock", "jq", "git", "gh", "node", "omp", "setsid"}


class Machine(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "creds.json").write_text("{}")
        self.table, self.tools, self.calls = dict(GNU), set(TOOLS), []

    def doctor(self, proc=True, creds="creds.json", usage=(0, "")):
        def run(argv):
            self.calls.append(argv)
            if argv[0].endswith("bin/usage"):
                return usage
            return self.table.get(tuple(argv), (1, ""))
        env = {"CLAUDE_CREDENTIALS": str(self.dir / creds), "HOME": str(self.dir)}
        return Doctor(self.dir, env, run=run, which=lambda n: f"/bin/{n}" if n in self.tools else None, has_proc=proc)

    def lines(self, **kw):
        return [f.line for f in self.doctor(**kw).check()]

    def test_everything_there(self):
        lines = self.lines()
        self.assertEqual([l for l in lines if l.startswith("missing")], [])
        self.assertEqual(lines[-1], f"ok       quota readable (credentials file {self.dir}/creds.json)")
        self.assertEqual(lines[0], "ok       bash >= 5")
        self.assertNotIn("lsof", " ".join(lines))   # /proc is there

    def test_a_missing_tool_names_the_command_that_brings_it(self):
        self.tools.discard("flock")
        self.assertIn("missing  flock: brew install flock", self.lines())

    def test_bsd_find_and_an_old_bash(self):
        self.table[("find", "--version")] = (1, "")
        self.table[("bash", "-c", 'echo "${BASH_VERSINFO[0]}"')] = (0, "3\n")
        missing = [l.split(":")[0] for l in self.lines() if l.startswith("missing")]
        self.assertEqual(missing, ["missing  bash >= 5", "missing  GNU find (find -printf)"])

    def test_gh_not_logged_in_or_absent(self):
        self.table[("gh", "auth", "status")] = (1, "")
        self.assertIn("missing  gh (logged in): gh auth login", self.lines())
        self.tools.discard("gh")
        self.assertIn("missing  gh: brew install gh, then gh auth login", self.lines())

    def test_setsid_or_perl_and_lsof_without_proc(self):
        self.tools -= {"setsid"}
        self.assertIn("missing  setsid or perl: brew install perl", self.lines())
        self.tools.add("perl")
        self.assertIn("ok       setsid or perl", self.lines())
        self.assertIn("missing  lsof (no /proc): lsof ships with macOS in /usr/sbin: put it in PATH", self.lines(proc=False))

    def test_the_quota_names_where_it_looked_for_the_token(self):
        self.assertIn("quota readable (neither " + str(self.dir / "none.json") + " nor a Keychain)",
                      self.lines(creds="none.json", usage=(4, ""))[-1])
        self.tools.add("security")
        self.assertEqual(self.lines(creds="none.json")[-1], "ok       quota readable (Keychain, Claude Code-credentials)")
        self.assertTrue(self.lines(usage=(4, ""))[-1].startswith("missing  quota readable"))


if __name__ == "__main__":
    unittest.main()

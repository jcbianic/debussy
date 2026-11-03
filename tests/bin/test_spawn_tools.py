"""bin/guildery spawn runs `claude -p` (proposal 2026-10-31-d14). --tools LIST
(proposal 2026-10-22-2) becomes Claude Code's --tools with its names (read,write →
Read,Write; "" → none); without the option no --tools, every tool stays enabled.
Every session keeps the Director's own Claude Code layer out (--setting-sources
project,local, --strict-mcp-config, no auto-memory) and plays no hook, the
project's own included (disableAllHooks, proposal 2026-11-01-d9); its cap is Claude Code's
--max-budget-usd. A new session's Claude id is its record's id (--session-id); a
resume continues it in place (--resume), but an omp record's session, which
Claude Code can't resume, starts a new one carrying its omp transcript.
bin/test heads PATH with a fake claude and omp and fails when one is called
(proposal 2026-11-01-d9)."""
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from tests.support import ROOT, tmp_home
from tests.test_doctor import farm, stub


class SpawnClaude(unittest.TestCase):
    """bin/guildery spawn in a throwaway home, claude stubbed to record its arguments and stdin."""

    def setUp(self):
        self.home = tmp_home(self)
        self.env = {**os.environ, "GUILDERY_HOME": str(self.home), "SECRETS_FILE": str(self.home / "no-secrets.env"),
                    "GUILDERY_CACHE": str(self.home / "cache"), "CLAUDE_CREDENTIALS": str(self.home / "none.json"),
                    "CLAUDE_CONFIG_DIR": str(self.home / "claude"), "TZ": "UTC"}
        self.path = farm(self.home / "path", {"omp", "claude", "curl", "gh"})
        self.calls = self.home / "claude.args"
        stub(self.path, "claude", f'printf "%s\\n" "$@" > "{self.calls}"; cat > "{self.calls}.stdin"')

    def spawn(self, *opts, role="compact-daily") -> tuple[str, list]:
        r = subprocess.run([str(ROOT / "bin/guildery"), "spawn", role, "--force", "--force-unknown",
                            *opts, "--", "Write the day."], capture_output=True, text=True,
                           env={**self.env, "PATH": str(self.path)}, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        sid = r.stdout.strip()
        rec = self.home / "runtime/sessions" / f"{sid}.json"
        for _ in range(150):   # the runner finishes before the home goes
            if json.loads(rec.read_text())["status"] != "running":
                break
            time.sleep(0.1)
        return sid, self.calls.read_text().splitlines()

    @staticmethod
    def opt(args: list, name: str):
        return args[args.index(name) + 1] if name in args else None

    def test_tools_given_with_claude_names(self):
        self.assertEqual(self.opt(self.spawn("--tools", "read,write")[1], "--tools"), "Read,Write")
        self.assertEqual(self.opt(self.spawn("--tools", "")[1], "--tools"), "")   # no tool at all

    def test_no_tools_option_all_tools(self):
        self.assertNotIn("--tools", self.spawn()[1])

    def test_the_directors_layer_stays_out_and_claude_code_holds_the_cap(self):
        sid, args = self.spawn("--budget", "2.5", "--model", "scout")
        self.assertEqual(args[:1], ["-p"])
        self.assertEqual(self.opt(args, "--setting-sources"), "project,local")   # never ~/.claude/settings.json nor CLAUDE.md
        self.assertIn("--strict-mcp-config", args)
        self.assertEqual(json.loads(self.opt(args, "--settings")),
                         {"autoMemoryEnabled": False, "disableAllHooks": True})   # not the project's hooks either
        self.assertNotIn("--bare", args)   # it would drop the subscription login
        self.assertEqual(self.opt(args, "--permission-mode"), "bypassPermissions")
        self.assertEqual(self.opt(args, "--max-budget-usd"), "2.5")
        self.assertEqual(self.opt(args, "--model"), "claude-haiku-4-5")
        self.assertEqual(self.opt(args, "--session-id"), sid)
        rec = json.loads((self.home / "runtime/sessions" / f"{sid}.json").read_text())
        self.assertEqual((rec["agent"], rec["session"]), ("claude", sid))

    def test_resume_in_place_or_from_an_omp_transcript(self):
        first, _ = self.spawn()
        tr = self.home / "claude/projects/-slug-" / f"{first}.jsonl"
        tr.parent.mkdir(parents=True)
        tr.write_text("{}\n")
        sid, args = self.spawn("--resume", first)
        self.assertEqual((self.opt(args, "--resume"), self.opt(args, "--session-id")), (first, None))
        rec = json.loads((self.home / "runtime/sessions" / f"{sid}.json").read_text())
        self.assertEqual((rec["session"], rec["transcript"]), (first, str(tr)))
        # An omp record: a new Claude session, its prompt carrying the omp transcript and last result.
        omp, otr = "0123abcd-0000-4000-8000-0123456789ab", self.home / "omp-session.jsonl"
        otr.write_text("{}\n")
        (self.home / "runtime/sessions" / f"{omp}.json").write_text(json.dumps({
            "id": omp, "role": "compact-daily", "agent": "omp", "status": "done", "session": "omp-s1",
            "transcript": str(otr), "cwd": str(self.home), "model_role": "default", "result": "Jour écrit.",
            "started_at": "2026-10-31T12:00:00+00:00"}))
        sid, args = self.spawn("--resume", omp)
        self.assertEqual((self.opt(args, "--resume"), self.opt(args, "--session-id")), (None, sid))
        stdin = (self.home / "claude.args.stdin").read_text()
        self.assertIn(f"transcript is {otr}", stdin)
        self.assertIn("Jour écrit.", stdin)
        self.assertTrue(stdin.endswith("Write the day.\n"))


class TestRunnerFakeAgents(unittest.TestCase):
    """bin/test, copied into a throwaway tree with one test: a claude or omp it reaches is
    the fake (exit 1), its call listed and the run failed; no call, the run passes."""

    def run_tree(self, body: str) -> subprocess.CompletedProcess:
        tree = Path(tempfile.mkdtemp(prefix="guildery-bintest-"))
        self.addCleanup(shutil.rmtree, tree, True)
        (tree / "bin").mkdir()
        shutil.copy2(ROOT / "bin/test", tree / "bin/test")
        (tree / "bin/lib").mkdir()
        shutil.copy2(ROOT / "bin/lib/python312", tree / "bin/lib/python312")   # bin/test's mandatory interpreter
        shutil.copy2(ROOT / "bin/lib/suite.py", tree / "bin/lib/suite.py")   # its runner
        shutil.copy2(ROOT / "bin/lib/testqueue.py", tree / "bin/lib/testqueue.py")   # the runner's test queue
        (tree / "tests").mkdir()
        (tree / "tests/__init__.py").write_text("")
        (tree / "tests/test_one.py").write_text(
            "import subprocess, unittest\n\nclass One(unittest.TestCase):\n"
            f"    def test_it(self):\n        {body}\n")
        return subprocess.run([str(tree / "bin/test")], capture_output=True, text=True, timeout=60)

    def test_an_agent_called_fails_the_run(self):
        r = self.run_tree('self.assertEqual(subprocess.run(["claude", "-p", "hi"]).returncode, 1)   # the fake')
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("a real agent was called", r.stderr)
        self.assertIn("claude -p hi |", r.stderr)
        r = self.run_tree('subprocess.run(["omp", "run"])')
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("omp run |", r.stderr)

    def test_no_call_passes_and_a_failure_keeps_its_code(self):
        self.assertEqual(self.run_tree("pass").returncode, 0)
        r = self.run_tree("self.fail()")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("a real agent was called", r.stderr)


if __name__ == "__main__":
    unittest.main()

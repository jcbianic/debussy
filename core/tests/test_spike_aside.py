"""tests/spike/aside_fork.py: the spike of SUP-10 (design § 9, tier 3), run by the Director on the live machine.
Here in the subprocess tier (tests/*.py), not tests/guildery/: it starts the script and a fake `claude` that sleeps.

Hermetic here: the script never meets a real `claude`. With none on PATH, or one whose --help has no --fork-session, it skips
(exit 77, « skip: … »); against a fake `claude` (this file's FAKE, a Python script that keeps transcripts under
CLAUDE_CONFIG_DIR/projects/<slug>/ as Claude Code does) it runs its checks: 0 when they all hold, 1 when the fork leaks into the
original transcript. Its report is runtime/spike/aside-report.json of GUILDERY_HOME (a throwaway home)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import ROOT

SCRIPT = ROOT / "core/tests/spike/aside_fork.py"

# A fake Claude Code: --help, a seed (--session-id), a resume (appends), a fork (--fork-session, --no-session-persistence:
# writes nothing). FAKE_MODE=notool: the --live resume answers at once, no Bash tool ever runs. FAKE_MODE=leak: the fork appends its question to the original transcript; FAKE_MODE=nologin: every
# call says it is not logged in. A resume with --tools Bash (--live) writes its prompt at once, its Bash tool_use 0.2 s later,
# then « runs » it 2 s; each fork appends to CLAUDE_CONFIG_DIR/forks whether that tool_use was in the transcript.
FAKE = r'''#!{python}
import json, os, re, sys
args = sys.argv[1:]
mode = os.environ.get("FAKE_MODE", "")
if "--help" in args:
    print("Usage: claude [options]\n  --resume <id>\n" + ("" if mode == "noflag" else "  --fork-session\n") + "  --no-session-persistence\n")
    sys.exit(0)
if "--version" in args:
    print("9.9.9 (Claude Code, fake)")
    sys.exit(0)
if mode == "nologin":
    print("Invalid API key · Please run /login", file=sys.stderr)
    sys.exit(1)
def opt(name):
    return args[args.index(name) + 1] if name in args else ""
q = sys.stdin.read()
folder = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "projects", re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()))
os.makedirs(folder, exist_ok=True)
sid = opt("--session-id") or opt("--resume")
path = os.path.join(folder, sid + ".jsonl")
def turn(text, answer):
    return json.dumps({{"type": "user", "message": {{"content": text}}}}) + "\n" + json.dumps({{"type": "assistant", "message": {{"content": answer}}}}) + "\n"
if opt("--session-id"):
    answer = "OK"
    with open(path, "a") as f:
        f.write(turn(q, answer))
else:
    before = open(path).read()
    word = re.search(r"PLUM-[0-9a-f]+", before).group(0)
    answer = "The code word is " + word + "."
    if "--fork-session" in args:
        with open(os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "forks"), "a") as f:
            f.write(("tool_use" if '"tool_use"' in before else "no tool_use") + "\n")
        if mode == "leak":
            with open(path, "a") as f:
                f.write(turn(q, answer))
    elif opt("--tools") == "Bash" and mode == "notool":
        answer = "DONE"
        with open(path, "a") as f:
            f.write(turn(q, answer))
    elif opt("--tools") == "Bash":
        import time
        with open(path, "a") as f:
            f.write(json.dumps({{"type": "user", "message": {{"content": q}}}}) + "\n")
        time.sleep(0.2)
        with open(path, "a") as f:
            f.write(json.dumps({{"type": "assistant", "message": {{"content": [{{"type": "tool_use", "name": "Bash",
                                                                               "input": {{"command": "sleep 40"}}}}]}}}}) + "\n")
        time.sleep(2)
        answer = "DONE"
        with open(path, "a") as f:
            f.write(json.dumps({{"type": "assistant", "message": {{"content": answer}}}}) + "\n")
    else:
        with open(path, "a") as f:
            f.write(turn(q, answer + " I saw no canary."))
model = opt("--model")
print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": answer, "session_id": sid,
                  "total_cost_usd": 0.00105, "num_turns": 1,
                  "modelUsage": {{model: {{"inputTokens": 1000, "outputTokens": 10, "cacheReadInputTokens": 0,
                                           "cacheCreationInputTokens": 0, "costUSD": 0.00105}}}}}}))
'''


class Spike(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="spike-aside-")).resolve()
        self.addCleanup(subprocess.run, ["rm", "-rf", str(self.tmp)])
        self.home, self.claude_dir, self.bin = self.tmp / "home", self.tmp / "claude", self.tmp / "bin"
        for d in (self.home, self.claude_dir, self.bin):
            d.mkdir()

    def fake(self, mode=""):
        p = self.bin / "claude"
        p.write_text(FAKE.format(python=sys.executable))
        p.chmod(0o755)
        self.mode = mode
        return p

    def run_spike(self, *args, path=None):
        env = {"PATH": str(self.bin) if path is None else path, "HOME": str(self.tmp), "GUILDERY_HOME": str(self.home),
               "CLAUDE_CONFIG_DIR": str(self.claude_dir), "FAKE_MODE": getattr(self, "mode", "")}
        p = subprocess.run([sys.executable, str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=60)
        return p.returncode, p.stdout, p.stderr

    def report(self):
        return json.loads((self.home / "runtime/spike/aside-report.json").read_text())

    def test_no_claude_on_path_skips(self):
        code, out, err = self.run_spike()
        self.assertEqual(code, 77, err)
        self.assertIn("skip: no claude", err)
        self.assertEqual(self.report()["status"], "skip")

    def test_a_claude_without_fork_session_skips(self):
        self.fake("noflag")
        code, _, err = self.run_spike()
        self.assertEqual(code, 77, err)
        self.assertIn("--fork-session", err)

    def test_a_claude_not_logged_in_skips(self):
        self.fake("nologin")
        code, _, err = self.run_spike()
        self.assertEqual(code, 77, err)
        self.assertIn("not logged in", err)

    def test_a_fork_that_leaves_the_original_alone_passes_every_check(self):
        self.fake()
        code, out, err = self.run_spike()
        self.assertEqual(code, 0, out + err)
        doc = json.loads(out)
        self.assertEqual(doc, self.report())
        self.assertEqual((doc["status"], doc["version"]), ("pass", "9.9.9 (Claude Code, fake)"))
        self.assertEqual({c["name"]: c["ok"] for c in doc["checks"]},
                         {"fork-answers": True, "original-unchanged": True, "cost": True, "original-resumable": True})

    def test_a_fork_that_writes_into_the_original_fails(self):
        self.fake("leak")
        code, out, err = self.run_spike()
        self.assertEqual(code, 1, out + err)
        checks = {c["name"]: c["ok"] for c in json.loads(out)["checks"]}
        self.assertFalse(checks["original-unchanged"])

    def test_live_forks_once_the_bash_tool_is_in_flight_not_on_the_prompt_s_own_words(self):
        self.fake()
        code, out, err = self.run_spike("--live")
        self.assertEqual(code, 0, out + err)
        self.assertTrue({c["name"]: c["ok"] for c in json.loads(out)["checks"]}["live"])
        self.assertEqual((self.claude_dir / "forks").read_text().splitlines()[-1], "tool_use")

    def test_live_fails_when_no_bash_tool_was_in_flight_at_the_fork(self):
        """Review 2, R5: the session ended without ever running its Bash tool; the fork that followed proves nothing live."""
        self.fake("notool")
        code, out, err = self.run_spike("--live")
        self.assertEqual(code, 1, out + err)
        [live] = [c for c in json.loads(out)["checks"] if c["name"] == "live"]
        self.assertFalse(live["ok"])
        self.assertEqual((live["bash_in_flight"], live["main_running"]), (False, False))
        self.assertEqual((self.claude_dir / "forks").read_text().splitlines()[-1], "no tool_use")

    def test_it_cleans_up_its_own_folders_only(self):
        self.fake()
        other = self.claude_dir / "projects/-someone-else"
        other.mkdir(parents=True)
        (other / "x.jsonl").write_text("{}\n")
        self.run_spike("--claude", str(self.bin / "claude"), path="")
        self.assertEqual([p.name for p in (self.claude_dir / "projects").iterdir()], ["-someone-else"])
        self.assertEqual([p.name for p in (self.home / "runtime/spike").iterdir()], ["aside-report.json"])


if __name__ == "__main__":
    unittest.main()

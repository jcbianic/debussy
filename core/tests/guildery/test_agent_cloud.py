"""agent_cloud: ClaudeCloud, the cloud adapter of the AgentRunner port: its launch under a pty, its send, its detached
watcher (`<control> cloud-watch <run>`), what `observe` reads, and the watcher's loop on a FakeGithub (no sleep, a
clock the test moves). `claude` is a stub script written here."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.agent_cloud import ClaudeCloud, CloudEnd  # noqa: E402
from guildery.repository.agent_runner import CloudError, Launch, Ref  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402

SID = "11111111-2222-3333-4444-555555555555"
T0 = 1_800_000_000.0


class _Branch:
    def __init__(self, cwd):
        self.cwd = cwd

    def read(self, *args):
        assert args == ("branch", "--show-current")
        return "build-1903"


def wait_for(cond, what, timeout=15):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if got := cond():
            return got
        time.sleep(0.02)
    raise AssertionError(f"timed out: {what}")


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.logs = self.tmp / "logs"
        self.stub = self.tmp / "claude-stub"
        self.control = self.tmp / "control"
        self.control.write_text('#!/bin/sh\nd=$(dirname "$0")\nprintf "%s %s %s\\n" "$*" "$GUILDERY_SESSION_ID" "$GUILDERY_RUN_ID" >> "$d/calls"\n'
                                'exec sleep 30\n')
        self.control.chmod(0o755)
        self.now = T0
        self.slept = []
        self.github = FakeGithub("acme/product")
        self.cloud = self.make()
        self.refs = []
        self.addCleanup(self.settle)

    def settle(self):
        """The watchers this test started are stopped and waited for."""
        for r in self.refs:
            self.cloud.kill(r)
        for r in self.refs:
            wait_for(lambda: not self.cloud.observe(r).alive, "a watcher outlived its test")

    def make(self, **kw):
        return ClaudeCloud(self.logs, self.github, "acme/product", **{
            "claude": str(self.stub), "control": [str(self.control)], "poll_s": 60, "timeout_s": 600,
            "git": _Branch, "clock": lambda: self.now, "sleep": self.sleep, **kw})

    def sleep(self, s):
        self.slept.append(s)
        self.now += s

    def stub_writes(self, body: str):
        self.stub.write_text("#!/bin/sh\n" + body)
        self.stub.chmod(0o755)

    def launch(self, run="run-1", text="the task") -> Launch:
        prompt = self.tmp / f"{run}.md"
        prompt.write_text(text)
        return Launch(SID, run, prompt, str(self.tmp), "m", "/h")

    def calls(self):
        path = self.tmp / "calls"
        return wait_for(lambda: path.exists() and path.read_text().splitlines(), "the watcher was not started")


class Launching(Case):
    def test_a_launch_starts_the_cloud_session_and_detaches_its_watcher(self):
        self.stub_writes("printf 'View: https://claude.ai/code/session_01Abc?from=cli\\r\\n'\n")
        ref = self.cloud.launch(self.launch())
        self.refs.append(ref)
        self.assertEqual((ref.run, ref.session), ("run-1", "session_01Abc"))
        self.assertEqual(self.calls(), [f"cloud-watch run-1 {SID} run-1"])
        ev = self.cloud.observe(ref)
        self.assertTrue(ev.alive)
        self.assertIsNone(ev.exit_code)
        self.assertEqual((ev.session, ev.summary.result), ("session_01Abc", "En cloud : https://claude.ai/code/session_01Abc"))
        self.cloud.kill(ref)
        wait_for(lambda: not self.cloud.observe(ref).alive, "the watcher outlived its kill")

    def test_a_launch_without_a_session_url_is_refused_and_starts_no_watcher(self):
        self.stub_writes("echo 'Error: cloud sessions are not enabled'\nexit 1\n")
        with self.assertRaises(CloudError) as c:
            self.cloud.launch(self.launch())
        self.assertEqual(c.exception.why, "no cloud session URL in the CLI's output")
        self.assertIn("cloud sessions are not enabled", (self.logs / "run-1.err").read_text())
        self.assertFalse((self.tmp / "calls").exists())

    def test_an_untrusted_folder_and_an_oversized_prompt_are_refused(self):
        self.stub_writes("echo 'Do you trust this folder?'\nsleep 5\n")
        with self.assertRaises(CloudError) as c:
            self.cloud.launch(self.launch())
        self.assertIn("not a folder Claude Code trusts", c.exception.why)
        with self.assertRaises(CloudError) as c:
            self.cloud.launch(self.launch(text="x" * 120_001))
        self.assertIn("over the 120 kB", c.exception.why)

    def test_without_a_control_argv_nothing_is_started(self):
        self.stub_writes("touch \"$(dirname \"$0\")/ran\"\n")
        with self.assertRaises(CloudError):
            self.make(control=None).launch(self.launch())
        self.assertFalse((self.tmp / "ran").exists())

    def test_send_queues_the_prompt_into_the_session_and_watches_the_new_run(self):
        self.stub_writes('d=$(dirname "$0")\nprintf "%s\\n" "$@" > "$d/argv"\ncat > "$d/stdin"\necho \'{"ok":true,"session_id":"s"}\'\n')
        ref = self.cloud.send("session_01X", self.launch("run-2", "hello"))
        self.refs.append(ref)
        self.assertEqual((self.tmp / "argv").read_text().split(), ["-p", "--cloud", "session_01X", "--output-format", "json"])
        self.assertEqual((self.tmp / "stdin").read_text(), "hello")
        self.assertEqual((ref.run, ref.session), ("run-2", "session_01X"))
        self.assertEqual(self.calls(), [f"cloud-watch run-2 {SID} run-2"])

    def test_a_send_not_taken_is_refused_with_what_the_cli_said(self):
        self.stub_writes('cat > /dev/null\necho "Error: not logged in" >&2\nexit 1\n')
        with self.assertRaises(CloudError) as c:
            self.cloud.send("session_01X", self.launch())
        self.assertIn("message not sent: Error: not logged in", c.exception.why)


class Watching(Case):
    PULLS = "repos/acme/product/pulls?head=acme:build-1903&state=open"

    def started(self, run="run-1"):
        """A run as launch leaves it (its state written; no watcher process: the test runs the loop itself)."""
        self.logs.mkdir(parents=True, exist_ok=True)
        (self.logs / f"{run}.cloud.json").write_text(json.dumps(
            {"session": "session_01Abc", "url": "https://claude.ai/code/session_01Abc", "branch": "build-1903", "started": T0, "cwd": "/w"}))
        return Ref(run, None, "session_01Abc")

    def test_a_ready_draft_pr_ends_the_run_done_and_is_taken_out_of_draft(self):
        ref = self.started()
        self.github = FakeGithub("acme/product", prs=[{"number": 12}], rest={self.PULLS: []})
        later = [{"number": 12, "draft": True, "labels": [{"name": "pr:ready-for-review"}]}]
        self.sleep = lambda s: (self.slept.append(s), self.github.rest.__setitem__(self.PULLS, later))   # the PR comes after one poll
        self.cloud = self.make()
        self.github.rest["repos/acme/product/issues/12/comments?since=2027-01-15T08:00:00Z&per_page=100"] = []
        end = self.cloud.watch("run-1")
        self.assertEqual(end, CloudEnd("done", "PR #12 prête (pr:ready-for-review)", "12", True, "build-1903",
                                       "https://claude.ai/code/session_01Abc"))
        self.assertEqual(self.slept, [60])
        self.assertIn(("ready", 12), self.github.calls)
        ev = self.cloud.observe(ref)
        self.assertEqual((ev.alive, ev.exit_code, ev.summary.result, ev.last_event), (False, 0, end.result, "result"))

    def test_a_blocked_comment_on_the_issue_ends_it_done_with_its_text(self):
        self.started()
        self.github.rest[self.PULLS] = []
        self.github.rest["repos/acme/product/issues/7/comments?since=2027-01-15T08:00:00Z&per_page=100"] = [
            {"body": "progress"}, {"body": "  BLOCKED: the API key is missing"}]
        end = self.cloud.watch("run-1", issue="7")
        self.assertEqual((end.status, end.result, end.ready), ("done", "  BLOCKED: the API key is missing", False))

    def test_nothing_before_the_timeout_fails_it_and_gh_errors_only_wait(self):
        ref = self.started()   # no rest answer at all: every read is a GithubError
        end = self.cloud.watch("run-1")
        self.assertEqual(end.status, "failed")
        self.assertIn("Aucune PR prête ni BLOCKED après 10 min", end.result)
        self.assertEqual(self.slept, [60] * 10)
        ev = self.cloud.observe(ref)
        self.assertEqual((ev.exit_code, ev.summary.error), (1, True))


if __name__ == "__main__":
    unittest.main()

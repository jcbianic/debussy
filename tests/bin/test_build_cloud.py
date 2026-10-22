"""Builders in Claude Code's cloud (proposal 2026-10-22-d3): with
operating/workers.json build.where = cloud, bin/build pushes the builder's
branch and `bin/guildery spawn --cloud` starts `claude --cloud` from its
worktree, under a pty (the CLI refuses without one); the record is a running
chantier whose watcher ends it on GitHub: the branch's PR labelled
pr:ready-for-review (done, taken out of draft), a BLOCKED comment on the issue
(done), or nothing before CLOUD_TIMEOUT_S (failed). `tell` queues into the
cloud session, a resume is refused, the spawn gap doesn't hold it; absent or
`local`, the builder runs on the machine as before. A fake `claude` (a TTY or
nothing, like the real one) and a fake `gh` (REST answers from fixture files,
through jq) stand in for the network."""
import json
import os
import signal
import subprocess
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

from tests.support import ROOT, tmp_home
from tests.test_doctor import farm

SID = "session_01FakeAbc123"
CLAUDE = r'''#!/bin/bash
d=$FAKE_DIR
if [ "${1:-}" = -p ]; then
  printf '%s\n' "$@" > "$d/tell.args"; cat > "$d/tell.stdin"
  printf '{"ok":true,"session_id":"%s","url":"https://claude.ai/code/%s?from=cli&m=0"}\n' "$3" "$3"; exit 0
fi
[ -t 0 ] && [ -t 1 ] || { echo "Error: --cloud requires an interactive terminal." >&2; exit 1; }
pwd > "$d/launch.cwd"; printf '%s' "$1" > "$d/launch.flag"; printf '%s' "$2" > "$d/launch.prompt"
[ -z "${FAKE_NO_URL:-}" ] || { echo "Error: cloud sessions are not enabled"; exit 1; }
printf '\033[2mCreated cloud session: x\033[0m\r\nView: https://claude.ai/code/%s?from=cli&m=0\r\nResume with: claude --teleport %s\r\n' "$FAKE_SID" "$FAKE_SID"
'''
GH = r'''#!/bin/bash
printf '%s\n' "$*" >> "$FAKE_DIR/gh.calls"
if [ "${1:-}" = api ]; then
  path=$2; shift 2; filter=.
  while [ $# -gt 0 ]; do case $1 in --jq) filter=$2; shift 2 ;; *) shift ;; esac; done
  case $path in
    */pulls\?*) f=$FAKE_DIR/pulls.json ;;
    */comments\?*) f=$FAKE_DIR/comments.json ;;
    *) exit 1 ;;
  esac
  [ -f "$f" ] || { echo '[]' | jq -r "$filter"; exit; }
  jq -r "$filter" "$f"; exit
fi
exit 0
'''


class Cloud(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        self.fake = h / "fake"
        self.fake.mkdir()
        self.path = farm(h / "path", {"omp", "curl", "gh", "claude"})
        for name, body in (("claude", CLAUDE), ("gh", GH)):
            (self.path / name).write_text(body)
            (self.path / name).chmod(0o755)
        (self.path / "omp").write_text(f'#!/bin/sh\necho "$*" >> "{self.fake}/omp.calls"\n')
        (self.path / "omp").chmod(0o755)
        (h / "operating/prompts").mkdir(parents=True)
        (h / "operating/prompts/builder.md").write_text((ROOT / "operating/prompts/builder.md").read_text())
        (h / "norms").mkdir()
        (h / "norms/L5-quality.md").write_text("# L5 marker-of-the-norms\n")
        # inklyne: a bare origin with main, the checkout bin/build works from.
        self.origin, self.inklyne = h / "origin.git", h / "inklyne"
        self.git(h, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.git(h, "clone", "-q", str(self.origin), str(self.inklyne))
        (self.inklyne / "README").write_text("inklyne\n")
        self.git(self.inklyne, "add", "README")
        self.git(self.inklyne, "commit", "-qm", "init")
        self.git(self.inklyne, "push", "-q", "origin", "main")
        self.env = {**os.environ, "GUILDERY_HOME": str(h), "SECRETS_FILE": str(h / "no-secrets.env"),
                    "GUILDERY_CACHE": str(h / "cache"), "CLAUDE_CREDENTIALS": str(h / "none.json"),
                    "PI_CODING_AGENT_DIR": str(h / "omp"), "TZ": "UTC", "PATH": str(self.path),
                    "INKLYNE_DIR": str(self.inklyne), "INKLYNE_REPO": "o/inklyne",
                    "FAKE_DIR": str(self.fake), "FAKE_SID": SID,
                    "CLOUD_POLL_S": "0.2", "CLOUD_TIMEOUT_S": "3600",
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                    "GIT_COMMITTER_EMAIL": "t@t"}
        self.env.pop("GUILDERY_SESSION_ID", None)
        self.addCleanup(self.stop_watchers)

    def git(self, cwd: Path, *args) -> str:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True,
                              env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}).stdout.strip()

    def stop_watchers(self):
        for f in (self.home / "runtime/sessions").glob("*.json"):
            pid = json.loads(f.read_text()).get("pid")
            if pid:
                try:
                    os.killpg(pid, signal.SIGTERM)
                except (ProcessLookupError, PermissionError):
                    pass
        time.sleep(0.3)

    def run_bin(self, *argv, env=None, timeout=60):
        return subprocess.run([str(ROOT / "bin" / argv[0]), *argv[1:]], capture_output=True, text=True,
                              env=env or self.env, timeout=timeout)

    def rec(self, sid: str) -> dict:
        return json.loads((self.home / "runtime/sessions" / f"{sid}.json").read_text())

    def wait_status(self, sid: str, timeout=20) -> dict:
        for _ in range(int(timeout * 10)):
            r = self.rec(sid)
            if r["status"] != "running":
                return r
            time.sleep(0.1)
        self.fail(f"still running: {r}")

    def workers(self, where):
        (self.home / "operating/workers.json").write_text(json.dumps({"pool": 6, "improve": 1, "build": {"where": where}}))

    def build(self, *extra):
        return self.run_bin("build", "7", "7-fix-thing", "frontend-dev", "--release", "auto/2026-10-26",
                            "--force-unknown", *extra)

    def checkout(self, branch: str) -> Path:
        """A worktree of inklyne on `branch`, pushed: what bin/build hands spawn --cloud."""
        wt = self.home / "wt"
        self.git(self.inklyne, "worktree", "add", "-q", "-b", branch, str(wt), "main")
        self.git(wt, "push", "-q", "origin", branch)
        return wt

    def spawn_cloud(self, cwd: Path, *extra, env=None):
        return self.run_bin("guildery", "spawn", "build-7", "--item", "issue-7", "--cwd", str(cwd), "--cloud",
                            "--force-unknown", *extra, "--", "Build #7", env=env)

    def test_build_cloud_pushes_launches_records_and_ends_on_ready_label(self):
        self.workers("cloud")
        r = self.build()
        self.assertEqual(r.returncode, 0, r.stderr)
        sid = r.stdout.strip().splitlines()[-1]
        wt = self.inklyne / ".claude/worktrees/7-fix-thing"
        # The branch is on GitHub at the worktree's head, cut from the auto branch.
        self.assertEqual(self.git(self.origin, "rev-parse", "refs/heads/7-fix-thing"), self.git(wt, "rev-parse", "HEAD"))
        self.assertEqual(self.git(self.origin, "rev-parse", "refs/heads/7-fix-thing"),
                         self.git(self.origin, "rev-parse", "refs/heads/auto/2026-10-26"))
        # claude --cloud ran under a TTY from the worktree, the whole prompt as its task.
        self.assertEqual((self.fake / "launch.cwd").read_text().strip(), str(wt))
        self.assertEqual((self.fake / "launch.flag").read_text(), "--cloud")
        prompt = (self.fake / "launch.prompt").read_text()
        self.assertTrue(prompt.startswith("Build inklyne #7 on 7-fix-thing (frontend-dev)"))
        self.assertIn("## En cloud", prompt)
        self.assertIn("- Where: **cloud**", prompt)
        self.assertIn("marker-of-the-norms", prompt)
        self.assertFalse((self.fake / "omp.calls").exists())
        rec = self.rec(sid)
        self.assertEqual((rec["agent"], rec["status"], rec["worker"], rec["session"], rec["branch"], rec["where"]),
                         ("claude-cloud", "running", True, SID, "7-fix-thing", "cloud"))
        self.assertEqual(rec["cloud_url"], f"https://claude.ai/code/{SID}")
        self.assertIsNone(rec["budget_usd"])
        self.assertNotIn("effort", rec)
        ps = self.run_bin("guildery", "ps", "--workers")
        self.assertIn(sid[:8], ps.stdout)
        # The PR labelled ready: the record ends done, the PR leaves draft (REST can't in the cloud).
        (self.fake / "pulls.json").write_text(json.dumps(
            [{"number": 12, "draft": True, "labels": [{"name": "auto"}, {"name": "pr:ready-for-review"}]}]))
        rec = self.wait_status(sid)
        self.assertEqual(rec["status"], "done")
        self.assertIn("PR #12", rec["result"])
        calls = (self.fake / "gh.calls").read_text()
        self.assertIn("pulls?head=o:7-fix-thing&state=open", calls)
        self.assertIn("pr ready 12 -R o/inklyne", calls)

    def test_label_missing_keeps_running(self):
        """A PR without the label is still work in progress: the record runs on."""
        wt = self.checkout("7-fix-thing")
        (self.fake / "pulls.json").write_text(json.dumps([{"number": 12, "draft": True, "labels": [{"name": "pr:in-progress"}]}]))
        r = self.spawn_cloud(wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        sid = r.stdout.strip()
        time.sleep(1.5)
        self.assertEqual(self.rec(sid)["status"], "running")
        self.assertNotIn("pr ready", (self.fake / "gh.calls").read_text())

    def test_blocked_comment_ends_done_with_its_text(self):
        wt = self.checkout("7-fix-thing")
        r = self.spawn_cloud(wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        sid = r.stdout.strip()
        (self.fake / "comments.json").write_text(json.dumps([
            {"body": "Scope noted.\n<!-- guildery -->"},
            {"body": "BLOCKED: the fix needs a migration.\nDone: tests.\n<!-- guildery -->"}]))
        rec = self.wait_status(sid)
        self.assertEqual(rec["status"], "done")
        self.assertTrue(rec["result"].startswith("BLOCKED: the fix needs a migration."), rec["result"])
        since = datetime.fromisoformat(rec["started_at"]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertIn(f"issues/7/comments?since={since}", (self.fake / "gh.calls").read_text())

    def test_no_ready_pr_after_timeout_fails(self):
        wt = self.checkout("7-fix-thing")
        r = self.spawn_cloud(wt, env={**self.env, "CLOUD_TIMEOUT_S": "1"})
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.wait_status(r.stdout.strip())
        self.assertEqual(rec["status"], "failed")
        self.assertIn(f"https://claude.ai/code/{SID}", rec["result"])

    def test_tell_queues_into_the_cloud_session_and_resume_is_refused(self):
        wt = self.checkout("7-fix-thing")
        sid = self.spawn_cloud(wt).stdout.strip()
        r = self.run_bin("guildery", "tell", sid, "--", "Rebase sur la release, puis repousse.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), f"queued {SID}")
        self.assertEqual((self.fake / "tell.args").read_text().split(), ["-p", "--cloud", SID, "--output-format", "json"])
        self.assertIn("Rebase sur la release, puis repousse.", (self.fake / "tell.stdin").read_text())
        self.assertEqual(len(list((self.home / "runtime/tell" / SID / "sent").glob("*.md"))), 1)
        r = self.run_bin("guildery", "spawn", "build-7", "--resume", sid, "--force", "--force-unknown", "--", "go on")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn(f"guildery tell {sid}", r.stderr)
        self.assertFalse((self.fake / "omp.calls").exists())

    def test_not_held_by_the_spawn_gap(self):
        """A chantier started a second ago holds a local one (SPAWN_GAP_S), not a cloud one."""
        wt = self.checkout("7-fix-thing")
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        (self.home / "runtime/sessions/0000aaaa-0000-4000-8000-000000000000.json").write_text(json.dumps(
            {"id": "0000aaaa-0000-4000-8000-000000000000", "role": "build-6", "status": "done", "worker": True,
             "started_at": now}))
        local = self.run_bin("guildery", "spawn", "build-8", "--cwd", str(wt), "--force-unknown", "--", "x")
        self.assertEqual(local.returncode, 3, local.stderr)
        self.assertIn("SPAWN_GAP_S", local.stderr)
        r = self.spawn_cloud(wt)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_launch_without_session_fails_the_record(self):
        wt = self.checkout("7-fix-thing")
        r = self.spawn_cloud(wt, env={**self.env, "FAKE_NO_URL": "1"})
        self.assertEqual(r.returncode, 1)
        self.assertIn("claude --cloud started no session", r.stderr)
        [f] = (self.home / "runtime/sessions").glob("*.json")
        rec = json.loads(f.read_text())
        self.assertEqual(rec["status"], "failed")
        self.assertIn("cloud sessions are not enabled", rec["result"])

    def test_local_where_runs_on_the_machine(self):
        """build.where local (the way back) or absent: omp on the machine, no claude --cloud, no push."""
        for where in ("local", None):
            with self.subTest(where=where):
                if where:
                    self.workers(where)
                branch = f"7-fix-{where or 'absent'}"
                r = self.run_bin("build", "7", branch, "frontend-dev", "--release", "auto/2026-10-26",
                                 "--force", "--force-unknown")
                self.assertEqual(r.returncode, 0, r.stderr)
                rec = self.wait_status(r.stdout.strip().splitlines()[-1])
                self.assertEqual(rec["agent"], "omp")
                self.assertFalse((self.fake / "launch.prompt").exists())
                self.assertEqual(self.git(self.origin, "branch", "--list", branch), "")


if __name__ == "__main__":
    unittest.main()

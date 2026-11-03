"""Builders in Claude Code's cloud (proposal 2026-10-22-d3): with
operating/workers.json build.where = cloud, bin/build pushes the builder's
branch and `bin/guildery spawn --cloud` starts `claude --cloud` from its
worktree, under a pty (the CLI refuses without one); the record is a running
chantier whose watcher ends it on GitHub: the branch's PR labelled
pr:ready-for-review (done, taken out of draft), a BLOCKED comment on the issue
(done), or nothing before CLOUD_TIMEOUT_S (failed). `tell` queues into the
cloud session, a resume is refused, the spawn gap doesn't hold it; absent or
`local`, the builder runs on the machine as before (`claude -p`, proposal
2026-10-31-d14). A fake `claude` (a TTY or nothing, like the real one; `-p`
without --cloud: a local session, its arguments kept) and a fake `gh` (REST
answers from fixture files, through jq) stand in for the network.
A closed record may leave its cloud session alive (Security, 2026-10-22): at
`stop` and at the timeout the governor gets the URL to archive, and the branch
is not started again in the cloud until `guildery archived`; a session that
reported its end (ready, BLOCKED) holds nothing. The environment's push guard
(operating/cloud-env-setup.sh, its `# >>> push guard` block run as is with a
throwaway system config) refuses real pushes to main, release/* and auto/*.
The cloud session commits on origin only: before the review (the watcher on a
ready PR, bin/pr-review) the worktree, left at the launch commit, follows
origin/<branch>, fast-forward only (improve-2026-10-23-g1); diverged, refused
and untouched; ahead (a local builder's unpushed commits), left as is."""
import json
import os
import signal
import subprocess
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

from tests import gitfix
from tests.support import ROOT, tmp_home
from tests.test_doctor import farm

SID = "session_01FakeAbc123"
CLAUDE = r'''#!/bin/bash
d=$FAKE_DIR
if [ "${1:-}" = -p ] && [ "${2:-}" = --cloud ]; then
  printf '%s\n' "$@" > "$d/tell.args"; cat > "$d/tell.stdin"
  printf '{"ok":true,"session_id":"%s","url":"https://claude.ai/code/%s?from=cli&m=0"}\n' "$3" "$3"; exit 0
fi
[ "${1:-}" != -p ] || { printf '%s\n' "$@" >> "$d/local.args"; cat > /dev/null; exit 0; }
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
case " $* " in *" pr view "*) [ ! -f "$FAKE_DIR/pr-view" ] || { cat "$FAKE_DIR/pr-view"; exit 0; } ;; esac
# pr list --head <branch>: the open PRs heads.json gives that branch; gh-list-fails: gh failing.
case " $* " in *" pr list "*)
  [ ! -f "$FAKE_DIR/gh-list-fails" ] || exit 1
  [ -f "$FAKE_DIR/heads.json" ] || exit 0
  head="" filter=.
  while [ $# -gt 0 ]; do case $1 in --head) head=$2; shift 2 ;; --jq) filter=$2; shift 2 ;; *) shift ;; esac; done
  jq -r --arg h "$head" ".[\$h] // [] | $filter" "$FAKE_DIR/heads.json"; exit ;;
esac
exit 0
'''


def _alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def _build_stubs(d: Path):
    """The PATH the builds run with, made once: today's executables but omp, curl, gh and claude, then the fake claude and gh."""
    path = farm(d / "path", {"omp", "curl", "gh", "claude"})
    for name, body in (("claude", CLAUDE), ("gh", GH)):
        (path / name).write_text(body)
        (path / name).chmod(0o755)


def _build_origin(d: Path):
    """inklyne: a bare origin with main, and the checkout bin/build works from."""
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}

    def git(cwd, *args):
        subprocess.run(["git", *gitfix.NO_HOOKS, "-C", str(cwd), *args], capture_output=True, text=True, check=True, env=env)
    git(d, "init", "-q", "--bare", "-b", "main", str(d / "origin.git"))
    git(d, "clone", "-q", str(d / "origin.git"), str(d / "inklyne"))
    (d / "inklyne/README").write_text("inklyne\n")
    git(d / "inklyne", "add", "README")
    git(d / "inklyne", "commit", "-qm", "init")
    git(d / "inklyne", "push", "-q", "origin", "main")


class Cloud(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        self.fake = h / "fake"
        self.fake.mkdir()
        self.path = gitfix.template("cloud-path", _build_stubs) / "path"   # shared: no test writes in it
        (h / "operating/prompts").mkdir(parents=True)
        for p in ("builder.md", "reviewer.md"):
            (h / "operating/prompts" / p).write_text((ROOT / "operating/prompts" / p).read_text())
        (h / "norms").mkdir()
        (h / "norms/L5-quality.md").write_text("# L5 marker-of-the-norms\n")
        # inklyne: a bare origin with main, the checkout bin/build works from.
        self.origin, self.inklyne = h / "origin.git", h / "inklyne"
        gitfix.clone_tree(gitfix.template("cloud-origin", _build_origin), h)
        self.env = {**os.environ, "GUILDERY_HOME": str(h), "SECRETS_FILE": str(h / "no-secrets.env"),
                    "GUILDERY_CACHE": str(h / "cache"), "CLAUDE_CREDENTIALS": str(h / "none.json"),
                    "PI_CODING_AGENT_DIR": str(h / "omp"), "TZ": "UTC", "PATH": str(self.path),
                    "INKLYNE_DIR": str(self.inklyne), "INKLYNE_REPO": "o/inklyne",
                    "FAKE_DIR": str(self.fake), "FAKE_SID": SID,
                    "CLOUD_POLL_S": "0.05", "CLOUD_TIMEOUT_S": "3600",
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                    "GIT_COMMITTER_EMAIL": "t@t"}
        self.env.pop("GUILDERY_SESSION_ID", None)
        self.addCleanup(self.stop_watchers)

    def git(self, cwd: Path, *args) -> str:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True,
                              env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}).stdout.strip()

    def stop_watchers(self):
        pids = []
        for f in (self.home / "runtime/sessions").glob("*.json"):
            pid = json.loads(f.read_text()).get("pid")
            if pid:
                try:
                    os.killpg(pid, signal.SIGTERM)
                    pids.append(pid)
                except (ProcessLookupError, PermissionError):
                    pass
        for _ in range(100):   # gone, not a fixed pause (a zombie answers too: they are the test's children's, reaped by init)
            pids = [p for p in pids if _alive(p)]
            if not pids:
                break
            time.sleep(0.01)

    def run_bin(self, *argv, env=None, timeout=60):
        return subprocess.run([str(ROOT / "bin" / argv[0]), *argv[1:]], capture_output=True, text=True,
                              env=env or self.env, timeout=timeout)

    def rec(self, sid: str) -> dict:
        return json.loads((self.home / "runtime/sessions" / f"{sid}.json").read_text())

    def wait_status(self, sid: str, timeout=20) -> dict:
        for _ in range(int(timeout * 50)):
            r = self.rec(sid)
            if r["status"] != "running":
                return r
            time.sleep(0.02)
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
        self.assertEqual((self.fake / "launch.cwd").read_text().strip(), str(wt.resolve()))   # the shell's pwd: real path (/private/var on macOS)
        self.assertEqual((self.fake / "launch.flag").read_text(), "--cloud")
        prompt = (self.fake / "launch.prompt").read_text()
        self.assertTrue(prompt.startswith("Build inklyne #7 on 7-fix-thing (frontend-dev)"))
        self.assertIn("## En cloud", prompt)
        self.assertIn("- Where: **cloud**", prompt)
        self.assertIn("marker-of-the-norms", prompt)
        self.assertFalse((self.fake / "local.args").exists())   # no session on the machine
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
        calls = self.fake / "gh.calls"
        end = time.monotonic() + 30   # the watch looked at the PR: its gh call is journaled
        while not (calls.exists() and "pulls?head=o:7-fix-thing" in calls.read_text()) and time.monotonic() < end:
            time.sleep(0.05)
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
        # It reported its end: its branch may be started again, and nobody was mailed.
        self.assertEqual(self.spawn_cloud(wt).returncode, 0)
        self.assertEqual(self.mails(), [])

    def test_no_ready_pr_after_timeout_fails(self):
        wt = self.checkout("7-fix-thing")
        r = self.spawn_cloud(wt, env={**self.env, "CLOUD_TIMEOUT_S": "1"})
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.wait_status(r.stdout.strip())
        self.assertEqual(rec["status"], "failed")
        self.assertIn(f"https://claude.ai/code/{SID}", rec["result"])
        for _ in range(50):   # the watcher writes it just after the record's end
            if self.mails():
                break
            time.sleep(0.1)
        [mail] = self.mails()
        self.assertIn("délai de 0 min", mail)
        self.assertIn(f"à archiver sur claude.ai/code, https://claude.ai/code/{SID}", mail)
        self.assertIn(f"bin/guildery archived {r.stdout.strip()[:8]}", mail)

    def mails(self) -> list:
        return [p.read_text() for p in sorted((self.home / "runtime/mailboxes/governor").glob("*-cloud-open-*.md"))]

    def test_stop_tells_the_url_to_archive_and_holds_the_branch_until_archived(self):
        wt = self.checkout("7-fix-thing")
        sid = self.spawn_cloud(wt).stdout.strip()
        again = self.spawn_cloud(wt)   # its session is running
        self.assertEqual(again.returncode, 4, again.stderr)
        self.assertIn(f"the cloud session of record {sid[:8]} may still live", again.stderr)
        r = self.run_bin("guildery", "stop", sid)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), f"stopped {sid}")
        self.assertIn("son enregistrement est fermé (arrêtée par stop), pas la session", r.stderr)
        self.assertIn(f"https://claude.ai/code/{SID}", r.stderr)
        [mail] = self.mails()
        self.assertIn("from: cloud", mail)
        self.assertIn("Seul l'archivage la coupe", mail)
        self.assertEqual(self.rec(sid)["status"], "stopped")
        again = self.spawn_cloud(wt)   # stopped here, maybe alive there
        self.assertEqual(again.returncode, 4, again.stderr)
        self.assertIn(f"guildery archived {sid[:8]}", again.stderr)
        self.assertEqual(len(list((self.home / "runtime/sessions").glob("*.json"))), 1)
        r = self.run_bin("guildery", "archived", sid)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, f"archived {sid}"))
        self.assertEqual(self.spawn_cloud(wt).returncode, 0)

    def test_a_tell_holds_the_branch_again(self):
        """A session that ended BLOCKED and is told to go on works again, unwatched: its branch is held."""
        wt = self.checkout("7-fix-thing")
        sid = self.spawn_cloud(wt).stdout.strip()
        (self.fake / "comments.json").write_text(json.dumps([{"body": "BLOCKED: needs a decision"}]))
        self.wait_status(sid)
        self.run_bin("guildery", "tell", sid, "--", "Décision : option A, continue.")
        (self.fake / "comments.json").unlink()
        again = self.spawn_cloud(wt)
        self.assertEqual(again.returncode, 4, again.stderr)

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
        self.assertFalse((self.fake / "local.args").exists())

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
        """build.where local (the way back) or absent: claude -p on the machine, no claude --cloud, no push."""
        for where in ("local", None):
            with self.subTest(where=where):
                if where:
                    self.workers(where)
                branch = f"7-fix-{where or 'absent'}"
                r = self.run_bin("build", "7", branch, "frontend-dev", "--release", "auto/2026-10-26",
                                 "--force", "--force-unknown")
                self.assertEqual(r.returncode, 0, r.stderr)
                rec = self.wait_status(r.stdout.strip().splitlines()[-1])
                self.assertEqual(rec["agent"], "claude")
                self.assertFalse((self.fake / "launch.prompt").exists())
                self.assertNotIn("--cloud", (self.fake / "local.args").read_text().splitlines())
                self.assertEqual(self.git(self.origin, "branch", "--list", branch), "")

    def cloud_push(self, branch: str, name: str) -> str:
        """A commit on origin/<branch> from another clone, as the cloud session pushes it."""
        c = self.home / "cloud"
        if not c.exists():
            self.git(self.home, "clone", "-q", "-b", branch, str(self.origin), str(c))
        (c / name).write_text("cloud\n")
        self.git(c, "add", name)
        self.git(c, "commit", "-qm", f"cloud {name}")
        self.git(c, "push", "-q", "origin", branch)
        return self.git(c, "rev-parse", "HEAD")

    def local_commit(self, wt: Path, name: str) -> str:
        (wt / name).write_text("local\n")
        self.git(wt, "add", name)
        self.git(wt, "commit", "-qm", f"local {name}")
        return self.git(wt, "rev-parse", "HEAD")

    def test_ready_pr_brings_the_worktree_to_what_the_cloud_pushed(self):
        """The review and the verify queue read the worktree: at origin's head once the PR is ready."""
        wt = self.checkout("7-fix-thing")
        launch = self.git(wt, "rev-parse", "HEAD")
        sid = self.spawn_cloud(wt).stdout.strip()
        head = self.cloud_push("7-fix-thing", "fix.txt")
        (self.fake / "pulls.json").write_text(json.dumps(
            [{"number": 12, "draft": False, "labels": [{"name": "pr:ready-for-review"}]}]))
        self.assertEqual(self.wait_status(sid)["status"], "done")
        for _ in range(50):   # the watcher follows origin just after the record's end
            if self.git(wt, "rev-parse", "HEAD") != launch:
                break
            time.sleep(0.1)
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), head)

    def review_worktree(self, branch: str, base: str = "main") -> Path:
        """A builder's worktree where bin/pr-review looks for it, its branch and base pushed; PR #12 is on it."""
        wt = self.inklyne / ".claude/worktrees" / branch
        self.git(self.inklyne, "worktree", "add", "-q", "-b", branch, str(wt), "main")
        self.git(wt, "push", "-q", "origin", branch, f"main:refs/heads/{base}")
        (self.fake / "pr-view").write_text(json.dumps({"headRefName": branch, "baseRefName": base}))
        return wt

    def test_review_refuses_a_diverged_worktree_untouched(self):
        wt = self.review_worktree("7-fix-thing")
        mine = self.local_commit(wt, "mine.txt")
        self.cloud_push("7-fix-thing", "theirs.txt")
        r = self.run_bin("pr-review", "12", "--force", "--force-unknown")
        self.assertEqual(r.returncode, 5, r.stderr)
        self.assertIn("7-fix-thing: the worktree and origin/7-fix-thing have diverged: not reviewed", r.stderr)
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), mine)
        self.assertEqual(self.git(wt, "status", "--porcelain"), "")
        self.assertEqual(list((self.home / "runtime/sessions").glob("*.json")), [])

    def test_review_leaves_a_worktree_ahead_of_origin(self):
        """A local builder's commits not pushed yet: no refusal, nothing moved."""
        wt = self.review_worktree("7-fix-thing")
        mine = self.local_commit(wt, "mine.txt")
        r = self.run_bin("pr-review", "12", "--force", "--force-unknown")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), mine)
        self.assertEqual(self.rec(r.stdout.strip().splitlines()[-1])["role"], "review-12")

    def review_prompt(self, r) -> str:
        self.assertEqual(r.returncode, 0, r.stderr)
        return (self.home / "runtime/sessions" / f"{r.stdout.strip().splitlines()[-1]}.prompt.md").read_text()

    def test_review_of_a_stack_floor_marks_it_and_says_so(self):
        """Base = the head of open PR #11: the prompt's This run says so, the marker holds #11."""
        self.review_worktree("7-fix-thing", "6-below")
        (self.fake / "heads.json").write_text(json.dumps({"6-below": [{"number": 11}]}))
        prompt = self.review_prompt(self.run_bin("pr-review", "12", "--force", "--force-unknown"))
        self.assertIn("- Stack floor: base 6-below is the head of open PR #11\n", prompt)
        self.assertEqual((self.home / "runtime/review-floor/pr12").read_text().strip(), "11")

    def test_a_release_or_auto_base_is_no_floor_and_clears_the_marker(self):
        """A root (no open PR on its base) or an auto/* batch (its PR not even asked for): no floor."""
        (self.fake / "heads.json").write_text(json.dumps({"auto/2026-10-26": [{"number": 30}]}))
        marker = self.home / "runtime/review-floor/pr12"
        for branch, base in (("7-fix-thing", "release/1.5.0"), ("8-other", "auto/2026-10-26")):
            with self.subTest(base=base):
                self.review_worktree(branch, base)
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text("11\n")   # left by its review as a floor
                (self.fake / "gh.calls").unlink(missing_ok=True)
                prompt = self.review_prompt(self.run_bin("pr-review", "12", "--force", "--force-unknown"))
                self.assertNotIn("Stack floor", prompt.split("## This run", 1)[1])
                self.assertFalse(marker.exists())
                lists = [c for c in (self.fake / "gh.calls").read_text().splitlines() if "pr list" in c]
                self.assertEqual(lists, [f"pr list -R o/inklyne --head {base} --state open --limit 100 --json number"]
                                 if base.startswith("release/") else [])

    def test_gh_failing_is_no_floor(self):
        self.review_worktree("7-fix-thing", "6-below")
        (self.fake / "heads.json").write_text(json.dumps({"6-below": [{"number": 11}]}))
        (self.fake / "gh-list-fails").touch()
        prompt = self.review_prompt(self.run_bin("pr-review", "12", "--force", "--force-unknown"))
        self.assertNotIn("Stack floor", prompt.split("## This run", 1)[1])
        self.assertFalse((self.home / "runtime/review-floor/pr12").exists())


class PushGuard(unittest.TestCase):
    """The `# >>> push guard` block of operating/cloud-env-setup.sh, run as the
    setup script runs it, but with GUARD_DIR and the system git config
    (GIT_CONFIG_SYSTEM) in a throwaway directory; then real pushes from a clone
    to a bare origin, through the system-level core.hooksPath it set."""

    def setUp(self):
        self.d = tmp_home(self)
        script = (ROOT / "operating/cloud-env-setup.sh").read_text()
        self.block = script.split("# >>> push guard\n", 1)[1].split("# <<< push guard\n", 1)[0]
        self.guard = self.d / "git-guildery"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {
            "GUARD_DIR": str(self.guard), "GIT_CONFIG_SYSTEM": str(self.d / "gitconfig"),
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}

    def install(self) -> subprocess.CompletedProcess:
        prelude = 'set -u\nlog() { echo "log: $*"; }\ndie() { echo "FATAL: $*" >&2; exit 1; }\n'
        return subprocess.run(["bash", "-c", prelude + self.block], capture_output=True, text=True, env=self.env, timeout=60)

    def git(self, cwd: Path, *args, check=True) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=self.env, check=check)

    def test_pushes_to_main_release_and_auto_refused_a_work_branch_passes(self):
        r = self.install()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("pre-push guard in place", r.stdout)
        self.assertEqual(self.git(self.d, "config", "--system", "--get", "core.hooksPath").stdout.strip(), str(self.guard))
        origin, clone = self.d / "origin.git", self.d / "clone"
        self.git(self.d, "init", "-q", "--bare", "-b", "main", str(origin))
        self.git(self.d, "clone", "-q", str(origin), str(clone))
        self.assertEqual(self.git(clone, "config", "--get", "core.hooksPath").stdout.strip(), str(self.guard))
        (clone / "f").write_text("x\n")
        self.git(clone, "add", "f")
        self.git(clone, "commit", "-qm", "work")
        for target in ("main", "release/x", "auto/y", "refs/heads/main"):
            with self.subTest(target=target):
                r = self.git(clone, "push", "origin", f"HEAD:{target}", check=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("push refused:", r.stderr)
        self.assertEqual(self.git(origin, "for-each-ref", "--format=%(refname)").stdout, "")
        r = self.git(clone, "push", "origin", "HEAD:7-fix-thing", check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        # Two refs in one push: one forbidden refuses the whole push.
        r = self.git(clone, "push", "origin", "HEAD:8-other", "HEAD:release/x", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.git(origin, "for-each-ref", "--format=%(refname)").stdout.split(), ["refs/heads/7-fix-thing"])

    def test_a_guard_that_lets_main_through_fails_the_setup(self):
        """The block checks its own hook against sample refs: a broken one stops the script."""
        self.block = self.block.replace("refs/heads/main|", "", 1)
        r = self.install()
        self.assertEqual(r.returncode, 1)
        self.assertIn("FATAL: pre-push guard lets refs/heads/main through", r.stderr)


if __name__ == "__main__":
    unittest.main()

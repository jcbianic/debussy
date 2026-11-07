"""bin/sweep starts the review of a PR with unreviewed commits itself
(improve-2026-10-19-d2): bin/pr-review started or queued is no governor mail,
only a refusal is, quoting it; a review-<pr> start already waiting in
runtime/spawn-queue/ on the PR's worktree counts as actioned; a "needs fixes"
review stays a mail. A ready review takes a draft PR out of draft and is
announced once, unless the PR is labelled status:blocked (improve-2026-10-24-d1).
A head that only rebases the reviewed one carries the review over, except for a
stack floor turned root (runtime/review-floor/pr<N>, proposal 2026-10-28-d1):
its review is started instead, once per head.
gh and bin/pr-review are simulated; the rebase is a real git one."""
import json
import os
import shutil
import subprocess
import unittest

from tests.support import ROOT, tmp_home

PR, BRANCH = 42, "41-some-fix"

# gh: the open PR list, its commits and comments, the force-push timeline from
# state.json, everything else empty; --jq applied by jq like gh does. Each call
# recorded, each `pr comment --body-file -` body kept in comments.out.
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
a = sys.argv[1:]
d = os.environ["FAKE_DIR"]
with open(os.path.join(d, "gh.calls"), "a") as f:
    f.write(" ".join(a) + "\n")
st = json.load(open(os.path.join(d, "state.json")))
jq = a[a.index("--jq") + 1] if "--jq" in a else None
if a[:2] == ["pr", "list"]:
    data = st["prs"] if "open" in a else []
elif a[:2] == ["pr", "view"]:
    data = st["views"][a[2]]
elif a[:2] == ["pr", "comment"]:
    with open(os.path.join(d, "comments.out"), "a") as f:
        f.write(sys.stdin.read() + "\0")
    sys.exit(0)
elif a[:2] == ["api", "graphql"]:
    data = {"data": {"repository": {"pullRequest": {"timelineItems": {"nodes": st.get("timeline", [])}},
                                    "pullRequests": {"nodes": []}}}}
elif a[:1] == ["api"]:
    data = []
else:
    sys.exit(0)
if jq is None:
    print(json.dumps(data))
else:
    sys.exit(subprocess.run(["jq", "-r", jq], input=json.dumps(data), text=True).returncode)
'''

# bin/pr-review: FAKE_PR_REVIEW says how bin/guildery spawn answers.
FAKE_PR_REVIEW = r'''#!/usr/bin/env bash
echo "$*" >> "$FAKE_DIR/pr-review.calls"
case "$FAKE_PR_REVIEW" in
  start) echo "11111111-2222-3333-4444-555555555555" ;;
  queued) echo "spawn of review-$1 en attente (runtime/spawn-queue/20261019T100000-7-review-$1.json): dernier chantier démarré il y a 64s (SPAWN_GAP_S 180). Le tick le démarre dès que SPAWN_GAP_S est passé et que la machine suit : ne le relance pas, ne le force pas" >&2; exit 3 ;;
  refused) echo "refusing to spawn review-$1: usine à l'arrêt (operating/NO_BUILD): no chantier starts until the Director turns chantiers back on; wait for it, don't retry" >&2; exit 3 ;;
esac
'''


class SweepStalled(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        (h / "bin/lib").mkdir(parents=True)
        for lib in ("pyrun", "python312"):
            shutil.copy(ROOT / "bin/lib" / lib, h / "bin/lib" / lib)
        shutil.copy(ROOT / "bin/sweep", h / "bin/sweep")
        shutil.copy(ROOT / "core/.python-version", h / ".python-version")
        (h / "src").symlink_to(ROOT / "core/src")
        shutil.copy(ROOT / "guildery.conf", h / "guildery.conf")
        self.fake = h / "fake"
        (self.fake / "path").mkdir(parents=True)
        for path, text in ((self.fake / "path/gh", FAKE_GH), (h / "bin/pr-review", FAKE_PR_REVIEW),
                           (h / "bin/pr-size", "#!/usr/bin/env bash\nexit 0\n")):
            path.write_text(text)
            path.chmod(0o755)
        (h / "runtime/logs").mkdir(parents=True)
        self.wt = h / "inklyne/.claude/worktrees" / BRANCH
        self.wt.mkdir(parents=True)
        self.env = {k: v for k, v in os.environ.items() if k not in ("GUILDERY_HOME", "GUILDERY_INSTANCE_CONF")} | {
            "PATH": f"{self.fake / 'path'}:{os.environ['PATH']}", "FAKE_DIR": str(self.fake),
            "PRODUCT_DIR": str(h / "inklyne"), "PRODUCT_REPO": "o/r",
            "SECRETS_FILE": str(h / "absent.env"), "GUILDERY_CACHE": str(h / "absent/cache")}

    def state(self, comments: list, draft=False, labels=(), head="a" * 40, base="release/1.5.0",
              committed="2026-10-19T08:00:00Z", timeline=(), more_prs=()):
        pr = {"number": PR, "headRefName": BRANCH, "baseRefName": base, "headRefOid": head,
              "body": "TL;DR x", "isDraft": draft, "labels": [{"name": l} for l in labels],
              "milestone": {"title": "1.5.0"}}
        (self.fake / "state.json").write_text(json.dumps({"prs": [*more_prs, pr], "timeline": list(timeline),
            "views": {str(PR): {"commits": [{"committedDate": committed}], "comments": comments}}}))

    def sweep(self, pr_review: str = "start"):
        r = subprocess.run([str(self.home / "bin/sweep")], env=self.env | {"FAKE_PR_REVIEW": pr_review},
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)

    def pr_review_calls(self) -> list:
        f = self.fake / "pr-review.calls"
        return f.read_text().splitlines() if f.exists() else []

    def mails(self) -> list:
        return [p.read_text() for p in sorted((self.home / "runtime/mailboxes/governor").glob(f"*-sweep-pr{PR}-stalled.md"))]

    def events(self) -> list:
        return [json.loads(l) for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for l in f.read_text().splitlines() if '"review.sweep"' in l]

    def ready_mails(self) -> list:
        return [p.read_text() for p in sorted((self.home / "runtime/mailboxes/governor").glob(f"*-sweep-pr{PR}-ready.md"))]

    def gh_writes(self) -> list:
        f = self.fake / "gh.calls"
        calls = f.read_text().splitlines() if f.exists() else []
        return [c for c in calls if c.startswith(("pr ready", "pr edit"))]

    def comments(self) -> list:
        f = self.fake / "comments.out"
        return [c for c in f.read_text().split("\0") if c] if f.exists() else []

    def carried(self) -> list:
        return [json.loads(l) for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for l in f.read_text().splitlines() if '"review.carried"' in l]

    def git(self, *args) -> str:
        return subprocess.run(["git", "-C", str(self.home / "inklyne"), *args], capture_output=True, text=True,
                              check=True, env=self.env | {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                                          "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}).stdout.strip()

    def commit(self, name: str) -> str:
        (self.home / "inklyne" / name).write_text(name + "\n")
        self.git("add", name)
        self.git("commit", "-qm", name)
        return self.git("rev-parse", "HEAD")

    def rebased(self, *bases: str) -> tuple:
        """inklyne with a bare origin: R0, C1 on the PR's branch, R1 on release/1.5.0
        (also pushed as each of `bases`), C1 rebased onto R1. Returns (C1, C1 rebased)."""
        origin = self.home / "origin.git"
        self.git("init", "-q", "--bare", str(origin))
        self.git("init", "-q", "-b", "release/1.5.0")
        self.git("remote", "add", "origin", str(origin))
        self.commit("r0.txt")
        self.git("checkout", "-q", "-b", BRANCH)
        c1 = self.commit("c1.txt")
        self.git("checkout", "-q", "release/1.5.0")
        r1 = self.commit("r1.txt")
        for b in ("release/1.5.0", *bases):
            self.git("push", "-q", "origin", f"{r1}:refs/heads/{b}")
        self.git("checkout", "-q", BRANCH)
        self.git("rebase", "-q", "release/1.5.0")
        return c1, self.git("rev-parse", "HEAD")

    FLOOR = ("## Guildery review\n**Verdict:** ready for Director — floor: no ci-fast, "
             "the cascade requests it once the base is the release\n<!-- guildery -->\n")

    def floor_rebased(self, base="release/1.5.0", more_prs=()):
        """A floor review at 09:00, then a force-push at 10:00 that only rebases its head."""
        c1, c1r = self.rebased(*([base] if base != "release/1.5.0" else []))
        self.state([{"createdAt": "2026-10-19T09:00:00Z", "body": self.FLOOR}], head=c1r, base=base,
                   committed="2026-10-19T10:00:00Z", more_prs=more_prs, timeline=[
                       {"__typename": "HeadRefForcePushedEvent", "createdAt": "2026-10-19T10:00:00Z",
                        "beforeCommit": {"oid": c1, "committedDate": "2026-10-19T08:00:00Z"},
                        "afterCommit": {"oid": c1r}}])
        return c1r

    def floor_marker(self):
        m = self.home / f"runtime/review-floor/pr{PR}"
        m.parent.mkdir(parents=True)
        m.write_text("41\n")
        return m

    def again(self, pr_review="start"):
        (self.home / "runtime/sweep.last").unlink()
        self.sweep(pr_review)

    def test_a_rebase_only_head_carries_the_review_over(self):
        """Without the floor marker, a ready review, floor clause included, is carried over."""
        head = self.floor_rebased()
        self.sweep()
        [comment] = self.comments()
        self.assertIn("## Guildery review (reconduite)", comment)
        self.assertIn("ready for Director — floor: no ci-fast", comment)
        self.assertEqual([(e["pr"], e["new"]) for e in self.carried()], [(PR, head)])
        self.assertEqual(self.pr_review_calls(), [])

    def test_a_floor_turned_root_is_reviewed_not_carried_over_once_per_head(self):
        head = self.floor_rebased()
        marker = self.floor_marker()
        self.sweep()
        self.assertEqual(self.pr_review_calls(), [str(PR)])
        self.assertEqual(self.comments(), [])
        self.assertEqual(self.carried(), [])
        self.assertEqual((self.home / f"runtime/sweep-flagged/pr{PR}.carry").read_text().strip(), head)
        marker.unlink()   # what bin/pr-review does at the root review
        self.again()
        self.assertEqual(self.pr_review_calls(), [str(PR)])
        self.assertEqual(self.comments(), [])
        self.assertEqual(self.carried(), [])
        self.assertEqual(self.mails(), [])

    def test_a_floor_still_stacked_is_carried_over(self):
        below = {"number": 41, "headRefName": "40-below", "baseRefName": "release/1.5.0", "headRefOid": "b" * 40,
                 "body": "TL;DR y", "isDraft": False, "labels": [], "milestone": {"title": "1.5.0"}}
        self.floor_rebased(base="40-below", more_prs=[below])
        self.floor_marker()
        self.sweep()
        [comment] = self.comments()
        self.assertIn("## Guildery review (reconduite)", comment)
        self.assertEqual(len(self.carried()), 1)
        self.assertEqual(self.pr_review_calls(), [])

    def test_a_red_root_review_after_the_floor_is_a_stall_never_ready(self):
        """QA's case: the root review's ci-fast came back red, a needs fixes newer than the head."""
        self.test_a_floor_turned_root_is_reviewed_not_carried_over_once_per_head()
        st = json.loads((self.fake / "state.json").read_text())
        st["views"][str(PR)]["comments"].append(
            {"createdAt": "2026-10-19T11:00:00Z", "body": "## Guildery review\n**Verdict:** needs fixes — ci-fast rouge\n"})
        (self.fake / "state.json").write_text(json.dumps(st))
        self.again()
        self.again()
        [mail] = self.mails()
        self.assertIn("needs-fixes review at 2026-10-19T11:00:00Z", mail)
        self.assertEqual(self.ready_mails(), [])
        self.assertEqual(self.comments(), [])
        self.assertEqual(self.pr_review_calls(), [str(PR)])

    def test_a_floor_verdict_reads_ready(self):
        self.state([{"createdAt": "2026-10-19T09:00:00Z", "body": self.FLOOR}])
        self.sweep()
        self.again()
        [mail] = self.ready_mails()
        self.assertIn("is ready for the Director", mail)
        self.assertEqual(self.mails(), [])
        self.assertEqual(self.pr_review_calls(), [])

    def test_unreviewed_commits_start_the_review_and_mail_nothing(self):
        self.state([])
        self.sweep("start")
        self.assertEqual(self.pr_review_calls(), [str(PR)])
        self.assertEqual(self.mails(), [])
        self.assertEqual([(e["pr"], e["session"]) for e in self.events()],
                         [(PR, "11111111-2222-3333-4444-555555555555")])
        self.assertIn(f"sweep: PR {PR} unreviewed since 2026-10-19T08:00:00Z: bin/pr-review {PR} → review-{PR} 11111111",
                      (self.home / "runtime/logs/tick.log").read_text())

    def test_a_review_queued_by_spawn_is_no_stall(self):
        self.state([])
        self.sweep("queued")
        self.assertEqual(self.pr_review_calls(), [str(PR)])
        self.assertEqual(self.mails(), [])
        self.assertEqual([(e["pr"], e["queued"]) for e in self.events()],
                         [(PR, f"20261019T100000-7-review-{PR}.json")])

    def test_a_queued_start_on_the_worktree_counts_as_actioned(self):
        self.state([])
        q = self.home / "runtime/spawn-queue"
        q.mkdir()
        (q / f"20261019T090000-7-review-{PR}.json").write_text(json.dumps({
            "queued_at": "2026-10-19T11:00:00+02:00", "role": f"review-{PR}", "reason": "gap",
            "args": ["--item", f"pr-{PR}", "--dept", "qa", "--cwd", str(self.wt)], "prompt": "x.prompt.md"}))
        self.sweep("start")
        self.assertEqual(self.pr_review_calls(), [])
        self.assertEqual(self.mails(), [])
        self.assertFalse((self.home / f"runtime/sweep-flagged/pr{PR}.flagged").exists())

    def test_a_queued_start_elsewhere_does_not_count(self):
        self.state([])
        q = self.home / "runtime/spawn-queue"
        q.mkdir()
        (q / "20261019T090000-7-review-43.json").write_text(json.dumps({
            "role": "review-43", "args": ["--cwd", str(self.wt.parent / "other")]}))
        self.sweep("start")
        self.assertEqual(self.pr_review_calls(), [str(PR)])

    def test_a_refused_review_is_mailed_with_the_refusal_once(self):
        self.state([])
        self.sweep("refused")
        [mail] = self.mails()
        self.assertIn("unreviewed commits at 2026-10-19T08:00:00Z", mail)
        self.assertIn(f"refusing to spawn review-{PR}: usine à l'arrêt (operating/NO_BUILD)", mail)
        self.assertEqual(self.events(), [])
        (self.home / "runtime/sweep.last").unlink()   # the next pass, same trigger: neither retried nor mailed again
        self.sweep("refused")
        self.assertEqual(len(self.pr_review_calls()), 1)
        self.assertEqual(len(self.mails()), 1)

    def test_needs_fixes_stays_a_mail(self):
        self.state([{"createdAt": "2026-10-19T09:00:00Z", "body": "## Guildery review\n**Verdict:** needs fixes\n- x\n"}])
        self.sweep("start")
        self.assertEqual(self.pr_review_calls(), [])
        [mail] = self.mails()
        self.assertIn("needs-fixes review at 2026-10-19T09:00:00Z", mail)
        self.assertIn(f"Spawn a follow-up builder on it (bin/guildery spawn build-{PR} --resume <prior id> --cwd {self.wt}", mail)

    READY = [{"createdAt": "2026-10-19T09:00:00Z", "body": "## Guildery review\n**Verdict:** ready for Director\n"}]

    def hold(self):
        """A blocked draft whose review was carried over: newer than the marker the last mail left."""
        marker = self.home / f"runtime/sweep-flagged/pr{PR}.ready"
        marker.parent.mkdir(parents=True)
        marker.write_text("2026-10-18T09:00:00Z\n")
        self.state(self.READY, draft=True, labels=("status:blocked",))
        self.sweep()
        return marker

    def test_a_blocked_draft_is_neither_promoted_nor_announced(self):
        marker = self.hold()
        self.assertEqual(self.gh_writes(), [])
        self.assertEqual(self.ready_mails(), [])
        self.assertFalse(marker.exists())

    def test_lifting_the_label_promotes_and_announces_once(self):
        marker = self.hold()
        self.state(self.READY, draft=True)
        (self.home / "runtime/sweep.last").unlink()
        self.sweep()
        self.assertEqual(self.gh_writes(), [f"pr ready {PR} -R o/r",
                                            f"pr edit {PR} -R o/r --add-label pr:ready-for-review"])
        [mail] = self.ready_mails()
        self.assertIn("sweep took it out of draft", mail)
        self.assertEqual(marker.read_text().strip(), "2026-10-19T09:00:00Z")
        self.state(self.READY)   # out of draft now
        (self.home / "runtime/sweep.last").unlink()
        self.sweep()
        self.assertEqual(len(self.gh_writes()), 2)
        self.assertEqual(len(self.ready_mails()), 1)

    def test_an_unblocked_draft_is_promoted_and_announced(self):
        self.state(self.READY, draft=True, labels=("pr:in-progress",))
        self.sweep()
        self.assertEqual(self.gh_writes(), [f"pr ready {PR} -R o/r",
                                            f"pr edit {PR} -R o/r --add-label pr:ready-for-review --remove-label pr:in-progress"])
        self.assertEqual(len(self.ready_mails()), 1)

    def test_a_blocked_pr_out_of_draft_is_not_announced(self):
        self.state(self.READY, labels=("status:blocked",))
        self.sweep()
        self.assertEqual(self.gh_writes(), [])
        self.assertEqual(self.ready_mails(), [])


if __name__ == "__main__":
    unittest.main()

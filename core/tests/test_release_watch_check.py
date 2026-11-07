"""bin/release-watch check, the release collector (improve-2026-10-08-d14):
on the head-of-queue release only, each finding at its bound, what waits on
the Director or on a chantier slot never one, the pass at most every
RELEASE_CHECK_MIN, and a finding woken on once, then again only 30 min later.
gh, git refs, spawn and bin/conversation are stubbed: nothing reaches GitHub
or wakes a session."""
import contextlib
import io
import json
import os
import types
import unittest
import uuid
from datetime import datetime, timezone
from unittest import mock

from tests.support import load_script, tmp_home

RW = load_script("release-watch")
RS = RW.RS
from guildery.repository.github import GithubError   # noqa: E402  (src/ is on sys.path since release_steps)
from guildery.repository.github_fake import FakeGithub   # noqa: E402


class FromTest(FakeGithub):
    """GitHub as the test sets it: `milestones`, `issues`, the release's open `prs` and `merged` ones, the open
    PRs `others` off its base, `pr view` rows `viewed` (`unreadable` ones fail). Every call is in test.calls."""

    def __init__(self, test):
        super().__init__("o/r")
        self.test, self.calls = test, test.calls

    def prs(self, *, base=None, state="open", **kw):
        self._enter("prs", base, state)
        t = self.test
        if base is None:   # every open PR, light
            return [{"baseRefName": f"release/{V}"} | p for p in t.prs] + t.others
        return t.prs if state == "open" else t.merged

    def pr(self, ref, fields):
        self._enter("pr", ref)
        if int(ref) in self.test.unreadable:
            raise GithubError(f"gh pr view: HTTP 502 on {ref}")
        return self.test.viewed.get(int(ref))

    def issues(self, **kw):
        self._enter("issues", kw["milestone"], kw.get("state", "open"))
        return self.test.issues

    def api(self, path, **kw):
        self._enter("api", path)
        return self.test.milestones

V = "1.3.14"
NOW = 1_800_000_000
OLD = NOW - 3 * 3600   # far beyond every bound
SHA = "a" * 40


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def review(at: float, verdict: str) -> dict:
    return {"body": f"## Guildery review\n**Verdict:** {verdict}\n0 blockers", "createdAt": iso(at)}


class Collector(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        rt = self.home / "runtime"
        for g, p in {"RUNTIME": rt, "STACKS": rt / "stacks", "STATE": rt / "release-watch",
                     "VERIFY": rt / "verify", "EVENTS": self.home / "memory/log/events"}.items():
            self.patch(RW, g, p)
        c = mock.patch.dict(RW.C, {"PRODUCT_REPO": "o/r", "PRODUCT_DIR": str(self.home / "none"),
                                   "DRIVE_MAX_WORKERS": "4", "RELEASE_CHECK_MIN": "5",
                                   "RELEASE_PR_STILL_MIN": "30", "RELEASE_QUIET_MIN": "15",
                                   "RELEASE_WAIT_MAX_MIN": "120"})
        c.start()
        self.addCleanup(c.stop)
        self.clock = NOW
        self.patch(RW, "time", types.SimpleNamespace(time=lambda: self.clock))
        (self.home / f"bridge/grills/{V}.waived").write_text("test\n")
        self.refs = {V: SHA}
        self.milestones = [{"title": V}]
        self.issues, self.prs, self.merged, self.calls, self.spawns = [], [], [], [], []
        self.others, self.viewed, self.unreadable = [], {}, set()   # open PRs off the base; `pr view` N; its failures
        self.patch(RW, "MOVES", self.home / "operating/release-moves.json")
        self.patch(RW, "release_refs", lambda: dict(self.refs))
        self.patch(RW, "GH", FromTest(self))
        self.patch(RW, "spawn", self.spawn)
        self.patch(RW, "run", lambda args: "")
        self.patch(RW, "prs_to_main", lambda: {})
        out = contextlib.redirect_stdout(io.StringIO())   # the pass's lines go to the tick log
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)

    def patch(self, obj, name, value):
        p = mock.patch.object(obj, name, value)
        p.start()
        self.addCleanup(p.stop)

    def spawn(self, v, prompt, prev):
        self.spawns.append((v, prompt, prev))
        return 0, str(uuid.uuid4())

    def session(self, role, items, silent_s=0, release=V, worker=True, log_silent_s=None):
        """A running record whose transcript is `silent_s` old; its runtime log
        `log_silent_s` old (None: no log, as a cloud session)."""
        sid = str(uuid.uuid4())
        tr = self.home / f"{sid}.jsonl"
        tr.write_text("{}\n")
        os.utime(tr, (NOW - silent_s, NOW - silent_s))
        if log_silent_s is not None:
            log = self.home / f"runtime/logs/{sid}.jsonl"
            log.parent.mkdir(exist_ok=True)
            log.write_text("{}\n")
            os.utime(log, (NOW - log_silent_s, NOW - log_silent_s))
        (self.home / f"runtime/sessions/{sid}.json").write_text(json.dumps({
            "id": sid, "role": role, "agent": "omp", "status": "running", "worker": worker, "release": release,
            "scope": {"items": items, "release": release}, "transcript": str(tr), "started_at": iso(OLD)}))
        return sid

    def found(self, now=NOW) -> dict:
        snap = RW.collect(V, V, SHA, RS.box_messages(), None, {}, now)
        return RW.findings(snap, now)

    def pr(self, n=2373, committed=OLD, **kw):
        p = {"number": n, "headRefName": f"2223-fix-{n}", "headRefOid": "b" * 40, "body": "Closes #2223",
             "commits": [{"committedDate": iso(committed)}], "comments": [], "reviews": []} | kw
        self.prs.append(p)
        return p

    # Each finding at its bound

    def test_issue_without_pr_or_session(self):
        self.issues = [{"number": 2205, "title": "flaky", "labels": []}]
        self.assertEqual(list(self.found()), ["issue:2205"])

    def test_issue_faced_by_a_pr_or_a_session(self):
        self.issues = [{"number": n, "title": "t", "labels": []} for n in (2201, 2202, 2203)]
        self.pr(2301, body="Closes #2201", committed=NOW)
        self.merged = [{"number": 2302, "headRefName": "2202-fix-x", "body": ""}]
        self.session("build-2203", ["issue-2203"])
        self.assertEqual(self.found(), {})

    # PRs off the release's base (improve-2026-10-25-d4)

    def moves(self, prs: dict):
        (self.home / "operating/release-moves.json").write_text(json.dumps({"prs": prs}))

    def test_an_issue_served_by_a_pr_filed_under_the_release(self):
        # 1.5.0, 25/10: #1986 #1987 #2340 #2366 #2367 found, their PRs merged onto release/1.3.10
        # or release/1.4.0 (GitHub keeps the base) and filed under 1.5.0 by release-moves.json.
        self.issues = [{"number": 1986, "title": "t", "labels": []}]
        self.viewed[1998] = {"number": 1998, "headRefName": "1986-x", "body": "", "state": "MERGED"}
        self.moves({"1998": f"release/{V}"})
        self.assertEqual(self.found(), {})
        self.moves({"1998": "release/1.4.0"})
        self.assertEqual(list(self.found()), ["issue:1986"])

    def test_an_issue_served_by_a_stacked_pr(self):
        # 1.5.0, 25/10: #2355 #2462 #2477 #2486 #2497 found, their open PRs stacked on another's branch.
        self.issues = [{"number": n, "title": "t", "labels": []} for n in (2355, 2462)]
        self.pr(2478, headRefName="2478-a", body="", committed=NOW)
        self.others = [{"number": 2481, "baseRefName": "2478-a", "headRefName": "2481-b", "body": ""},
                       {"number": 2492, "baseRefName": "2481-b", "headRefName": "2492-c", "body": "Closes #2355"},
                       {"number": 2600, "baseRefName": "feat-x", "headRefName": "2600-d", "body": "Closes #2462"}]
        self.assertEqual(list(self.found()), ["issue:2462"])

    def test_a_stacked_pr_idle_for_hours_is_no_pr_finding(self):
        # It waits on its base, which has its own pr: finding.
        self.pr(2478, headRefName="2478-a", body="", committed=NOW)
        self.others = [{"number": 2481, "baseRefName": "2478-a", "headRefName": "2481-b", "body": "",
                        "commits": [{"committedDate": iso(OLD)}]}]
        self.assertEqual(self.found(), {})

    def test_a_failed_read_of_a_moved_pr_blinds_the_pass(self):
        self.issues = [{"number": 1986, "title": "t", "labels": []}]
        self.viewed[1998] = {"number": 1998, "headRefName": "1986-x", "body": "", "state": "MERGED"}
        self.moves({"1998": f"release/{V}"})
        self.unreadable.add(1998)
        self.assertIsNone(RW.collect(V, V, SHA, RS.box_messages(), None, {}, NOW))

    def test_pr_still_at_its_bound(self):
        self.pr(committed=NOW - 30 * 60 + 1)
        self.assertEqual(self.found(), {})
        self.prs.clear()
        self.pr(committed=NOW - 30 * 60)
        self.assertEqual(list(self.found()), ["pr:2373"])

    def test_a_review_or_his_verdict_is_movement(self):
        self.pr(comments=[review(NOW - 60, "needs fixes")])
        self.assertEqual(self.found(), {})
        self.prs.clear()
        self.pr(n=2374)
        (self.home / "bridge/inbox/processed/v.md").write_text("---\npr: 2374\nverdict: changes\nat: "
                                                                f"{iso(NOW - 60)}\n---\nfix it\n")
        self.assertEqual(self.found(), {})

    def test_pr_faced_by_a_session_or_its_ci_fast(self):
        self.pr()
        sid = self.session("review-2373", ["pr-2373"])
        self.assertNotIn("pr:2373", self.found())
        (self.home / f"runtime/sessions/{sid}.json").unlink()
        (self.home / "runtime/verify/current.json").write_text(json.dumps(
            {"id": "1-pr2373-bbbbbbbb", "pr": 2373, "sha": "b" * 40, "started_at": iso(NOW)}))
        self.assertEqual(self.found(), {})

    def test_session_quiet_at_its_bound(self):
        self.session("build-2197", ["issue-2197"], silent_s=15 * 60 - 1)
        self.assertEqual(self.found(), {})
        sid = self.session("build-2241", ["issue-2241"], silent_s=15 * 60)
        self.assertEqual(list(self.found()), [f"session:{sid}"])

    def test_a_session_waiting_on_its_sub_agents_is_not_frozen(self):
        # build-2936, 26/10: its transcript silent 29 then 30 min while it waited on its
        # sub-agent BackendFixes, its runtime log written all along; flagged twice.
        self.session("build-2936", ["issue-2936"], silent_s=29 * 60, log_silent_s=5)
        self.assertEqual(self.found(), {})

    def test_transcript_and_log_both_quiet_at_the_bound(self):
        self.session("build-2197", ["issue-2197"], silent_s=40 * 60, log_silent_s=15 * 60 - 1)
        self.assertEqual(self.found(), {})
        sid = self.session("build-2241", ["issue-2241"], silent_s=40 * 60, log_silent_s=15 * 60)
        self.assertEqual(list(self.found()), [f"session:{sid}"])

    def test_a_log_moving_beyond_the_wait_bound_hides_nothing(self):
        # review-2838, 24/10: stopped twice by the governor, stuck in a `wait` whose log kept moving.
        self.session("review-2838", ["pr-2838"], silent_s=120 * 60 - 1, log_silent_s=5)
        self.assertEqual(self.found(), {})
        sid = self.session("review-2839", ["pr-2839"], silent_s=120 * 60, log_silent_s=5)
        self.assertEqual(list(self.found()), [f"session:{sid}"])

    def request(self, pr, requester="manual", age=40 * 60):
        """A ci-fast request of `pr` waiting in runtime/verify/queue/, asked `age` seconds ago."""
        (self.home / f"runtime/verify/queue/{pr}.json").write_text(json.dumps(
            {"id": f"1-pr{pr}-bbbbbbbb", "pr": pr, "sha": "b" * 40, "mode": "fast", "requester": requester,
             "requested_at": iso(NOW - age)}))

    def test_a_session_on_the_pr_of_a_queued_request_waits_on_it(self):
        # 1.4.5, 17→23/10: 41 wakes on session: findings, the session waiting on its own
        # bin/verify request --wait; bin/verify keeps the first requester of a sha only.
        self.pr()   # 2373, Closes #2223
        self.request(2373)
        self.session("review-2373", ["pr-2373"], silent_s=40 * 60)
        self.session("build-2223", ["issue-2223"], silent_s=40 * 60)
        self.assertEqual(self.found(), {})

    def test_the_requester_waits_on_its_request_until_the_mask_bound(self):
        sid = self.session("build-2241", ["issue-2241"], silent_s=40 * 60)
        self.assertEqual(list(self.found()), [f"session:{sid}"])
        self.request(2400, requester=sid, age=RW.VERIFY_MASK_S - 1)
        self.assertEqual(self.found(), {})
        self.request(2400, requester=sid, age=RW.VERIFY_MASK_S)
        self.assertEqual(list(self.found()), [f"session:{sid}"])

    def test_a_request_of_another_pr_masks_nothing(self):
        self.pr()
        self.pr(2400, headRefName="2400-x", body="")
        self.request(2400)
        sid = self.session("build-2223", ["issue-2223"], silent_s=40 * 60)
        self.assertEqual(list(self.found()), [f"session:{sid}"])

    def test_only_the_release_sessions_and_never_its_manager(self):
        self.session("build-9", ["issue-9"], silent_s=3600, release="1.4.0")
        self.session(RW.role(V), [f"release-{V}"], silent_s=3600)
        self.assertEqual(self.found(), {})

    def test_verify_queued_beyond_an_hour(self):
        q = self.home / "runtime/verify/queue"
        (q / "a.json").write_text(json.dumps({"id": "1-release-1.3.14-aaaaaaaa", "release": V, "sha": SHA,
                                              "requested_at": iso(NOW - 3600)}))
        self.assertEqual(self.found(), {})
        (q / "a.json").write_text(json.dumps({"id": "1-release-1.3.14-aaaaaaaa", "release": V, "sha": SHA,
                                              "requested_at": iso(NOW - 3601)}))
        self.assertEqual(list(self.found()), ["verify:1-release-1.3.14-aaaaaaaa"])

    # What waits on the Director or on a slot

    def test_what_waits_on_the_director_is_ignored(self):
        self.issues = [{"number": 2210, "title": "t", "labels": [{"name": "status:blocked"}]},
                       {"number": 2211, "title": "t", "labels": []}, {"number": 2212, "title": "t", "labels": []}]
        (self.home / f"bridge/grills/{V}.pool.json").write_text(json.dumps({"2211": {"note": "", "at": iso(OLD)}}))
        self.pr(2301, body="Closes #2221", comments=[review(OLD + 60, "ready for Director")])
        self.pr(2302, body="Closes #2222")
        (self.home / "bridge/inbox/processed/h.md").write_text(f"---\npr: 2302\nverdict: hold\nat: {iso(OLD)}\n---\n")
        snap = RW.collect(V, V, SHA, RS.box_messages(), None, {}, NOW)
        snap["questions"] = [{"id": "q9", "stakes": "medium", "refs": [2212]}]
        self.assertEqual(RW.findings(snap, NOW), {})

    def test_a_pr_labelled_status_blocked_is_ignored(self):
        self.pr(labels=[{"name": "status:blocked"}])
        self.assertEqual(self.found(), {})
        self.prs.clear()
        self.pr(labels=[{"name": "pr:in-progress"}])
        self.assertEqual(list(self.found()), ["pr:2373"])
        self.prs.clear()
        self.pr()
        self.assertEqual(list(self.found()), ["pr:2373"])

    def asks(self, text):
        (self.home / "bridge/asks.md").write_text("# Asks\n\n" + text)

    def test_a_pr_cited_by_an_open_ask_waits_on_the_director(self):
        # 1.4.6, 25/10: 3 wakes, 10.07 $, on #2773 while the ask citing it awaited his A/B/C.
        self.pr()
        self.asks("- [ ] 2026-10-25 Keep or close #2373? — options: A) keep / B) close — context: draft\n")
        self.assertEqual(self.found(), {})
        self.asks("- [ ] 2026-10-24 Which banner scope? — options: A) merge #2373 / B) drop it — context: x\n")
        self.assertEqual(self.found(), {})
        self.asks("- [ ] 2026-10-24 Which banner scope? — options: A) one / B) two — context: x\n"
                  "  note 25/10: the release notes PR #2373 describe A\n")
        self.assertEqual(self.found(), {})

    def test_a_checked_or_other_ask_or_none_does_not_hold_a_pr(self):
        self.pr()
        self.asks("- [x] 2026-10-25 Keep or close #2373? — options: A) keep / B) close (answered A)\n")
        self.assertEqual(list(self.found()), ["pr:2373"])
        self.asks("- [ ] 2026-10-25 Keep or close #23731? — options: A) keep / B) close\n")
        self.assertEqual(list(self.found()), ["pr:2373"])
        (self.home / "bridge/asks.md").unlink()
        self.assertEqual(list(self.found()), ["pr:2373"])

    def test_ready_review_older_than_the_last_commit_is_the_guilderys(self):
        self.pr(comments=[review(OLD - 60, "ready for Director")])
        self.assertEqual(list(self.found()), ["pr:2373"])

    def test_his_approve_hands_it_back(self):
        self.pr(comments=[review(OLD + 60, "ready for Director")])
        (self.home / "bridge/inbox/processed/a.md").write_text(f"---\npr: 2373\nverdict: approve\nat: {iso(OLD)}\n---\n")
        self.assertEqual(list(self.found()), ["pr:2373"])

    def test_cap_reached_waits_for_a_slot(self):
        self.issues = [{"number": 2205, "title": "t", "labels": []}]
        self.pr()
        for n in range(4):
            self.session(f"build-{n}", [f"issue-{n}"], release="1.4.0")
        self.assertEqual(self.found(), {})

    def test_starts_held_in_the_spawn_queue_wait_for_capacity(self):
        # 1.3.14 on 2026-10-08: 1 worker of 10, 7 builds held by the machine's saturation;
        # #2268 and three more counted as « sans builder » though any build would queue behind.
        self.issues = [{"number": 2268, "title": "t", "labels": []}]
        self.pr()
        (self.home / "runtime/spawn-queue").mkdir()
        (self.home / "runtime/spawn-queue/x-build-2309.json").write_text(json.dumps(
            {"role": "build-2309", "args": ["--item", "issue-2309", "--release", f"release/{V}"]}))
        self.assertEqual(self.found(), {})
        (self.home / "runtime/spawn-queue/x-build-2309.json").unlink()
        self.assertEqual(sorted(self.found()), ["issue:2268", "pr:2373"])

    def test_a_ci_fast_refused_by_the_disk_waits_on_the_director_while_it_is_short(self):
        # 1.4.3 on 2026-10-17: reviews « needs fixes » on the ci-fast gate alone, every ci-fast
        # refused by bin/verify's disk check; the PRs counted as « no session on it ».
        self.pr(comments=[review(OLD, "needs fixes")])
        res = self.home / "runtime/verify/results"
        (res / "1-pr2373-bbbbbbbb.json").write_text(json.dumps(
            {"id": "1-pr2373-bbbbbbbb", "mode": "fast", "status": "error", "pr": 2373,
             "reason": "disque : / 5.8 Gio libres (< 8): run not started, a purge is the Director's call; "
                       "request again once there is room"}))
        free = {"gib": 5.8}
        self.patch(RW.VQ, "root_free_gib", lambda: free["gib"])
        self.assertEqual(self.found(), {})
        free["gib"] = RW.VQ.MIN_FREE_GIB + 0.1
        self.assertEqual(list(self.found()), ["pr:2373"])
        free["gib"] = 5.8
        (res / "2-pr2373-bbbbbbbb.json").write_text(json.dumps(
            {"id": "2-pr2373-bbbbbbbb", "mode": "fast", "status": "error", "pr": 2373,
             "reason": "cannot read the ledger"}))
        self.assertEqual(list(self.found()), ["pr:2373"])
        (res / "3-pr2373-bbbbbbbb.json").write_text(json.dumps({"id": "3-pr2373-bbbbbbbb", "mode": "fast",
                                                                 "status": "red", "pr": 2373}))
        self.assertEqual(list(self.found()), ["pr:2373"])

    # The pass

    def test_only_the_smallest_open_version_is_seen(self):
        self.refs = {"1.3.9": "9" * 40, "1.3.13": "c" * 40, V: SHA, "1.4.0": "b" * 40, "1.10.0": "d" * 40}
        self.milestones = [{"title": "1.3.13"}, {"title": "v1.10.0"}, {"title": "1.4.0"}, {"title": V}]
        (self.home / "bridge/archives/1.3.13.release.json").write_text("{}")
        self.assertEqual(RW.head_release(), (V, V, SHA))
        RW.check()
        targets = {c[1] for c in self.calls if c[0] == "issues" or (c[0] == "prs" and c[1])}
        self.assertEqual(targets, {V, f"release/{V}"})
        self.assertFalse(any(p.name.startswith("1.4.0") for p in RW.STATE.iterdir()))

    def test_no_check_before_its_grill_passed(self):
        (self.home / f"bridge/grills/{V}.waived").unlink()
        RW.check()
        self.assertEqual([c[0] for c in self.calls], ["api"])
        self.assertFalse((self.home / "memory/log/events").exists() and any((self.home / "memory/log/events").iterdir()))

    def test_pass_skipped_before_release_check_min(self):
        RW.STATE.mkdir(parents=True)
        stamp = RW.STATE / "check.last"
        stamp.touch()
        os.utime(stamp, (NOW - 299, NOW - 299))
        RW.check()
        self.assertEqual(self.calls, [])
        os.utime(stamp, (NOW - 300, NOW - 300))
        RW.check()
        self.assertTrue(self.calls)
        self.assertEqual(stamp.stat().st_mtime, NOW)

    def test_one_wake_per_finding_then_30_min_later(self):
        self.issues = [{"number": 2205, "title": "flaky", "labels": []}]
        RW.check()
        self.assertEqual(len(self.spawns), 1)
        self.assertIn("`issue:2205` (new)", self.spawns[0][1])
        for dt in (300, 1795):
            self.clock = NOW + dt
            RW.check()
        self.assertEqual(len(self.spawns), 1)
        self.clock = NOW + 1800 + 300
        RW.check()
        self.assertEqual(len(self.spawns), 2)
        self.assertNotIn("(new)", self.spawns[1][1])
        self.assertEqual(self.spawns[1][2], None)   # the stub's session has no omp record to resume
        evs = [json.loads(x) for f in RW.EVENTS.glob("*.jsonl") for x in f.read_text().splitlines()]
        self.assertEqual({(e["kind"], e["version"], tuple(e["findings"])) for e in evs},
                         {("release.check", V, ("issue:2205",))})

    def test_a_new_finding_wakes_at_once_but_never_during_its_run(self):
        self.issues = [{"number": 2205, "title": "t", "labels": []}]
        RW.check()
        self.issues.append({"number": 2206, "title": "t", "labels": []})
        sid = self.session(RW.role(V), [f"release-{V}"])
        self.clock = NOW + 300
        RW.check()
        self.assertEqual(len(self.spawns), 1)
        (self.home / f"runtime/sessions/{sid}.json").unlink()
        self.clock = NOW + 600
        RW.check()
        self.assertEqual(len(self.spawns), 2)
        self.assertIn("`issue:2206` (new)", self.spawns[1][1])

    def test_a_held_start_keeps_the_stamps_it_could_not_evaluate(self):
        # 1.4.3 on 2026-10-17: review-2638 queued at 17:08 Paris, the pass found nothing and
        # erased its stamps; the next pass with a slot woke on 8 « new » findings at 17:20.
        self.issues = [{"number": 2205, "title": "t", "labels": []}]
        self.pr()
        RW.check()
        self.assertEqual(len(self.spawns), 1)
        held = self.home / "runtime/spawn-queue/x-review-2638.json"
        held.parent.mkdir()
        held.write_text(json.dumps({"role": "review-2638", "args": ["--item", "pr-2638"]}))
        self.clock = NOW + 300
        RW.check()
        held.unlink()
        for dt in (600, 1795):
            self.clock = NOW + dt
            RW.check()
        self.assertEqual(len(self.spawns), 1)
        self.clock = NOW + 1800 + 300
        RW.check()
        self.assertEqual(len(self.spawns), 2)
        self.assertIn("still there 30 min later: issue:2205, pr:2373", self.spawns[1][1])
        self.assertNotIn("(new)", self.spawns[1][1])


if __name__ == "__main__":
    unittest.main()

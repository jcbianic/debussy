"""The verification queue's collaborators at their own interfaces, no git, no make, no real clock or sleep: `VerifyQueue` (the files of
runtime/verify/), `Admission` (how a request enters), `Worker` (the slot and the runs, with a fake make) and `Feeder` (the scans)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service._pr_config import Config, Refused, Tuning  # noqa: E402
from guildery.service._verify_admission import Admission  # noqa: E402
from guildery.service._verify_feed import Feeder  # noqa: E402
from guildery.service._verify_queue import NotQueued, VerifyQueue  # noqa: E402
from guildery.service._verify_worker import Worker  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
SHA = "c" * 40


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.said: list[str] = []
        self.now = NOW
        self.store = StateStore(self.root)
        self.queue = VerifyQueue(self.root / "runtime", self.store, clock=lambda: self.now, log=self.said.append)
        self.queue.ensure_dirs()

    def put(self, rid: str, **kw) -> dict:
        req = {"id": rid, "pr": 1, "branch": "b", "worktree": str(self.root), "sha": SHA, "mode": "fast", "requester": "manual",
               "requested_at": NOW.isoformat(timespec="seconds"), **kw}
        self.queue.enqueue(req)
        return req


class Queue(Case):
    def test_requests_come_out_in_the_queue_order_and_enter_the_slot(self):
        self.put("3-pr1-x")
        self.put("5-release-1.0.0-x", release="1.0.0")
        self.put("4-pr2-x", front_at=7)
        got = []
        while req := self.queue.take_next():
            got.append(req["id"])
            self.assertEqual(self.queue.current()["id"], req["id"])      # in the slot before its file goes
            self.assertEqual(req["started_at"], "2026-11-03T12:00:00+00:00")
            self.queue.clear_current()
        self.assertEqual(got, ["4-pr2-x", "5-release-1.0.0-x", "3-pr1-x"])
        self.assertFalse(self.queue.has_files())

    def test_a_skipped_request_stays_and_an_unreadable_file_is_dropped_never_wedging_the_queue(self):
        self.put("1-pr1-x", release="9.9.9")
        self.put("2-pr2-x")
        (self.queue.queue_dir / "0-broken.json").write_text("{not json")
        self.assertEqual(self.queue.take_next(skip=lambda r: r.get("release") == "9.9.9")["id"], "2-pr2-x")
        self.assertEqual(self.said, ["dropping unreadable 0-broken.json"])
        self.assertEqual([r["id"] for r in self.queue.waiting()], ["1-pr1-x"])

    def test_a_request_put_back_loses_its_start(self):
        self.put("1-pr1-x")
        req = self.queue.take_next()
        req["yielded_s"] = 12
        with self.queue.locked():
            self.queue.put_back(req)
        (back,) = self.queue.waiting()
        self.assertEqual((back["id"], back["yielded_s"], "started_at" in back), ("1-pr1-x", 12, False))

    def test_front_puts_a_request_and_its_series_first_and_refuses_one_it_does_not_hold(self):
        self.put("1-pr1-x")
        self.put("2-pr2-x", repeat={"run": 1, "of": 2, "series": "2-pr2-x"})
        self.put("3-pr2-x", repeat={"run": 2, "of": 2, "series": "2-pr2-x"})
        changed = self.queue.front("3-pr2-x")
        self.assertEqual([r["id"] for r in changed], ["3-pr2-x", "2-pr2-x"])
        self.assertEqual([r["id"] for r in self.queue.waiting()], ["2-pr2-x", "3-pr2-x", "1-pr1-x"])   # the series keeps its inner order
        for rid in ("9-pr9-x", "../x", ""):
            with self.assertRaises(NotQueued):
                self.queue.front(rid)

    def test_the_slot_is_one_workers_and_its_pid_is_written_while_held(self):
        with self.queue.slot() as held:
            self.assertTrue(held)
            self.assertEqual(self.queue.worker_pid(), os.getpid())
            with self.queue.slot() as other:
                self.assertFalse(other)
            self.assertEqual(self.queue.worker_pid(), os.getpid())   # the refused one let nothing go
        self.assertIsNone(self.queue.worker_pid())
        with self.queue.slot() as again:
            self.assertTrue(again)

    def test_a_run_left_in_the_slot_by_a_dead_worker_is_answered_error_once(self):
        req = self.put("1-pr1-x")
        self.queue.take_next()
        self.queue.recover_dead_run()
        res = self.queue.result("1-pr1-x")
        self.assertEqual((res["status"], res["reason"]), ("error", "the worker died during this run: request again"))
        self.assertEqual(res["sha"], req["sha"])
        self.assertIsNone(self.queue.current())
        self.queue.recover_dead_run()   # nothing left: nothing happens

    def test_answers(self):
        self.assertIsNone(self.queue.result("1-pr1-x"))
        self.assertFalse(self.queue.answered("1-pr1-x"))
        self.queue.answer({"id": "1-pr1-x", "status": "green"})
        (self.queue.results_dir / "2-pr1-x.json").write_text("[1]")
        self.assertTrue(self.queue.answered("1-pr1-x"))
        self.assertEqual(self.queue.result("1-pr1-x"), {"id": "1-pr1-x", "status": "green"})
        self.assertEqual(self.queue.answers("*-pr1-x.json"), [{"id": "1-pr1-x", "status": "green"}])   # only dicts

    def test_snapshot_reads_the_waits_off_the_queues_clock(self):
        self.put("1-pr1-x", requested_at=(NOW - timedelta(seconds=90)).isoformat(timespec="seconds"))
        self.put("2-pr2-x", requested_at=(NOW - timedelta(seconds=30)).isoformat(timespec="seconds"))
        self.queue.take_next()   # 1-pr1-x runs, started now
        self.now = NOW + timedelta(seconds=45)
        self.queue.answer({"id": "0-pr3-x", "pr": 3, "mode": "fast", "source": "run", "status": "red", "wait_s": 8, "requester": "director",
                           "failed": [{"check": "unit", "seconds": 3}]})
        s = self.queue.snapshot()
        self.assertEqual(s["depth"], 2)
        self.assertEqual([(r["id"], r["waiting_s"]) for r in s["queued"]], [("2-pr2-x", 75)])
        self.assertEqual((s["current"]["id"], s["current"]["running_s"]), ("1-pr1-x", 45))
        self.assertIsNone(s["worker_pid"])
        self.assertEqual(s["last_wait_s"], 8)
        self.assertEqual(s["recent"]["red"], 1)
        self.assertEqual([(r["id"], r["requester_role"]) for r in s["recent"]["results"]], [("0-pr3-x", "toi")])

    def test_the_targeted_runs_markers(self):
        wd = self.queue.waiting_dir()
        wd.mkdir()
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait()
        (wd / str(os.getpid())).touch()
        (wd / str(dead.pid)).touch()      # a testrun killed while waiting
        (wd / "notapid").touch()
        self.assertEqual(self.queue.targeted_waiting(), [os.getpid()])
        self.assertFalse((wd / str(dead.pid)).exists())
        self.assertFalse(self.queue.targeted_recent(60))
        self.queue.mark_targeted_done()
        self.assertTrue(self.queue.targeted_recent(60))
        past = (self.queue.root / "targeted.last")
        os.utime(past, (1, 1))
        self.assertFalse(self.queue.targeted_recent(60))


class FakeWorktrees:
    """The git side as the collaborators ask it: no repository, what the test sets."""

    def __init__(self, root: Path):
        self.root, self.head, self.dirty, self.green, self.prs, self.origin = root, SHA, False, False, [], SHA
        self.prepared, self.refuse, self.preps = [], None, []
        self.led = {"result": "green", "dirty": "false"}   # what the make ci of the run wrote

    def worktree_of(self, branch): return self.root / "wts" / branch
    def head_of(self, wt): return self.head
    def is_dirty(self, wt): return self.dirty
    def ledger_green(self, wt, sha): return self.green, "green note" if self.green else ""
    def open_prs_onto(self, branch): return self.prs
    def origin_head(self, wt, branch): return self.origin
    def fresh_ledger(self, wt, sha, since): return self.led
    def commit_ledger(self, req): return {}
    def auto_paths(self, d): return f"auto/{d}", f"auto-full-{d}"
    def worktrees(self): return []

    def prepare(self, kind, key):
        if self.refuse:
            raise Refused(self.refuse)
        self.prepared.append((kind, key))
        return f"{kind}/{key}", self.worktree_of(f"{kind}-{key}"), SHA

    def prep(self, wt, say):
        self.preps.append(wt)
        return {"prep": {"disque": "ok"}, "failed": None, "detail": None}


class Admit(Case):
    def setUp(self):
        super().setUp()
        self.wt = FakeWorktrees(self.root)
        self.t = 1000
        self.adm = Admission(self.queue, self.wt, environ={"GUILDERY_SESSION_ID": "s1"}, log=self.said.append, ns=self.ns)

    def ns(self):
        self.t += 10
        return self.t

    def base(self, **kw):
        return {"pr": 4, "branch": "b", "worktree": str(self.root), "sha": SHA, "mode": "fast", "requester": "manual",
                "requested_at": "t", **kw}

    def test_a_commit_is_queued_once(self):
        rid, res = self.adm.fast(self.base(), self.root)
        self.assertEqual((rid, res), (f"1010-pr4-{SHA[:8]}", None))
        self.assertEqual([r["id"] for r in self.queue.waiting()], [rid])
        again, res = self.adm.fast(self.base(), self.root)
        self.assertEqual((again, res), (rid, None))              # merged into the request already waiting
        self.assertEqual(len(self.queue.waiting()), 1)
        self.assertIn(f"#4 {SHA[:8]}: already queued as {rid}, one run", self.said)

    def test_a_commit_already_running_is_one_run_too(self):
        rid, _ = self.adm.fast(self.base(), self.root)
        self.queue.take_next()
        self.assertEqual(self.adm.fast(self.base(), self.root), (rid, None))
        self.assertEqual(self.queue.waiting(), [])

    def test_a_commit_green_in_the_ledger_is_answered_and_nothing_is_queued(self):
        self.wt.green = True
        rid, res = self.adm.fast(self.base(), self.root)
        self.assertEqual((res["status"], res["source"], res["ledger_note"]), ("green", "ledger", "green note"))
        self.assertEqual(self.queue.result(rid), res)
        self.assertEqual(self.queue.waiting(), [])

    def test_a_series_is_n_consecutive_requests_that_dedup_and_the_ledger_never_touch(self):
        self.wt.green = True
        self.adm.fast(self.base(), self.root)   # answered from the ledger; the series is run anyway
        rids = self.adm.series("4", 3, self.base(), SHA)
        self.assertEqual(rids, [f"{t}-pr4-{SHA[:8]}" for t in (1020, 1021, 1022)])
        self.assertEqual([r["repeat"] for r in self.queue.waiting()], [{"run": i, "of": 3, "series": rids[0]} for i in (1, 2, 3)])

    def test_a_make_ci_is_prepared_once_and_asked_by_the_session(self):
        rid, sha = self.adm.full("release", "1.2.3")
        self.assertEqual((rid, sha), (f"1010-release-1.2.3-{SHA[:8]}", SHA))
        req = self.queue.waiting()[0]
        self.assertEqual((req["mode"], req["release"], req["requester"], req["branch"], req["pr"]), ("full", "1.2.3", "s1", "release/1.2.3", None))
        self.assertEqual(self.adm.full("release", "1.2.3"), (rid, SHA))   # a run of it waits: it answers instead
        self.assertEqual(self.wt.prepared, [("release", "1.2.3")])
        self.adm.full("auto", "2026-11-02", requester="auto-scan")
        self.assertEqual(self.queue.waiting()[1]["requester"], "auto-scan")

    def test_a_lot_that_cannot_be_prepared_queues_nothing(self):
        self.wt.refuse = "cannot fetch deps/2026-11 from origin: push it first"
        with self.assertRaises(Refused):
            self.adm.full("deps", "2026-11")
        self.assertFalse(self.queue.has_files())


class FakeFd:
    closed = False

    def fileno(self): return 99
    def close(self): self.closed = True


class Run(Case):
    def setUp(self):
        super().setUp()
        self.wt = FakeWorktrees(self.root)
        self.tuning = Tuning(root_free_gib=lambda: 100.0, yield_max_s=60, poll_s=1, run_timeout_s={"fast": 11, "full": 22})
        self.cfg = Config(home=self.root, state=self.root, product=self.root / "inklyne", repo="o/r", release_branch="release/1.0.0",
                          runtime=self.root / "runtime", logs=self.root / "runtime/logs", inbox=self.root, outbox=self.root, auto_paths=(),
                          max_app_loc=0, max_total_loc=0, max_files=0, catalogue=self.root / "c", routine_runs=self.root / "r",
                          tuning=self.tuning)
        self.no_verify, self.release_off = self.root / "operating/NO_VERIFY", self.root / "operating/RELEASE_OFF"
        self.make = [(0, {"cpu_s": 1})]
        self.made, self.sleeps, self.lock_waits, self.fd = [], [], [], FakeFd()
        self.lock_result = self.fd
        self.worker = Worker(self.cfg, self.queue, self.wt, environ={"E": "1"}, no_verify=self.no_verify, release_off=self.release_off,
                             log=self.said.append, clock=lambda: NOW, sleep=self.sleeps.append, kick_hook=lambda: None,
                             take_lock=self.take_lock, run=self.run_make)

    def take_lock(self, max_wait_s, path):
        self.lock_waits.append((max_wait_s, path))
        return self.lock_result

    def run_make(self, cmd, cwd, env, out, timeout=None, pass_fds=(), kill_grace_s=None):
        self.made.append((cmd, timeout, list(pass_fds), env["E"], env["NODE_OPTIONS"]))
        rc, profile = self.make.pop(0) if len(self.make) > 1 else self.make[0]
        if isinstance(rc, Exception):
            raise rc
        return rc, profile

    def wtdir(self) -> Path:
        d = self.root / "wt"
        d.mkdir(exist_ok=True)
        return d

    def request(self, rid, **kw) -> dict:
        return self.put(rid, worktree=str(self.wtdir()), **kw)

    def answer(self, rid) -> dict:
        return self.queue.result(rid)

    def test_the_queue_is_drained_in_order_each_request_answered_and_the_slot_let_go(self):
        self.request("1-pr1-x")
        self.request("2-release-1.0.0-x", mode="full", release="1.0.0", branch="release/1.0.0")
        self.worker.run()
        self.assertEqual([c[0] for c in self.made], [["make", "ci"], ["make", "ci-fast"]])   # the release first
        self.assertEqual(self.made[0][1:], (22, [99], "1", "--max-old-space-size=8192"))
        for rid in ("1-pr1-x", "2-release-1.0.0-x"):
            self.assertEqual(self.answer(rid)["status"], "green", rid)
        self.assertEqual(self.answer("1-pr1-x")["profile"], {"cpu_s": 1})
        self.assertEqual(self.answer("2-release-1.0.0-x")["prep"], {"disque": "ok"})
        self.assertTrue(self.fd.closed)
        self.assertEqual((self.queue.waiting(), self.queue.current(), self.queue.worker_pid()), ([], None, None))

    def test_a_red_run_keeps_the_tail_of_its_output_and_a_cut_or_a_missing_lock_is_an_error_never_red(self):
        for rc, status, reason in ((2, "red", None), (None, "error", "timed out after 11 s")):
            with self.subTest(rc=rc):
                self.make = [(rc, {})]
                self.request(f"{rc}-pr1-x")
                self.worker.run()
                res = self.answer(f"{rc}-pr1-x")
                self.assertEqual((res["status"], res.get("reason")), (status, reason))
        self.lock_result = None
        self.request("9-pr1-x")
        self.worker.run()
        self.assertEqual(self.answer("9-pr1-x")["status"], "error")
        self.assertIn("verrou Postgres non pris", self.answer("9-pr1-x")["reason"])
        self.assertEqual(self.lock_waits[-1], (self.tuning.lock_wait_max_s, None))

    def test_nothing_runs_on_a_commit_that_moved_a_dirty_tree_or_a_full_disk(self):
        def moved(): self.wt.head = "d" * 40
        def dirty(): self.wt.dirty = True
        def full_disk(): self.worker._cfg = Config(**{**self.cfg.__dict__, "tuning": Tuning(root_free_gib=lambda: 1.0)})
        for expect, setup in (("stale", moved), ("refused", dirty), ("error", full_disk)):
            with self.subTest(expect):
                self.wt.head, self.wt.dirty = SHA, False
                setup()
                self.request(f"{expect}-pr1-x")
                self.worker.run()
                self.assertEqual(self.answer(f"{expect}-pr1-x")["status"], expect)
        self.assertEqual(self.made, [])

    def test_a_make_ci_is_green_only_with_a_clean_tree_ledger_of_its_own_run(self):
        full = dict(mode="full", release="1.0.0", branch="release/1.0.0")
        for n, (rc, led, expect) in enumerate(((0, {"result": "green", "dirty": "false"}, "green"), (0, {"result": "green", "dirty": "true"}, "error"),
                                               (0, None, "error"), (1, {"result": "red"}, "red"), (1, {"result": "green"}, "error"))):
            with self.subTest(rc=rc, led=led):
                self.make, self.wt.led = [(rc, {})], led
                self.request(f"{n}-release-1.0.0-x", **full)
                self.worker.run()
                self.assertEqual(self.answer(f"{n}-release-1.0.0-x")["status"], expect)

    def test_a_ci_fast_of_a_commit_green_in_the_ledger_meanwhile_is_answered_from_it(self):
        self.wt.green = True
        self.request("1-pr1-x")
        self.worker.run()
        res = self.answer("1-pr1-x")
        self.assertEqual((res["status"], res["source"]), ("green", "ledger"))
        self.assertEqual(self.made, [])

    def test_an_exception_in_a_run_is_an_error_answer_and_the_worker_goes_on(self):
        self.make = [(RuntimeError("boom"), None), (0, {})]
        self.request("1-pr1-x")
        self.request("2-pr2-x")
        self.worker.run()
        self.assertEqual(self.answer("1-pr1-x")["status"], "error")
        self.assertIn("worker error: RuntimeError('boom')", self.answer("1-pr1-x")["reason"])
        self.assertEqual(self.answer("2-pr2-x")["status"], "green")
        self.assertIsNone(self.queue.current())

    def test_a_request_of_a_release_en_pause_stays_and_no_verify_stops_the_next_not_the_run(self):
        (self.release_off).mkdir(parents=True)
        (self.release_off / "9.9.9").write_text("")
        self.request("1-release-9.9.9-x", mode="full", release="9.9.9")
        self.request("2-pr1-x")
        self.request("3-pr2-x")

        def stop_after_the_first(cmd, *a, **kw):
            self.no_verify.parent.mkdir(parents=True, exist_ok=True)
            self.no_verify.write_text("")
            return 0, {}
        self.worker._run = stop_after_the_first
        self.worker.run()
        self.assertEqual(self.answer("2-pr1-x")["status"], "green")   # the run in the slot finishes
        self.assertIsNone(self.answer("3-pr2-x"))
        self.assertEqual([r["id"] for r in self.queue.waiting()], ["1-release-9.9.9-x", "3-pr2-x"])
        self.assertIn("operating/NO_VERIFY: Répétitions à l'arrêt, the queue waits", self.said)

    def test_a_worker_already_running_leaves_the_queue_to_it(self):
        self.request("1-pr1-x")
        with self.queue.slot() as held:
            self.assertTrue(held)
            self.worker.run()
        self.assertIsNone(self.answer("1-pr1-x"))

    def test_a_run_left_by_a_dead_worker_is_answered_before_the_queue_is_taken(self):
        self.request("1-pr1-x")
        self.queue.take_next()
        self.request("2-pr2-x")
        self.worker.run()
        self.assertEqual(self.answer("1-pr1-x")["status"], "error")
        self.assertEqual(self.answer("2-pr2-x")["status"], "green")

    def test_a_ci_fast_waits_for_a_targeted_run_then_goes(self):
        wd = self.queue.waiting_dir()
        wd.mkdir()
        marker = wd / str(os.getpid())
        marker.touch()
        self.worker._sleep = lambda s: (self.sleeps.append(s), marker.unlink())
        self.request("1-pr1-x")
        self.worker.run()
        self.assertEqual(self.sleeps, [1])   # one poll, the marker gone
        self.assertEqual(self.answer("1-pr1-x")["status"], "green")
        self.assertIn("yielded_s", self.answer("1-pr1-x"))

    def test_a_ci_fast_held_back_returns_to_the_queue_when_a_request_of_a_higher_priority_arrives(self):
        wd = self.queue.waiting_dir()
        wd.mkdir()
        (wd / str(os.getpid())).touch()
        req = self.request("5-pr1-x")
        self.request("9-release-1.0.0-x", mode="full", release="1.0.0")
        taken = self.queue.take_next(skip=lambda r: r.get("release"))   # the worker holds the ci-fast, the make ci waits behind it
        self.assertEqual(taken["id"], req["id"])
        self.assertFalse(self.worker._yield_to_targeted(taken))
        self.assertEqual([r["id"] for r in self.queue.waiting()], ["9-release-1.0.0-x", "5-pr1-x"])
        self.assertNotIn("started_at", self.queue.waiting()[1])
        self.assertTrue(any("back in the queue" in s for s in self.said))


class Feed(Case):
    def setUp(self):
        super().setUp()
        self.wt = FakeWorktrees(self.root)
        self.kicks = []
        self.gh = FakeGithub("o/r")
        self.no_verify, self.release_off = self.root / "operating/NO_VERIFY", self.root / "operating/RELEASE_OFF"
        self.adm = Admission(self.queue, self.wt, environ={}, log=self.said.append, ns=lambda: 77)
        self.feeder = Feeder(self.queue, self.wt, self.adm, github=self.gh, store=self.store, tuning=Tuning(), no_verify=self.no_verify,
                             release_off=self.release_off, log=self.said.append, clock=lambda: NOW, kick=lambda: self.kicks.append(1),
                             ns=lambda: 88)

    def test_prefetch_asks_nothing_of_github_while_the_lane_is_busy(self):
        self.gh.prs = None   # would raise if called
        self.no_verify.parent.mkdir(parents=True)
        self.no_verify.write_text("")
        self.assertEqual(self.feeder.prefetch(), 0)
        self.no_verify.unlink()
        self.put("1-pr1-x")
        self.assertEqual(self.feeder.prefetch(), 0)

    def test_an_auto_lot_that_cannot_be_prepared_is_a_refused_answer_of_its_head_and_no_worker_is_kicked(self):
        self.gh = FakeGithub("o/r", prs=[{"number": 5, "headRefName": "auto/2026-11-02", "headRefOid": SHA, "isDraft": False,
                                          "mergeable": "MERGEABLE", "baseRefName": "main", "labels": [{"name": "auto"}]}])
        self.feeder._github = self.gh
        self.wt.fetch_auto_refs = lambda: None
        self.wt.main_is_ancestor_of = lambda sha: True
        self.wt.refuse = "cannot fetch auto/2026-11-02 from origin: push it first"
        self.assertEqual(self.feeder.scan_auto_lots(), 0)
        res = self.queue.result(f"88-auto-2026-11-02-{SHA[:8]}")
        self.assertEqual((res["status"], res["requester"], res["reason"], res["worktree"]),
                         ("refused", "auto-scan", self.wt.refuse, str(self.root / "wts/auto-full-2026-11-02")))
        self.assertEqual((self.kicks, self.queue.waiting()), ([], []))

    def test_an_auto_lot_due_is_queued_for_the_scan_and_the_worker_kicked(self):
        self.gh = FakeGithub("o/r", prs=[{"number": 5, "headRefName": "auto/2026-11-02", "headRefOid": SHA, "isDraft": False,
                                          "mergeable": "MERGEABLE", "baseRefName": "main", "labels": [{"name": "auto"}]}])
        self.feeder._github = self.gh
        self.wt.fetch_auto_refs = lambda: None
        self.wt.main_is_ancestor_of = lambda sha: True
        self.assertEqual(self.feeder.scan_auto_lots(), 0)
        self.assertEqual([(r["auto"], r["requester"]) for r in self.queue.waiting()], [("2026-11-02", "auto-scan")])
        self.assertEqual(self.kicks, [1])
        self.assertEqual(self.feeder.scan_auto_lots(), 0)   # now queued: not asked twice
        self.assertEqual(len(self.queue.waiting()), 1)

    def test_import_full_copies_a_ledger_once_and_dates_the_answer_at_the_runs_end(self):
        wt = self.root / "someone"
        runs = wt / "logs/ci/runs"
        runs.mkdir(parents=True)
        end = (datetime.now(timezone.utc) - timedelta(days=1)).replace(microsecond=0)
        (runs / f"{SHA}.full").write_text(f"result=red\ndate={end.isoformat().replace('+00:00', 'Z')}\ncommit={SHA}\nbranch=b\nduration=90\n"
                                          "dirty=false\ncheck_unit=FAIL|7\nfact_loc=5\n")
        (runs / "old.full").write_text("result=green\ndate=2020-01-01T00:00:00Z\ncommit=old\n")   # older than keep_days
        (runs / "bad.full").write_text("result=green\n")                                    # no date
        self.wt.worktrees = lambda: [wt]
        self.feeder.import_full()
        self.feeder.import_full()   # a second pass copies nothing new
        copies = sorted(self.queue.results_dir.glob("full-*.json"))
        self.assertEqual([p.name for p in copies], [f"full-{SHA}-{end.strftime('%Y%m%dT%H%M%SZ')}.json"])
        res = json.loads(copies[0].read_text())
        self.assertEqual((res["status"], res["duration_s"], res["failed"], res["facts"], res["source"]),
                         ("red", 90, [{"check": "unit", "seconds": 7}], {"loc": "5"}, "ledger"))
        self.assertEqual(int(copies[0].stat().st_mtime), int(end.timestamp()))
        self.assertEqual(sum("no readable date" in s for s in self.said), 2)


if __name__ == "__main__":
    unittest.main()

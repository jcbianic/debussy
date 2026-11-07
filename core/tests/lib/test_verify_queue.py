import json
import os
import unittest
from datetime import datetime, timezone

from tests.support import tmp_home
import verify_queue as VQ

NOW = datetime(2026, 10, 4, 12, 0, tzinfo=timezone.utc)
LOG = "[WAITING] Lint\n[RUNNING] Lint\n[WAITING] Unit tests\n[SUCCESS] Lint\n[FAIL] Unit tests\nnoise [FAIL] x\n"


class Pure(unittest.TestCase):
    def test_secs_since(self):
        self.assertEqual(VQ.secs_since("2026-10-04T11:59:00+00:00", NOW), 60)
        self.assertEqual(VQ.secs_since("2026-10-04T12:00:30+00:00", NOW), 0)   # clock ahead: 0, never negative
        for bad in (None, "bad", "2026-10-04T11:59:00"):   # naive against an aware now
            with self.subTest(iso=bad):
                self.assertIsNone(VQ.secs_since(bad, NOW))

    def test_check_slug(self):
        self.assertEqual(VQ.check_slug("Backend: Pytest (unit)"), "backend-pytest-unit")

    def test_mode_of(self):
        for name, mode in (("full-abc-2026-10-04.json", "full"), ("1-release-1.3.11-abcd.json", "full"),
                           ("1-targeted-abcd.json", "targeted"), ("1-pr2041-abcd.json", "fast")):
            with self.subTest(name=name):
                self.assertEqual(VQ.mode_of(name), mode)


class Files(unittest.TestCase):
    def setUp(self):
        self.runtime = tmp_home(self) / "runtime"
        self.v = VQ.vdir(self.runtime)

    def put(self, rel, data, mtime=None):
        p = self.v / rel
        p.write_text(data if isinstance(data, str) else json.dumps(data))
        if mtime is not None:
            os.utime(p, (mtime, mtime))
        return p

    def test_log_checks_last_state_wins(self):
        log = self.put("logs/r.log", LOG)
        self.assertEqual(VQ.log_checks(log), [{"name": "Lint", "check": "lint", "state": "SUCCESS"},
                                              {"name": "Unit tests", "check": "unit-tests", "state": "FAIL"}])
        self.assertEqual(VQ.log_checks(self.v / "logs/missing.log"), [])

    def test_read_ledger(self):
        led = self.put("ledger", "result=red\nsha=abc\ncheck_lint=SUCCESS|12\ncheck_unit-tests=FAIL|\nfact_coverage=81%\nnoequals\n")
        self.assertEqual(VQ.read_ledger(str(led)), {
            "result": "red", "sha": "abc", "facts": {"coverage": "81%"},
            "checks": {"lint": {"state": "SUCCESS", "seconds": 12}, "unit-tests": {"state": "FAIL", "seconds": None}}})
        self.assertIsNone(VQ.read_ledger(None))
        self.assertIsNone(VQ.read_ledger(str(self.v / "missing")))

    def test_result_row_falls_back_on_the_log(self):
        log = self.put("logs/r.log", LOG)
        led = self.put("ledger", "result=green\ncheck_lint=FAIL|3\n")   # a later run's ledger: not this answer's
        row = VQ.result_row({"id": "r", "status": "red", "ledger": str(led), "output_log": str(log)})
        self.assertEqual((row["mode"], row["failed"]), ("fast", [{"check": "unit-tests", "seconds": None}]))

    def test_result_row_reads_its_ledger(self):
        led = self.put("ledger", "result=red\ncheck_lint=FAIL|3\nfact_n=2\n")
        row = VQ.result_row({"id": "r", "status": "red", "ledger": str(led), "mode": "full"})
        self.assertEqual((row["mode"], row["failed"], row["facts"]), ("full", [{"check": "lint", "seconds": 3}], {"n": "2"}))

    def test_requester_of(self):
        (self.runtime / "sessions/s1.json").write_text(json.dumps({"role": "build-1948", "scope": {"dept": "tech"}}))
        (self.runtime / "evil.json").write_text(json.dumps({"role": "outside", "dept": "x"}))
        cache = {}
        self.assertEqual(VQ.requester_of(self.runtime, "director", cache), {"requester_role": "toi", "requester_dept": None})
        self.assertEqual(VQ.requester_of(self.runtime, "s1", cache), {"requester_role": "build-1948", "requester_dept": "tech"})
        # A rid with a / reads no file, even one that exists there.
        self.assertEqual(VQ.requester_of(self.runtime, "../evil", cache), {"requester_role": None, "requester_dept": None})

    def test_snapshot(self):
        self.put("queue/200-pr1-aaaa.json", {"id": "200-pr1-aaaa", "pr": 1, "requester": "director"})
        self.put("queue/100-pr2-bbbb.json", {"id": "100-pr2-bbbb", "pr": 2})
        self.put("queue/300-release-1.3.11-cccc.json", {"id": "300-release-1.3.11-cccc", "release": "1.3.11"})
        self.put("current.json", {"id": "cur", "requester": "manual"})
        self.put("logs/cur.log", "[RUNNING] Lint\n")
        unit = [{"check": "unit-tests", "seconds": 5}]
        self.put("results/1-pr1-a.json", {"id": "1-pr1-a", "status": "green", "source": "run", "wait_s": 10}, 1000)
        self.put("results/2-pr2-b.json", {"id": "2-pr2-b", "status": "red", "source": "run", "wait_s": 30, "failed": unit}, 2000)
        self.put("results/3-pr3-c.json", {"id": "3-pr3-c", "status": "red", "source": "run", "wait_s": 20, "failed": unit}, 3000)
        self.put("results/4-targeted-d.json", {"id": "4-targeted-d", "status": "green", "mode": "targeted"}, 4000)
        s = VQ.snapshot(self.runtime)
        # A release's make ci first, then FIFO.
        self.assertEqual([r["id"] for r in s["queued"]], ["300-release-1.3.11-cccc", "100-pr2-bbbb", "200-pr1-aaaa"])
        self.assertEqual(s["queued"][2]["requester_role"], "toi")
        self.assertEqual(s["depth"], 4)
        self.assertEqual((s["current"]["checks"], s["current"]["requester_role"]),
                         ([{"name": "Lint", "check": "lint", "state": "RUNNING"}], "à la main"))
        self.assertIsNone(s["worker_pid"])
        self.assertEqual([r["id"] for r in s["recent"]["results"]], ["4-targeted-d", "3-pr3-c", "2-pr2-b", "1-pr1-a"])
        self.assertEqual({k: s[k] for k in ("avg_wait_s", "median_wait_s", "last_wait_s", "max_wait_s", "runs_counted")},
                         {"avg_wait_s": 20, "median_wait_s": 20, "last_wait_s": 20, "max_wait_s": 30, "runs_counted": 3})
        r = s["recent"]
        self.assertEqual((r["fast"], r["runs"], r["red"], r["red_rate"], r["top_failing"]),
                         (3, 3, 2, 0.67, {"check": "unit-tests", "count": 2}))

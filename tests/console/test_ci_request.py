"""bin/console /api/ship/ci (proposal 2026-10-08-d2): « Demander le make ci final »
from a release card writes to the governor and records the request
(bridge/straighten/<x.y.z>.ci.json); ci_requested holds it, and refuses another,
until a run of the release finished after it or a new head. Never a lot."""
import json
import unittest
from datetime import datetime, timedelta
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")
V, HEAD = "1.3.13", "a" * 40
REL = {"version": V, "branch": f"release/{V}", "head": HEAD, "kind": "release"}
LOT = {"version": "auto-2026-10-05", "branch": "auto/2026-10-05", "head": "b" * 40, "kind": "auto"}


@ice
class CiRequest(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.runtime, self.inbox = self.home / "runtime", self.home / "bridge/inbox"
        for name, val in (("RUNTIME", self.runtime), ("INBOX", self.inbox), ("wake", lambda: None)):
            p = mock.patch.object(CONSOLE, name, val)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(CONSOLE.CACHE, {"gh": [dict(REL), dict(LOT)]})
        p.start()
        self.addCleanup(p.stop)

    def ask(self, version=V):
        return CONSOLE.act("/api/ship/ci", {"version": version})

    def messages(self):
        return sorted(self.inbox.glob("*.md"))

    def requested(self, rel=REL):
        return CONSOLE.ci_requested(rel, CONSOLE.release_ci_runs(rel["branch"]))

    def run_result(self, finished: datetime):
        ns = int(finished.timestamp() * 1e9)
        (self.runtime / "verify/results" / f"{ns}-release-{V}-aaaaaaaa.json").write_text(json.dumps({
            "id": f"{ns}-release-{V}-aaaaaaaa", "release": V, "branch": REL["branch"], "sha": HEAD, "mode": "full",
            "status": "red", "source": "run", "finished_at": finished.isoformat(timespec="seconds")}))

    def test_a_lot_or_an_unknown_version_is_refused(self):
        for version in (LOT["version"], "9.9.9"):
            with self.assertRaises(ValueError):
                self.ask(version)
        self.assertEqual(self.messages(), [])

    def test_the_request_reaches_the_governor_and_a_second_is_refused(self):
        r = self.ask()
        self.assertEqual(r["thread"], f"straighten-{V}")
        [msg] = self.messages()
        text = msg.read_text()
        self.assertIn(f"thread: straighten-{V}", text)
        self.assertIn(f"[@console] demander le make ci final {V}", text)
        self.assertIsNotNone(self.requested())
        with self.assertRaises(ValueError):
            self.ask()
        self.assertEqual(len(self.messages()), 1)

    def test_an_older_run_keeps_it_a_newer_run_clears_it(self):
        self.ask()
        self.run_result(datetime.now(CONSOLE.PARIS) - timedelta(hours=1))
        self.assertIsNotNone(self.requested())
        self.run_result(datetime.now(CONSOLE.PARIS) + timedelta(minutes=1))
        self.assertIsNone(self.requested())
        self.ask()   # asked again on the same head: a new request
        self.assertEqual(len(self.messages()), 2)

    def test_a_new_head_clears_it(self):
        self.ask()
        self.assertIsNone(self.requested(REL | {"head": "c" * 40}))

    def test_a_queued_run_of_the_release_holds_it(self):
        at = CONSOLE.now_iso()
        (self.runtime / "verify/queue" / f"1-release-{V}-aaaaaaaa.json").write_text(json.dumps(
            {"id": f"1-release-{V}-aaaaaaaa", "release": V, "sha": HEAD, "mode": "full", "requested_at": at}))
        self.assertEqual(self.requested(), at)
        with self.assertRaises(ValueError):
            self.ask()
        self.assertEqual(self.messages(), [])


if __name__ == "__main__":
    unittest.main()

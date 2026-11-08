"""Sync: the push of main to origin, at the service tier: a fake git, a throwaway home, no process, no wait."""
import fcntl
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.git import GitError, Refusal  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402
from guildery.service.sync import Sync  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
OLD, NEW = "a" * 40, "b" * 40


class FakeGit:
    """origin/main at `old`, main at `new`; `ahead`/`behind` what rev-list counts; `ancestor` the merge-base answer."""

    def __init__(self, ahead=2, behind=0, ancestor=True, fetch_error=None, push_refusal=None):
        self.ahead, self.behind, self.ancestor = ahead, behind, ancestor
        self.fetch_error, self.push_refusal, self.calls = fetch_error, push_refusal, []

    def fetch(self, *refspecs):
        self.calls.append(("fetch", refspecs))
        if self.fetch_error:
            raise self.fetch_error

    def read(self, *args):
        self.calls.append(args)
        if args[0] == "rev-parse":
            return OLD if "origin" in args[1] else NEW
        if args[0] == "rev-list":
            return str(self.ahead if args[2].startswith(OLD) else self.behind)
        if args[0] == "merge-base":
            if not self.ancestor:
                raise GitError("not an ancestor", 1)
            return ""
        raise AssertionError(args)

    def push(self, src, branch, *, expect):
        self.calls.append(("push", src, branch, expect))
        return self.push_refusal


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.store = StateStore(self.home, clock=lambda: NOW)
        self.told, self.slept = [], []
        self.clock = [0.0]

    def sync(self, git, wait=300):
        ledger = Ledger(self.store, Settings.load(self.home, {}), home=self.home, git=None, clock=lambda: NOW)
        return Sync(git, self.store, ledger, self.told.append, wait=wait, sleep=self._sleep, monotonic=lambda: self.clock[0])

    def _sleep(self, s):
        self.slept.append(s)
        self.clock[0] += s

    def events(self):
        return Ledger(self.store, Settings.load(self.home, {}), home=self.home, clock=lambda: NOW).events()


class Run(Case):
    def test_pushes_main_alone_and_records_it(self):
        g = FakeGit(ahead=3)
        r = self.sync(g).run()
        self.assertEqual((r.kind, r.message), ("ok", f"sync: pushed 3 commit(s) to origin/main, {OLD[:7]} → {NEW[:7]}"))
        self.assertEqual(g.calls[-1], ("push", "refs/heads/main", "main", None))   # plain: never a lease, never forced
        self.assertEqual(g.calls[0], ("fetch", ("+refs/heads/main:refs/remotes/origin/main",)))
        [e] = self.events()
        self.assertEqual((e["kind"], e["commits"], e["old"], e["new"]), ("sync.ok", 3, OLD, NEW))
        self.assertEqual(self.told, [])

    def test_nothing_to_push_is_silent(self):
        g = FakeGit(ahead=0)
        self.assertEqual(self.sync(g).run().kind, "current")
        self.assertEqual((self.events(), self.told), ([], []))
        self.assertNotIn("push", [c[0] for c in g.calls])

    def test_a_diverged_origin_is_refused_never_forced(self):
        g = FakeGit(ahead=1, behind=2, ancestor=False)
        r = self.sync(g).run()
        self.assertEqual(r.kind, "refused")
        self.assertEqual(r.message, "sync: refused: origin/main diverged from main (1 ahead, 2 behind); nothing pushed")
        [e] = self.events()
        self.assertEqual((e["kind"], e["reason"], e["ahead"], e["behind"]), ("sync.refused", "diverged", 1, 2))
        self.assertIn("a divergé de main (main : 1 devant, 2 derrière)", self.told[0])
        self.assertNotIn("push", [c[0] for c in g.calls])

    def test_a_failed_fetch_or_push_is_an_event_and_a_notice(self):
        for g, step, code in ((FakeGit(fetch_error=GitError("x", 128, "\nfatal: no route\nmore")), "fetch", 128),
                              (FakeGit(push_refusal=Refusal("! rejected\nsecond", 1)), "push", 1)):
            with self.subTest(step=step):
                self.told.clear()
                r = self.sync(g).run()
                self.assertEqual(r.kind, "failed")
                e = self.events()[-1]
                self.assertEqual((e["kind"], e["step"], e["code"]), ("sync.failed", step, code))
                self.assertEqual(r.message, f"sync: {step} failed ({code}): {e['stderr']}")
                self.assertEqual(len(self.told), 1)
        self.assertEqual(self.events()[0]["stderr"], "fatal: no route")   # the first line only

    def test_a_landing_holding_the_lock_is_waited_for_then_failed(self):
        (self.home / "runtime").mkdir()
        with open(self.home / "runtime/land.lock", "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            g = FakeGit()
            r = self.sync(g, wait=1).run()
        self.assertEqual(r.kind, "failed")
        self.assertEqual(r.message, "sync: lock failed (1): runtime/land.lock held for 1s by a landing")
        self.assertGreaterEqual(sum(self.slept), 1)
        self.assertEqual(g.calls, [])   # nothing touched while a landing runs
        self.assertEqual(self.events()[0]["step"], "lock")


if __name__ == "__main__":
    unittest.main()

"""Control.drain (bin/spawn-drain): the oldest chantier waiting in runtime/spawn-queue/ starts if it may, else it stays or
is dropped; the dry run's lines; the locks. Fakes: no subprocess, no gh, no quota fetch."""
import fcntl
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from tests.guildery.test_sessions import CONF, Case  # noqa: E402


class Drain(Case):
    def setUp(self):
        super().setUp()
        self.build(CONF.replace('SPAWN_GAP_S="0"', 'SPAWN_GAP_S="180"') + 'PRODUCT_REPO="o/inklyne"\n')
        self.q = self.home / "runtime/spawn-queue"
        self.cwd = self.home / "wt"
        self.cwd.mkdir()
        self.said, self.started, self.rc, self.usage = [], [], (0, "0123abcd-1111\n"), 0

    def enqueue(self, name="20261103T120000-1-review-7", role="review-7", args=None, prompt="Relis.", at=None, **doc):
        self.q.mkdir(parents=True, exist_ok=True)
        (self.q / f"{name}.json").write_text(json.dumps({
            "queued_at": (at or self.now - timedelta(minutes=7)).isoformat(timespec="seconds"), "role": role,
            "reason": "dernier chantier démarré il y a 60s", "args": args if args is not None else ["--cwd", str(self.cwd)],
            "prompt": f"{name}.prompt.md", **doc}))
        if prompt is not None:
            (self.q / f"{name}.prompt.md").write_text(prompt)
        return name

    def drain(self, dry=False):
        def spawn(argv):
            self.started.append(argv)
            return self.rc
        self.svc.control.drain(dry=dry, usage_rc=lambda: self.usage, spawn=spawn, say=self.said.append, sleep=self.slept.append)

    def log(self) -> str:
        p = self.home / "runtime/logs/tick.log"
        return p.read_text() if p.exists() else ""

    def entries(self):
        return sorted(p.name for p in self.q.glob("*.json")) if self.q.exists() else []

    def test_nothing_waiting_says_empty_in_a_dry_run_only(self):
        self.drain()
        self.drain(dry=True)
        self.assertEqual(self.said, ["spawn-queue: empty"])

    def test_the_oldest_starts_with_its_options_and_goes(self):
        old = self.enqueue("20261103T110000-1-review-7")
        self.enqueue("20261103T120000-2-build-9", role="build-9")
        self.drain()
        self.assertEqual(self.started, [["review-7", "--cwd", str(self.cwd), "--queued", old + ".json", "--prompt-file", str(self.q / f"{old}.prompt.md")]])
        self.assertEqual(self.entries(), ["20261103T120000-2-build-9.json"])
        self.assertFalse((self.q / f"{old}.prompt.md").exists())
        self.assertIn("spawn-queue: review-7 démarré 0123abcd après 7 min d'attente (mis en attente pour : dernier chantier démarré il y a 60s), 1 encore en attente", self.log())

    def test_held_guards_leave_the_entry_and_log_nothing(self):
        self.enqueue()
        for setup, why in ((lambda: (self.home / "operating").mkdir(exist_ok=True) or (self.home / "operating/NO_BUILD").write_text(""),
                            "chantiers off (operating/NO_BUILD)"),
                           (lambda: (self.home / "operating/NO_BUILD").unlink() or (self.home / "operating/PAUSE").write_text(""), "operating/PAUSE"),
                           (lambda: (self.home / "operating/PAUSE").unlink() or (self.home / "runtime/quota.hardstop").write_text(""),
                            "quota hard-stop (runtime/quota.hardstop)"),
                           (lambda: (self.home / "runtime/quota.hardstop").unlink() or setattr(self, "usage", 2), "usage check rc=2")):
            setup()
            self.said.clear()
            self.drain(dry=True)
            self.assertEqual(self.said, [f"spawn-queue: 1 waiting, review-7 held (7 min): {why}"])
        self.usage = 0
        self.put("runtime/sessions/0000aaaa.json", {"id": "0000aaaa", "role": "build-6", "status": "done", "worker": True,
                                                    "started_at": (self.now - timedelta(seconds=60)).isoformat()})
        self.said.clear()
        self.drain()
        self.drain(dry=True)
        self.assertEqual(self.said, ["spawn-queue: 1 waiting, review-7 held (7 min): dernier chantier démarré il y a 60s (SPAWN_GAP_S 180)"])
        self.assertEqual((self.started, self.entries(), self.log()), ([], ["20261103T120000-1-review-7.json"], ""))

    def test_an_unreadable_entry_is_dropped(self):
        self.q.mkdir(parents=True)
        (self.q / "20261103T110000-1-x.json").write_text("not json")
        (self.q / "20261103T110000-1-x.prompt.md").write_text("p")
        self.drain()
        self.assertEqual(list(self.q.glob("*")), [])
        self.assertIn("spawn-queue: 20261103T110000-1-x.json illisible, abandonné", self.log())

    def test_dropped_when_its_work_is_gone(self):
        self.put("runtime/sessions/1111bbbb.json", {"id": "1111bbbb-x", "role": "review-7", "status": "running"})
        self.enqueue()
        self.drain()
        self.assertEqual(self.entries(), [])
        self.assertIn("review-7 abandonné après 7 min d'attente (review-7 déjà en cours, 1111bbbb)", self.log())
        self.enqueue(prompt="")
        self.put("runtime/sessions/1111bbbb.json", {"id": "1111bbbb-x", "role": "review-7", "status": "done"})
        self.drain()
        self.assertIn("(prompt 20261103T120000-1-review-7.prompt.md absent)", self.log())
        self.enqueue(args=["--cwd", str(self.home / "gone")])
        self.drain()
        self.assertIn(f"(dossier {self.home / 'gone'} disparu)", self.log())
        self.assertEqual((self.started, self.entries()), ([], []))

    def test_items_no_longer_open_drop_it_and_a_gh_failure_keeps_it(self):
        self.github.rest["repos/o/inklyne/issues/8"] = {"state": "closed"}
        self.enqueue(args=["--item", "issue-8", "--item", "bogus"])
        self.drain()
        self.assertEqual(self.entries(), [])
        self.assertIn("(plus rien d'ouvert : issue-8 CLOSED)", self.log())
        self.enqueue(args=["--item", "issue-9"])
        self.drain()   # no answer for #9: gh failed
        self.assertEqual(self.entries(), ["20261103T120000-1-review-7.json"])
        self.assertIn("review-7 gardé : gh issue view 9 a échoué", self.log())
        self.assertEqual(self.started, [])

    def test_spawn_outcomes(self):
        self.enqueue()
        self.rc = (3, "refusing to spawn: pace\nretry later\n")
        self.drain()
        self.assertEqual(len(self.entries()), 1)
        self.assertIn("review-7 gardé : refusing to spawn: pace retry later", self.log())
        self.rc = (2, "invalid")
        self.drain()
        self.assertEqual(self.entries(), [])
        self.assertIn("(spawn refusé, exit 2 : invalid)", self.log())

    def test_a_dry_run_prints_the_acts_and_writes_nothing(self):
        name = self.enqueue(args=["--cwd", str(self.cwd), "--item", "pr-7"])
        self.drain(dry=True)
        self.assertEqual(self.said, [
            "spawn-queue: 1 waiting, start the oldest, review-7 (7 min)",
            "    act: gh pr view 7 -R o/inklyne --json state --jq .state",
            "    spawn-queue: état de pr-7 non évalué : dépend de gh",
            f"    act: bin/guildery spawn review-7 --cwd wt --item pr-7 --queued <now>-1-review-7.json --prompt-file runtime/spawn-queue/<now>-1-review-7.prompt.md"])
        self.assertEqual((self.started, self.entries(), self.log()), ([], [name + ".json"], ""))

    def test_one_drain_at_a_time(self):
        self.enqueue()
        (self.home / "runtime").mkdir(exist_ok=True)
        with open(self.home / "runtime/spawn-drain.lock", "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            self.drain()
        self.assertEqual(self.started, [])
        with open(self.home / "runtime/spawn-queue.lock", "a") as f:   # a start or a rename under way: 5 s, then nothing
            fcntl.flock(f, fcntl.LOCK_EX)
            self.drain()
        self.assertEqual((self.started, len(self.slept)), ([], 49))


if __name__ == "__main__":
    unittest.main()

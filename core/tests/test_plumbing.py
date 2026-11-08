"""bin/lib/plumbing.py (proposal 2026-11-01-d2): the snapshot of the queues, read
the way bin/tick reads them, on a throwaway home."""
import json
import os
import subprocess
import time
import unittest

from tests.support import tmp_home

import plumbing

NOW = 1_793_500_000.0


class Plumbing(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "departments/roster.json").write_text(
            '{"departments": [{"id": "governor"}, {"id": "security"}, {"id": "data"}]}\n')

    def msg(self, rel: str, ago: int, head: str = "", body: str = "Corps du message.") -> None:
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"---\n{head}---\n{body}\n")
        os.utime(p, (NOW - ago,) * 2)

    def snap(self) -> dict:
        return plumbing.snapshot(self.home, now=NOW, dry=False, systemd=False)

    @staticmethod
    def q(snap: dict, qid: str) -> dict:
        return next(q for q in snap["queues"] if q["id"] == qid)

    def test_a_seen_message_still_in_its_box_is_an_orphan(self):
        """bin/tick 4b never relaunches what runtime/to-<id>.spawned lists: left in the box, it is stuck."""
        box = "bridge/inbox/to-security"
        self.msg(f"{box}/old.md", 12 * 86400, "from: product\nthread: grill-1.4.6\n", body="q1 A : secret du fil")
        self.msg(f"{box}/new.md", 60, "from: governor\nthread: gov-security\n")
        (self.home / "runtime/to-security.spawned").write_text(
            f"{self.home / box / 'old.md'}\n{self.home / box / 'gone.md'}\n")
        s = self.snap()
        q = self.q(s, "to-security")
        self.assertEqual((q["count"], q["orphans"], q["level"], q["step"]), (2, 1, "red", "4b"))
        by = {i["file"]: i for i in q["items"]}
        self.assertTrue(by["old.md"]["orphan"])
        self.assertEqual((by["old.md"]["from"], by["old.md"]["thread"]), ("product", "grill-1.4.6"))
        self.assertFalse(by["new.md"]["orphan"])
        self.assertEqual([i["file"] for i in s["waiting"] if i["orphan"]], ["old.md"])
        # The snapshot keeps who, when and which thread, never the message itself.
        self.assertNotIn("secret du fil", json.dumps(s, ensure_ascii=False))

    def test_no_improve_queue_is_listed_any_more(self):
        """A full pool refuses an improve-* and queues nothing: a left-over file of runtime/improve-queue/ is read by nobody."""
        (self.home / "runtime/improve-queue").mkdir(parents=True)
        (self.home / "runtime/improve-queue/2026-11-01-d1").write_text("2026-11-01T08:00:00+01:00\n")
        s = self.snap()
        self.assertNotIn("improve-queue", [q["id"] for q in s["queues"]])
        self.assertNotIn("runtime/improve-queue/", s["sources"])

    def test_an_unrouted_message_waits_for_step_2_and_says_where_it_goes(self):
        self.msg("bridge/inbox/20261101T000000-director.md", 30, "from: director\nto: data\n")
        self.msg("bridge/inbox/20261101T000001-director.md", 20, "from: director\nto: nobody\n")
        q = self.q(self.snap(), "inbox")
        self.assertEqual((q["step"], q["count"], q["orphans"]), ("2", 2, 0))
        self.assertEqual([i["status"] for i in q["items"]],
                         ["routé à l'étape 2 vers to-data/", "routé à l'étape 2 vers to-governor/"])

    def test_the_queue_age_is_its_oldest_message(self):
        """Its `at:` when it has one, else the file's mtime (the order bin/tick reads them in)."""
        mail = "runtime/mailboxes/governor"
        (self.home / mail).mkdir(parents=True, exist_ok=True)
        for name, ago in (("a-drive.md", 120), ("b-land.md", 7200), ("c-sweep.md", 600)):
            p = self.home / mail / name
            p.write_text("from: drive\n\nBudget on pace.\n")
            os.utime(p, (NOW - ago,) * 2)
        q = self.q(self.snap(), "mail-governor")
        self.assertEqual((q["count"], q["oldest"]["file"], q["oldest"]["age_s"], q["level"]), (3, "b-land.md", 7200, "amber"))
        # A message whose `at:` is older than its file (a later edit moved the mtime).
        at = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(NOW - 3 * 86400))
        self.msg("bridge/inbox/to-data/edited.md", 10, f"from: product\nat: {at}\n")
        self.msg("bridge/inbox/to-data/plain.md", 86400, "from: product\n")
        q = self.q(self.snap(), "to-data")
        self.assertEqual((q["oldest"]["file"], q["oldest"]["age_s"]), ("edited.md", 3 * 86400))

    def test_a_refusal_whose_branch_is_gone_is_residue_not_waiting(self):
        """bin/tick 2c reads runtime/land/<slug> only for an existing improve-* branch."""
        def git(*a):
            return subprocess.run(["git", "-C", str(self.home), *a], check=True, capture_output=True, text=True).stdout
        git("init", "-q", "-b", "main")
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x")
        git("branch", "improve-live")
        head = git("rev-parse", "improve-live").strip()
        land = self.home / "runtime/land"
        land.mkdir()
        for slug, rec, ago in (("improve-live", f"3 {head}", 600), ("improve-gone", "1 " + "0" * 40, 30 * 86400)):
            (land / slug).write_text(rec + "\n")
            os.utime(land / slug, (NOW - ago,) * 2)
        s = self.snap()
        q = self.q(s, "land")
        self.assertEqual((q["count"], q["residue"], q["oldest"]["file"], q["level"]), (2, 1, "improve-live", "ok"))
        self.assertEqual([i["file"] for i in s["waiting"]], ["improve-live"])


if __name__ == "__main__":
    unittest.main()

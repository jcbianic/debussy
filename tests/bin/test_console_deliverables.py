"""bin/console deliverable / dept_work (proposal 2026-10-05-d17): a card's
`deliverable:` files, linked only under bridge/review/ or the department's own
departments/<id>/, newest first."""
import unittest
from datetime import datetime, timedelta
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")


@ice
class Deliverable(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        p = mock.patch.object(CONSOLE, "HOME", self.home)
        p.start()
        self.addCleanup(p.stop)
        for rel in ("bridge/review/promo/v3.mp4", "departments/marketing/contacts.md", "departments/design/secret.md",
                    "departments/marketing-old/x.md", "memory/journal/day.md"):
            (self.home / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.home / rel).write_text("x")

    def test_linked_under_review_or_own_folder(self):
        for rel, kind in (("bridge/review/promo/v3.mp4", "video"), ("departments/marketing/contacts.md", "md")):
            with self.subTest(rel=rel):
                self.assertEqual(CONSOLE.deliverable(rel, "marketing"), {"path": rel, "ok": True, "kind": kind})

    def test_path_normalized_when_inside(self):
        d = CONSOLE.deliverable("departments/marketing/../marketing/./contacts.md", "marketing")
        self.assertEqual((d["path"], d["ok"]), ("departments/marketing/contacts.md", True))
        d = CONSOLE.deliverable(str(self.home / "bridge/review/promo/v3.mp4"), "marketing")
        self.assertEqual((d["path"], d["ok"]), ("bridge/review/promo/v3.mp4", True))

    def test_never_linked_outside(self):
        (self.home / "departments/marketing/escape.md").symlink_to(self.home / "departments/design/secret.md")
        for rel in ("departments/design/secret.md", "departments/marketing/../design/secret.md",
                    "departments/marketing-old/x.md", "memory/journal/day.md", "/etc/passwd",
                    "bridge/review/../../memory/journal/day.md", "departments/marketing/escape.md",
                    "departments/marketing/missing.mp4", "departments/marketing", "bad\x00path"):
            with self.subTest(rel=rel):
                d = CONSOLE.deliverable(rel, "marketing")
                self.assertFalse(d["ok"])
                self.assertEqual(d["path"], rel)

    def test_unsafe_dept_gets_review_only(self):
        self.assertFalse(CONSOLE.deliverable("departments/design/secret.md", "../departments/design")["ok"])
        self.assertTrue(CONSOLE.deliverable("bridge/review/promo/v3.mp4", "../x")["ok"])


@ice
class DeptWorkFiles(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        p = mock.patch.object(CONSOLE, "HOME", self.home)
        p.start()
        self.addCleanup(p.stop)
        for rel in ("bridge/review/v1.mp4", "bridge/review/v3.mp4"):
            (self.home / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.home / rel).write_text("x")

    def test_newest_first_repeat_counted_at_latest(self):
        now = datetime.now(CONSOLE.PARIS)
        at = lambda h: CONSOLE.iso((now - timedelta(hours=h)).timestamp())   # noqa: E731
        msg = lambda h, who="guildery", inbound=False, work="", files=(): {   # noqa: E731
            "thread": "dept-marketing-1", "who": who, "inbound": inbound, "work": work,
            "deliverable": list(files), "at": at(h), "body": "Vidéo livrée"}
        msgs = [msg(5, who="director", inbound=True),
                msg(4, work="building", files=["bridge/review/v1.mp4"]),
                msg(3, files=["bridge/review/v3.mp4", "notes/elsewhere.md"]),
                msg(2, who="guildery", inbound=True, files=["bridge/review/v1.mp4"]),   # another department's ask
                msg(1, work="delivered", files=["bridge/review/v1.mp4"])]
        threads = [{"id": "dept-marketing-1", "subject": "dept-marketing", "archived": None, "title": "Vidéo",
                    "started": at(5), "last": at(1), "answered": True, "running": False}]
        [card] = CONSOLE.dept_work(msgs, threads)
        self.assertEqual(card["stage"], "delivered")
        self.assertEqual([(f["path"], f["ok"], f["at"]) for f in card["deliverables"]],
                         [("bridge/review/v1.mp4", True, at(1)), ("bridge/review/v3.mp4", True, at(3)),
                          ("notes/elsewhere.md", False, at(3))])


if __name__ == "__main__":
    unittest.main()

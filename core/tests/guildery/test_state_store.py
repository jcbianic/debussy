"""StateStore: atomic writes, the event log, frontmatter, mailboxes, locks."""
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.state_store import PARIS, StateStore  # noqa: E402

NOW = datetime(2026, 11, 3, 23, 30, 5, tzinfo=timezone.utc)   # 00:30:05 on the 4th in Paris


class StoreCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = StateStore(self.root, clock=lambda: NOW)


class Files(StoreCase):
    def test_json_roundtrip_and_absent(self):
        self.store.write("operating/x.json", {"é": [1, 2]})
        self.assertEqual(self.store.read("operating/x.json"), {"é": [1, 2]})
        self.assertIn("é", (self.root / "operating/x.json").read_text())
        self.assertIsNone(self.store.read("operating/none.json"))
        (self.root / "bad.json").write_text("{")
        self.assertIsNone(self.store.read("bad.json"))

    def test_text_and_bytes(self):
        self.store.write("a/b.md", "hello")
        self.store.write("a/c.bin", b"\x00\x01")
        self.assertEqual(self.store.read("a/b.md"), "hello")
        self.assertEqual((self.root / "a/c.bin").read_bytes(), b"\x00\x01")
        self.assertEqual(self.store.read("a/none.md"), "")

    def test_private_is_0600_and_default_is_not(self):
        self.store.write("s.json", {"k": 1}, private=True)
        self.assertEqual(stat.S_IMODE((self.root / "s.json").stat().st_mode), 0o600)
        self.store.write("p.json", {"k": 1})
        self.assertNotEqual(stat.S_IMODE((self.root / "p.json").stat().st_mode), 0o600)

    def test_a_writer_killed_before_the_rename_leaves_the_old_file_whole(self):
        self.store.write("d.json", {"v": "old"})
        with mock.patch("os.replace", side_effect=OSError("killed")):
            with self.assertRaises(OSError):
                self.store.write("d.json", {"v": "new" * 1000})
        self.assertEqual(self.store.read("d.json"), {"v": "old"})
        self.assertEqual([p.name for p in self.root.iterdir()], ["d.json"])   # no .part left

    def test_a_failed_first_write_leaves_nothing(self):
        with mock.patch("os.replace", side_effect=OSError("killed")):
            with self.assertRaises(OSError):
                self.store.write("n.json", {"v": 1})
        self.assertEqual(list(self.root.iterdir()), [])

    def test_the_new_content_is_fsynced_before_the_rename(self):
        order = []
        real_fsync, real_replace = os.fsync, os.replace
        with mock.patch("os.fsync", side_effect=lambda fd: (order.append("fsync"), real_fsync(fd))[1]), \
                mock.patch("os.replace", side_effect=lambda a, b: (order.append("replace"), real_replace(a, b))[1]):
            self.store.write("f.json", {})
        self.assertEqual(order, ["fsync", "replace"])

    def test_lock_excludes_a_second_holder_without_waiting(self):
        with self.store.lock("run/x.lock") as first:
            self.assertTrue(first)
            with self.store.lock("run/x.lock", wait=False) as second:
                self.assertFalse(second)
        with self.store.lock("run/x.lock", wait=False) as again:
            self.assertTrue(again)


class Events(StoreCase):
    def test_one_format_dated_by_the_paris_day(self):
        self.store.log("land.ok", slug="é", n=2)
        f = self.root / "memory/log/events/2026-11-04.jsonl"
        self.assertEqual(json.loads(f.read_text()),
                         {"ts": "2026-11-04T00:30:05+01:00", "kind": "land.ok", "slug": "é", "n": 2})
        self.assertIn("é", f.read_text())

    def test_the_events_own_time_wins(self):
        self.store.log("x", when=datetime(2026, 1, 2, 12, 0, tzinfo=PARIS))
        self.assertTrue((self.root / "memory/log/events/2026-01-02.jsonl").exists())

    def test_data_may_be_named_when_or_at(self):
        self.store.log("x", at="now")
        self.assertEqual(json.loads(next((self.root / "memory/log/events").iterdir()).read_text())["at"], "now")

    def test_concurrent_writers_never_interleave_a_line(self):
        def work(i):
            for j in range(50):
                self.store.log("t", who=i, pad="x" * 3000, j=j)
        threads = [threading.Thread(target=work, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        lines = next((self.root / "memory/log/events").iterdir()).read_text().splitlines()
        self.assertEqual(len(lines), 200)
        self.assertTrue(all(json.loads(l)["pad"] == "x" * 3000 for l in lines))


class Frontmatter(unittest.TestCase):
    fm = staticmethod(StateStore.frontmatter)

    def test_block_comment_and_quotes(self):
        meta, body = self.fm('---\nfrom: "gov"\nat: 2026-11-03 # note\nurl: http://x/#a\n---\n\nBody\n')
        self.assertEqual(meta, {"from": "gov", "at": "2026-11-03", "url": "http://x/#a"})
        self.assertEqual(body, "Body\n")

    def test_no_block_or_unclosed_is_not_frontmatter(self):
        self.assertEqual(self.fm("plain"), ({}, "plain"))
        self.assertEqual(self.fm("---\nfrom: a\nno end"), ({}, "---\nfrom: a\nno end"))

    def test_bare_from_only_when_asked(self):
        text = "from: land  extra\n\nthe body\n"
        self.assertEqual(self.fm(text), ({}, text))
        self.assertEqual(self.fm(text, bare_from=True), ({"from": "land"}, "the body\n"))


class Mailboxes(StoreCase):
    def test_bare_form_in_a_named_mailbox(self):
        p = self.store.post("governor", "straighten", "what.\n\n- a\n", "reparent-1.2")
        self.assertEqual(p, self.root / "runtime/mailboxes/governor/20261103T233005-reparent-1.2.md")
        self.assertEqual(p.read_text(), "from: straighten\n\nwhat.\n\n- a\n")
        self.assertEqual(StateStore.frontmatter(p.read_text(), bare_from=True), ({"from": "straighten"}, "what.\n\n- a\n"))

    def test_frontmatter_form_in_a_folder(self):
        inbox = self.root / "bridge/inbox"
        p = self.store.post(inbox, "judge", "  Body  ", "judge-q1", headers={"via": "auto", "empty": "", "none": None, "n": 3})
        self.assertEqual(p.read_text(), "---\nfrom: judge\nvia: auto\nn: 3\n---\nBody\n")
        self.assertEqual(StateStore.frontmatter(p.read_text())[0]["from"], "judge")

    def test_a_message_is_never_seen_half_written(self):
        with mock.patch("os.replace", side_effect=OSError("killed")):
            with self.assertRaises(OSError):
                self.store.post("governor", "x", "b", "s")
        box = self.root / "runtime/mailboxes/governor"
        self.assertEqual(list(box.glob("*")), [])


if __name__ == "__main__":
    unittest.main()

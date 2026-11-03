"""bin/console's watcher (proposal 2026-10-27-d4): watched_signature, one pass a turn
in three parts (common, events, transcripts), and Watch, which pushes the state.
A live stack's run.log and deploy.log, written at every line, change nothing; what
stacks() reads of a stack (env, status.json, deployed, want), a stack added or removed,
portal.token and a message do. A change of the live transcripts alone pushes the state
at most every 15 s; any other change at once."""
import os
import unittest
from pathlib import Path
from unittest import mock

from tests.support import ROOT, load_script, tmp_home, ice

CONSOLE = load_script("console")


@ice
class Signature(unittest.TestCase):
    def setUp(self):
        home = tmp_home(self)
        for k, v in list(vars(CONSOLE).items()):   # every path the console fixes at import, into the throwaway home
            if isinstance(v, Path) and v.is_relative_to(ROOT):
                p = mock.patch.object(CONSOLE, k, home / v.relative_to(ROOT))
                p.start()
                self.addCleanup(p.stop)
        self.transcript = home / "transcript.jsonl"
        p = mock.patch.object(CONSOLE.FACTORY, "watched", lambda: [self.transcript])
        p.start()
        self.addCleanup(p.stop)
        self.stacks = home / "runtime/stacks"
        self.stack = self.stacks / "1-6-0"
        self.stack.mkdir(parents=True)
        for f, text in (("env", "RELEASE=1.6.0\n"), ("status.json", '{"status": "up"}'), ("deployed", "abc\n"),
                        ("run.log", "start\n"), ("deploy.log", "build\n")):
            self.write(self.stack / f, text, 1_700_000_000)
        self.write(self.transcript, "{}\n", 1_700_000_000)
        self.write(self.stacks / "portal.token", "t0\n", 1_700_000_000)

    @staticmethod
    def write(f: Path, text: str, ts: int, append: bool = False):
        with f.open("a" if append else "w") as fh:
            fh.write(text)
        os.utime(f, (ts, ts))

    def test_a_stack_log_line_changes_nothing(self):
        before = CONSOLE.watched_signature()
        for f in ("run.log", "deploy.log"):
            self.write(self.stack / f, "a line\n", 1_700_000_100, append=True)
        self.assertEqual(CONSOLE.watched_signature(), before)

    def test_what_the_state_reads_of_a_stack_changes_the_common_part(self):
        for f in ("env", "status.json", "deployed", "want"):
            with self.subTest(file=f):
                before = CONSOLE.watched_signature()[0]
                self.write(self.stack / f, "changed\n", 1_700_000_200)
                self.assertNotEqual(CONSOLE.watched_signature()[0], before)

    def test_want_dropped_changes_the_common_part(self):
        self.write(self.stack / "want", "2026-10-31\n", 1_700_000_000)
        before = CONSOLE.watched_signature()[0]
        (self.stack / "want").unlink()
        self.assertNotEqual(CONSOLE.watched_signature()[0], before)

    def test_a_new_stack_changes_the_common_part(self):
        before = CONSOLE.watched_signature()[0]
        (self.stacks / "1-7-0").mkdir()
        self.assertNotEqual(CONSOLE.watched_signature()[0], before)

    def test_portal_token_changes_the_common_part(self):
        before = CONSOLE.watched_signature()[0]
        self.write(self.stacks / "portal.token", "t1\n", 1_700_000_300)
        self.assertNotEqual(CONSOLE.watched_signature()[0], before)

    def test_a_message_changes_the_common_part(self):
        before = CONSOLE.watched_signature()[0]
        self.write(CONSOLE.INBOX / "2026-10-31-hello.md", "bonjour\n", 1_700_000_400)
        self.assertNotEqual(CONSOLE.watched_signature()[0], before)

    def test_a_transcript_moves_its_own_part_by_15_s_bucket(self):
        common, events, tr = CONSOLE.watched_signature()
        self.write(self.transcript, "{}\n", 1_700_000_005, append=True)   # same 15 s bucket
        self.assertEqual(CONSOLE.watched_signature(), (common, events, tr))
        self.write(self.transcript, "{}\n", 1_700_000_020, append=True)
        self.assertEqual(CONSOLE.watched_signature()[:2], (common, events))
        self.assertNotEqual(CONSOLE.watched_signature()[2], tr)


@ice
class Turn(unittest.TestCase):
    def setUp(self):
        self.watch = CONSOLE.Watch()
        self.assertEqual(self.watch.turn(("c", "e", "t0"), 1000.0), (True, True))   # the first turn pushes and observes

    def test_transcripts_alone_push_at_most_every_15_s(self):
        self.assertEqual(self.watch.turn(("c", "e", "t1"), 1005.0), (False, False))
        self.assertEqual(self.watch.turn(("c", "e", "t2"), 1014.9), (False, False))
        self.assertEqual(self.watch.turn(("c", "e", "t2"), 1015.0), (True, False))   # held, pushed once due
        self.assertEqual(self.watch.turn(("c", "e", "t3"), 1020.0), (False, False))

    def test_unchanged_pushes_nothing(self):
        self.assertEqual(self.watch.turn(("c", "e", "t0"), 1100.0), (False, False))

    def test_events_push_at_once_without_observe(self):
        self.assertEqual(self.watch.turn(("c", "e1", "t0"), 1001.0), (True, False))

    def test_common_pushes_at_once_and_observes_carrying_the_transcripts(self):
        self.assertEqual(self.watch.turn(("c", "e", "t1"), 1002.0), (False, False))
        self.assertEqual(self.watch.turn(("c1", "e", "t1"), 1003.0), (True, True))
        self.assertEqual(self.watch.turn(("c1", "e", "t1"), 1004.0), (False, False))   # t1 went with that push
        self.assertEqual(self.watch.turn(("c1", "e", "t2"), 1016.0), (False, False))   # 15 s from that push, not the first
        self.assertEqual(self.watch.turn(("c1", "e", "t2"), 1018.0), (True, False))


if __name__ == "__main__":
    unittest.main()

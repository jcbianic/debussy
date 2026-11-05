"""The supervision board (SUP-12): what the console's Supervision panel reads, built from the registry, the supervisors' files
and the session records, writing nothing. A throwaway home seeded by console2/gateway/tests/supervision_fixture.py, an
injected clock."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "console2/gateway/tests"))

import supervision_fixture  # noqa: E402
from guildery.domain import supervision_board  # noqa: E402
from guildery.service.supervision_board import SupervisionBoard  # noqa: E402
from tests.support import tmp_home  # noqa: E402

T0 = datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc)   # 15:00 in Paris


class Domain(unittest.TestCase):
    def test_an_instance_is_down_from_its_second_failure_in_a_row(self):
        self.assertEqual([supervision_board.down(n) for n in (0, 1, 2, 3)], [False, False, True, True])

    def test_an_unknown_wake_mode_reads_off(self):
        self.assertEqual([supervision_board.mode(w) for w in ("off", "dry", "on", " on ", "", "nope", None)],
                         ["off", "dry", "on", "on", "off", "off", "off"])

    def test_the_board_master_is_absent_without_its_prompt_whatever_else(self):
        state = supervision_board.board_master_state
        self.assertEqual(state(prompt=False, failures=5, running=True), "absent")
        self.assertEqual(state(prompt=True, failures=2, running=False), "down")
        self.assertEqual(state(prompt=True, failures=0, running=True), "running")
        self.assertEqual(state(prompt=True, failures=1, running=False), "idle")

    def test_an_excerpt_is_cut_at_a_word_and_says_so(self):
        self.assertEqual(supervision_board.excerpt("  court  "), "court")
        self.assertEqual(supervision_board.excerpt("un deux trois quatre", 10), "un deux …")

    def test_a_thread_is_oldest_first_and_keeps_the_newest(self):
        at = lambda h: datetime(2026, 11, 5, h, tzinfo=timezone.utc)   # noqa: E731
        msgs = [{"at": at(9), "text": "b"}, {"at": None, "text": "sans date"}]
        replies = [{"at": at(8), "text": "a"}, {"at": at(10), "text": "c"}]
        self.assertEqual([e["text"] for e in supervision_board.thread(msgs, replies)], ["a", "b", "c"])
        self.assertEqual([e["text"] for e in supervision_board.thread(msgs, replies, limit=2)], ["b", "c"])


class Case(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.now = T0
        self.seeded = supervision_fixture.seed(self.home, T0)
        self.env = {"GUILDERY_HOME": str(self.home), "HOME": str(self.home)}

    def board(self, **env) -> SupervisionBoard:
        return SupervisionBoard.for_tree(ROOT, {**self.env, **env}, clock=lambda: self.now)

    def tree(self) -> dict:
        return {str(p.relative_to(self.home)): p.read_bytes() for p in sorted(self.home.rglob("*")) if p.is_file()}


class Overview(Case):
    def test_the_second_instance_failed_twice_and_is_the_one_down(self):
        o = self.board().overview()
        self.assertEqual(o["at"], T0)
        self.assertEqual([(i["id"], i["failures"], i["down"]) for i in o["instances"]],
                         [("tm-self-1", 0, False), ("tm-self-2", 2, True)])
        self.assertEqual(o["down"], ["tm-self-2"])

    def test_the_slots_are_the_registry_s_ended_ones_included(self):
        s0, s1, s2, _ = self.seeded["cards"]
        tm1 = self.board().overview()["instances"][0]
        self.assertEqual([(s["card"], s["outcome"]) for s in tm1["slots"]], [(s0, "landed"), (s1, None), (s2, None)])
        self.assertIsNotNone(tm1["slots"][0]["ended_at"])

    def test_the_board_master_is_absent_while_its_prompt_is_missing(self):
        self.assertEqual(self.board().overview()["board_master"]["state"], "absent")
        (self.home / "operating/prompts").mkdir(parents=True, exist_ok=True)
        (self.home / "operating/prompts/boardmaster.md").write_text("You are the Board Master.\n")
        self.assertEqual(self.board().overview()["board_master"]["state"], "idle")

    def test_the_wake_mode_is_off_for_an_unknown_word(self):
        self.assertEqual(self.board(SUP_WAKE="nope").overview()["mode"], "off")
        self.assertEqual(self.board(SUP_WAKE="dry").overview()["mode"], "dry")

    def test_no_improve_then_pause_say_why_supervision_is_held(self):
        self.assertIsNone(self.board().overview()["paused"])
        (self.home / "operating").mkdir(exist_ok=True)
        (self.home / "operating/PAUSE").write_text("x\n")
        self.assertEqual(self.board().overview()["paused"], "PAUSE")
        (self.home / "operating/NO_IMPROVE").write_text("x\n")
        self.assertEqual(self.board().overview()["paused"], "NO_IMPROVE")

    def test_reading_writes_nothing(self):
        before = self.tree()
        self.board().overview()
        self.assertEqual(self.tree(), before)


if __name__ == "__main__":
    unittest.main()

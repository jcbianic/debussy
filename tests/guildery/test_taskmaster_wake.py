"""domain/taskmaster_wake.py (SUP-11, design § 8.4, § 12): whether the tick wakes a task-master this pass (one test per row of
the decision table, first match wins) and the brief it hands it (one golden). Pure: classes, signals and `now` built here."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.domain import supervision  # noqa: E402
from guildery.domain.card_log import Journal  # noqa: E402
from guildery.domain.supervision import CardClass, InFlight, Signals  # noqa: E402
from guildery.domain.taskmaster_wake import Decision, State, brief, decide, state_of  # noqa: E402

NOW = datetime(2026, 11, 5, 14, 30, tzinfo=timezone.utc)   # 15:30 in Paris
HOUR = 3600


def ago(minutes: float) -> datetime:
    return NOW - timedelta(minutes=minutes)


def cls(card: str, c: str, key: str = "R1", since: datetime | None = None) -> CardClass:
    return CardClass(card, c, key, since or ago(30), c in supervision.JUDGMENT)


def go(state=State(), classes=(), inbox=(), failures=0, last_failure_at=None) -> Decision:
    return decide(state, list(classes), list(inbox), failures=failures, last_failure_at=last_failure_at, now=NOW, backoff_s=HOUR)


class Decide(unittest.TestCase):
    def test_a_retired_instance_or_one_with_no_card_and_no_inbox_is_skipped(self):
        self.assertEqual(go(State(retired=True), [cls("d1", "run-silent")]), Decision())
        self.assertEqual(go(State(), []), Decision())

    def test_a_wake_still_running_skips_even_with_an_inbox(self):
        self.assertEqual(go(State(running=True), [cls("d1", "run-silent")], ["1.md"]), Decision())

    def test_two_failures_hold_it_for_the_backoff_then_one_try(self):
        d = go(State(), [cls("d1", "run-silent")], failures=2, last_failure_at=ago(30))
        self.assertEqual((d.held, d.wake, d.save), ("failed", False, False))
        d = go(State(), [cls("d1", "run-silent")], failures=2, last_failure_at=ago(61))
        self.assertEqual((d.held, d.wake), ("", True))
        self.assertTrue(go(State(), [cls("d1", "run-silent")], failures=1, last_failure_at=ago(1)).wake)

    def test_an_inbox_wakes_it_whatever_the_cards(self):
        c = cls("d1", "moving")
        d = go(State(seen={"d1": "moving|R1"}), [c], ["1.md", "2.md"])
        self.assertEqual((d.wake, d.reason, d.digest), (True, "inbox (2)", supervision.digest([c], ["1.md", "2.md"])))

    def test_a_card_needing_judgment_not_yet_seen_wakes_it_and_says_which(self):
        d = go(State(seen={"d14": "moving|R1"}), [cls("d14", "run-silent"), cls("d15", "blocked", "x"), cls("d16", "moving")])
        self.assertEqual((d.wake, d.reason, d.save), (True, "changed: d14 run-silent, d15 blocked", False))
        self.assertEqual(d.seen, {"d14": "run-silent|R1", "d15": "blocked|x", "d16": "moving|R1"})

    def test_a_card_already_judged_wakes_nothing(self):
        classes = [cls("d14", "run-silent")]
        state = State(digest=supervision.digest(classes), seen={"d14": "run-silent|R1"})
        self.assertEqual(go(state, classes), Decision())

    def test_a_change_with_nothing_to_judge_is_saved_silently(self):
        d = go(State(digest="old", seen={"d1": "run-silent|R1"}), [cls("d1", "moving"), cls("d2", "landing", "t")])
        self.assertEqual((d.wake, d.save, d.seen), (False, True, {"d1": "moving|R1", "d2": "landing|t"}))

    def test_nothing_changed_is_nothing(self):
        classes = [cls("d1", "moving")]
        self.assertEqual(go(State(digest=supervision.digest(classes), seen={"d1": "moving|R1"}), classes), Decision())

    def test_director_overdue_wakes_once_per_ask(self):
        overdue = cls("d15", "director-overdue", "q2")
        d = go(State(seen={"d15": "awaiting-director|q2"}), [overdue])
        self.assertEqual((d.wake, d.flagged), (True, ("d15|q2",)))
        # the Director went away and came back: overdue again on the same ask, already flagged
        again = go(State(digest="x", seen={"d15": "awaiting-director|q2"}, flagged=("d15|q2",)), [overdue])
        self.assertEqual((again.wake, again.save), (False, True))
        # another card's ask with the same id is not flagged by it
        self.assertTrue(go(State(flagged=("d15|q2",)), [cls("d16", "director-overdue", "q2")]).wake)

    def test_the_state_reads_a_wake_document_and_nothing_malformed(self):
        s = state_of({"digest": "h", "seen": {"d1": "moving|R1", "d2": 3}, "flagged": ["d15|q2", 4]}, retired=True)
        self.assertEqual(s, State("h", {"d1": "moving|R1"}, ("d15|q2",), True, False))
        self.assertEqual(state_of(None), State())


class Brief(unittest.TestCase):
    def sig(self, card, **kw) -> Signals:
        return Signals(card=card, journal=kw.pop("journal", Journal(mode="orchestrated")), **kw)

    def test_the_golden_brief(self):
        j14 = Journal(mode="orchestrated", phase="build", go_at=ago(120), verdict="go", verdict_at=ago(120))
        s14 = self.sig("d14", journal=j14, run_id="R1", run_status="running", run_started_at=ago(100), activity_at=ago(45),
                       in_flight=InFlight("Bash", ago(45), "t1"), subagents_live=1)
        s15 = self.sig("d15", journal=Journal(mode="orchestrated", awaiting="director"), wait_since=ago(90), wait_item="q2",
                       director_active=True)
        classes = [cls("d17", "landing", "b"), cls("d14", "run-silent", "R1", ago(45)), cls("d16", "moving", "R6"),
                   cls("d15", "director-overdue", "q2", ago(90))]
        seen = {"d14": "moving|R1", "d15": "awaiting-director|q2", "d16": "moving|R6", "d17": "landing|b"}
        tails = {"d14": [{"at": "2026-11-05T13:01:00Z", "from": "engine", "kind": "say", "type": "info", "text": "relance"},
                         {"at": "2026-11-05T13:02:00Z", "from": "orchestrator", "kind": "phase", "label": "build"},
                         {"at": "2026-11-05T13:05:00Z", "from": "orchestrator", "kind": "say", "type": "info", "text": "tests verts"}]}
        text = brief(classes, seen, {"d14": s14, "d15": s15}, tails, [], NOW)
        self.assertEqual(text, """\
- d14 · moving → run-silent since 14:45 (45 min) · phase build · run R1 running · activity 45 min ago · sub-agents live 1
  in flight: Bash 45 min · episode d14:run-silent:20261105T134500 · acts this episode: none
  journal: 14:02 orchestrator phase build · 14:05 orchestrator say « tests verts »
- d15 · awaiting-director → director-overdue since 14:00 (90 min) · ask q2 · Director active after the ask · flag note: none yet
Unchanged cards: d16 (moving), d17 (landing)
""")

    def test_the_acts_of_the_episode_and_a_flag_note_are_shown(self):
        s14 = self.sig("d14", run_id="R1", run_status="running", run_started_at=ago(100), activity_at=ago(45))
        s15 = self.sig("d15", journal=Journal(mode="orchestrated", awaiting="director"), wait_since=ago(90), wait_item="q2")
        acts = [{"at": "2026-11-05T13:50:00Z", "by": "tm-self-1", "verb": "look", "card": "d14"},
                {"at": "2026-11-05T13:00:00Z", "by": "tm-self-1", "verb": "nudge", "card": "d14"},   # before the episode
                {"at": "2026-11-05T13:55:00Z", "by": "tm-self-1", "verb": "look", "card": "d9"}]
        tails = {"d15": [{"at": "2026-11-05T13:40:00Z", "from": "taskmaster", "kind": "note", "topic": "flag", "text": "Choisis A ou B",
                          "by": "tm-self-1"}]}
        text = brief([cls("d14", "run-silent", "R1", ago(45)), cls("d15", "director-overdue", "q2", ago(90))], {}, {"d14": s14, "d15": s15},
                     tails, acts, NOW)
        self.assertIn("- d14 · new → run-silent", text)
        self.assertIn("acts this episode: look by tm-self-1 14:50\n", text)
        self.assertIn("Director not seen since the ask · flag note: « Choisis A ou B »", text)
        self.assertNotIn("Unchanged cards", text)


if __name__ == "__main__":
    unittest.main()

"""domain/supervise_caps.py: who may call a supervisor verb, on which class, how often (SUP-9, design § 8.2), through refusal().

The caps count the ledger's lines (runtime/supervision/actions.jsonl) of the same verb whose result starts with « ok »; a day is
the Paris day of `now`; an episode is the card's (class, key); a wake is the caller's session, the ledger's `run` of a verb that
targets no run."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import supervise_caps  # noqa: E402
from guildery.domain.supervision import CardClass  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=PARIS)


def line(verb, at="2026-11-05T09:00:00+01:00", by="tm-self-1", card="", run="", episode="", result="ok"):
    d = {"at": at, "by": by, "verb": verb, "result": result}
    d.update({k: v for k, v in (("card", card), ("run", run), ("episode", episode)) if v})
    return d


def refusal(verb, lines=(), kind="tm", cls="moving", by="tm-self-1", card="c1", episode="c1:moving:R1", wake="S1", now=NOW):
    return supervise_caps.refusal(verb, kind=kind, card_class=cls, lines=lines, by=by, card=card, episode=episode, wake=wake,
                                  now=now, tz=PARIS)


class Roles(unittest.TestCase):
    def test_a_task_master_and_the_board_master_have_their_own_verbs(self):
        for verb in ("look", "note", "retry", "memo"):
            with self.subTest(verb=verb):
                self.assertEqual(refusal(verb, kind="tm", cls="restarts-spent"), "")
                self.assertEqual(refusal(verb, kind="boardmaster", by="boardmaster", cls="restarts-spent"), "")
        for verb, cls in (("nudge", "moving"), ("rebase", "moving"), ("stop", "run-silent"), ("grant", "budget"), ("escalate", "")):
            with self.subTest(verb=verb):
                self.assertEqual(refusal(verb, cls=cls), "")
                self.assertIn("task-master", refusal(verb, kind="boardmaster", by="boardmaster", cls=cls))
        for verb in ("reassign", "report", "tell-director"):
            with self.subTest(verb=verb):
                self.assertEqual(refusal(verb, kind="boardmaster", by="boardmaster"), "")
                self.assertIn("Board Master", refusal(verb))

    def test_an_unknown_verb_or_caller_is_refused(self):
        self.assertIn("unknown verb", refusal("merge"))
        self.assertNotEqual(refusal("look", kind=""), "")
        self.assertNotEqual(refusal("look", kind="dispatch"), "")

    def test_kind_of_a_role(self):
        self.assertEqual([supervise_caps.kind_of(r) for r in ("tm-self-1", "boardmaster", "dispatch-self", "", "card-c1")],
                         ["tm", "boardmaster", "", "", ""])

    def test_the_default_episode_is_the_card_its_class_and_key(self):
        c = CardClass("c1", "run-silent", "R7", None, True)
        self.assertEqual(supervise_caps.default_episode(c), "c1:run-silent:R7")


class Classes(unittest.TestCase):
    def test_a_nudge_wants_a_card_a_task_master_can_move(self):
        for cls in ("blocked", "restarts-spent", "run-silent", "land-stuck", "stopped", "restarting", "moving"):
            with self.subTest(cls=cls):
                self.assertEqual(refusal("nudge", cls=cls), "")
                self.assertEqual(refusal("rebase", cls=cls), "")
        for cls in ("awaiting-director", "director-overdue", "landing", "held", "later", "budget"):
            with self.subTest(cls=cls):
                self.assertIn(cls, refusal("nudge", cls=cls))
                self.assertIn(cls, refusal("rebase", cls=cls))

    def test_stop_retry_and_grant_want_their_one_class(self):
        self.assertIn("moving", refusal("stop", cls="moving"))
        self.assertIn("moving", refusal("retry", cls="moving"))
        self.assertIn("moving", refusal("grant", cls="moving"))

    def test_look_and_note_take_any_live_class(self):
        for cls in ("awaiting-director", "director-overdue", "held", "later", "budget", "moving"):
            self.assertEqual(refusal("look", cls=cls), "")
            self.assertEqual(refusal("note", cls=cls), "")


class Caps(unittest.TestCase):
    def test_six_notes_per_card_per_paris_day(self):
        six = [line("note", card="c1", at=f"2026-11-05T0{h}:00:00+01:00") for h in range(1, 7)]
        self.assertIn("6 per card per day", refusal("note", six))
        self.assertEqual(refusal("note", six, card="c2"), "")
        self.assertEqual(refusal("note", six[1:]), "")

    def test_the_paris_day_is_counted_not_utc(self):
        # 23:30 UTC on the 4th is 00:30 in Paris on the 5th: it counts; 23:59 Paris on the 4th does not.
        today = [line("note", card="c1", at="2026-11-04T23:30:00+00:00")] * 6
        yesterday = [line("note", card="c1", at="2026-11-04T23:59:00+01:00")] * 6
        self.assertNotEqual(refusal("note", today), "")
        self.assertEqual(refusal("note", yesterday), "")

    def test_only_ok_lines_of_the_same_verb_count(self):
        refused = [line("note", card="c1", result="refused: cap")] * 6
        others = [line("look", card="c1")] * 6
        self.assertEqual(refusal("note", refused + others), "")

    def test_one_nudge_per_episode(self):
        done = [line("nudge", card="c1", episode="c1:moving:R1")]
        self.assertIn("1 per episode", refusal("nudge", done))
        self.assertEqual(refusal("nudge", done, episode="c1:moving:R2"), "")     # a new run: a new episode

    def test_stop_once_per_episode_and_twice_per_card_per_day(self):
        one = [line("stop", card="c1", episode="c1:run-silent:R1")]
        self.assertIn("1 per episode", refusal("stop", one, cls="run-silent", episode="c1:run-silent:R1"))
        two = one + [line("stop", card="c1", episode="c1:run-silent:R2")]
        self.assertIn("2 per card per day", refusal("stop", two, cls="run-silent", episode="c1:run-silent:R3"))
        old = [line("stop", card="c1", episode=f"c1:run-silent:R{n}", at="2026-11-04T12:00:00+01:00") for n in (1, 2)]
        self.assertEqual(refusal("stop", old, cls="run-silent", episode="c1:run-silent:R3"), "")

    def test_one_grant_per_card_for_its_lifetime(self):
        long_ago = [line("grant", card="c1", episode="c1:budget:R1", at="2026-10-01T12:00:00+02:00")]
        self.assertIn("1 per card", refusal("grant", long_ago, cls="budget", episode="c1:budget:R9"))
        self.assertEqual(refusal("grant", long_ago, cls="budget", card="c2"), "")

    def test_three_escalations_per_instance_per_day(self):
        three = [line("escalate", run=f"S{n}") for n in range(3)]
        self.assertIn("3 per day", refusal("escalate", three, card="", cls=""))
        self.assertEqual(refusal("escalate", three, by="tm-self-2", card="", cls=""), "")

    def test_one_memo_per_wake(self):
        done = [line("memo", run="S1")]
        self.assertIn("1 per wake", refusal("memo", done, card="", cls="", wake="S1"))
        self.assertEqual(refusal("memo", done, card="", cls="", wake="S2"), "")
        self.assertEqual(refusal("memo", done, by="boardmaster", kind="boardmaster", card="", cls="", wake="S1"), "")

    def test_look_is_free(self):
        self.assertEqual(refusal("look", [line("look", card="c1")] * 50), "")

    def test_the_board_master_s_daily_caps(self):
        for verb in ("reassign", "tell-director"):
            with self.subTest(verb=verb):
                three = [line(verb, by="boardmaster", card="c1")] * 3
                self.assertIn("3 per day", refusal(verb, three, kind="boardmaster", by="boardmaster"))
        report = [line("report", by="boardmaster", run="S1")]
        self.assertIn("1 per wake", refusal("report", report, kind="boardmaster", by="boardmaster", card="", cls=""))

    def test_a_line_with_no_readable_instant_counts_for_no_day(self):
        bad = [line("note", card="c1", at="yesterday")] * 6
        self.assertEqual(refusal("note", bad), "")


class Limits(unittest.TestCase):
    def test_the_text_limits_and_the_arguments_each_verb_needs(self):
        R = supervise_caps.RULES
        self.assertEqual((R["memo"].chars, R["report"].chars, R["note"].chars), (2000, 1500, 600))
        self.assertEqual(set(R["note"].needs), {"card", "text", "topic"})
        self.assertEqual(set(R["stop"].needs), {"card", "run"})
        self.assertEqual(set(R["reassign"].needs), {"card", "to"})
        self.assertEqual(set(R["grant"].needs), {"card", "text"})
        self.assertEqual(set(R["memo"].needs), {"text"})
        self.assertEqual(set(R["look"].needs), {"card"})


if __name__ == "__main__":
    unittest.main()

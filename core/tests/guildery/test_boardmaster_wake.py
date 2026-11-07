"""domain/boardmaster_wake.py (SUP-13, design § 11, § 12): whether the tick wakes the Board Master this pass (one test per row
of the wake table, first match wins), what its digest covers, and the brief it hands it. Pure: rows, incidents and `now` built
here."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain import incidents  # noqa: E402
from guildery.domain.boardmaster_wake import Decision, Row, State, board_digest, brief, decide, flow, state_of  # noqa: E402
from guildery.domain.custody import Instance, Registry, Slot  # noqa: E402
from guildery.domain.episodes import Episode  # noqa: E402

NOW = datetime(2026, 11, 5, 14, 30, tzinfo=timezone.utc)   # 15:30 in Paris
HOUR = 3600


def ago(minutes: float) -> datetime:
    return NOW - timedelta(minutes=minutes)


def go(state=State(), digest="D1", inbox=(), active=True, running=False, failures=0, last_failure_at=None, what="1 live") -> Decision:
    return decide(state, digest, list(inbox), active=active, running=running, failures=failures, last_failure_at=last_failure_at,
                  now=NOW, every_s=HOUR, backoff_s=HOUR, what=what)


class Decide(unittest.TestCase):
    def test_a_wake_still_running_skips_even_with_an_inbox(self):
        self.assertEqual(go(running=True, inbox=["1.md"]), Decision())

    def test_two_failures_within_the_backoff_hold_it_then_one_try(self):
        self.assertEqual(go(failures=2, last_failure_at=ago(10), inbox=["1.md"]), Decision(held="failed"))
        self.assertTrue(go(failures=2, last_failure_at=ago(61)).wake)

    def test_a_quiet_board_with_no_inbox_wakes_no_one(self):
        self.assertEqual(go(active=False), Decision())

    def test_an_inbox_wakes_it_at_once_whatever_the_interval_and_the_digest(self):
        d = go(State("D1", ago(5)), inbox=["1.md"], active=False)
        self.assertEqual((d.wake, d.reason, d.digest), (True, "urgent: inbox (1)", "D1"))

    def test_one_failure_and_a_changed_digest_is_retried_inside_the_interval(self):
        d = go(State("D0", ago(5)), failures=1)
        self.assertEqual((d.wake, d.reason), (True, "retry"))

    def test_the_digest_it_last_judged_wakes_no_one(self):
        self.assertEqual(go(State("D1", ago(300))), Decision())
        self.assertEqual(go(State("D1", ago(5)), failures=1), Decision())

    def test_a_change_inside_the_interval_waits_and_saves_nothing(self):
        self.assertEqual(go(State("D0", ago(59))), Decision())

    def test_a_change_past_the_interval_wakes_it_and_says_what(self):
        d = go(State("D0", ago(60)), what="2 live, judgment: d14 blocked")
        self.assertEqual((d.wake, d.reason, d.digest), (True, "changed: 2 live, judgment: d14 blocked", "D1"))
        self.assertTrue(go(State()).wake)   # never woken: no interval to wait


class Digest(unittest.TestCase):
    def test_it_ignores_order_and_keys_and_sees_each_part(self):
        base = board_digest([("d2", "moving"), ("d1", "blocked")], "d9:blocked:1", [("tm-self-1", 2, 0, False)], ["1.md"])
        self.assertEqual(base, board_digest([("d1", "blocked"), ("d2", "moving")], "d9:blocked:1", [("tm-self-1", 2, 0, False)], ["1.md"]))
        for other in (board_digest([("d1", "blocked"), ("d2", "run-silent")], "d9:blocked:1", [("tm-self-1", 2, 0, False)], ["1.md"]),
                      board_digest([("d1", "blocked"), ("d2", "moving")], "d9:blocked:2", [("tm-self-1", 2, 0, False)], ["1.md"]),
                      board_digest([("d1", "blocked"), ("d2", "moving")], "d9:blocked:1", [("tm-self-1", 2, 1, False)], ["1.md"]),
                      board_digest([("d1", "blocked"), ("d2", "moving")], "d9:blocked:1", [("tm-self-1", 2, 0, False)], []),
                      board_digest([("d1", "blocked"), ("d2", "moving")], "d9:blocked:1", [("tm-self-1", 2, 0, False)], ["1.md"],
                                   held=["d2"])):
            self.assertNotEqual(base, other)


class StateOf(unittest.TestCase):
    def test_it_reads_the_committed_digest_and_the_last_opened_wake(self):
        self.assertEqual(state_of({"digest": "D1", "at": "2026-11-05T15:00:00+01:00", "pending": {"digest": "D2"}}),
                         State("D1", datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc)))

    def test_anything_malformed_reads_as_nothing_judged(self):
        self.assertEqual(state_of({"digest": 3, "at": "soon"}), State())
        self.assertEqual(state_of(None), State())


def inc(episode, cause, step, minutes_ago, duration_min, card="d1"):
    ts = ago(minutes_ago)
    return incidents.normalize({"ts": ts.isoformat(), "kind": "incident.card", "v": 2, "episode": episode, "board": "self",
                                "card": card, "cause": cause, "detail": "", "step": step, "since": ts.isoformat(),
                                "until": ts.isoformat(), "duration_s": duration_min * 60, "detected_by": "tick", "remedies": [],
                                "outcome": "cleared"})


ROWS = [Row("d14", "blocked", ago(52), "build", True), Row("d11", "moving", ago(10), "build", False),
        Row("d16", "director-overdue", ago(190), "verdict", True), Row("d09", "land-stuck", ago(41), "landing", True),
        Row("d17", "held", ago(75), "build", False, "pace ahead")]
INCIDENTS = [inc("d12:blocked:20261101T101500", "blocked", "build", 4 * 24 * 60, 31),
             inc("d14:blocked:20261103T101500", "blocked", "build", 2 * 24 * 60, 125),
             inc("d14:run-silent:20261105T120000", "run-silent", "build", 90, 34)]


class Flow(unittest.TestCase):
    def test_now_per_step_and_the_history_of_closed_episodes_by_step_and_cause(self):
        f = flow(ROWS, INCIDENTS, NOW)
        self.assertEqual(f["now"]["build"], {"live": 3, "judgment": 1, "oldest": ("d14", "blocked", 52 * 60)})
        self.assertEqual(f["now"]["landing"], {"live": 1, "judgment": 1, "oldest": ("d09", "land-stuck", 41 * 60)})
        self.assertEqual(f["steps"]["build"], {"24h": {"n": 1, "p50_s": 34 * 60, "p90_s": 34 * 60},
                                               "7d": {"n": 3, "p50_s": 34 * 60, "p90_s": 125 * 60}})
        self.assertEqual(f["causes"]["blocked"], {"24h": 0, "7d": 2, "episodes": ["d12:blocked:20261101T101500",
                                                                                  "d14:blocked:20261103T101500"]})


class Brief(unittest.TestCase):
    def test_every_section_of_the_board_in_its_literal_lines(self):
        reg = Registry((Instance("tm-self-1", "self", ago(600), tuple(Slot(c, ago(300)) for c in ("d11", "d14", "d16", "d17")),
                                 extra={"wake": {"day": {"date": "2026-11-05", "wakes": 3, "cost_usd": 0.31}}}),))
        ep = Episode("d14:blocked:20261105T130600", "d14", "blocked", "k", ago(84), ago(84), "build", "pas de droit")
        acts = [{"at": ago(80).isoformat(), "by": "tm-self-1", "verb": "note", "card": "d14", "result": "ok"},
                {"at": ago(32).isoformat(), "by": "tm-self-1", "verb": "escalate", "card": "d14", "result": "ok"}]
        text = brief(ROWS, INCIDENTS, [ep], reg, {"tm-self-1": "watch d14"}, ("all calm", ago(149)),
                     {"tm-self": (0.31, 5), "boardmaster": (1.4, 6)},
                     [{"at": ago(60 * 24).isoformat(), "card": "2026-11-04-d3", "cause": "run-silent", "state": "open"}], NOW,
                     acts_flag="talk", actions=acts)
        lines = text.splitlines()
        self.assertEqual(lines[0], "## The board · acts talk · proposals today 0/2")
        self.assertIn("Flow now: build 3 live (1 judgment; oldest d14 blocked 52 min) · landing 1 live (1 judgment; oldest d09 "
                      "land-stuck 41 min) · verdict 1 live (1 judgment; oldest d16 director-overdue 3 h 10)", lines)
        self.assertIn("Stalls by step 24 h | 7 d: build n1 p50 34 min p90 34 min | n3 p50 34 min p90 2 h 05", lines)
        self.assertIn("By cause 24 h | 7 d: blocked 0 | 2 (d12:blocked:20261101T101500, d14:blocked:20261103T101500) · "
                      "run-silent 1 | 1 (d14:run-silent:20261105T120000)", lines)
        self.assertIn("Open episodes: d14 blocked since 14:06 « pas de droit » · acts: note by tm-self-1 14:10, escalate by "
                      "tm-self-1 14:58", lines)
        self.assertIn("Held: d17 75 min (limits: pace ahead)", lines)
        self.assertIn("Task-masters: tm-self-1 4/5 (d11 d14 d16 d17) · failures 0 · 3 wakes 0.31 $ · memo « watch d14 »", lines)
        self.assertIn("Costs today: tm-self 0.31/5 $ · boardmaster 1.4/6 $", lines)
        self.assertIn("Your last report (13:01): « all calm »", lines)
        self.assertIn("Your proposals 7 d: 2026-11-04-d3 run-silent open", lines)

    def test_an_instance_shows_its_own_slot_count(self):
        reg = Registry((Instance("tm-self-2", "self", ago(600), (Slot("d11", ago(300)),), capacity=3),))
        self.assertIn("Task-masters: tm-self-2 1/3 (d11) · failures 0 · 0 wakes 0 $",
                      brief([], [], [], reg, {}, None, {}, [], NOW).splitlines())

    def test_the_sealed_post_mortems_not_rolled_up_yet_one_line_each(self):
        # SUP-17: leads for the next roll-up, not evidence for `propose`
        def tm(n, status, by_cause, finds):
            at = ago(60 * n).isoformat()
            return {"kind": "tm", "id": f"tm-self-{n}", "status": status, "sealed_at": at,
                    "metrics": {"cards": 5, "landed": 4, "episodes": sum(by_cause.values()), "by_cause": by_cause},
                    "findings": [{"id": f"f{k}", "kind": "worked_less", "rule": r, "evidence": []} for k, r in enumerate(finds, 1)]}
        text = brief([], [], [], Registry(), {}, None, {}, [], NOW,
                     postmortems=[tm(2, "facts-only", {"run-silent": 2, "blocked": 1}, ["repeat-cause", "wake-failed"]),
                                  tm(1, "judged", {}, [])], every=5)
        lines = text.splitlines()
        i = lines.index("Post-mortems not rolled up yet: 2 of the 5 a roll-up takes")
        self.assertEqual(lines[i + 1:i + 3], [
            "- tm-self-2 facts-only sealed 13:30 · cards 5, landed 4 · episodes 3 (blocked 1, run-silent 2) · worked less: repeat-cause, wake-failed",
            "- tm-self-1 judged sealed 14:30 · cards 5, landed 4 · episodes 0 · worked less: none"])
        self.assertIn("Post-mortems not rolled up yet: none", brief([], [], [], Registry(), {}, None, {}, [], NOW).splitlines())

    def test_an_empty_board_says_none_in_each_section(self):
        text = brief([], [], [], Registry(), {}, None, {}, [], NOW)
        for line in ("## The board · acts off · proposals today 0/2", "Flow now: no live card", "Stalls by step 24 h | 7 d: none",
                     "By cause 24 h | 7 d: none", "Open episodes: none", "Held: none", "Task-masters: none",
                     "Your last report: none", "Your proposals 7 d: none"):
            self.assertIn(line, text.splitlines())


if __name__ == "__main__":
    unittest.main()

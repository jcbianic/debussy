"""domain/supervision.py: the deterministic class of an orchestrated card (SUP-1, design § 3, § 5.1-5.2), through its interface.

classify(signals, thresholds, now) is the first matching row of the ladder; the thresholds come from guildery.conf's SUP_*_MIN."""
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import card_log, supervision  # noqa: E402
from guildery.domain.supervision import InFlight, Signals, Thresholds  # noqa: E402

NOW = datetime(2026, 11, 5, 15, 0, tzinfo=timezone.utc)
TH = Thresholds()


def ago(minutes: float) -> datetime:
    return NOW - timedelta(minutes=minutes)


def iso(minutes: float) -> str:
    return ago(minutes).isoformat(timespec="seconds")


def journal(*lines: dict) -> card_log.Journal:
    """A journal armed orchestrated 3 h ago with a Go 2 h ago, then `lines` (each {kind, ...}, `at` minutes ago in `ago`)."""
    entries = [{"at": iso(180), "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "x", "context": ""},
               {"at": iso(120), "from": "director", "kind": "answer", "verdict": "go"}]
    for line in lines:
        e = dict(line)
        e["at"] = iso(e.pop("ago", 60))
        e.setdefault("from", "director" if e["kind"] == "answer" else "orchestrator")
        entries.append(e)
    return card_log.fold(entries)


def running(activity_min: float, tool_min: float | None = None, **kw) -> Signals:
    return Signals(card="c1", journal=kw.pop("journal", journal()), run_id="R1", run_status="running", run_started_at=ago(90),
                   activity_at=ago(activity_min),
                   in_flight=InFlight("Bash", ago(tool_min), "toolu_1") if tool_min is not None else None, **kw)


def cls(sig: Signals) -> str:
    return supervision.classify(sig, TH, NOW).cls


class ClassifyRunTest(unittest.TestCase):
    def test_silent_for_25_min_with_nothing_in_flight_is_run_silent(self):
        c = supervision.classify(running(25), TH, NOW)
        self.assertEqual((c.card, c.cls, c.judgment), ("c1", "run-silent", True))

    def test_a_tool_in_flight_for_30_min_keeps_a_silent_run_moving(self):
        self.assertEqual(cls(running(25, tool_min=30)), "moving")

    def test_a_tool_in_flight_for_50_min_is_run_silent(self):
        self.assertEqual(cls(running(50, tool_min=50)), "run-silent")

    def test_activity_5_min_ago_is_moving(self):
        c = supervision.classify(running(5), TH, NOW)
        self.assertEqual((c.cls, c.judgment), ("moving", False))

    def test_the_key_of_a_silent_run_is_its_run(self):
        self.assertEqual(supervision.classify(running(25), TH, NOW).key, supervision.classify(running(40), TH, NOW).key)


def ask(qid: str, minutes: float) -> dict:
    return {"kind": "ask", "ago": minutes, "id": qid, "text": "?", "options": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
            "recommendation": {"option": "a", "why": "w"}, "validate": False}


def idle(**kw) -> Signals:
    """No run going: the last one ended `status` (default done)."""
    return Signals(card="c1", journal=kw.pop("journal", journal()), run_id="R1", run_status=kw.pop("status", "done"),
                   run_started_at=ago(90), activity_at=ago(80), **kw)


class LadderTest(unittest.TestCase):
    def test_a_close_or_a_landing_is_closed(self):
        self.assertEqual(cls(running(50, journal=journal({"kind": "answer", "verdict": "close", "ago": 5}))), "closed")
        self.assertEqual(cls(idle(landed=True, budget_said=True)), "closed")

    def test_budget_said_is_budget(self):
        c = supervision.classify(running(50, budget_said=True), TH, NOW)
        self.assertEqual((c.cls, c.judgment), ("budget", True))

    def test_blocked_wins_over_a_silent_run(self):
        c = supervision.classify(running(50, journal=journal({"kind": "blocked", "why": "stuck", "ago": 30}), blocked_at=ago(30)), TH, NOW)
        self.assertEqual((c.cls, c.judgment, c.since), ("blocked", True, ago(30)))
        self.assertNotEqual(c.key, supervision.classify(running(50, journal=journal({"kind": "blocked", "why": "stuck", "ago": 30}),
                                                                blocked_at=ago(10)), TH, NOW).key)

    def test_tries_spent_on_a_run_the_tick_would_resume_is_restarts_spent(self):
        self.assertEqual(cls(idle(status="failed", respawns=supervision.AUTO_TRIES)), "restarts-spent")
        self.assertEqual(cls(idle(status="done", respawns=supervision.AUTO_TRIES)), "restarts-spent")

    def test_tries_spent_is_not_restarts_spent_while_a_run_goes_or_the_journal_waits(self):
        self.assertEqual(cls(running(5, respawns=supervision.AUTO_TRIES)), "moving")
        self.assertEqual(cls(idle(respawns=supervision.AUTO_TRIES, journal=journal(ask("q1", 5)))), "awaiting-director")

    def test_a_stopped_run_is_stopped_and_wakes_nobody(self):
        c = supervision.classify(idle(status="stopped"), TH, NOW)
        self.assertEqual((c.cls, c.key, c.judgment), ("stopped", "R1", False))

    def test_a_stopped_run_of_a_card_that_waits_takes_the_wait(self):
        self.assertEqual(cls(idle(status="stopped", journal=journal(ask("q1", 5)))), "awaiting-director")

    def test_a_refusal_unchanged_past_the_threshold_is_land_stuck(self):
        ready = journal({"kind": "build", "worktree": "w", "branch": "improve-c1", "ago": 60}, {"kind": "ready", "ago": 50})
        c = supervision.classify(idle(journal=ready, land_refusal=(3, 2), land_since=ago(31)), TH, NOW)
        self.assertEqual((c.cls, c.judgment), ("land-stuck", True))

    def test_a_refusal_4_is_land_stuck_at_once(self):
        ready = journal({"kind": "build", "worktree": "w", "branch": "improve-c1", "ago": 60}, {"kind": "ready", "ago": 50})
        c = supervision.classify(idle(journal=ready, land_refusal=(4, 0), land_since=ago(1)), TH, NOW)
        self.assertEqual((c.cls, c.judgment), ("land-stuck", True))

    def test_a_retrying_or_recent_refusal_is_landing(self):
        ready = journal({"kind": "build", "worktree": "w", "branch": "improve-c1", "ago": 60}, {"kind": "ready", "ago": 50})
        for refusal, since in (((1, 0), 31), ((3, 0), 31), ((3, 1), 31), ((2, 0), 10)):
            self.assertEqual(cls(idle(journal=ready, land_refusal=refusal, land_since=ago(since))), "landing", refusal)
        self.assertEqual(cls(idle(journal=ready)), "landing")

    def test_an_overdue_wait_is_director_overdue_only_while_he_is_active(self):
        waits = journal(ask("q2", 41))
        c = supervision.classify(idle(journal=waits, wait_since=ago(41), wait_item="q2", director_active=True), TH, NOW)
        self.assertEqual((c.cls, c.key, c.since, c.judgment), ("director-overdue", "q2@2026-11-05T14:19:00Z", ago(41), True))
        c = supervision.classify(idle(journal=waits, wait_since=ago(41), wait_item="q2", director_active=False), TH, NOW)
        self.assertEqual((c.cls, c.key, c.judgment), ("awaiting-director", "q2@2026-11-05T14:19:00Z", False))
        self.assertEqual(cls(idle(journal=waits, wait_since=ago(10), wait_item="q2", director_active=True)), "awaiting-director")

    def test_a_held_start_is_held(self):
        c = supervision.classify(Signals(card="c1", journal=journal(), held_since=ago(70)), TH, NOW)
        self.assertEqual((c.cls, c.since, c.judgment), ("held", ago(70), False))

    def test_later_is_later(self):
        self.assertEqual(cls(idle(journal=journal({"kind": "answer", "verdict": "later", "ago": 5}))), "later")

    def test_no_run_going_with_tries_left_is_restarting(self):
        self.assertEqual(cls(idle(status="failed", respawns=1)), "restarting")
        self.assertEqual(cls(Signals(card="c1", journal=journal())), "restarting")

    def test_every_class_is_named_once_in_ladder_order(self):
        self.assertEqual(len(supervision.CLASSES), 14)
        self.assertEqual(supervision.CLASSES.index("stopped"), supervision.CLASSES.index("restarts-spent") + 1)
        self.assertTrue(set(supervision.JUDGMENT) <= set(supervision.CLASSES))


class JudgmentTest(unittest.TestCase):
    def test_director_overdue_needs_judgment_once_per_ask(self):
        c = supervision.classify(idle(journal=journal(ask("q2", 41)), wait_since=ago(41), wait_item="q2", director_active=True), TH, NOW)
        self.assertTrue(supervision.needs_judgment(c))
        self.assertFalse(supervision.needs_judgment(c, flagged=("q2@2026-11-05T14:19:00Z",)))
        self.assertTrue(supervision.needs_judgment(c, flagged=("q2@2026-11-05T13:00:00Z",)))   # the same id opened at another time
        self.assertFalse(supervision.needs_judgment(c, flagged=("q2",)))   # a bare key, written before X2: the same ask (P5)

    def test_only_the_judgment_classes_need_it(self):
        self.assertTrue(supervision.needs_judgment(supervision.classify(running(25), TH, NOW), flagged=("R1",)))
        self.assertFalse(supervision.needs_judgment(supervision.classify(running(5), TH, NOW)))


class DigestTest(unittest.TestCase):
    def test_same_classes_and_keys_give_the_same_digest_whatever_the_order_and_times(self):
        a = [supervision.CardClass("c1", "moving", "R1", ago(5), False), supervision.CardClass("c2", "run-silent", "R2", ago(30), True)]
        b = [supervision.CardClass("c2", "run-silent", "R2", ago(31), True), supervision.CardClass("c1", "moving", "R1", ago(1), False)]
        self.assertEqual(supervision.digest(a), supervision.digest(b))
        self.assertEqual(len(supervision.digest(a)), 64)

    def test_a_class_a_key_or_the_inbox_changing_changes_it(self):
        a = [supervision.CardClass("c1", "moving", "R1", None, False)]
        self.assertNotEqual(supervision.digest(a), supervision.digest([supervision.CardClass("c1", "run-silent", "R1", None, True)]))
        self.assertNotEqual(supervision.digest(a), supervision.digest([supervision.CardClass("c1", "moving", "R2", None, False)]))
        self.assertNotEqual(supervision.digest(a), supervision.digest(a, inbox=("20261105-1500.md",)))
        self.assertEqual(supervision.digest(a, inbox=("x", "y")), supervision.digest(a, inbox=("y", "x")))


def use(tid: str, name: str, minutes: float) -> str:
    return json.dumps({"type": "assistant", "timestamp": iso(minutes),
                       "message": {"content": [{"type": "tool_use", "id": tid, "name": name, "input": {}}]}})


def result(tid: str, minutes: float) -> str:
    return json.dumps({"type": "user", "timestamp": iso(minutes), "message": {"content": [{"type": "tool_result", "tool_use_id": tid}]}})


class InFlightTest(unittest.TestCase):
    def test_the_last_call_with_no_result_is_in_flight(self):
        lines = [use("t1", "Read", 40), result("t1", 39), use("t2", "Bash", 30)]
        self.assertEqual(supervision.in_flight(lines), InFlight("Bash", ago(30), "t2"))

    def test_every_call_answered_is_none_in_flight(self):
        self.assertIsNone(supervision.in_flight([use("t1", "Bash", 40), result("t1", 39), "{cut sho"]))

    def test_an_agent_call_whose_sub_agent_is_live_is_not_a_leaf(self):
        lines = [use("t1", "Bash", 40), use("t2", "Agent", 30)]
        self.assertEqual(supervision.in_flight(lines, live=("t2",)), InFlight("Bash", ago(40), "t1"))
        self.assertEqual(supervision.in_flight(lines), InFlight("Agent", ago(30), "t2"))
        self.assertIsNone(supervision.in_flight([use("t3", "Task", 30)], live=("t3",)))


class WaitTest(unittest.TestCase):
    def entries(self, *lines):
        out = []
        for line in lines:
            e = dict(line)
            e["at"] = iso(e.pop("ago"))
            e.setdefault("from", "director" if e["kind"] == "answer" else "orchestrator")
            out.append(e)
        return out

    def test_the_oldest_open_item_opens_the_wait(self):
        es = self.entries(ask("q1", 50), ask("q2", 41), {"kind": "answer", "question": "q1", "option": "a", "ago": 45})
        self.assertEqual(supervision.wait_of(es), (ago(41), "q2"))

    def test_a_frame_waits_for_its_verdict_and_a_validation_for_its_answer(self):
        frame = {"kind": "frame", "file": "f.json", "title": "t", "questions": [], "ago": 60}
        self.assertEqual(supervision.wait_of(self.entries(frame)), (ago(60), "verdict"))
        self.assertEqual(supervision.wait_of(self.entries(frame, {"kind": "answer", "verdict": "go", "ago": 50})), (None, ""))
        v = dict(ask("q3", 20), validate=True)
        self.assertEqual(supervision.wait_of(self.entries(v)), (ago(20), "q3"))
        self.assertEqual(supervision.wait_of(self.entries(v, {"kind": "answer", "verdict": "validate", "ago": 10})), (None, ""))


class PinnedTest(unittest.TestCase):
    def test_the_tick_constants_it_copies_are_the_ticks(self):
        from guildery.service import _tick_cards, _tick_land
        self.assertEqual(supervision.AUTO_TRIES, _tick_cards.CARD_AUTO_TRIES)
        self.assertEqual(supervision.LAND_RETRIES, _tick_land.LAND_RETRIES)

    def test_both_supervisors_and_the_panel_share_one_failures_count(self):
        # review 3 S1.6: the panel's `down` used the task-master's FAILURES for the Board Master too
        from guildery.domain import boardmaster_wake, supervision_board, taskmaster_wake
        self.assertEqual({taskmaster_wake.FAILURES, boardmaster_wake.FAILURES}, {supervision.FAILURES})
        self.assertEqual((supervision_board.down(supervision.FAILURES - 1), supervision_board.down(supervision.FAILURES)), (False, True))


class ConfTest(unittest.TestCase):
    """guildery.conf's SUP_*_MIN, read as bash would source them (test_settings checks the parity with bash)."""
    ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])

    def settings(self, **env):
        from guildery.repository.settings import Settings
        return Settings.load(self.ROOT, env)

    def test_the_real_file_sets_the_defaults(self):
        s = self.settings()
        self.assertEqual([s.get(k) for k in ("SUP_SILENT_MIN", "SUP_TOOL_MIN", "SUP_HELD_MIN", "SUP_LAND_MIN", "SUP_WAIT_MIN")],
                         ["20", "45", "60", "30", "30"])
        self.assertEqual(Thresholds.of(s.number), Thresholds())

    def test_the_environment_overrides_a_threshold(self):
        th = Thresholds.of(self.settings(SUP_SILENT_MIN="5").number)
        self.assertEqual((th.silent_s, th.tool_s), (300, 2700))


if __name__ == "__main__":
    unittest.main()

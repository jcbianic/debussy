"""domain/postmortem.py: a task-master's post-mortem, its facts read from its slots, the incidents of its cards, its ledger lines,
its asides and its wakes (SUP-17), pure. Hand-written fixtures, literal expected values."""
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import card_log, postmortem  # noqa: E402
from guildery.domain.custody import Instance, Slot  # noqa: E402
from guildery.domain.moment import PARIS  # noqa: E402


def at(day: int, hm: str) -> datetime:
    h, m = hm.split(":")
    return datetime(2026, 11, day, int(h), int(m), tzinfo=PARIS)


def iso(day: int, hm: str) -> str:
    return at(day, hm).isoformat(timespec="seconds")


def go(day: int, hm: str) -> card_log.Journal:
    return card_log.fold([{"at": iso(day, "07:00"), "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "x",
                           "context": ""},
                          {"at": iso(day, hm), "from": "director", "kind": "answer", "verdict": "go"}])


TM1 = Instance("tm-self-1", "self", at(6, "09:00"), (
    Slot("d1", at(6, "09:00"), at(7, "09:00"), "landed"),
    Slot("d2", at(6, "09:00"), at(8, "09:00"), "landed"),
    Slot("d3", at(6, "09:00"), at(6, "18:00"), "close"),
    Slot("d4", at(7, "09:00"), at(9, "09:00"), "landed"),
    Slot("d5", at(8, "09:00"), at(8, "10:00"), "reassigned"),
), retired_at=at(9, "09:00"))
JOURNALS = {"d1": go(6, "08:00"), "d2": go(6, "08:30"), "d3": go(6, "08:45"), "d4": go(7, "09:00"), "d5": go(8, "09:00")}
E1 = "d1:run-silent:20261106T1200"
E2 = "d2:run-silent:20261106T1400"
E3 = "d2:run-silent:20261107T1000"
E4 = "d4:director-wait:20261108T1000"


def incident(episode, card, cause, since, until, duration_s, remedies, outcome):
    return {"ts": until, "kind": "incident.card", "v": 2, "episode": episode, "board": "self", "card": card, "cause": cause,
            "since": since, "until": until, "duration_s": duration_s, "detected_by": "tick", "remedies": remedies, "outcome": outcome}


INCIDENTS = [
    incident(E1, "d1", "run-silent", iso(6, "12:00"), iso(6, "12:40"), 2400,
             [{"at": iso(6, "12:30"), "by": "tm-self-1", "act": "stop"}, {"at": iso(6, "12:31"), "by": "tick", "act": "resume"}], "moved"),
    incident(E1, "d1", "run-silent", iso(6, "12:00"), iso(6, "12:40"), 2400, [], "moved"),   # a replay: deduplicated
    incident(E2, "d2", "run-silent", iso(6, "14:00"), iso(6, "14:30"), 1800, [], "cleared"),
    incident(E3, "d2", "run-silent", iso(7, "10:00"), iso(7, "11:00"), 3600,
             [{"at": iso(7, "10:30"), "by": "tm-self-1", "act": "stop"}], "superseded"),
    incident(E4, "d4", "director-wait", iso(8, "10:00"), iso(8, "11:30"), 5400,
             [{"at": iso(8, "11:30"), "by": "director", "act": "answer"}], "director-acted"),
    incident("d1:blocked:20261110T1000", "d1", "blocked", iso(10, "10:00"), iso(10, "11:00"), 3600, [], "cleared"),   # after its slot
    incident("x9:blocked:20261106T1000", "x9", "blocked", iso(6, "10:00"), iso(6, "11:00"), 3600, [], "cleared"),     # not its card
]
ACTIONS = [
    {"at": iso(6, "12:30"), "by": "tm-self-1", "verb": "stop", "card": "d1", "result": "ok"},
    {"at": iso(7, "10:30"), "by": "tm-self-1", "verb": "stop", "card": "d2", "result": "ok"},
    {"at": iso(7, "10:40"), "by": "tm-self-1", "verb": "note", "card": "d2", "result": "ok"},
    {"at": iso(7, "10:50"), "by": "tm-self-1", "verb": "nudge", "card": "d2", "result": "refused: 1 per episode"},
    {"at": iso(7, "10:55"), "by": "tm-self-1", "verb": "nudge", "card": "d2", "result": "refused: 1 per episode"},
    {"at": iso(8, "10:20"), "by": "tm-self-1", "verb": "grant", "card": "d4", "result": "refused: class"},
    {"at": iso(8, "10:20"), "by": "tm-self-2", "verb": "stop", "card": "d9", "result": "ok"},
    {"at": iso(8, "10:21"), "by": "tm-self-1", "verb": "aside", "card": "d4", "result": "pending"},
]
ASIDES = [{"at": iso(7, "10:45"), "by": "tm-self-1", "card": "d2", "q": "why?", "a": "because", "cost_usd": 0.3},
          {"at": iso(7, "10:45"), "by": "tm-self-2", "card": "d9", "q": "?", "a": "!", "cost_usd": 0.4}]
WAKES = [{"run": "R1", "status": "done", "cost_usd": 0.12}, {"run": "R2", "status": "failed", "cost_usd": 0.05},
         {"run": "R3", "status": "done", "cost_usd": 0.1}]


def facts():
    return postmortem.facts(TM1, JOURNALS, INCIDENTS, ACTIONS, ASIDES, WAKES, at(9, "09:05"))


class Facts(unittest.TestCase):
    def test_the_header_and_the_slots(self):
        d = facts()
        self.assertEqual({k: d[k] for k in ("v", "kind", "id", "instance", "board", "capacity", "created_at", "retired_at", "status",
                                            "facts_at", "judged_at", "sealed_at", "judgment")},
                         {"v": 1, "kind": "tm", "id": "tm-self-1", "instance": "tm-self-1", "board": "self", "capacity": 5,
                          "created_at": "2026-11-06T09:00:00+01:00", "retired_at": "2026-11-09T09:00:00+01:00", "status": "facts",
                          "facts_at": "2026-11-09T09:05:00+01:00", "judged_at": None, "sealed_at": None, "judgment": None})
        self.assertEqual(d["slots"][0], {"card": "d1", "go_at": "2026-11-06T08:00:00+01:00", "assigned_at": "2026-11-06T09:00:00+01:00",
                                         "ended_at": "2026-11-07T09:00:00+01:00", "outcome": "landed", "lead_h": 25.0,
                                         "episodes": [E1], "director_wait_min": 0})
        self.assertEqual([(s["card"], s["lead_h"], s["episodes"], s["director_wait_min"]) for s in d["slots"]],
                         [("d1", 25.0, [E1], 0), ("d2", 48.5, [E2, E3], 0), ("d3", None, [], 0), ("d4", 48.0, [E4], 90),
                          ("d5", None, [], 0)])

    def test_the_metrics(self):
        self.assertEqual(facts()["metrics"], {
            "cards": 5, "landed": 3, "closed": 1, "reassigned": 1, "lead_h_p50": 48.0, "lead_h_max": 48.5, "episodes": 4,
            "by_cause": {"director-wait": 1, "run-silent": 3}, "repeat_causes": [["run-silent", "d2", 2]], "remedied_pct": 75,
            "outcomes": {"cleared": 1, "director-acted": 1, "moved": 1, "superseded": 1}, "acts": {"note": 1, "stop": 2},
            "refused": {"n": 3, "top": ["nudge", 2]}, "asides": {"n": 1, "usd": 0.3}, "wakes": {"n": 3, "failed": 1, "usd": 0.27},
            "director_wait_min": {"n": 1, "p50": 90, "max": 90}, "grants": 0, "retries": 1})

    def test_the_findings_by_rule(self):
        self.assertEqual(facts()["findings"], [
            {"id": "f1", "kind": "worked", "rule": "moved-after-remedy", "text": "d1 run-silent moved after stop", "evidence": [E1]},
            {"id": "f2", "kind": "worked_less", "rule": "repeat-cause", "text": "run-silent 2 times on d2", "evidence": [E2, E3]},
            {"id": "f3", "kind": "worked_less", "rule": "remedy-did-not-move", "text": "d2 run-silent: stop did not move it (superseded)",
             "evidence": [E3]},
            {"id": "f4", "kind": "worked_less", "rule": "closed-or-reassigned", "text": "d3 closed without landing", "evidence": ["d3"]},
            {"id": "f5", "kind": "worked_less", "rule": "closed-or-reassigned", "text": "d5 reassigned to another instance",
             "evidence": ["d5"]},
            {"id": "f6", "kind": "worked_less", "rule": "refused", "text": "3 verbs refused (nudge 2)", "evidence": ["d2", "d4"]},
            {"id": "f7", "kind": "worked_less", "rule": "wake-failed", "text": "1 of 3 wakes failed", "evidence": ["R2"]}])

    def test_the_index(self):
        self.assertEqual(facts()["index"], {"causes": ["director-wait", "run-silent"], "outcomes": ["close", "landed", "reassigned"],
                                            "period": ["2026-11-06T09:00:00+01:00", "2026-11-09T09:00:00+01:00"]})

    def test_a_quiet_instance_has_no_finding_and_empty_metrics(self):
        quiet = Instance("tm-self-2", "self", at(6, "09:00"), (Slot("d1", at(6, "09:00"), at(7, "09:00"), "landed"),),
                         retired_at=at(7, "09:00"), capacity=1)
        d = postmortem.facts(quiet, {"d1": go(6, "09:00")}, [], [], [], [], at(7, "09:01"))
        self.assertEqual((d["findings"], d["capacity"], d["metrics"]["remedied_pct"], d["metrics"]["refused"],
                          d["metrics"]["director_wait_min"], d["metrics"]["lead_h_p50"]),
                         ([], 1, None, {"n": 0, "top": None}, {"n": 0, "p50": None, "max": None}, 24.0))


class Render(unittest.TestCase):
    def test_the_markdown_of_a_facts_report(self):
        lines = postmortem.render(facts()).splitlines()
        self.assertEqual(lines[0], "# Post-mortem tm-self-1 · 2026-11-06 → 2026-11-09 · facts")
        for line in ("| card | outcome | Go → end | lead | episodes |",
                     "| d1 | landed | 11-06 08:00 → 11-07 09:00 | 25.0 h | 1 |",
                     "| d3 | close | 11-06 08:45 → 11-06 18:00 | – | 0 |",
                     "## Metrics",
                     "- cards 5 · landed 3 · closed 1 · reassigned 1 · lead p50 48.0 h · max 48.5 h",
                     "- episodes 4 (director-wait 1, run-silent 3) · remedied 75 % · outcomes cleared 1, director-acted 1, moved 1, "
                     "superseded 1",
                     "- acts note 1, stop 2 · refused 3 (top nudge 2) · asides 1 (0.3 $) · wakes 3 (1 failed, 0.27 $)",
                     "- overdue Director waits 1 (p50 90 min, max 90 min) · grants 0 · retries 1",
                     "## What worked", "- f1 d1 run-silent moved after stop [d1:run-silent:20261106T1200]",
                     "## What worked less", "- f7 1 of 3 wakes failed [R2]",
                     "## Lessons / Suggestions", "_Waiting for the task-master's judgment._"):
            self.assertIn(line, lines)

    def test_a_judged_report_shows_the_judgment_with_its_evidence(self):
        doc = facts() | {"status": "judged", "judgment": {
            "by": "tm-self-1", "run": "R4", "worked": [{"text": "stopping early paid", "evidence": ["f1"]}],
            "worked_less": [{"text": "d2 kept hanging", "evidence": ["f2", E3]}], "lessons": [{"text": "look first", "evidence": ["d2"]}],
            "suggestions": [{"text": "bin/test timeout", "cause": "run-silent", "evidence": ["f2"], "expected_effect": "fewer silences"}]}}
        lines = postmortem.render(doc).splitlines()
        self.assertEqual(lines[0], "# Post-mortem tm-self-1 · 2026-11-06 → 2026-11-09 · judged")
        for line in ("- stopping early paid [f1]", "- d2 kept hanging [f2, d2:run-silent:20261107T1000]", "- Lesson: look first [d2]",
                     "- Suggestion (run-silent): bin/test timeout → fewer silences [f2]"):
            self.assertIn(line, lines)

    def test_a_facts_only_report_says_so(self):
        self.assertIn("_No judgment: facts only._", postmortem.render(facts() | {"status": "facts-only"}).splitlines())


if __name__ == "__main__":
    unittest.main()

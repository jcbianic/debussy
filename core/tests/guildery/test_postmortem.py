"""domain/postmortem.py: a task-master's post-mortem, its facts read from its slots, the incidents of its cards, its ledger lines,
its asides and its wakes (SUP-17), pure. Hand-written fixtures, literal expected values."""
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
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
            "director_wait_min": {"n": 1, "p50": 90, "max": 90}, "grants": 0, "retries": 1, "context": None})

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


def wake(run, minute, pct=None, resumed=True, window=1_000_000, status="done"):
    """A wake of the instance at 10:`minute` on the 7th, its session `pct` % full when it ended (None: not measured)."""
    return {"run": run, "status": status, "cost_usd": 0.1, "at": iso(7, f"10:{minute:02d}"), "resumed": resumed,
            "context_tokens": None if pct is None else window * pct // 100, "context_window": None if pct is None else window}


class Reported(unittest.TestCase):
    """An incident a task-master wrote itself (cause tm-reported, SUP-18) counts in its report like the tick's."""

    def test_it_counts_in_the_slot_of_its_card_by_cause_with_no_remedy_and_is_citable(self):
        ep = "d1:tm-reported:20261106T130000"
        found = [incident(ep, "d1", "tm-reported", iso(6, "13:00"), iso(6, "13:00"), 0, [], None) | {"detected_by": "tm-self-1", "detail": "x"}]
        d = postmortem.facts(TM1, JOURNALS, found, [], [], [], at(9, "09:05"))
        self.assertEqual(d["slots"][0]["episodes"], [ep])
        self.assertEqual((d["metrics"]["episodes"], d["metrics"]["by_cause"], d["metrics"]["remedied_pct"], d["index"]["causes"]),
                         (1, {"tm-reported": 1}, 0, ["tm-reported"]))
        self.assertIn(ep, postmortem.evidence_ids(d))
        clean, faults = postmortem.judgment_clean({"suggestions": [{"text": "read land messages", "cause": "tm-reported", "evidence": [ep],
                                                                    "expected_effect": "fewer"}]}, d)
        self.assertEqual((faults, clean["suggestions"][0]["cause"]), ([], "tm-reported"))


class Context(unittest.TestCase):
    """How full the context of a task-master's session got: `context_of` and what the report makes of it (SUP-18)."""

    def test_the_fill_at_the_end_the_max_and_the_growth_per_wake(self):
        c = postmortem.context_of([wake("R1", 0, 10, resumed=False), wake("R2", 10, 25), wake("R3", 20, 40), wake("R4", 30, 52)])
        self.assertEqual(c, {"wakes": 4, "first_pct": 10.0, "last_pct": 52.0, "max_pct": 52.0, "last_tokens": 520000,
                             "window": 1000000, "growth_pct_per_wake": 14.0, "rotations": 0, "last_run": "R4"})

    def test_the_wakes_are_read_in_time_order_whatever_the_order_given(self):
        c = postmortem.context_of([wake("R3", 20, 40), wake("R1", 0, 10, resumed=False), wake("R2", 10, 25)])
        self.assertEqual((c["first_pct"], c["last_pct"], c["last_run"]), (10.0, 40.0, "R3"))

    def test_a_fresh_session_is_a_rotation_and_its_drop_is_not_growth(self):
        c = postmortem.context_of([wake("R1", 0, 40, resumed=False), wake("R2", 10, 88), wake("R3", 20, 6, resumed=False),
                                   wake("R4", 30, 16)])
        self.assertEqual((c["rotations"], c["max_pct"], c["last_pct"], c["growth_pct_per_wake"]), (1, 88.0, 16.0, 29.0))

    def test_a_compaction_counts_as_it_fell(self):
        c = postmortem.context_of([wake("R1", 0, 50, resumed=False), wake("R2", 10, 30)])
        self.assertEqual(c["growth_pct_per_wake"], -20.0)

    def test_a_single_wake_has_no_growth(self):
        c = postmortem.context_of([wake("R1", 0, 12, resumed=False)])
        self.assertEqual((c["wakes"], c["last_pct"], c["growth_pct_per_wake"], c["rotations"]), (1, 12.0, None, 0))

    def test_unmeasured_wakes_are_left_out_and_none_measured_is_none(self):
        c = postmortem.context_of([wake("R1", 0, resumed=False), wake("R2", 10, 30), wake("R3", 20)])
        self.assertEqual((c["wakes"], c["last_pct"], c["last_run"]), (1, 30.0, "R2"))
        self.assertIsNone(postmortem.context_of([wake("R1", 0, resumed=False)]))
        self.assertIsNone(postmortem.context_of([]))
        self.assertIsNone(postmortem.context_of([{"run": "R1", "context_tokens": 5, "context_window": 0}]))
        self.assertIsNone(postmortem.context_of([{"run": "R1", "context_tokens": True, "context_window": 10}]))

    def report(self, *wakes):
        return postmortem.facts(TM1, JOURNALS, INCIDENTS, ACTIONS, ASIDES, list(wakes), at(9, "09:05"))

    def test_the_report_carries_it_in_its_metrics(self):
        d = self.report(wake("R1", 0, 10, resumed=False), wake("R2", 10, 30))
        self.assertEqual(d["metrics"]["context"]["last_pct"], 30.0)
        self.assertEqual(d["metrics"]["wakes"]["n"], 2)

    def test_a_context_that_stayed_low_is_no_finding(self):
        d = self.report(wake("R1", 0, 10, resumed=False), wake("R2", 10, 69))
        self.assertNotIn("context-fill", [f["rule"] for f in d["findings"]])

    def test_a_context_that_filled_up_is_a_finding_citing_its_last_run(self):
        d = self.report(wake("R1", 0, 10, resumed=False), wake("R2", 10, 40), wake("R3", 20, 70))
        [f] = [f for f in d["findings"] if f["rule"] == "context-fill"]
        self.assertEqual((f["kind"], f["text"], f["evidence"]),
                         ("worked_less", "context 70 % full when it went out (max 70 %, +30 % a wake, 0 rotation(s))", ["R3"]))
        self.assertIn(f["id"], postmortem.evidence_ids(d))
        clean, faults = postmortem.judgment_clean({"lessons": [{"text": "rotate earlier", "evidence": [f["id"], "R3"]}]}, d)
        self.assertEqual((faults, clean["lessons"][0]["evidence"]), ([], [f["id"], "R3"]))

    def test_a_rotation_is_a_finding_even_when_the_end_is_low(self):
        d = self.report(wake("R1", 0, 90, resumed=False), wake("R2", 10, 5, resumed=False))
        [f] = [f for f in d["findings"] if f["rule"] == "context-fill"]
        self.assertEqual(f["text"], "context 5 % full when it went out (max 90 %, 1 rotation(s))")

    def test_the_markdown_says_it(self):
        lines = postmortem.render(self.report(wake("R1", 0, 10, resumed=False), wake("R2", 10, 30))).splitlines()
        self.assertIn("- context 30 % full at the end (300k of 1000k) · max 30 % · +20 % a wake · 0 rotation(s) · 2 wakes measured", lines)
        none = postmortem.render(facts()).splitlines()
        self.assertFalse(any(l.startswith("- context ") for l in none))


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


class JudgmentClean(unittest.TestCase):
    """The task-master's judgment kept only where its evidence is in the report: an invented id never survives."""

    def test_unknown_evidence_is_dropped_and_an_item_left_with_none_too(self):
        clean, faults = postmortem.judgment_clean({
            "worked": [{"text": "stopping early paid", "evidence": ["f1", "f99"]}, {"text": "made up", "evidence": ["zz"]}],
            "worked_less": [{"text": "d2 kept hanging", "evidence": ["d2", E3]}],
            "lessons": [{"text": "look first", "evidence": ["R2"]}],
            "suggestions": [{"text": "bin/test timeout", "cause": "run-silent", "evidence": ["f2"], "expected_effect": "fewer"},
                            {"text": "x", "cause": "nonsense", "evidence": ["f2"]}]}, facts())
        self.assertEqual(clean, {
            "worked": [{"text": "stopping early paid", "evidence": ["f1"]}],
            "worked_less": [{"text": "d2 kept hanging", "evidence": ["d2", E3]}],
            "lessons": [{"text": "look first", "evidence": ["R2"]}],
            "suggestions": [{"text": "bin/test timeout", "cause": "run-silent", "evidence": ["f2"], "expected_effect": "fewer"},
                            {"text": "x", "cause": "other", "evidence": ["f2"], "expected_effect": ""}]})
        self.assertEqual(faults, ["worked[0]: unknown evidence f99", "worked[1]: unknown evidence zz", "worked[1]: no evidence left, dropped",
                                  "suggestions[1]: cause nonsense is no cause, read as other"])

    def test_five_items_per_list_and_three_hundred_characters_each(self):
        many = [{"text": f"t{n}", "evidence": ["f1"]} for n in range(7)]
        clean, faults = postmortem.judgment_clean({"worked": many, "lessons": [{"text": "x" * 301, "evidence": ["f1"]}]}, facts())
        self.assertEqual([x["text"] for x in clean["worked"]], ["t0", "t1", "t2", "t3", "t4"])
        self.assertEqual(clean["lessons"], [{"text": "x" * 300, "evidence": ["f1"]}])
        self.assertEqual(faults, ["worked: 7 items, the first 5 kept", "lessons[0]: text cut to 300 characters"])

    def test_nothing_left_is_none(self):
        for bad in ({}, {"worked": [{"text": "x", "evidence": ["nope"]}]}, {"worked": "x"}, [], {"lessons": [{"text": " ", "evidence": ["f1"]}]}):
            self.assertIsNone(postmortem.judgment_clean(bad, facts())[0], bad)


def tm(n: int, sealed: str, *, repeat=(), rules=(), suggestions=(), landed=1, created=None) -> dict:
    """A sealed task-master report tm-self-<n>, its findings as given (repeat: the causes of a repeat-cause finding)."""
    finds = [{"id": f"f{k}", "kind": "worked_less", "rule": "repeat-cause", "text": "", "evidence": [f"c{n}:{c}:20261106T1000"]}
             for k, c in enumerate(repeat, 1)]
    finds += [{"id": f"f{len(finds) + k}", "kind": "worked_less", "rule": r, "text": "", "evidence": [f"c{n}"]} for k, r in enumerate(rules, 1)]
    return {"v": 1, "kind": "tm", "id": f"tm-self-{n}", "instance": f"tm-self-{n}", "board": "self", "status": "facts-only",
            "sealed_at": sealed, "created_at": created or iso(1, "09:00"), "retired_at": sealed,
            "slots": [{"card": f"c{n}", "outcome": "landed", "lead_h": float(10 * n), "director_wait_min": 0, "episodes": []}],
            "metrics": {"cards": 1, "landed": landed, "closed": 0, "reassigned": 0, "episodes": 2, "by_cause": {"run-silent": 2},
                        "remedied_pct": 50, "outcomes": {"moved": 1, "cleared": 1}, "acts": {"stop": 1}, "refused": {"n": 1, "top": ["nudge", 1]},
                        "asides": {"n": 1, "usd": 0.25}, "wakes": {"n": 2, "failed": 1, "usd": 0.5}, "grants": 0, "retries": 1,
                        "director_wait_min": {"n": 0, "p50": None, "max": None}},
            "findings": finds,
            "judgment": {"suggestions": list(suggestions)} if suggestions else None,
            "index": {"causes": ["run-silent"], "outcomes": ["landed"], "period": [created or iso(1, "09:00"), sealed]}}


class Rollup(unittest.TestCase):
    def setUp(self):
        sug = {"text": "bin/test timeout", "cause": "run-silent", "evidence": ["f1"], "expected_effect": "fewer silences"}
        self.five = [tm(3, iso(5, "10:00"), repeat=["run-silent"], suggestions=[sug]), tm(1, iso(3, "10:00"), rules=["wake-failed"]),
                     tm(2, iso(4, "10:00"), repeat=["run-silent"], rules=["wake-failed"], suggestions=[sug]), tm(5, iso(7, "10:00")),
                     tm(4, iso(6, "10:00"), repeat=["blocked"])]
        self.props = [{"at": iso(4, "12:00"), "card": "d31", "cause": "run-silent", "episodes": ["a", "b"], "title": "x", "state": "landed"},
                      {"at": iso(5, "12:00"), "card": "d32", "cause": "blocked", "episodes": ["c", "d", "e"], "title": "y", "state": "open"},
                      {"at": iso(9, "12:00"), "card": "d40", "cause": "held", "episodes": [], "title": "z", "state": "open"}]
        self.runs = [{"run": "B1", "status": "done", "cost_usd": 0.3, "at": iso(4, "11:00")},
                     {"run": "B2", "status": "failed", "cost_usd": 0.1, "at": iso(6, "11:00")},
                     {"run": "B9", "status": "done", "cost_usd": 9, "at": iso(9, "11:00")}]
        self.acts = [{"at": iso(4, "11:05"), "by": "boardmaster", "verb": "tell-director", "result": "ok"},
                     {"at": iso(4, "11:06"), "by": "boardmaster", "verb": "reassign", "card": "c2", "result": "ok"},
                     {"at": iso(4, "11:07"), "by": "boardmaster", "verb": "reassign", "card": "c2", "result": "refused: cap"}]
        self.doc = postmortem.rollup("bm-1", self.five, self.props, self.runs, self.acts, at(8, "09:00"), open_causes={"blocked": "d32"})

    def test_covers_in_sealed_order_and_the_summed_metrics(self):
        d = self.doc
        self.assertEqual((d["v"], d["kind"], d["id"], d["status"], d["covers"], d["judgment"], d["facts_at"]),
                         (1, "bm", "bm-1", "facts", ["tm-self-1", "tm-self-2", "tm-self-3", "tm-self-4", "tm-self-5"], None,
                          "2026-11-08T09:00:00+01:00"))
        m = d["metrics"]
        self.assertEqual({k: m[k] for k in ("instances", "cards", "landed", "episodes", "by_cause", "remedied_pct", "outcomes", "acts",
                                            "refused", "asides", "wakes", "lead_h_p50", "lead_h_max", "grants", "retries")},
                         {"instances": 5, "cards": 5, "landed": 5, "episodes": 10, "by_cause": {"run-silent": 10}, "remedied_pct": 50,
                          "outcomes": {"cleared": 5, "moved": 5}, "acts": {"stop": 5}, "refused": {"n": 5, "top": ["nudge", 5]},
                          "asides": {"n": 5, "usd": 1.25}, "wakes": {"n": 10, "failed": 5, "usd": 2.5}, "lead_h_p50": 30.0,
                          "lead_h_max": 50.0, "grants": 0, "retries": 5})
        self.assertEqual(d["index"], {"causes": ["run-silent"], "outcomes": ["landed"],
                                      "period": ["2026-11-01T09:00:00+01:00", "2026-11-07T10:00:00+01:00"]})

    def test_a_theme_in_two_instances_recurs_once(self):
        self.assertEqual(self.doc["recurring"], [
            {"theme": "repeat-cause run-silent", "rule": "repeat-cause", "cause": "run-silent", "n": 2, "instances": ["tm-self-2", "tm-self-3"]},
            {"theme": "wake-failed", "rule": "wake-failed", "cause": None, "n": 2, "instances": ["tm-self-1", "tm-self-2"]}])

    def test_suggestions_merged_by_text_and_cause_and_the_board_master_s_own_window(self):
        self.assertEqual(self.doc["suggestions"], [{"text": "bin/test timeout", "cause": "run-silent", "expected_effect": "fewer silences",
                                                    "evidence": ["tm-self-2/f1", "tm-self-3/f1"], "from": ["tm-self-2", "tm-self-3"],
                                                    "covered_by": None}])
        self.assertEqual(self.doc["proposals"], [{"card": "d31", "cause": "run-silent", "episodes": 2, "state": "landed"},
                                                 {"card": "d32", "cause": "blocked", "episodes": 3, "state": "open"}])
        self.assertEqual(self.doc["bm"], {"wakes": 2, "failed": 1, "usd": 0.4, "tell_director": 1, "reassigns": 1})

    def test_a_suggestion_whose_cause_has_an_open_card_is_covered(self):
        sug = {"text": "watch the gate", "cause": "blocked", "evidence": ["f1"]}
        doc = postmortem.rollup("bm-2", [tm(6, iso(5, "10:00"), suggestions=[sug])], [], [], [], at(8, "09:00"), open_causes={"blocked": "d32"})
        self.assertEqual(doc["suggestions"][0]["covered_by"], "d32")

    def test_the_markdown_of_a_roll_up(self):
        lines = postmortem.render(self.doc).splitlines()
        self.assertEqual(lines[0], "# Post-mortem bm-1 · 2026-11-01 → 2026-11-07 · facts")
        for line in ("Covers: tm-self-1, tm-self-2, tm-self-3, tm-self-4, tm-self-5", "Proposals: d31 run-silent landed · d32 blocked open",
                     "- repeat-cause run-silent in 2 instances (tm-self-2, tm-self-3)", "_Waiting for the Board Master's judgment._"):
            self.assertIn(line, lines)

    def test_the_roll_up_s_evidence_ids(self):
        ids = postmortem.evidence_ids(self.doc)
        for i in ("tm-self-1", "tm-self-2/f1", "d31", "repeat-cause run-silent"):
            self.assertIn(i, ids)
        self.assertNotIn("tm-self-9", ids)


class Uncovered(unittest.TestCase):
    def test_twelve_uncovered_every_five_give_two_groups_oldest_first_and_two_wait(self):
        docs = [tm(n, iso(1 + n, "10:00")) for n in range(12, 0, -1)]
        self.assertEqual(postmortem.uncovered(docs, [], 5), [[f"tm-self-{n}" for n in range(1, 6)], [f"tm-self-{n}" for n in range(6, 11)]])

    def test_a_covered_or_unsealed_report_waits_out(self):
        docs = [tm(n, iso(1 + n, "10:00")) for n in range(1, 8)]
        docs[6]["sealed_at"] = None
        bm = [{"kind": "bm", "id": "bm-1", "covers": ["tm-self-1", "tm-self-3"]}]
        self.assertEqual(postmortem.uncovered(docs, bm, 2), [["tm-self-2", "tm-self-4"], ["tm-self-5", "tm-self-6"]])
        self.assertEqual(postmortem.uncovered(docs, bm, 0), [])



class Aggregate(unittest.TestCase):
    """The weekly retro's two layers: the roll-ups sealed in the week with their own numbers, then the task-master reports no
    roll-up covers; a report a roll-up covers is never counted twice."""

    def setUp(self):
        sug = {"text": "bin/test timeout", "cause": "run-silent", "evidence": ["f1"], "expected_effect": "fewer silences"}
        five = [tm(n, iso(1 + n, "10:00"), repeat=["run-silent"] if n in (1, 2) else []) for n in range(1, 6)]
        self.bm1 = postmortem.rollup("bm-1", five, [], [], [], at(7, "09:00")) | {"status": "facts-only", "sealed_at": iso(7, "09:00")}
        self.uncovered = [tm(6, iso(7, "10:00"), repeat=["blocked"], suggestions=[sug | {"cause": "blocked"}]),
                          tm(7, iso(8, "10:00"), repeat=["blocked", "run-silent"])]
        self.docs = five + self.uncovered

    def test_bm_1_and_two_uncovered_count_seven_instances_once(self):
        agg = postmortem.aggregate(self.docs, [self.bm1], at(2, "00:00"), at(9, "00:00"), open_causes={"blocked": "d32"})
        self.assertEqual((agg["instances"], agg["cards"], agg["landed"], agg["episodes"]), (7, 7, 7, 14))
        self.assertEqual([r["id"] for r in agg["rollups"]], ["bm-1"])
        self.assertEqual([r["id"] for r in agg["uncovered"]], ["tm-self-6", "tm-self-7"])

    def test_recurring_themes_come_from_the_roll_up_and_the_uncovered_reports_only(self):
        agg = postmortem.aggregate(self.docs, [self.bm1], at(2, "00:00"), at(9, "00:00"), open_causes={"blocked": "d32"})
        self.assertEqual(agg["recurring"], [
            {"theme": "repeat-cause run-silent", "n": 3, "instances": ["tm-self-1", "tm-self-2", "tm-self-7"]},
            {"theme": "repeat-cause blocked", "n": 2, "instances": ["tm-self-6", "tm-self-7"]}])
        self.assertEqual(agg["suggestions"], [{"text": "bin/test timeout", "cause": "blocked", "from": ["tm-self-6"], "covered_by": "d32"}])

    def test_a_roll_up_sealed_outside_the_week_is_left_out_and_its_reports_stay_covered(self):
        agg = postmortem.aggregate(self.docs, [self.bm1], at(8, "00:00"), at(9, "00:00"))
        self.assertEqual((agg["rollups"], [r["id"] for r in agg["uncovered"]], agg["instances"]), ([], ["tm-self-7"], 1))


if __name__ == "__main__":
    unittest.main()

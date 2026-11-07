"""guildery.domain.card_time: a card's journal, runs, land events and sub-agents as timed phases (work, Director wait, system).

The d5 fixture is a trimmed copy of the real journal of card 2026-11-05-d5 (texts cut, times and shapes kept), its eight card-<id>
run records (times, cost as the engine recorded it: cumulative over the resumed session) and its bin/land events.
"""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import card_log, card_time as T  # noqa: E402
from guildery.domain.run_reading import Subagent  # noqa: E402

NOW = datetime(2026, 11, 6, 9, 0, tzinfo=timezone.utc)


def at(hms: str) -> str:
    return f"2026-11-05T{hms}+01:00"


def dt(hms: str) -> datetime:
    return datetime.fromisoformat(at(hms))


def jl(hms: str, kind: str, sender: str = "orchestrator", **f) -> dict:
    return {"at": at(hms), "from": sender, "kind": kind, **f}


def ask(qid="q1", validate=False) -> dict:
    return {"id": qid, "text": "Valider ?", "options": [{"id": "a", "label": "Oui"}, {"id": "b", "label": "Non"}],
            "recommendation": {"option": "a", "why": "ok"}, "validate": validate}


def armed(hms="10:00:00") -> dict:
    return jl(hms, "armed", "engine", mode="orchestrated", idea="Une idée", context="")


def rec(n, start, end, cost, status="done", session="60115ffd") -> dict:
    return {"id": f"r{n}", "role": "card-2026-11-05-d5", "status": status, "started_at": at(start), "ended_at": at(end) if end else None,
            "cost_usd": cost, "session": session, "resumed_from": f"r{n - 1}" if n > 1 else None}


def land(hms: str, kind: str, **f) -> dict:
    return {"ts": at(hms), "kind": kind, "slug": "improve-2026-11-05-d5", "landed": kind == "land.ok", **f}


D5_ENTRIES = [
    {"at": "2026-11-05T10:59:56+01:00", "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "Budget du sous-agent dans le DAG", "context": ""},
    {"at": "2026-11-05T11:00:03+01:00", "from": "orchestrator", "kind": "say", "type": "update", "text": "Je cadre l'idée."},
    {"at": "2026-11-05T11:02:58+01:00", "from": "orchestrator", "kind": "frame", "file": "memory/log/proposals/2026-11-05-d5.json", "title": "Budget par sous-agent", "questions": ["portee"]},
    {"at": "2026-11-05T11:03:02+01:00", "from": "orchestrator", "kind": "say", "type": "cadrage", "text": "Le coût de chaque sous-agent."},
    {"at": "2026-11-05T11:04:09+01:00", "from": "director", "kind": "answer", "question": "portee", "option": "b"},
    {"at": "2026-11-05T11:13:05+01:00", "from": "orchestrator", "kind": "frame", "file": "memory/log/proposals/2026-11-05-d5.json", "title": "Budget et fil en direct", "questions": []},
    {"at": "2026-11-05T11:37:02+01:00", "from": "director", "kind": "answer", "verdict": "go"},
    {"at": "2026-11-05T11:37:34+01:00", "from": "orchestrator", "kind": "phase", "label": "plan"},
    {"at": "2026-11-05T11:37:35+01:00", "from": "orchestrator", "kind": "build", "worktree": ".worktrees/improve-2026-11-05-d5", "branch": "improve-2026-11-05-d5"},
    {"at": "2026-11-05T11:42:34+01:00", "from": "orchestrator", "kind": "phase", "label": "implémentation"},
    {"at": "2026-11-05T12:24:48+01:00", "from": "orchestrator", "kind": "phase", "label": "revue"},
    {"at": "2026-11-05T12:27:23+01:00", "from": "orchestrator", "kind": "phase", "label": "preuves"},
    {"at": "2026-11-05T12:38:45+01:00", "from": "orchestrator", "kind": "proof", "file": "bridge/review/improve-2026-11-05-d5-avant.png", "note": False, "caption": "Avant"},
    {"at": "2026-11-05T12:38:52+01:00", "from": "orchestrator", "kind": "ask", **ask("q1", validate=True)},
    {"at": "2026-11-05T13:11:46+01:00", "from": "director", "kind": "answer", "verdict": "validate"},
    {"at": "2026-11-05T13:16:07+01:00", "from": "orchestrator", "kind": "ready"},
    {"at": "2026-11-05T13:22:35+01:00", "from": "orchestrator", "kind": "ready"},
    {"at": "2026-11-05T13:28:22+01:00", "from": "director", "kind": "answer", "text": "je valide, tu peux avancer. file an incident."},
    {"at": "2026-11-05T13:29:03+01:00", "from": "orchestrator", "kind": "say", "type": "update", "text": "Ton message n'est pas un verdict."},
    {"at": "2026-11-05T14:18:19+01:00", "from": "orchestrator", "kind": "say", "type": "update", "text": "Livrée."},
]
D5_RUNS = [
    rec(1, "10:59:57", "11:03:06", 1.5947621000000005), rec(2, "11:12:46", "11:13:11", 1.6583025000000005),
    rec(3, "11:37:22", "12:37:37", 6.600808300000006), rec(4, "12:38:13", "12:39:02", 6.790455800000006),
    rec(5, "13:15:59", "13:16:11", 6.835203100000006), rec(6, "13:17:05", "13:22:44", 7.108768500000008),
    rec(7, "13:28:29", "13:29:07", 7.2089430000000085), rec(8, "14:17:38", "14:18:24", 7.258952600000009),
]
D5_LANDS = [
    land("13:17:05", "land.refused", reason="conflict", detail="rebase on main conflicts in: core/console2/app/utils/labels.ts", checks=[]),
    land("13:49:55", "land.refused", reason="test", detail="bin/test failed, nothing merged: FAIL: test_pytest_passes", checks=["py_compile a.py"]),
    land("14:03:32", "land.refused", reason="test", detail="bin/test failed, nothing merged: FAIL: test_pytest_passes", checks=["py_compile a.py"]),
    land("14:11:59", "land.refused", reason="test", detail="bin/test failed, nothing merged: FAIL: test_pytest_passes", checks=["py_compile a.py"]),
    land("14:17:37", "land.ok", checks=["py_compile a.py", "tests: 2373 (110.5 s, fast)", "console2 build"]),
    {"ts": "2026-11-05T14:27:10+01:00", "kind": "land.full_failed", "slug": "improve-2026-11-05-d5", "landed": True, "reason": "test"},
]


def d5() -> T.Timeline:
    return T.timeline(D5_ENTRIES, D5_RUNS, D5_LANDS, [], NOW)


def by_label(tl: T.Timeline, label: str) -> T.Phase:
    return next(p for p in tl.phases if p.label == label)


class D5(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tl = d5()

    def test_it_runs_from_armed_to_land_ok(self):
        self.assertEqual(self.tl.start, dt("10:59:56"))
        self.assertEqual(self.tl.end, dt("14:17:37"))   # the land.ok, not the last say nor the last run
        self.assertEqual(self.tl.total_s, 11861)        # 3 h 17 min 41 s: « 3 h 18 »
        self.assertFalse(self.tl.live)

    def test_the_phases_come_from_the_closed_list(self):
        self.assertEqual([p.label for p in self.tl.phases],
                         ["cadrage", "plan", "implémentation", "revue", "preuves", "validation", "atterrissage"])

    def test_the_phases_cover_the_card_with_no_gap(self):
        ph = self.tl.phases
        self.assertEqual(ph[0].start, self.tl.start)
        self.assertEqual(ph[-1].end, self.tl.end)
        for a, b in zip(ph, ph[1:]):
            self.assertEqual(a.end, b.start)
        self.assertEqual(sum(p.duration_s for p in ph), self.tl.total_s)
        for p in ph:
            self.assertAlmostEqual(p.work_s + p.wait_s + p.system_s, p.duration_s)
        self.assertEqual([p.duration_s for p in ph], [2258, 300, 2534, 155, 689, 2235, 3690])

    def test_the_stretch_with_no_line_lands_in_the_phases_around_it(self):
        # 12:38:56 -> 13:11:46 (the Director's validation) and 13:29:03 -> 14:17:37 (the landing) have no journal line
        self.assertEqual(by_label(self.tl, "validation").wait_s, 1974)
        landing = by_label(self.tl, "atterrissage")
        self.assertEqual((landing.start, landing.end), (dt("13:16:07"), dt("14:17:37")))

    def test_director_wait_is_frame_or_ask_to_its_answer(self):
        # 11:02:58 -> 11:04:09, 11:13:05 -> 11:37:02 (go), 12:38:52 -> 13:11:46 (validate)
        self.assertEqual(self.tl.wait_s, 71 + 1437 + 1974)
        self.assertEqual(by_label(self.tl, "cadrage").wait_s, 71 + 1437)
        self.assertEqual(by_label(self.tl, "atterrissage").wait_s, 0)   # a free text is no answer: no wait

    def test_work_is_run_time_outside_the_wait_and_landing_tests(self):
        # runs 181 + 19 + 3615 + 39 + 12 + 339 + 38 s (the 8th starts after the land.ok), landing tests 110.5 s
        self.assertEqual(self.tl.work_s, 4353.5)
        self.assertEqual(self.tl.system_s, 11861 - 3482 - 4353.5)
        self.assertEqual(self.tl.work_s + self.tl.wait_s + self.tl.system_s, self.tl.total_s)
        landing = by_label(self.tl, "atterrissage")
        self.assertEqual(landing.work_s, 4 + 339 + 38 + 110.5)   # run 5's last 4 s, runs 6 and 7, bin/test of the landing
        self.assertEqual(landing.system_s, 3690 - landing.work_s)

    def test_signals(self):
        kinds = [s.kind for s in self.tl.signals]
        self.assertEqual(sorted(kinds), sorted(["refused"] * 4 + ["resume"] * 7 + ["long_wait"] * 2 + ["free_text"]))
        self.assertEqual([s.at for s in self.tl.signals if s.kind == "refused"],
                         [dt("13:17:05"), dt("13:49:55"), dt("14:03:32"), dt("14:11:59")])
        self.assertEqual(sorted(s.seconds for s in self.tl.signals if s.kind == "long_wait"), [1437, 1974])
        self.assertEqual([s.at for s in self.tl.signals if s.kind == "free_text"], [dt("13:28:22")])
        self.assertEqual([s.kind for s in by_label(self.tl, "cadrage").signals], ["resume", "long_wait", "resume"])   # runs 2, 3 and the Go wait
        self.assertEqual([s.kind for s in by_label(self.tl, "validation").signals], ["long_wait", "resume"])          # the validation wait, run 5
        self.assertEqual(sorted(s.kind for s in by_label(self.tl, "atterrissage").signals),
                         sorted(["refused"] * 4 + ["resume"] * 3 + ["free_text"]))   # run 8 starts after the land.ok: it stays in the last phase

    def test_the_friction_counts_the_signals_but_the_resumes(self):
        self.assertEqual(dict(self.tl.friction), {"refused": 4, "held": 0, "long_wait": 2, "free_text": 1, "resume": 7})
        self.assertEqual(self.tl.friction_count, 4 + 2 + 1)

    def test_the_landing_attempts_say_why(self):
        attempts = by_label(self.tl, "atterrissage").lands
        self.assertEqual([(a.outcome, a.reason, a.code) for a in attempts],
                         [("refused", "conflict", 2), ("refused", "test", 3), ("refused", "test", 3), ("refused", "test", 3), ("ok", "", 0)])
        self.assertEqual(attempts[-1].tests_s, 110.5)   # land.full_failed is not an attempt

    def test_cost_is_the_session_cost_split_by_run_then_by_phase_time(self):
        # the engine records each resumed run's cost as the session's total so far: the card costs the last one, 7.26 $
        self.assertAlmostEqual(self.tl.cost_usd, 7.258952600000009)
        self.assertAlmostEqual(sum(p.cost_usd for p in self.tl.phases), self.tl.cost_usd)
        self.assertEqual([r.n for r in self.tl.runs], list(range(1, 9)))
        self.assertAlmostEqual(self.tl.runs[2].cost_usd, 6.600808300000006 - 1.6583025000000005)   # run 3: 4.94 $
        # the revue (155 s) is inside run 3 only (3615 s long)
        self.assertAlmostEqual(by_label(self.tl, "revue").cost_usd, (6.600808300000006 - 1.6583025000000005) * 155 / 3615)
        # run 8 starts after the land.ok: its cost goes to the last phase
        self.assertGreater(by_label(self.tl, "atterrissage").cost_usd, 0.0501)

    def test_the_three_parts_make_the_card(self):
        self.assertEqual(self.tl.work_s + self.tl.wait_s + self.tl.system_s, self.tl.total_s)
        self.assertAlmostEqual(self.tl.wait_s / self.tl.total_s, 3482 / 11861)


class D5WithTheEngineAndOrchestratorLines(unittest.TestCase):
    def test_the_real_run_agent_and_check_lines_change_none_of_the_d5_numbers(self):
        extra = [jl("10:59:57", "run", "engine", event="start", run="r1")] \
            + [jl(r["started_at"][11:19], "run", "engine", event="resume", run=r["id"], why="réponse du Director") for r in D5_RUNS[1:]] \
            + [jl("12:27:30", "run", "engine", event="told", run="r3"), jl("14:18:24", "run", "engine", event="delivered", run="r8"),
               jl("11:40:00", "agent", role="implementer", state="start"), jl("12:20:00", "agent", role="implementer", state="end", cost_usd=1.2),
               jl("12:30:00", "check", what="tests", ok=True, text="tests verts")]
        entries = sorted(D5_ENTRIES + extra, key=lambda e: e["at"])
        tl, ref = T.timeline(entries, D5_RUNS, D5_LANDS, [], NOW), d5()
        self.assertEqual((tl.total_s, tl.wait_s, tl.work_s, tl.system_s), (ref.total_s, ref.wait_s, ref.work_s, ref.system_s))
        self.assertEqual([(p.label, p.duration_s, p.work_s, p.wait_s) for p in tl.phases], [(p.label, p.duration_s, p.work_s, p.wait_s) for p in ref.phases])
        self.assertAlmostEqual(tl.cost_usd, ref.cost_usd)
        self.assertEqual(dict(tl.friction), dict(ref.friction))   # the resumes are the lines' now: still 7
        self.assertEqual([(a.type, a.duration_s) for p in tl.phases for a in p.agents], [("implementer", 2400)])


class Rules(unittest.TestCase):
    def test_the_closed_list_of_phases_is_card_logs_own(self):
        self.assertIs(T.PHASES, card_log.PHASES)

    def test_a_free_or_old_label_is_autre_and_adjacent_ones_merge(self):
        entries = [armed(), jl("10:10:00", "phase", label="conception"), jl("10:20:00", "phase", label="implementation"),
                   jl("10:30:00", "phase", label="build"), jl("10:40:00", "phase", label="relecture"), jl("10:50:00", "phase", label="Revue")]
        tl = T.timeline(entries, [], [land("11:00:00", "land.ok")], [], NOW)
        self.assertEqual([p.label for p in tl.phases], ["cadrage", "conception", "implémentation", "autre", "revue"])
        autre = by_label(tl, "autre")
        self.assertEqual((autre.start, autre.end, autre.raw), (dt("10:30:00"), dt("10:50:00"), ("build", "relecture")))

    def test_the_validation_request_and_ready_open_their_phases(self):
        entries = [armed(), jl("10:10:00", "frame", file="f.json", title="T", questions=[]), jl("10:20:00", "answer", "director", verdict="go"),
                   jl("10:30:00", "ask", **ask(validate=True)), jl("10:40:00", "answer", "director", verdict="validate"), jl("10:50:00", "ready"),
                   jl("10:55:00", "ask", **ask("q2", validate=True))]   # a second validation after the rebase stays in the landing
        tl = T.timeline(entries, [], [land("11:00:00", "land.ok")], [], NOW)
        self.assertEqual([(p.label, p.start) for p in tl.phases], [("cadrage", dt("10:00:00")), ("validation", dt("10:30:00")), ("atterrissage", dt("10:50:00"))])

    def test_a_blocked_card_is_not_director_wait(self):
        entries = [armed(), jl("10:01:00", "frame", file="f.json", title="T", questions=[]), jl("10:11:00", "answer", "director", verdict="go"),
                   jl("10:11:00", "phase", label="implémentation"), jl("10:12:00", "build", worktree="w", branch="b"),
                   jl("10:30:00", "blocked", why="droit de capture manquant"), jl("11:30:00", "build", worktree="w", branch="b")]
        runs = [rec(1, "10:00:00", "10:01:00", 1.0), rec(2, "10:11:00", "10:30:00", 2.0), rec(3, "11:30:00", "11:45:00", 3.0)]
        tl = T.timeline(entries, runs, [land("11:45:00", "land.ok")], [], NOW)
        self.assertEqual(tl.wait_s, 600)                 # the frame -> go only
        self.assertEqual(tl.work_s, 60 + 1140 + 900)
        self.assertEqual(tl.system_s, 3600)              # the blocked hour
        self.assertEqual(tl.total_s, 6300)

    def test_landing_tests_are_work_even_with_no_run(self):
        entries = [armed(), jl("10:10:00", "ready")]
        tl = T.timeline(entries, [], [land("10:30:00", "land.ok", checks=["tests: 2373 (60.0 s, fast)"])], [], NOW)
        landing = by_label(tl, "atterrissage")
        self.assertEqual((landing.work_s, landing.wait_s, landing.system_s), (60, 0, 1140))

    def test_a_wait_of_exactly_20_minutes_is_no_signal_a_longer_one_is(self):
        entries = [armed(), jl("10:01:00", "ask", **ask("q1")), jl("10:21:00", "answer", "director", question="q1", option="a"),
                   jl("10:30:00", "ask", **ask("q2")), jl("10:51:00", "answer", "director", question="q2", option="b")]
        tl = T.timeline(entries, [], [land("11:00:00", "land.ok")], [], NOW)
        self.assertEqual(tl.wait_s, 1200 + 1260)
        self.assertEqual([(s.kind, s.seconds) for s in tl.signals], [("long_wait", 1260)])

    def test_pool_plein_is_a_run_line_of_event_held_and_lasts_until_the_next_run(self):
        entries = [armed(), jl("10:03:00", "run", "engine", event="held", why="pool plein pour l'auto-amélioration (3/3)")]
        runs = [rec(1, "10:00:00", "10:02:00", 1.0), rec(2, "10:12:00", "10:20:00", 1.5)]
        tl = T.timeline(entries, runs, [land("10:30:00", "land.ok")], [], NOW)
        held = [s for s in tl.signals if s.kind == "held"]
        self.assertEqual([(s.at, s.seconds) for s in held], [(dt("10:03:00"), 540)])
        self.assertEqual(held[0].label, "pool plein pour l'auto-amélioration (3/3)")
        self.assertEqual(dict(tl.friction)["held"], 1)
        self.assertEqual(tl.held_s, 540)

    def test_a_held_line_with_no_reason_says_pool_plein(self):
        entries = [armed(), jl("10:03:00", "run", "engine", event="held")]
        tl = T.timeline(entries, [rec(1, "10:00:00", "10:02:00", 1.0), rec(2, "10:12:00", "10:20:00", 1.5)], [land("10:30:00", "land.ok")], [], NOW)
        self.assertEqual([s.label for s in tl.signals if s.kind == "held"], ["pool plein"])

    def test_the_run_lines_say_the_resumes_and_the_records_keep_the_time_and_the_cost(self):
        entries = [armed(), jl("10:00:00", "run", "engine", event="start", run="r1"),
                   jl("10:12:00", "run", "engine", event="resume", run="r2", why="réponse du Director"),
                   jl("10:20:00", "run", "engine", event="delivered", run="r2"), jl("10:21:00", "run", "engine", event="told", run="r2")]
        runs = [rec(1, "10:00:00", "10:02:00", 1.0), rec(2, "10:12:00", "10:20:00", 1.5)]
        tl = T.timeline(entries, runs, [land("10:30:00", "land.ok")], [], NOW)
        self.assertEqual([(s.kind, s.at, s.label) for s in tl.signals], [("resume", dt("10:12:00"), "réponse du Director")])   # one, not one per record too
        self.assertEqual(dict(tl.friction)["resume"], 1)
        self.assertEqual((tl.work_s, tl.cost_usd), (120 + 480, 1.5))   # the records' times and cost, not the lines'

    def test_with_no_run_record_the_run_lines_give_a_coarse_start_and_end(self):
        entries = [armed(), jl("10:00:00", "run", "engine", event="start"), jl("10:03:00", "run", "engine", event="held", why="pool plein"),
                   jl("10:12:00", "run", "engine", event="resume"), jl("10:20:00", "run", "engine", event="delivered")]
        tl = T.timeline(entries, [], [land("10:30:00", "land.ok")], [], NOW)
        self.assertEqual((tl.work_s, tl.system_s, tl.total_s), (180 + 480, 1800 - 660, 1800))
        self.assertEqual([(r.start, r.end) for r in tl.runs], [(dt("10:00:00"), dt("10:03:00")), (dt("10:12:00"), dt("10:20:00"))])
        self.assertEqual([(s.kind, s.seconds) for s in tl.signals], [("held", 540), ("resume", None)])
        self.assertIsNone(tl.cost_usd)

    def test_the_invented_legacy_shape_is_not_read(self):
        entries = [armed(), jl("10:03:00", "run", "engine", held="pool plein"), jl("10:05:00", "run", "engine", started_at=at("10:00:00"), ended_at=at("10:04:00")),
                   jl("10:12:00", "agent", agent="implementer", title="x", started_at=at("10:06:00"), duration_s=360),
                   jl("10:20:00", "check", name="tests rapides", ok=True, duration_s=38)]
        tl = T.timeline(entries, [], [land("10:30:00", "land.ok")], [], NOW)
        self.assertEqual((tl.signals, tl.runs, tl.work_s), ((), (), 0))
        self.assertEqual((tl.phases[0].agents, tl.phases[0].checks), ((), ()))

    def test_a_run_cost_is_split_across_phases_in_proportion_to_its_time(self):
        entries = [armed(), jl("10:20:00", "phase", label="implémentation")]
        tl = T.timeline(entries, [rec(1, "10:00:00", "11:00:00", 6.0)], [land("11:00:00", "land.ok")], [], NOW)
        self.assertEqual([(p.label, round(p.cost_usd, 6)) for p in tl.phases], [("cadrage", 2.0), ("implémentation", 4.0)])

    def test_a_run_with_no_session_in_common_costs_its_own_cost(self):
        runs = [rec(1, "10:00:00", "10:10:00", 1.0, session="a"), rec(2, "10:20:00", "10:30:00", 2.0, session="b")]
        tl = T.timeline([armed()], runs, [land("10:30:00", "land.ok")], [], NOW)
        self.assertAlmostEqual(tl.cost_usd, 3.0)

    def test_the_journal_agent_lines_win_over_the_dag_agents(self):
        dag = [{"agent_type": "card-implementer", "agent_id": "a1", "started_at": at("10:05:00"), "ended_at": at("10:09:00"), "duration_s": 240,
                "description": "du DAG", "usage": {"costUsd": 0.5}}]
        lines = [jl("10:06:00", "agent", role="implementer", state="start"),
                 jl("10:12:00", "agent", role="implementer", state="end", cost_usd=0.7, note="tranche 1")]
        entries = [armed(), jl("10:01:00", "phase", label="implémentation")] + lines
        tl = T.timeline(entries, [], [land("10:30:00", "land.ok")], dag, NOW)
        agents = by_label(tl, "implémentation").agents
        self.assertEqual([(a.type, a.label, a.start, a.end, a.duration_s, a.cost_usd, a.source) for a in agents],
                         [("implementer", "tranche 1", dt("10:06:00"), dt("10:12:00"), 360, 0.7, "journal")])
        tl = T.timeline([armed(), jl("10:01:00", "phase", label="implémentation")], [], [land("10:30:00", "land.ok")], dag, NOW)
        agents = by_label(tl, "implémentation").agents
        self.assertEqual([(a.type, a.duration_s, a.cost_usd, a.source) for a in agents], [("implementer", 240, 0.5, "dag")])

    def test_each_agent_end_pairs_with_the_earliest_open_start_of_its_role(self):
        entries = [armed(), jl("10:01:00", "phase", label="implémentation"),
                   jl("10:10:00", "agent", role="implementer", state="start"), jl("10:12:00", "agent", role="reviewer", state="start"),
                   jl("10:20:00", "agent", role="implementer", state="end", cost_usd=0.4),
                   jl("10:25:00", "agent", role="implementer", state="start"), jl("10:28:00", "agent", role="reviewer", state="end"),
                   jl("10:40:00", "agent", role="implementer", state="end", cost_usd=0.9, note="tranche 2")]
        tl = T.timeline(entries, [], [land("11:00:00", "land.ok")], [], NOW)
        agents = by_label(tl, "implémentation").agents
        self.assertEqual([(a.type, a.label, a.start, a.end, a.duration_s, a.cost_usd, a.open) for a in agents], [
            ("implementer", "implementer", dt("10:10:00"), dt("10:20:00"), 600, 0.4, False),
            ("reviewer", "reviewer", dt("10:12:00"), dt("10:28:00"), 960, None, False),
            ("implementer", "tranche 2", dt("10:25:00"), dt("10:40:00"), 900, 0.9, False)])
        self.assertEqual(tl.work_s, 1800)    # 10:10 -> 10:40, the agents overlapping once
        self.assertEqual(tl.cost_usd, None)  # an agent's cost is informational: the cost comes from the run records

    def test_an_unpaired_start_is_an_agent_still_running_and_an_unpaired_end_has_no_duration(self):
        entries = [armed(), jl("10:01:00", "phase", label="revue"), jl("10:05:00", "agent", role="reviewer", state="end", cost_usd=0.2),
                   jl("10:10:00", "agent", role="prover", state="start")]
        now = datetime.fromisoformat(at("10:30:00"))
        tl = T.timeline(entries, [rec(1, "10:00:00", None, 1.0, status="running")], [], [], now)
        ended, running = by_label(tl, "revue").agents
        self.assertEqual((ended.type, ended.start, ended.end, ended.duration_s, ended.cost_usd, ended.open), ("reviewer", None, dt("10:05:00"), None, 0.2, False))
        self.assertEqual((running.type, running.start, running.end, running.duration_s, running.open), ("prover", dt("10:10:00"), None, None, True))
        self.assertTrue(tl.live)

    def test_a_subagent_of_the_dag_is_read_as_it_is(self):
        sub = Subagent(agent_id="a1", agent_type="card-reviewer", description="revue", started_at=at("10:05:00"), ended_at=at("10:07:00"),
                       duration_s=120, usage={"costUsd": 0.25})
        tl = T.timeline([armed(), jl("10:01:00", "phase", label="revue")], [], [land("10:30:00", "land.ok")], [sub], NOW)
        (a,) = by_label(tl, "revue").agents
        self.assertEqual((a.type, a.duration_s, a.cost_usd, a.start, a.end), ("reviewer", 120, 0.25, dt("10:05:00"), dt("10:07:00")))

    def test_a_check_line_is_labelled_by_its_text_and_has_no_duration(self):
        entries = [armed(), jl("10:01:00", "phase", label="revue"),
                   jl("10:20:00", "check", what="tests", ok=True, text="197 tests verts"), jl("10:25:00", "check", what="review", ok=False, text="deux points à reprendre")]
        tl = T.timeline(entries, [], [land("10:30:00", "land.ok")], [], NOW)
        self.assertEqual([(c.label, c.ok, c.duration_s) for c in by_label(tl, "revue").checks],
                         [("197 tests verts", True, None), ("deux points à reprendre", False, None)])
        self.assertEqual(tl.work_s, 0)

    def test_an_old_journal_gets_no_invented_end(self):
        entries = [armed(), jl("10:30:00", "phase", label="relecture"), jl("10:45:00", "say", type="update", text="Je relis")]
        tl = T.timeline(entries, [], [], [], NOW)
        self.assertEqual(tl.end, dt("10:45:00"))
        self.assertFalse(tl.live)
        self.assertEqual([(p.label, p.end, p.open) for p in tl.phases], [("cadrage", dt("10:30:00"), False), ("autre", dt("10:45:00"), True)])
        self.assertEqual(tl.total_s, 2700)

    def test_a_running_run_or_an_open_question_runs_to_now(self):
        now = datetime.fromisoformat(at("12:00:00"))
        tl = T.timeline([armed()], [rec(1, "10:00:00", None, 1.0, status="running")], [], [], now)
        self.assertTrue(tl.live)
        self.assertEqual((tl.end, tl.total_s, tl.work_s), (now, 7200, 7200))
        entries = [armed(), jl("10:10:00", "frame", file="f.json", title="T", questions=[])]
        tl = T.timeline(entries, [rec(1, "10:00:00", "10:11:00", 1.0)], [], [], now)
        self.assertTrue(tl.live)
        self.assertEqual(tl.wait_s, 6600)                # the open frame waits since 10:10
        self.assertEqual([s.kind for s in tl.signals], ["long_wait"])

    def test_a_crashed_run_closes_at_the_next_run(self):
        runs = [rec(1, "10:00:00", None, 1.0), rec(2, "10:10:00", "10:20:00", 1.5)]
        tl = T.timeline([armed()], runs, [land("10:30:00", "land.ok")], [], NOW)
        self.assertEqual(tl.work_s, 1200)
        self.assertEqual([(r.end, r.duration_s) for r in tl.runs], [(None, None), (dt("10:20:00"), 600)])

    def test_unknown_lines_and_other_cards_modes_are_ignored(self):
        entries = [armed(), {"at": at("10:05:00"), "from": "orchestrator", "kind": "mystery"}, {"at": "nope", "kind": "say"}, "junk",
                   jl("10:10:00", "phase", label="revue")]
        tl = T.timeline(entries, [], [land("10:20:00", "land.ok")], [], NOW)
        self.assertEqual([p.label for p in tl.phases], ["cadrage", "revue"])
        classic = [jl("10:00:00", "armed", "engine", mode="classic", idea="x", context="")]
        for nothing in (T.timeline([], [], [], [], NOW), T.timeline(classic, [], [], [], NOW)):
            self.assertEqual((nothing.phases, nothing.signals, nothing.total_s), ((), (), 0))

    def test_land_events_before_the_card_was_armed_are_ignored(self):
        old = {"ts": "2026-11-04T10:00:00+01:00", "kind": "land.ok", "slug": "x", "landed": True}
        tl = T.timeline([armed()], [], [old], [], NOW)
        self.assertEqual(tl.end, dt("10:00:00"))


if __name__ == "__main__":
    unittest.main()

"""guildery.domain.card_dag: an orchestrated card's session as nodes and edges, from hand-made runs, steps, subagents, journal."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import card_dag as D  # noqa: E402
from guildery.domain.run_reading import Step, Subagent  # noqa: E402

CARD = "2026-11-05-d3"
S = "11111111-aaaa"


def z(hm: str, day: str = "2026-11-05") -> str:
    return f"{day}T{hm}:00Z"


def jl(hm: str, kind: str, sender: str = "orchestrator", **f) -> dict:
    """A journal line, Paris time: z(hm) + 1 h in winter."""
    h, m = int(hm[:2]), int(hm[3:])
    return {"at": f"2026-11-05T{h + 1:02d}:{m:02d}:00+01:00", "from": sender, "kind": kind, **f}


def ask(qid="q1", validate=False) -> dict:
    return {"id": qid, "text": "Valider l'avant/après ?", "options": [{"id": "a", "label": "Valider"}, {"id": "b", "label": "Refuser"}],
            "recommendation": {"option": "a", "why": "ok"}, "validate": validate}


def run(n, start, end=None, status="done", cost=1.0, resumed=None) -> dict:
    return {"id": f"r{n}", "role": f"card-{CARD}", "status": status, "started_at": z(start), "ended_at": z(end) if end else None,
            "cost_usd": cost, "resumed_from": resumed, "model": "sonnet", "session": S}


def sub(aid, typ, start, end, tool_use, say="rendu", tools=(("Read", 3), ("Grep", 1)), prompt="brief", finished=True, brief="", reply="", files=()) -> Subagent:
    from datetime import datetime
    dur = (datetime.fromisoformat(z(end).replace("Z", "+00:00")) - datetime.fromisoformat(z(start).replace("Z", "+00:00"))).total_seconds()
    return Subagent(agent_id=aid, tool_use_id=tool_use, agent_type=typ, description=f"{typ} desc", model="sonnet", prompt=prompt, tools=tools,
                    started_at=z(start), ended_at=z(end), duration_s=dur, finished=finished, steps=(Step(z(end), "say", say),),
                    brief=brief, reply=reply, files=files)


def call(hm, ref) -> Step:
    return Step(z(hm), "tool", "Agent: x", ref)


FRAME = dict(file=f"memory/log/proposals/{CARD}.json", title="Cadrage", questions=["f1", "f2"])


def scenario():
    """Three runs: PO and architect, then the framing and its answers, then the build."""
    entries = [
        jl("10:00", "armed", "engine", mode="orchestrated", idea="Voir le coût", context=""),
        jl("10:19", "frame", **FRAME),
        jl("10:44", "answer", "director", question="f1", option="a"),
        jl("10:45", "answer", "director", question="f2", option="b"),
        jl("10:50", "frame", file=FRAME["file"], title="Cadrage v2", questions=[]),
        jl("11:37", "answer", "director", verdict="go"),
        jl("11:50", "phase", label="relecture"),
        jl("12:10", "proof", file="bridge/review/improve-x.png", note=False, caption="avant"),
        jl("12:12", "ask", **ask(validate=True)),
        jl("14:00", "answer", "director", verdict="validate"),
        jl("14:01", "ready"),
    ]
    runs = [run(1, "10:00", "10:20", cost=0.5), run(2, "10:44", "10:55", cost=0.25, resumed="r1"),
            run(3, "11:37", "12:13", cost=2.0, resumed="r2"), run(4, "14:01", None, status="running", cost=0.1, resumed="r3")]
    steps = [Step(z("10:00"), "prompt", "Réveil : une idée"), call("10:02", "tu1"), call("10:10", "tu2"),
             Step(z("10:19"), "say", "Garde le besoin"), Step(z("10:44"), "prompt", "Les réponses"),
             Step(z("11:37"), "prompt", "Go"), call("11:38", "tu3"), Step(z("11:45"), "say", "Garde le plan"),
             call("11:46", "tu4"), Step(z("12:00"), "say", "Garde le commit")]
    subs = [sub("a1", "card-po", "10:02", "10:09", "tu1"), sub("a2", "card-architect", "10:10", "10:18", "tu2", say="Taille S"),
            sub("a3", "card-planner", "11:38", "11:44", "tu3"), sub("a4", "card-implementer", "11:46", "11:59", "tu4", tools=(("Edit", 14), ("Read", 22)))]
    lands = [{"ts": "2026-11-05T14:02:00+01:00", "kind": "land.refused", "slug": f"improve-{CARD}", "reason": "test", "detail": "test_stream"},
             {"ts": "2026-11-05T14:10:00+01:00", "kind": "land.ok", "slug": f"improve-{CARD}"}]
    return D.build(CARD, runs, steps, subs, entries, lands)


def by_label(dag, label):
    return [n for n in dag.nodes if n.label == label]


class Scenario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dag = scenario()
        cls.byid = {n.id: n for n in cls.dag.nodes}

    def test_lanes_and_chronological_order(self):
        lanes = [n.lane for n in self.dag.nodes]
        self.assertEqual(lanes[0], "director")
        for lane in ("po", "architect", "planner", "implementer", "land"):
            self.assertIn(lane, lanes)
        self.assertNotIn("reviewer", lanes)
        ats = [n.at for n in self.dag.nodes]
        self.assertEqual(ats, sorted(ats))

    def test_runs_are_numbered_and_their_costs_summed(self):
        self.assertEqual([(r.n, r.id) for r in self.dag.runs], [(1, "r1"), (2, "r2"), (3, "r3"), (4, "r4")])
        self.assertAlmostEqual(self.dag.stats.cost_usd, 2.85)
        self.assertEqual(self.dag.stats.runs, 4)
        self.assertEqual(self.dag.runs[0].started_at, "2026-11-05T10:00:00Z")

    def test_a_run_starts_with_an_orchestrator_node(self):
        starts = [n for n in self.dag.nodes if n.lane == "orchestrator" and n.caption.startswith("run ")]
        self.assertEqual([(n.label, n.caption, n.run) for n in starts],
                         [("Lit idée", "run 1", 1), ("↺ Reprise", "run 2", 2), ("↺ Reprise", "run 3", 3), ("↺ Reprise", "run 4", 4)])
        self.assertEqual(starts[0].note, "Réveil : une idée")
        self.assertEqual(starts[1].note, "Les réponses")

    def test_each_agent_has_a_digest_keeping_the_first_say_after_it_ended(self):
        agents = [n for n in self.dag.nodes if n.kind == "agent"]
        self.assertEqual([n.lane for n in agents], ["po", "architect", "planner", "implementer"])
        po = agents[0]
        self.assertEqual((po.brief, po.returned, po.calls, po.caption), ("brief", "rendu", 4, "4 appels"))
        self.assertEqual(po.transcript, "subagents/agent-a1.jsonl")
        self.assertEqual(po.tools, (("Read", 3), ("Grep", 1)))
        digests = [n for n in self.dag.nodes if n.digest]
        self.assertEqual(len(digests), 4)
        self.assertEqual([n.kept for n in digests], ["Garde le besoin", "Garde le besoin", "Garde le plan", "Garde le commit"])
        self.assertTrue(all(n.lane == "orchestrator" for n in digests))
        # the box names the card's step where the orchestrator read the return: the framing before any phase, the last phase after
        self.assertEqual([n.label for n in digests], ["Cadrage", "Cadrage", "Retenu", "Revue"])
        self.assertEqual(digests[2].caption, "Garde le plan")
        self.assertEqual(digests[0].at, "2026-11-05T10:09:00Z")

    def test_a_long_agent_says_its_duration(self):
        d = D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [sub("a", "card-implementer", "10:01", "10:42", "t")], [], [])
        self.assertEqual([n.caption for n in d.nodes if n.kind == "agent"], ["4 appels · 41 min"])

    def test_an_agent_node_carries_its_id_and_budget_and_the_cost_in_its_caption(self):
        from dataclasses import replace
        usage = {"in": 1200, "out": 400, "cacheRead": 10700, "cacheWrite": 0, "costUsd": 0.42}
        s = replace(sub("a1", "card-po", "10:01", "10:03", "t", tools=(("Read", 3),)), usage=usage)
        d = D.build(CARD, [run(1, "10:00", cost=1.0)], [call("10:01", "t")], [s], [], [])
        n = [n for n in d.nodes if n.kind == "agent"][0]
        self.assertEqual((n.agent_id, n.cost_usd, n.cost_partial, n.caption), ("a1", 0.42, False, "3 appels · 0,42 $"))
        self.assertEqual(dict(n.tokens), {"in": 1200, "out": 400, "cacheRead": 10700, "cacheWrite": 0})
        self.assertEqual(d.stats.cost_usd, 1.0)

    def test_an_agent_node_carries_its_whole_brief_its_reply_and_its_files(self):
        brief = "Lis\nl’idée" + "x" * 1500
        reply = '```json\n{"verdict": "ok",\n "taille": "S"}\n```'
        s = sub("a1", "card-po", "10:01", "10:03", "t", brief=brief, reply=reply, files=("a.py", "b.py"))
        n = [n for n in D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [s], [], []).nodes if n.kind == "agent"][0]
        self.assertEqual((n.brief, n.returned, n.artifacts), (brief, reply, ("a.py", "b.py")))

    def test_without_a_reply_the_return_is_still_the_last_say(self):
        s = sub("a1", "card-po", "10:01", "10:03", "t", say="Taille S", prompt="la consigne")
        n = [n for n in D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [s], [], []).nodes if n.kind == "agent"][0]
        self.assertEqual((n.returned, n.brief, n.artifacts), ("Taille S", "la consigne", ()))

    def test_a_partial_agent_says_its_artifacts_may_be_incomplete(self):
        from dataclasses import replace
        s = replace(sub("a1", "card-po", "10:01", "10:03", "t", files=("a.py",)), partial=True)
        build = lambda x: [n for n in D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [x], [], []).nodes if n.kind == "agent"][0]
        self.assertTrue(build(s).artifacts_partial)
        self.assertFalse(build(replace(s, files=())).artifacts_partial)
        self.assertFalse(build(replace(s, partial=False)).artifacts_partial)

    def test_only_agent_nodes_carry_artifacts(self):
        others = [n for n in self.dag.nodes if n.kind != "agent"]
        self.assertTrue(others)
        self.assertTrue(all(n.artifacts == () and not n.artifacts_partial for n in others))

    def test_an_agent_without_usage_has_no_cost(self):
        s = sub("a1", "card-po", "10:01", "10:03", "t", tools=(("Read", 3),))
        d = D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [s], [], [])
        n = [n for n in d.nodes if n.kind == "agent"][0]
        self.assertEqual((n.agent_id, n.cost_usd, n.tokens, n.cost_partial, n.caption), ("a1", None, (), False, "3 appels"))

    def test_a_partial_agent_says_its_cost_is_approximate(self):
        from dataclasses import replace
        s = replace(sub("a1", "card-po", "10:01", "10:03", "t", tools=(("Read", 3),)), partial=True, usage={"in": 1, "out": 1, "cacheRead": 0, "cacheWrite": 0, "costUsd": 0.42})
        n = [n for n in D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [s], [], []).nodes if n.kind == "agent"][0]
        self.assertEqual((n.caption, n.cost_partial), ("3 appels · ≈0,42 $", True))

    def test_a_long_costly_agent_drops_its_duration_before_its_cost_when_the_caption_overflows(self):
        from dataclasses import replace
        usage = {"in": 1, "out": 1, "cacheRead": 0, "cacheWrite": 0, "costUsd": 123.456}
        s = replace(sub("a", "card-implementer", "10:01", "10:42", "t", tools=(("Read", 140),)), usage=usage, partial=True)
        n = [n for n in D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [s], [], []).nodes if n.kind == "agent"][0]
        self.assertEqual(n.caption, "140 appels · ≈123,46 $")
        self.assertLessEqual(len(n.caption), D.CAPTION_MAX)
        short = replace(s, partial=False, tools=(("Read", 4),))
        n = [n for n in D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [short], [], []).nodes if n.kind == "agent"][0]
        self.assertEqual(n.caption, "4 appels · 41 min · 123,46 $")

    def test_edges_follow_the_spine_dispatch_and_return(self):
        by = {(self.byid[e.source].label, self.byid[e.target].label, e.kind) for e in self.dag.edges}
        self.assertIn(("Lit idée", "po", "dispatch"), by)
        self.assertIn(("po", "Cadrage", "return"), by)
        self.assertIn(("Armée", "Lit idée", "human"), by)
        self.assertIn(("Lit idée", "Cadrage", "flow"), by)
        self.assertIn(("Frame", "Réponse", "human"), by)
        self.assertIn(("Réponse", "↺ Reprise", "human"), by)
        self.assertIn(("↺ Reprise", "planner", "dispatch"), by)
        self.assertTrue(all(self.byid[e.source].kind != "agent" or e.kind == "return" for e in self.dag.edges))

    def test_parallel_calls_dispatch_from_the_same_node(self):
        d = D.build(CARD, [run(1, "10:00")], [call("10:01", "t1"), call("10:01", "t2")],
                    [sub("a", "card-po", "10:01", "10:05", "t1"), sub("b", "card-planner", "10:01", "10:06", "t2")], [], [])
        by = {n.id: n for n in d.nodes}
        src = {e.source for e in d.edges if e.kind == "dispatch"}
        self.assertEqual(len(src), 1)
        self.assertEqual(by[next(iter(src))].label, "Lit idée")

    def test_the_go_waited_since_the_last_frame_and_the_waits_are_summed(self):
        go = by_label(self.dag, "Go")[0]
        frame2 = by_label(self.dag, "Frame")[1]
        self.assertEqual(go.wait_from, frame2.id)
        self.assertEqual(go.step, "go-sent")
        reps = by_label(self.dag, "Réponse")
        self.assertEqual([r.wait_from for r in reps], [by_label(self.dag, "Frame")[0].id] * 2)
        # frame 1 (10:19) to 10:45, frame 2 (10:50) to 11:37, validation ask (12:12) to 14:00
        self.assertEqual(self.dag.stats.wait_s, (26 + 47 + 108) * 60)

    def test_stage_of_each_node(self):
        self.assertEqual(by_label(self.dag, "Armée")[0].step, "framing")
        self.assertEqual([n.step for n in by_label(self.dag, "Frame")], ["awaiting-verdict"] * 2)
        self.assertEqual(by_label(self.dag, "? Valider")[0].step, "validation")
        self.assertEqual(by_label(self.dag, "Valide")[0].step, "go-sent")
        self.assertEqual(by_label(self.dag, "Ready")[0].step, "landing")
        self.assertEqual(by_label(self.dag, "land ✓")[0].step, "delivered")

    def test_the_run_after_the_go_is_building(self):
        reprise3 = [n for n in self.dag.nodes if n.caption == "run 3"][0]
        self.assertEqual(reprise3.step, "building")
        self.assertIsNone([n for n in self.dag.nodes if n.caption == "run 2"][0].step)

    def test_a_phase_entry_sets_the_phase_of_the_next_node(self):
        self.assertEqual([n.phase for n in self.dag.nodes if n.phase], ["relecture"])
        self.assertEqual([n.label for n in self.dag.nodes if n.phase], ["Revue"])   # the implementer's digest, 11:59
        self.assertEqual(by_label(self.dag, "Preuve")[0].command, f"bin/guildery card {CARD} proof bridge/review/improve-x.png")

    def test_land_refused_then_ok(self):
        refused, ok = by_label(self.dag, "land ✗ 3")[0], by_label(self.dag, "land ✓")[0]
        self.assertEqual((refused.kind, refused.caption, refused.lane), ("land-refused", "code 3", "land"))
        self.assertEqual((ok.kind, ok.step), ("land", "delivered"))
        self.assertLess(refused.at, ok.at)

    def test_a_running_run_is_live_and_has_a_running_node(self):
        self.assertTrue(self.dag.live)
        self.assertEqual([n.run for n in self.dag.nodes if n.running], [4])

    def test_stats_of_the_agents(self):
        st = self.dag.stats
        self.assertEqual((st.agents, st.tools), (4, 48))
        self.assertEqual(st.agent_s, (7 + 8 + 6 + 13) * 60)
        self.assertGreater(st.duration_s, 4 * 3600)

    def test_the_command_of_an_entry_is_rebuilt(self):
        self.assertEqual(by_label(self.dag, "Frame")[0].command, f"bin/guildery card {CARD} frame --file memory/log/proposals/{CARD}.json")
        self.assertEqual(by_label(self.dag, "Ready")[0].command, f"bin/guildery card {CARD} ready")
        self.assertEqual(self.dag.nodes[1].command, f"claude -p --session-id {S}")

    def test_a_digest_box_names_the_last_phase_of_the_journal_in_9_characters_at_most(self):
        phases = [("plan", "Plan"), ("planification", "Plan"), ("implémentation", "Dév."), ("revue", "Revue"), ("preuves", "Preuves"),
                  ("Conception", "Concept."), ("Relecture", "Revue"), ("atterrissage", "Retenu")]
        entries, subs, steps = [jl("10:00", "armed", "engine", mode="orchestrated", idea="i", context="")], [], []
        for i, (phase, _) in enumerate(phases):
            m = 10 + 2 * i
            entries.append(jl(f"10:{m:02d}", "phase", label=phase))
            subs.append(sub(f"a{i}", "card-implementer", f"10:{m:02d}", f"10:{m + 1:02d}", f"t{i}"))
            steps += [call(f"10:{m:02d}", f"t{i}"), Step(z(f"10:{m + 1:02d}"), "say", f"Garde {i}")]
        d = D.build(CARD, [run(1, "10:00")], steps, subs, entries, [])
        digests = [n for n in d.nodes if n.digest]
        self.assertEqual([n.label for n in digests], [want for _, want in phases])
        self.assertTrue(all(len(n.label) <= 9 for n in digests))
        self.assertEqual([n.caption for n in digests], [f"Garde {i}" for i in range(len(phases))])   # the caption still keeps the say

    def test_a_digest_title_says_what_the_orchestrator_kept_of_whom(self):
        self.assertEqual([n.title for n in self.dag.nodes if n.digest],
                         ["Retenu du retour du product owner", "Retenu du retour de l'architecte", "Retenu du retour du planificateur",
                          "Retenu du retour de l'implémenteur"])
        titles = {typ: [n.title for n in D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [sub("a", typ, "10:01", "10:02", "t")], [], []).nodes if n.digest][0]
                  for typ in ("card-reviewer", "card-prover", "card-designer", "general-purpose")}
        self.assertEqual(titles, {"card-reviewer": "Retenu du retour du relecteur", "card-prover": "Retenu du retour du prouveur",
                                  "card-designer": "Retenu du retour du designer", "general-purpose": "Retenu du retour de general-purpose"})

    def test_say_entries_are_no_nodes(self):
        d = D.build(CARD, [], [], [], [jl("10:00", "armed", "engine", mode="orchestrated", idea="i", context=""),
                                       jl("10:01", "say", type="update", text="je lis")], [])
        self.assertEqual([n.label for n in d.nodes], ["Armée"])


class Edges(unittest.TestCase):
    def test_edge_kind(self):
        self.assertEqual(D.edge_kind("orchestrator", "orchestrator"), "flow")
        self.assertEqual(D.edge_kind("orchestrator", "po"), "dispatch")
        self.assertEqual(D.edge_kind("implementer", "orchestrator"), "return")
        self.assertEqual(D.edge_kind("director", "orchestrator"), "human")
        self.assertEqual(D.edge_kind("orchestrator", "director"), "human")
        self.assertEqual(D.edge_kind("orchestrator", "land"), "flow")
        self.assertEqual(D.edge_kind("land", "orchestrator"), "flow")


class Edge(unittest.TestCase):
    def test_an_agent_without_its_subagent_is_a_bare_node_on_the_other_lane(self):
        d = D.build(CARD, [run(1, "10:00")], [call("10:01", "lost")], [], [], [])
        agent = [n for n in d.nodes if n.kind == "agent"][0]
        self.assertEqual((agent.lane, agent.tools, agent.calls, agent.transcript), ("other", (), None, None))
        self.assertFalse([n for n in d.nodes if n.digest])

    def test_an_unknown_agent_type_goes_to_other(self):
        d = D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [sub("a", "Explore", "10:01", "10:02", "t")], [], [])
        self.assertEqual([n.lane for n in d.nodes if n.kind == "agent"], ["other"])

    def test_no_run_yet_only_the_journal(self):
        d = D.build(CARD, [], [], [], [jl("10:00", "armed", "engine", mode="orchestrated", idea="i", context="")], [])
        self.assertEqual([(n.lane, n.step) for n in d.nodes], [("director", "framing")])
        self.assertEqual((d.edges, d.runs, d.live, d.partial, d.stats.runs, d.stats.cost_usd), ((), (), False, False, 0, None))

    def test_nothing_at_all(self):
        d = D.build(CARD, [], [], [], [], [])
        self.assertEqual((d.nodes, d.edges, d.stats.duration_s), ((), (), 0))

    def test_a_classic_card_or_an_invalid_line_makes_no_node(self):
        d = D.build(CARD, [], [], [], [jl("10:00", "armed", "engine", mode="classic", idea="i", context=""), {"kind": "frame"}], [])
        self.assertEqual(d.nodes, ())

    def test_lands_before_the_arming_are_ignored(self):
        old = {"ts": "2026-11-01T10:00:00+01:00", "kind": "land.ok", "slug": f"improve-{CARD}"}
        d = D.build(CARD, [], [], [], [jl("10:00", "armed", "engine", mode="orchestrated", idea="i", context="")], [old])
        self.assertEqual([n.lane for n in d.nodes], ["director"])

    def test_over_400_nodes_keeps_the_most_recent_and_says_partial(self):
        entries = [jl("10:00", "armed", "engine", mode="orchestrated", idea="i", context="")]
        entries += [{"at": f"2026-11-05T{11 + n // 3600:02d}:{n % 3600 // 60:02d}:{n % 60:02d}+01:00", "from": "orchestrator", "kind": "ready"}
                    for n in range(450)]
        d = D.build(CARD, [], [], [], entries, [])
        self.assertEqual(len(d.nodes), 400)
        self.assertTrue(d.partial)
        self.assertEqual(d.nodes[0].at, "2026-11-05T10:00:50Z")
        ids = {n.id for n in d.nodes}
        self.assertTrue(all(e.source in ids and e.target in ids for e in d.edges))

    def test_a_partial_subagent_makes_the_dag_partial(self):
        s = sub("a", "card-po", "10:01", "10:02", "t")
        from dataclasses import replace
        d = D.build(CARD, [run(1, "10:00")], [call("10:01", "t")], [replace(s, partial=True)], [], [])
        self.assertTrue(d.partial)

    def test_a_subagent_no_step_calls_still_shows(self):
        d = D.build(CARD, [run(1, "10:00")], [], [sub("a", "card-po", "10:01", "10:02", "t")], [], [])
        self.assertEqual([n.lane for n in d.nodes if n.kind == "agent"], ["po"])

    def test_a_running_agent_is_the_running_node(self):
        s = sub("a", "card-po", "10:01", "10:02", "t", finished=False)
        d = D.build(CARD, [run(1, "10:00", status="running")], [call("10:01", "t")], [s], [], [])
        self.assertEqual([n.kind for n in d.nodes if n.running], ["agent"])


if __name__ == "__main__":
    unittest.main()

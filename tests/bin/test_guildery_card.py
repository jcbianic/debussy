"""bin/guildery card <id> <verb>: the orchestrated card's journal, from the orchestrator's side (exit codes 0 to 4)."""
import io
import json
import os
import subprocess
import sys
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from tests.support import ROOT, tmp_home

sys.path.insert(0, str(ROOT / "src"))
from guildery.api.cli import guildery as cli  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.proposal_flow import FlowRefused, ProposalFlow  # noqa: E402
from tests.guildery.test_card_journal import FakeGit  # noqa: E402
from tests.guildery.test_framing import doc, proposal  # noqa: E402

NOW = datetime(2026, 11, 4, 12, 0, tzinfo=ZoneInfo("Europe/Paris"))
ID = "d1"


class Card(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "operating").mkdir(exist_ok=True)
        (self.home / "operating/improvement-themes.json").write_text(json.dumps({"themes": [{"id": "console", "label": "C"}]}))
        self.git = FakeGit()
        self.journal = CardJournal(self.home, StateStore(self.home, clock=lambda: NOW), Settings.load(self.home, environ={}), self.git, clock=lambda: NOW)
        self.flow = ProposalFlow.for_tree(self.home, StateStore(self.home), Settings.load(self.home, environ={}))

    def run_card(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["card", *args], home=self.home, environ={}, out=out, err=err, journal=self.journal, flow=self.flow)
        return code, out.getvalue(), err.getvalue()

    def arm(self, mode="orchestrated"):
        self.journal.record(ID, "armed", sender="engine", mode=mode, idea="une idée", context="")

    def go(self):
        self.journal.record(ID, "answer", sender="director", verdict="go")

    def file(self, name, text):
        p = self.home / name
        p.write_text(text)
        return str(p)


class Verbs(Card):
    def test_say_phase_blocked_and_thread_in_order(self):
        self.arm()
        self.assertEqual(self.run_card(ID, "say", "update", "x", "y")[0], 0)
        self.assertEqual(self.run_card(ID, "say", "plan", "--file", self.file("t.txt", "le plan\n"))[0], 0)
        self.assertEqual(self.run_card(ID, "phase", "revue")[0], 0)
        self.assertEqual(self.run_card(ID, "blocked", "pas de réseau")[0], 0)
        code, out, _ = self.run_card(ID, "thread")
        self.assertEqual(code, 0)
        rows = out.splitlines()
        self.assertEqual([r.split(" ", 3)[1:] for r in rows], [["engine", "armed", "orchestrated une idée"], ["orchestrator", "say", "[update] x y"],
                                                              ["orchestrator", "say", "[plan] le plan"], ["orchestrator", "phase", "revue"],
                                                              ["orchestrator", "blocked", "pas de réseau"]])
        self.assertTrue(rows[0].startswith("2026-11-04T12:00:00+01:00 "))

    def test_thread_shows_the_screen_of_the_armed_line(self):
        self.journal.record(ID, "armed", sender="engine", mode="orchestrated", idea="une idée", context="", screen="/board/tasks/x?vue=tests")
        code, out, _ = self.run_card(ID, "thread")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0].split(" ", 3)[1:], ["engine", "armed", "orchestrated (depuis /board/tasks/x?vue=tests) une idée"])

    def test_thread_shows_a_supervisor_note_with_its_topic_and_has_no_note_verb(self):
        self.arm()
        self.journal = CardJournal(self.home, StateStore(self.home, clock=lambda: NOW), Settings.load(self.home, environ={}), self.git,
                                   clock=lambda: NOW, signer=lambda cid: "boardmaster")
        self.journal.record(ID, "note", sender="taskmaster", text="le run   tourne en rond", topic="flag")
        code, out, _ = self.run_card(ID, "thread")
        self.assertEqual((code, out.splitlines()[-1].split(" ", 1)[1]), (0, "taskmaster note [flag] le run tourne en rond"))
        self.assertEqual(self.run_card(ID, "note", "flag", "x")[0], 2)   # the supervisor's verb is SUP-9's, not the orchestrator's

    def test_invalid_arguments_are_2_with_the_help(self):
        self.arm()
        for args in ((ID, "nope"), (ID,), ("bad id", "say", "update", "x"), (ID, "say", "chat", "x"), (ID, "say", "update", " "), (ID, "phase"), (ID, "blocked"),
                     (ID, "phase", "x" * 81), (ID, "phase", "les tests"), (ID, "ready", "now"), (ID, "proof"), (ID, "frame"), (ID, "say", "update", "--file", "/absent/f")):
            code, out, err = self.run_card(*args)
            self.assertEqual(code, 2, args)
            self.assertTrue(err.strip(), args)
        self.assertIn("guildery card <id> <verb>", self.run_card(ID, "nope")[1])

    def test_unknown_card_is_1_and_classic_or_no_improve_are_3(self):
        self.assertEqual(self.run_card(ID, "say", "update", "x")[0], 1)
        self.assertEqual(self.run_card(ID, "thread")[0], 1)
        self.arm("classic")
        self.assertEqual(self.run_card(ID, "say", "update", "x")[0], 3)
        self.assertEqual(self.run_card(ID, "thread")[0], 3)

    def test_no_improve_refuses_every_verb_but_thread(self):
        self.arm()
        (self.home / "operating/NO_IMPROVE").write_text("pause\n")
        code, _, err = self.run_card(ID, "say", "update", "x")
        self.assertEqual(code, 3)
        self.assertIn("NO_IMPROVE", err)
        for args in ((ID, "phase", "x"), (ID, "ready"), (ID, "build"), (ID, "blocked", "w")):
            self.assertEqual(self.run_card(*args)[0], 3, args)
        self.assertEqual(self.run_card(ID, "thread")[0], 0)
        self.assertEqual(len(self.run_card(ID, "thread")[1].splitlines()), 1)

    def test_a_faulty_frame_is_2_one_fault_per_line_and_a_good_one_prints_the_path(self):
        self.arm()
        bad = self.file("bad.json", json.dumps(doc(proposal(id=ID, theme="nope", size="XL"))))
        code, out, err = self.run_card(ID, "frame", "--file", bad)
        self.assertEqual((code, out, sorted(err.splitlines())), (2, "", ["size: one of S|M|L", "theme: not a known theme"]))
        self.assertEqual(self.run_card(ID, "frame", "--file", self.file("junk.json", "{"))[0], 2)
        code, out, _ = self.run_card(ID, "frame", "--file", self.file("ok.json", json.dumps(doc(proposal(id=ID)))))
        self.assertEqual((code, out), (0, f"{self.home}/memory/log/proposals/{ID}.json\n"))
        self.go()
        self.assertEqual(self.run_card(ID, "frame", "--file", self.file("ok.json", json.dumps(doc(proposal(id=ID)))))[0], 3)

    def test_ask_prints_the_question_id_and_a_validation_needs_a_proof(self):
        self.arm()
        code, out, _ = self.run_card(ID, "ask", "Quelle portée ?", "--options", "Étroite,Large", "--recommend", "Large", "--why", "plus utile")
        self.assertEqual((code, out), (0, "q1\n"))
        entry = self.journal.thread(ID)[-1]
        self.assertEqual((entry["options"], entry["recommendation"], entry["validate"]), ([{"id": "a", "label": "Étroite"}, {"id": "b", "label": "Large"}],
                                                                                           {"option": "b", "why": "plus utile"}, False))
        self.assertEqual(self.run_card(ID, "ask", "?", "--options", "seule", "--why", "w")[0], 2)
        self.assertEqual(self.run_card(ID, "ask", "?", "--options", "a,b", "--recommend", "z", "--why", "w")[0], 2)
        self.assertEqual(self.run_card(ID, "ask", "?", "--options", "a,b")[0], 2)   # --why is required
        self.assertEqual(self.run_card(ID, "ask", "?", "--validate")[0], 3)   # no Go
        self.go()
        self.assertEqual(self.run_card(ID, "ask", "?", "--validate")[0], 3)   # no proof yet
        self.assertEqual(self.run_card(ID, "proof", self.file("n.md", "n"), "--note")[0], 0)
        code, out, _ = self.run_card(ID, "ask", "Valides-tu ?", "--validate")
        self.assertEqual((code, out), (0, "q2\n"))
        self.assertTrue(self.journal.journals()[ID].validating)

    def test_a_design_question_carries_the_topic_conception(self):
        self.arm()
        code, out, _ = self.run_card(ID, "ask", "Quel rail ?", "--options", "A,B,C,Aucune", "--topic", "conception", "--why", "le plus simple")
        self.assertEqual((code, out), (0, "q1\n"))
        self.assertEqual(self.journal.thread(ID)[-1]["topic"], "conception")
        self.assertEqual(self.run_card(ID, "ask", "Quel rail ?", "--options", "A,B", "--topic", "autre", "--why", "w")[0], 2)
        self.assertEqual(self.run_card(ID, "ask", "?", "--topic", "conception", "--validate")[0], 2)
        self.assertIn("q1 (conception) Quel rail ?", self.run_card(ID, "thread")[1])

    def test_agent_and_check_lines_are_written_and_shown_by_thread(self):
        self.arm()
        self.assertEqual(self.run_card(ID, "agent", "planner", "start")[0], 0)
        self.assertEqual(self.run_card(ID, "agent", "planner", "end", "--cost", "0.4", "--note", "plan")[0], 0)
        self.assertEqual(self.run_card(ID, "check", "tests", "ok", "88 tests")[0], 0)
        self.assertEqual(self.run_card(ID, "check", "review", "ko", "2", "bloquants")[0], 0)
        self.assertEqual(self.run_card(ID, "phase", "revue")[0], 0)
        thread = self.journal.thread(ID)
        self.assertEqual({k: v for k, v in thread[2].items() if k in ("role", "state", "cost_usd", "note")},
                         {"role": "planner", "state": "end", "cost_usd": 0.4, "note": "plan"})
        self.assertEqual({k: v for k, v in thread[3].items() if k in ("what", "ok", "text")}, {"what": "tests", "ok": True, "text": "88 tests"})
        self.assertIs(thread[4]["ok"], False)
        rows = self.run_card(ID, "thread")[1].splitlines()
        self.assertEqual([r.split(" ", 2)[1:] for r in rows[1:]], [
            ["orchestrator", "agent planner start"], ["orchestrator", "agent planner end 0.4 plan"],
            ["orchestrator", "check tests ok 88 tests"], ["orchestrator", "check review ko 2 bloquants"], ["orchestrator", "phase revue"]])

    def test_invalid_agent_check_and_phase_are_2(self):
        self.arm()
        for args in ((ID, "agent", "x", "start"), (ID, "agent", "planner", "pause"), (ID, "agent", "planner"), (ID, "agent", "planner", "start", "--cost", "-1"),
                     (ID, "agent", "planner", "start", "--cost", "cher"), (ID, "agent", "planner", "end", "--note"), (ID, "agent", "planner", "start", "--bogus", "1"),
                     (ID, "check", "tests", "maybe", "x"), (ID, "check", "lint", "ok", "x"), (ID, "check", "tests", "ok"), (ID, "check", "tests", "ok", "x" * 301),
                     (ID, "phase", "bidule")):
            code, _, err = self.run_card(*args)
            self.assertEqual(code, 2, args)
            self.assertTrue(err.strip(), args)
        self.assertEqual(self.journal.thread(ID)[1:], [])

    def test_no_improve_refuses_agent_and_check(self):
        self.arm()
        (self.home / "operating/NO_IMPROVE").write_text("pause\n")
        self.assertEqual(self.run_card(ID, "agent", "planner", "start")[0], 3)
        self.assertEqual(self.run_card(ID, "check", "tests", "ok", "1")[0], 3)

    def test_usage_documents_agent_and_check(self):
        self.assertIn("agent <role> start|end", cli.CARD_USAGE)
        self.assertIn("check tests|review ok|ko", cli.CARD_USAGE)

    def test_usage_documents_the_topic_option(self):
        self.assertIn("--topic conception", cli.CARD_USAGE)

    def test_build_proof_and_ready(self):
        self.arm()
        self.assertEqual(self.run_card(ID, "build")[0], 3)
        self.run_card(ID, "frame", "--file", self.file("ok.json", json.dumps(doc(proposal(id=ID)))))
        self.go()
        code, out, _ = self.run_card(ID, "build")
        self.assertEqual((code, out), (0, f"{self.home}/.worktrees/improve-{ID}\n"))
        self.assertEqual(self.run_card(ID, "ready")[0], 3)   # the framing asks a proof: none yet
        code, out, _ = self.run_card(ID, "proof", self.file("shot.png", "p"), "--caption", "avant")
        self.assertEqual((code, out), (0, f"{self.home}/bridge/review/improve-{ID}-shot.png\n"))
        self.assertEqual(self.run_card(ID, "proof", self.file("a.exe", "p"))[0], 2)
        self.assertEqual(self.run_card(ID, "proof", self.file("shot.png", "p"), "--note")[0], 2)
        self.assertEqual(self.run_card(ID, "proof", "/absent.png")[0], 2)
        self.assertEqual(self.run_card(ID, "ready")[0], 3)   # the note itself is missing
        self.run_card(ID, "proof", self.file("n.md", "n"), "--note")
        self.assertEqual(self.run_card(ID, "ready")[0], 0)

    def test_help_shows_the_card_section(self):
        out = io.StringIO()
        self.assertEqual(cli.main(["help"], home=self.home, out=out), 0)
        self.assertIn("guildery card <id> <verb>", out.getvalue())
        self.assertEqual(self.run_card("help")[0], 0)


class Split(Card):
    def split(self, *ideas, name="s.json"):
        return self.run_card(ID, "split", "--file", self.file(name, json.dumps({"cards": [{"idea": i} for i in ideas]})))

    def cards_dir(self):
        return sorted(p.stem for p in (self.home / "memory/log/cards").glob("*.jsonl"))

    def test_split_arms_each_child_prints_one_id_per_line_and_notes_them_on_the_mother(self):
        self.arm()
        code, out, err = self.split("Première part", "Seconde part")
        ids = out.split()
        self.assertEqual((code, err, len(ids), out.count("\n")), (0, "", 2, 2))
        self.assertEqual(self.journal.journals()[ID].children, tuple(ids))
        for cid, idea in zip(ids, ("Première part", "Seconde part")):
            j = self.journal.journals()[cid]
            self.assertEqual((j.parent, j.idea, j.mode), (ID, idea, "orchestrated"))
        self.assertEqual([r.split(" ", 3)[1:3] for r in self.run_card(ID, "thread")[1].splitlines()], [["engine", "armed"], ["engine", "child"], ["engine", "child"]])
        self.assertEqual(self.run_card(ID, "build")[0], 3)   # a mother builds nothing

    def test_split_needs_two_to_five_distinct_ideas_and_writes_nothing_otherwise(self):
        self.arm()
        for args in (("seule",), ("a", "b", "c", "d", "e", "f"), ("pareille", "pareille"), ("pareille", "  pareille ")):
            code, out, err = self.split(*args)
            self.assertEqual((code, out), (2, ""), args)
            self.assertTrue(err.strip(), args)
        for text in ("{", "[]", '{"cards": "x"}', '{"cards": [{"idea": "a"}, {"idea": 3}]}', '{"cards": [{"idea": "a"}, {"idea": " "}]}', '{"cards": [{"idea": "a"}, "b"]}'):
            self.assertEqual(self.run_card(ID, "split", "--file", self.file("b.json", text))[0], 2, text)
        for args in ((ID, "split"), (ID, "split", "x"), (ID, "split", "--file", "/absent.json")):
            self.assertEqual(self.run_card(*args)[0], 2, args)
        self.assertEqual((self.cards_dir(), self.journal.journals()[ID].children), ([ID], ()))

    def test_split_counts_the_children_it_already_has_against_the_cap_of_five(self):
        self.arm()
        for c in ("x1", "x2", "x3", "x4"):
            self.journal.record(ID, "child", "engine", id=c)
        code, out, err = self.split("une", "deux")
        self.assertEqual((code, out), (3, ""))
        self.assertIn("5", err)
        self.assertEqual((self.cards_dir(), len(self.journal.journals()[ID].children)), ([ID], 4))

    def test_split_is_refused_after_a_go_under_no_improve_on_a_child_and_on_a_closed_or_unknown_card(self):
        self.assertEqual(self.split("une", "deux")[0], 1)   # unknown
        self.arm()
        (self.home / "operating/NO_IMPROVE").write_text("pause\n")
        code, _, err = self.split("une", "deux")
        self.assertEqual(code, 3)
        self.assertIn("NO_IMPROVE", err)
        (self.home / "operating/NO_IMPROVE").unlink()
        self.go()
        self.assertEqual(self.split("une", "deux")[0], 3)
        self.assertEqual(self.cards_dir(), [ID])
        self.journal.record("k1", "armed", sender="engine", mode="orchestrated", idea="fille", context="", parent="m1")
        self.assertEqual(self.run_card("k1", "split", "--file", self.file("s.json", json.dumps({"cards": [{"idea": "a"}, {"idea": "b"}]})))[0], 3)
        self.assertEqual(self.cards_dir(), ["d1", "k1"])

    def test_a_flow_refusal_becomes_its_code(self):
        self.arm()

        class Refusing:
            def __init__(self, kind):
                self.kind = kind

            def idea(self, *a, **k):
                raise FlowRefused(self.kind, "non")

        for kind, code in (("invalid", 2), ("conflict", 3), ("unavailable", 4)):
            out, err = io.StringIO(), io.StringIO()
            got = cli.main(["card", ID, "split", "--file", self.file("s.json", json.dumps({"cards": [{"idea": "a"}, {"idea": "b"}]}))], home=self.home,
                           environ={}, out=out, err=err, journal=self.journal, flow=Refusing(kind))
            self.assertEqual((got, out.getvalue()), (code, ""), kind)
            self.assertEqual(err.getvalue(), "non\n")

    def test_usage_documents_split(self):
        self.assertIn("split --file", cli.CARD_USAGE)


class Process(unittest.TestCase):
    def test_card_on_an_empty_home_is_unknown_and_builds_no_sessions(self):
        home = tmp_home(self)
        env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(home), "GUILDERY_CACHE": str(home / "absent/cache"), "SECRETS_FILE": str(home / "absent.env")}
        r = subprocess.run([str(ROOT / "bin/guildery"), "card", "d9", "thread"], env=env, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertIn("carte inconnue", r.stderr)


if __name__ == "__main__":
    unittest.main()

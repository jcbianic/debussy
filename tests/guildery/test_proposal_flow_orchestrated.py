"""guildery.service.proposal_flow reads an orchestrated card from its journal; the classic cards of the same home do not change."""
import json
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.service.proposal_flow import FlowRefused, ProposalFlow  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from tests.guildery.test_card_journal import FakeGit as JournalGit  # noqa: E402
from tests.guildery.test_proposal_flow import DAY, NOW, Case as FlowCase, ago  # noqa: E402

ID = "o1"


class Case(FlowCase):
    def setUp(self):
        super().setUp()
        self.at = NOW - timedelta(hours=3)
        self.journal = CardJournal(self.home, StateStore(self.home, clock=lambda: self.at), Settings.load(self.home, environ={}), JournalGit(),
                                   clock=lambda: self.at)

    def step(self, minutes=10):
        self.at += timedelta(minutes=minutes)

    def write(self, kind, sender="orchestrator", pid=ID, **f):
        self.step()
        return self.journal.record(pid, kind, sender=sender, **f)

    def arm(self, pid=ID, idea="Une idée orchestrée\nsur deux lignes", mode="orchestrated"):
        return self.write("armed", "engine", pid=pid, mode=mode, idea=idea, context="")

    def frame(self, pid=ID, **extra):
        self.step()
        self.proposal(pid, **extra)   # what `card frame` writes: the proposal file (the board reads the file; the line is the journal's)
        return self.write("frame", pid=pid, file=f"memory/log/proposals/{pid}.json", title="Une amélioration", questions=[])

    def go(self, pid=ID):
        return self.write("answer", "director", pid=pid, verdict="go")

    def card(self, pid=ID):
        return super().card(pid)


class Reading(Case):
    def test_an_armed_card_alone_is_dropped_and_titled_by_its_idea(self):
        self.arm()
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c["title"], c["idea"], c["framing_stall"]), ("dropped", "cadrage calé : l'orchestrateur ne tourne plus", "Une idée orchestrée", "Une idée orchestrée\nsur deux lignes", None))
        self.assertEqual(c.verdicts, {"close"})

    def test_a_running_orchestrator_without_a_framing_is_framing(self):
        self.arm()
        self.session("s1", f"card-{ID}", "running", started=170)
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c["who"], c["framing_stall"], c["run"]["id"]), ("dropped", "Cadrage : l'orchestrateur la cadre", "guildery", None, "s1"))
        self.write("ask", id="q1", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], recommendation={"option": "a", "why": "w"}, validate=False)
        self.assertEqual(self.card()["why"], "question posée")

    def test_a_framed_card_with_a_question_waits_for_the_director(self):
        self.arm()
        self.frame()
        self.write("ask", id="q1", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], recommendation={"option": "a", "why": "w"}, validate=False)
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c["who"], c.step), ("framed", "à décider", "director", "awaiting-verdict"))
        self.assertEqual(c.verdicts, {"go", "later", "reframe", "close"})
        self.assertEqual(c["title"], "Une amélioration")

    def test_a_go_in_the_inbox_is_ignored_the_journal_decides(self):
        self.arm()
        self.frame()
        self.answer(ID, "go")
        self.session("s1", f"card-{ID}", "running", started=100)
        c = self.card()
        self.assertEqual(c["stage"], "framed")
        self.assertEqual(c["reply"], None)
        self.go()
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c.step, c["who"]), ("building", "construction", "building", "guildery"))
        self.assertEqual(c.verdicts, {"close"})
        self.write("phase", label="revue")
        self.assertEqual(self.card()["why"], "construction : revue")
        self.assertEqual(self.card()["reply"]["answer"], "go")

    def test_a_dead_orchestrator_after_a_go_stalls_the_card(self):
        self.arm()
        self.frame()
        self.go()
        self.session("s1", f"card-{ID}", "failed", started=100, ended=90)
        self.assertEqual((self.card()["stage"], self.card()["why"]), ("building", "calée : l'orchestrateur ne tourne plus"))
        self.write("blocked", why="pas de réseau")
        self.assertEqual(self.card()["why"], "calée : l'orchestrateur ne tourne plus (pas de réseau)")

    def test_a_question_after_the_go_with_the_orchestrator_stopped_is_the_directors(self):
        self.arm()
        self.frame()
        self.go()
        self.session("s1", f"card-{ID}", "done", started=100, ended=5)
        self.write("ask", id="q1", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], recommendation={"option": "a", "why": "w"}, validate=False, topic="conception")
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c["who"], c.step), ("building", "question posée", "director", "go-sent"))
        self.write("answer", "director", question="q1", text="la B")
        self.assertEqual(self.card()["who"], "governor")

    def test_a_proof_and_a_validation_request_is_to_validate_a_ux_card_without_a_pair(self):
        self.arm()
        self.frame(kind="ux")
        self.go()
        self.session("s1", f"card-{ID}", "running", started=100)
        self.journal.build(ID)
        self.step()
        self.journal.proof(ID, self.put("src.md", "note"), note=True)
        self.write("ask", id="q1", text="valide ?", options=[{"id": "a", "label": "valider"}, {"id": "b", "label": "refuser"}],
                   recommendation={"option": "a", "why": "w"}, validate=True)
        c = self.card()
        self.assertEqual((c["stage"], c["who"], c.step), ("validate", "director", "validation"))
        self.assertEqual(c["pairs"], 0)
        self.assertEqual(c["proof_files"][0]["name"], f"improve-{ID}.md")
        self.assertEqual(c.verdicts, {"close", "later", "reframe"})   # kind ux: no go without a before/after pair

    def test_a_process_card_validates_with_a_go_and_no_pair(self):
        self.arm()
        self.frame()
        self.go()
        self.session("s1", f"card-{ID}", "running", started=100)
        self.journal.build(ID)
        self.step()
        self.journal.proof(ID, self.put("src.md", "note"), note=True)
        self.write("ask", id="q1", text="valide ?", options=[{"id": "a", "label": "valider"}, {"id": "b", "label": "refuser"}],
                   recommendation={"option": "a", "why": "w"}, validate=True)
        c = self.card()
        self.assertEqual((c["stage"], "go" in c.verdicts), ("validate", True))

    def validated_card(self):
        self.arm()
        self.frame()
        self.go()
        self.session("s1", f"card-{ID}", "done", started=100, ended=5)
        self.journal.build(ID)
        self.step()
        self.journal.proof(ID, self.put("src.md", "note"), note=True)
        self.write("ask", id="q1", text="valide ?", options=[{"id": "a", "label": "valider"}, {"id": "b", "label": "refuser"}],
                   recommendation={"option": "a", "why": "w"}, validate=True)
        self.write("answer", "director", verdict="validate")

    def test_a_validated_card_with_no_ready_yet_is_the_engines_not_stalled(self):
        self.validated_card()
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c["who"]), ("building", "validée : l'orchestrateur la prépare pour l'atterrissage", "guildery"))

    def test_a_validated_card_that_is_ready_is_left_to_the_tick(self):
        self.validated_card()
        self.write("ready")
        c = self.card()
        self.assertEqual((c["why"], c["who"]), ("prête : le tick la lande (bin/land)", "guildery"))

    def test_a_validated_card_the_orchestrator_blocked_says_why(self):
        self.validated_card()
        self.write("blocked", why="pas de réseau")
        c = self.card()
        self.assertEqual((c["why"], c["who"]), ("calée : l'orchestrateur ne tourne plus (pas de réseau)", "governor"))

    def test_a_card_refused_after_a_validation_is_stalled_again(self):
        self.validated_card()
        self.write("answer", "director", verdict="refuse")
        c = self.card()
        self.assertEqual((c["why"], c["who"]), ("calée : l'orchestrateur ne tourne plus", "governor"))

    def test_ready_is_go_sent_then_landed_by_a_land_ok_after_the_build(self):
        self.arm()
        self.frame()
        self.go()
        self.session("s1", f"card-{ID}", "done", started=100, ended=5)
        self.journal.build(ID)
        self.write("ready")
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c.step, c["who"]), ("building", "prête : le tick la lande (bin/land)", "go-sent", "guildery"))
        self.put(f"memory/log/events/{DAY}.jsonl", json.dumps({"ts": ago(hours=6), "kind": "land.ok", "slug": f"improve-{ID}", "commits": ["x"], "checks": []}) + "\n")
        self.assertEqual(self.card()["stage"], "building")   # a landing before the build is not this card's
        self.put(f"memory/log/events/{DAY}.jsonl", json.dumps({"ts": ago(minutes=20), "kind": "land.ok", "slug": f"improve-{ID}", "commits": ["x"], "checks": []}) + "\n")
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c.step, c["done_at"]), ("landed", "livrée", "delivered", ago(minutes=20)))

    def test_a_closed_card_with_an_open_question_does_not_break_the_board(self):
        self.arm()
        self.frame()
        self.write("ask", id="q1", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], recommendation={"option": "a", "why": "w"}, validate=False)
        self.write("answer", "director", verdict="close")
        c = self.card()
        self.assertEqual((c["stage"], c["why"]), ("closed", "fermée"))

    def test_the_board_without_a_cards_folder_and_with_a_classic_journal(self):
        self.assertFalse((self.home / "memory/log/cards").exists())
        self.proposal("a1")
        self.assertEqual([c.id for c in self.flow.board()], ["a1"])
        self.arm("c1", mode="classic")   # a classic card's armed line adds no card
        self.assertEqual([c.id for c in self.flow.board()], ["a1"])


class ClassicUnchanged(Case):
    def build_home(self):
        self.idea("d1", "Une idée\nsur deux lignes")
        self.proposal("a1", problem="p", files=["x.md"])
        self.proposal("a2", kind="ux")
        self.answer("a2", "go", at=ago(hours=3))
        self.session("s1", "improve-a2", "done", started=60, ended=50)
        self.proposal("a3")
        self.answer("a3", "go")
        self.session("s2", "improve-a3", "running", started=10)

    def test_the_same_home_with_and_without_journals_gives_the_same_classic_cards(self):
        self.build_home()
        before = {c.id: (dict(c.data), c.step, c.verdicts) for c in self.flow.board()}
        self.arm("o1")
        self.frame("o1")
        self.arm("c1", mode="classic")
        self.write("say", pid="o1", type="update", text="x")
        after = {c.id: (dict(c.data), c.step, c.verdicts) for c in self.flow.board()}
        self.assertEqual(sorted(after), sorted([*before, "o1"]))
        for k, v in before.items():
            self.assertEqual(after[k], v, k)


class Gestures(Case):
    """The Director's verdicts and « Relancer » on an orchestrated card go to its journal and wake the tick: never to bridge/inbox."""

    def lines(self, pid=ID):
        return [json.loads(x) for x in (self.home / f"memory/log/cards/{pid}.jsonl").read_text().splitlines()]

    def answers(self, pid=ID):
        return [e for e in self.lines(pid) if e["kind"] == "answer"]

    def events(self, kind):
        return [e for f in sorted((self.home / "memory/log/events").glob("*.jsonl")) for e in map(json.loads, f.read_text().splitlines()) if e["kind"] == kind]

    def validating(self, kind):
        self.arm()
        self.frame(kind=kind)
        self.go()
        self.session("s1", f"card-{ID}", "running", started=100)
        self.journal.build(ID)
        self.step()
        self.journal.proof(ID, self.put("src.md", "note"), note=True)
        self.write("ask", id="v1", text="valide ?", options=[{"id": "a", "label": "valider"}, {"id": "b", "label": "refuser"}],
                   recommendation={"option": "a", "why": "w"}, validate=True)
        self.put("bridge/review/improve-o1-home-avant.png", "a")
        self.put("bridge/review/improve-o1-home-apres.png", "b")
        self.git.patch = "p1"
        self.woke.clear()

    def test_a_go_is_an_answer_line_from_the_director_and_wakes_the_tick(self):
        self.arm()
        self.frame()
        self.woke.clear()
        out = self.flow.decide(ID, "go")
        (a,) = self.answers()
        self.assertEqual((a["from"], a["verdict"], "text" in a), ("director", "go", False))
        self.assertEqual(out, f"card-{ID}@{a['at']}")
        self.assertEqual((self.inbox(), self.woke), ([], [1]))
        self.assertEqual(self.card()["stage"], "building")

    def test_a_reframe_needs_its_note_and_carries_it_as_text(self):
        self.arm()
        self.frame()
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide(ID, "reframe")
        self.assertEqual((e.exception.kind, e.exception.field), ("invalid", "note"))
        self.assertEqual(self.answers(), [])
        self.flow.decide(ID, "reframe", "plus petit")
        (a,) = self.answers()
        self.assertEqual((a["verdict"], a["text"]), ("reframe", "plus petit"))
        self.assertEqual(self.inbox(), [])

    def test_where_cloud_is_refused_local_or_absent_accepted_and_the_boards_mode_is_not_read(self):
        self.arm()
        self.frame()
        self.put("operating/workers.json", {"improve_where": "cloud", "improve_both": False})   # a cloud-only board: a classic local Go would be refused
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide(ID, "go", where="cloud")
        self.assertEqual((e.exception.kind, e.exception.field), ("invalid", "where"))
        self.assertEqual(self.answers(), [])
        self.flow.decide(ID, "go", where="local")
        self.assertEqual([a["verdict"] for a in self.answers()], ["go"])
        self.arm("o2")
        self.frame("o2")
        self.flow.decide("o2", "go")
        self.assertEqual([a["verdict"] for a in self.answers("o2")], ["go"])

    def test_validating_a_ux_card_writes_land_valid_the_event_and_the_answer(self):
        self.validating("ux")
        out = self.flow.decide(ID, "go", "bien")
        (a,) = [x for x in self.answers() if x["verdict"] == "validate"]
        self.assertEqual((a["text"], out), ("bien", f"card-{ID}@{a['at']}"))
        self.assertEqual((self.home / f"runtime/land.valid/improve-{ID}").read_text(), "p1\n")
        self.assertEqual([e["slug"] for e in self.events("improve.validated")], [f"improve-{ID}"])
        self.assertEqual((self.inbox(), self.woke), ([], [1]))

    def test_validating_a_process_card_is_the_answer_alone(self):
        self.validating("process")
        self.flow.decide(ID, "go")
        self.assertEqual([x["verdict"] for x in self.answers()], ["go", "validate"])
        self.assertFalse((self.home / f"runtime/land.valid/improve-{ID}").exists())
        self.assertEqual(self.events("improve.validated"), [])

    def test_a_reframe_on_a_validation_is_a_refusal(self):
        self.validating("process")
        self.flow.decide(ID, "reframe", "le tri est faux")
        self.assertEqual([(x["verdict"], x.get("text")) for x in self.answers()][-1], ("refuse", "le tri est faux"))
        self.assertEqual(self.inbox(), [])

    def test_no_improve_refuses_a_go_and_takes_a_close(self):
        self.arm()
        self.frame()
        self.put("operating/NO_IMPROVE", "pause\n")
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide(ID, "go")
        self.assertEqual(e.exception.kind, "conflict")
        self.assertEqual(self.answers(), [])
        self.flow.decide(ID, "close")
        self.assertEqual([a["verdict"] for a in self.answers()], ["close"])

    def test_play_on_a_dead_orchestrator_asks_the_engine_to_resume_it(self):
        self.arm()
        self.frame()
        self.go()
        self.session("s1", f"card-{ID}", "failed", started=100, ended=50)
        self.woke.clear()
        out = self.flow.advance(ID)
        self.assertEqual(out, f"card-{ID}")
        retry = json.loads((self.home / f"runtime/cards/{ID}.retry").read_text())
        self.assertEqual((retry["by"], retry["run"], bool(retry["at"])), ("director", "s1", True))
        # SUP-2: no v1 incident for an orchestrated card; the gesture is an action, the remedy of its episode's incident
        self.assertEqual(self.events("incident.card"), [])
        (a,) = [json.loads(l) for l in (self.home / "runtime/supervision/actions.jsonl").read_text().splitlines()]
        self.assertEqual({k: v for k, v in a.items() if k != "at"}, {"by": "director", "verb": "retry", "card": ID, "run": "s1"})
        self.assertTrue(a["at"])
        self.assertEqual((self.inbox(), self.woke), ([], [1]))
        self.assertEqual(len(self.lines()), 3)   # armed, frame, answer: nothing written for it in the journal

    def test_play_is_refused_while_the_session_runs_the_card_waits_or_is_ready_or_over(self):
        self.arm()
        self.frame()
        self.go()
        self.session("s1", f"card-{ID}", "running", started=100)
        for setup, word in ((None, "tourne"), ("ask", "verdict"), ("close", "fermée")):
            with self.subTest(word):
                if setup == "ask":
                    self.session("s1", f"card-{ID}", "failed", started=100, ended=50)
                    self.write("ask", id="q1", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                               recommendation={"option": "a", "why": "w"}, validate=False)
                if setup == "close":
                    self.write("answer", "director", verdict="close")
                with self.assertRaises(FlowRefused) as e:
                    self.flow.advance(ID)
                self.assertEqual(e.exception.kind, "conflict")
                self.assertIn(word, str(e.exception))
        self.assertEqual((self.inbox(), list((self.home / "runtime/cards").glob("*.retry"))), ([], []))

    def test_only_an_orchestrated_card_has_a_mode_and_the_journal_is_the_homes(self):
        self.proposal("a1")
        self.arm()
        self.frame()
        cards = {c.id: c for c in self.flow.board()}
        self.assertEqual((cards[ID]["mode"], "mode" in cards["a1"].data), ("orchestrated", False))
        self.assertIsInstance(self.flow.journal, CardJournal)
        self.assertEqual([e["kind"] for e in self.flow.journal.thread(ID)], ["armed", "frame"])


class Arming(Case):
    """In card_mode orchestrated, an idea of the Guildery's board arms a card (a journal line) instead of writing to AIOps."""

    def setUp(self):
        super().setUp()
        self.put("operating/prompts/orchestrator.md", "# orchestrator\n")

    def mode(self, value="orchestrated", **more):
        self.put("operating/workers.json", {"card_mode": value, **more})

    def lines(self, pid):
        return [json.loads(x) for x in (self.home / f"memory/log/cards/{pid}.jsonl").read_text().splitlines()]

    def test_an_orchestrated_idea_is_an_armed_line_and_wakes_the_tick(self):
        self.mode()
        pid = self.flow.idea("x")
        self.assertEqual(pid, f"{DAY}-d1")
        (line,) = self.lines(pid)
        self.assertEqual((line["from"], line["kind"], line["mode"], line["idea"], line["context"]), ("engine", "armed", "orchestrated", "x", ""))
        self.assertEqual(self.inbox(), [])
        self.assertEqual(self.woke, [1])
        self.assertEqual(self.card(pid)["stage"], "dropped")
        self.assertNotIn("screen", line)
        (line,) = self.lines(self.flow.idea("y", screen="/board/self"))
        self.assertEqual(line["screen"], "/board/self")
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("z", screen="a b")
        self.assertEqual(e.exception.kind, "invalid")
        self.assertEqual(len(list((self.home / "memory/log/cards").glob("*.jsonl"))), 2)

    def test_a_declared_context_stays_classic(self):
        self.mode()
        pid = self.flow.idea("x", context="tempo")
        (f,) = self.inbox()
        self.assertEqual(StateStore.frontmatter(f.read_text())[0]["to"], "ops")
        self.assertFalse((self.home / f"memory/log/cards/{pid}.jsonl").exists())

    def test_an_explicit_classic_mode_sends_the_idea_to_aiops(self):
        self.mode("classic")
        self.flow.idea("idée classique")
        self.assertEqual(len(self.inbox()), 1)
        self.assertFalse((self.home / "memory/log/cards").exists())

    def test_an_absent_mode_arms_a_card_while_the_prompt_is_installed_and_goes_to_aiops_without_it(self):
        pid = self.flow.idea("idée sans mode")
        (line,) = self.lines(pid)
        self.assertEqual((line["kind"], line["mode"]), ("armed", "orchestrated"))
        self.assertEqual(self.inbox(), [])
        (self.home / "operating/prompts/orchestrator.md").unlink()
        self.flow.idea("autre idée sans mode")
        self.assertEqual(len(self.inbox()), 1)
        self.assertEqual(len(list((self.home / "memory/log/cards").glob("*.jsonl"))), 1)

    def test_an_explicit_mode_wins_over_the_boards_default(self):
        self.mode("classic")
        pid = self.flow.idea("a", mode="orchestrated")
        (line,) = self.lines(pid)
        self.assertEqual((line["kind"], line["mode"]), ("armed", "orchestrated"))
        self.assertEqual(self.inbox(), [])
        self.mode("orchestrated")
        self.flow.idea("b", mode="classic")
        self.assertEqual(len(self.inbox()), 1)
        self.assertEqual(len(list((self.home / "memory/log/cards").glob("*.jsonl"))), 1)
        self.flow.idea("c", mode=None)   # None: the board's default (orchestrated)
        self.assertEqual(len(list((self.home / "memory/log/cards").glob("*.jsonl"))), 2)

    def test_an_orchestrated_idea_with_a_context_or_an_unknown_mode_is_refused(self):
        for kw in ({"context": "tempo", "mode": "orchestrated"}, {"mode": "fancy"}):
            with self.subTest(kw=kw):
                with self.assertRaises(FlowRefused) as e:
                    self.flow.idea("x", **kw)
                self.assertEqual(e.exception.kind, "invalid")
        self.assertEqual(self.inbox(), [])
        self.assertFalse((self.home / "memory/log/cards").exists())

    def test_a_board_master_idea_is_an_armed_line_with_its_source_and_an_automatic_card(self):
        self.mode("classic")
        pid = self.flow.idea("Borner bin/test", mode="orchestrated", source="boardmaster")
        (line,) = self.lines(pid)
        self.assertEqual((line["kind"], line["mode"], line["source"]), ("armed", "orchestrated", "boardmaster"))
        c = self.card(pid)
        self.assertEqual((c["source"], c["origin"]), ("boardmaster", "auto"))
        self.assertNotIn("source", self.lines(self.flow.idea("une idée du Directeur", mode="orchestrated"))[0])

    def test_a_source_off_the_orchestrated_path_or_unknown_is_invalid(self):
        self.mode()
        for kw in ({"mode": "classic", "source": "boardmaster"}, {"context": "tempo", "source": "boardmaster"},
                   {"mode": "orchestrated", "source": "retro"}):
            with self.subTest(kw=kw):
                with self.assertRaises(FlowRefused) as e:
                    self.flow.idea("x", **kw)
                self.assertEqual(e.exception.kind, "invalid")
        self.assertEqual(self.inbox(), [])
        self.assertFalse((self.home / "memory/log/cards").exists())

    def test_ids_count_the_journals_and_a_classic_idea_after_an_orchestrated_one_takes_the_next(self):
        self.mode()
        self.assertEqual((self.flow.idea("a"), self.flow.idea("b")), (f"{DAY}-d1", f"{DAY}-d2"))
        self.mode("classic")
        self.assertEqual(self.flow.idea("c"), f"{DAY}-d3")

    def test_the_same_orchestrated_idea_twice_within_five_minutes_is_refused(self):
        self.mode()
        self.flow.idea("x")
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("x")
        self.assertEqual(e.exception.kind, "conflict")
        self.assertEqual(len(list((self.home / "memory/log/cards").glob("*.jsonl"))), 1)

    def test_no_improve_refuses_without_a_journal(self):
        self.mode()
        self.put("operating/NO_IMPROVE", "pause\n")
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("x")
        self.assertEqual(e.exception.kind, "conflict")
        self.assertFalse((self.home / "memory/log/cards").exists())

    def test_the_board_mode_reads_card_mode_and_setting_the_place_keeps_it(self):
        self.assertEqual(self.flow.modes.get("self").cards, "orchestrated")   # absent, prompt installed
        self.mode(improve_where="local")
        self.assertEqual(self.flow.modes.get("self").cards, "orchestrated")
        self.flow.modes.set("self", "both", "cloud")
        doc = json.loads((self.home / "operating/workers.json").read_text())
        self.assertEqual((doc["card_mode"], doc["improve_where"], doc["improve_both"]), ("orchestrated", "cloud", True))
        self.assertEqual(self.flow.modes.get("self").cards, "orchestrated")


class Splitting(Case):
    """idea(parent=) arms a child card and notes it on the mother's journal; the mother is a card the orchestrator armed and not yet Go'd."""

    def setUp(self):
        super().setUp()
        self.put("operating/prompts/orchestrator.md", "# orchestrator\n")
        self.mode()
        self.arm("m1", idea="Une carte trop grosse")

    def mode(self, value="orchestrated"):
        self.put("operating/workers.json", {"card_mode": value})

    def lines(self, pid):
        return [json.loads(x) for x in (self.home / f"memory/log/cards/{pid}.jsonl").read_text().splitlines()]

    def kinds(self, pid):
        return [x["kind"] for x in self.lines(pid)]

    def test_a_child_is_armed_with_its_parent_and_noted_on_the_mother(self):
        cid = self.flow.idea("Première moitié", parent="m1")
        self.assertEqual(cid, f"{DAY}-d1")
        (line,) = self.lines(cid)
        self.assertEqual((line["from"], line["kind"], line["mode"], line["idea"], line["parent"]), ("engine", "armed", "orchestrated", "Première moitié", "m1"))
        child = self.lines("m1")[-1]
        self.assertEqual((child["from"], child["kind"], child["id"]), ("engine", "child", cid))
        self.assertEqual(self.woke, [1])
        self.assertEqual(self.flow.idea("Seconde moitié", parent="m1"), f"{DAY}-d2")
        self.assertEqual([x["id"] for x in self.lines("m1") if x["kind"] == "child"], [f"{DAY}-d1", f"{DAY}-d2"])
        self.assertNotIn("parent", self.lines(self.flow.idea("Sans mère"))[0])

    def test_a_child_wins_over_a_classic_board_mode(self):
        self.mode("classic")
        cid = self.flow.idea("Fille", parent="m1")
        self.assertEqual(self.lines(cid)[0]["kind"], "armed")
        self.assertEqual(self.inbox(), [])

    def test_a_parent_with_a_context_a_classic_mode_or_no_card_id_is_invalid_and_writes_nothing(self):
        for kw in ({"context": "tempo"}, {"mode": "classic"}, {"parent": "pas un id"}, {"parent": "inconnue"}):
            with self.subTest(kw=kw):
                with self.assertRaises(FlowRefused) as e:
                    self.flow.idea("x", **{"parent": "m1", **kw})
                self.assertEqual(e.exception.kind, "invalid")
        self.assertEqual(self.kinds("m1"), ["armed"])
        self.assertEqual(self.inbox(), [])
        self.assertEqual(len(list((self.home / "memory/log/cards").glob("*.jsonl"))), 1)

    def test_a_mother_with_a_go_or_a_child_or_six_children_refuses_and_arms_nothing(self):
        self.arm("m2")
        self.frame("m2")
        self.go("m2")
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("x", parent="m2")
        self.assertEqual(e.exception.kind, "conflict")
        cid = self.flow.idea("Fille", parent="m1")
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("Petite-fille", parent=cid)   # a child does not split
        self.assertEqual(e.exception.kind, "conflict")
        for n in range(4):
            self.flow.idea(f"Fille {n}", parent="m1")
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("La sixième", parent="m1")
        self.assertEqual(e.exception.kind, "conflict")
        self.assertEqual(len([x for x in self.lines("m1") if x["kind"] == "child"]), 5)
        self.assertEqual(len(list((self.home / "memory/log/cards").glob("*.jsonl"))), 7)   # m1, m2, five children

    def test_no_improve_refuses_a_child_before_any_line(self):
        self.put("operating/NO_IMPROVE", "pause\n")
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("x", parent="m1")
        self.assertEqual(e.exception.kind, "conflict")
        self.assertEqual(self.kinds("m1"), ["armed"])

    def test_an_arming_that_fails_leaves_the_child_line_dangling_and_the_board_ignores_it(self):
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("x", parent="m1", screen="a b")
        self.assertEqual(e.exception.kind, "invalid")
        self.assertEqual(self.kinds("m1"), ["armed", "child"])
        self.assertEqual([c.id for c in self.flow.board()], ["m1"])


class Mother(Case):
    """The board shows a split card as a « méta » card: building while its children are carried out, to validate once they are all closed or landed."""

    def setUp(self):
        super().setUp()
        self.put("operating/prompts/orchestrator.md", "# orchestrator\n")
        self.put("operating/workers.json", {"card_mode": "orchestrated"})
        self.arm("m1", idea="Une carte trop grosse")
        self.kids = [self.flow.idea(f"Fille {n}", parent="m1") for n in (1, 2)]

    def lines(self, pid):
        return [json.loads(x) for x in (self.home / f"memory/log/cards/{pid}.jsonl").read_text().splitlines()]

    def ask_validation(self):
        self.write("ask", pid="m1", id="v1", text="clore ?", options=[{"id": "a", "label": "clore"}, {"id": "b", "label": "attendre"}],
                   recommendation={"option": "a", "why": "w"}, validate=True)

    def test_a_mother_builds_with_its_count_of_delivered_children_and_takes_a_close_only(self):
        c = self.card("m1")
        self.assertEqual((c["stage"], c["why"], c["who"], c.step, c.verdicts), ("building", "méta : 0/2 livrées", "guildery", "building", {"close"}))
        self.write("answer", "director", pid=self.kids[0], verdict="close")
        self.assertEqual(self.card("m1")["why"], "méta : 1/2 livrées")
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide("m1", "go")
        self.assertEqual((e.exception.kind, str(e.exception)), ("conflict", "carte méta : chaque fille attend son Go"))

    def test_a_child_with_a_land_ok_after_its_build_counts_as_delivered(self):
        self.frame(self.kids[0])
        self.go(self.kids[0])
        self.journal.build(self.kids[0])
        self.step()
        self.put(f"memory/log/events/{DAY}.jsonl", json.dumps({"ts": ago(minutes=5), "kind": "land.ok", "slug": f"improve-{self.kids[0]}", "commits": ["x"], "checks": []}) + "\n")
        self.assertEqual(self.card(self.kids[0])["stage"], "landed")
        self.assertEqual(self.card("m1")["why"], "méta : 1/2 livrées")

    def test_a_dangling_child_line_is_not_counted(self):
        self.write("child", "engine", pid="m1", id="o9")
        self.assertEqual(self.card("m1")["why"], "méta : 0/2 livrées")

    def test_a_question_open_on_the_mother_says_so(self):
        self.write("ask", pid="m1", id="q1", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], recommendation={"option": "a", "why": "w"}, validate=False)
        self.assertEqual((self.card("m1")["stage"], self.card("m1")["why"]), ("building", "question posée"))

    def test_the_validation_of_a_mother_closes_it_as_delivered(self):
        for k in self.kids:
            self.write("answer", "director", pid=k, verdict="close")
        self.ask_validation()
        c = self.card("m1")
        self.assertEqual((c["stage"], c["who"], c.step, c.verdicts), ("validate", "director", "validation", {"go", "later", "close"}))
        self.flow.decide("m1", "go", "bien")
        self.assertEqual([x["verdict"] for x in self.lines("m1") if x["kind"] == "answer"], ["validate"])
        c = self.card("m1")
        self.assertEqual((c["stage"], c["why"], c.step, c.verdicts), ("landed", "livrée", "delivered", set()))

    def test_closing_a_mother_leaves_its_children_open(self):
        self.flow.decide("m1", "close")
        self.assertEqual(self.card("m1")["stage"], "closed")
        self.assertEqual(self.card(self.kids[0])["stage"], "dropped")


class ForTree(unittest.TestCase):
    def test_the_flow_builds_on_a_hermetic_tree_without_a_store_or_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            flow = ProposalFlow.for_tree(home)
            self.assertEqual(flow.board(), [])
            pid = flow.idea("Une idée", mode="orchestrated")
            self.assertEqual([c.id for c in flow.board()], [pid])


if __name__ == "__main__":
    unittest.main()

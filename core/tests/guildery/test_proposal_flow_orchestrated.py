"""guildery.service.proposal_flow reads an orchestrated card from its journal; the classic cards of the same home do not change."""
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import moment  # noqa: E402
from guildery.service.proposal_flow import FlowRefused  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from tests.guildery.test_card_journal import FakeGit as JournalGit  # noqa: E402
from tests.guildery.test_proposal_flow import DAY, NOW, TEMPO, TEMPO_INTAKE, Case as FlowCase, ProjectGithub, ago, plain  # noqa: E402
from guildery.service.proposal_flow import ProposalFlow  # noqa: E402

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
        self.assertEqual((c["stage"], c["why"], c["title"], c["idea"]), ("dropped", "cadrage calé : l'orchestrateur ne tourne plus", "Une idée orchestrée", "Une idée orchestrée\nsur deux lignes"))
        self.assertEqual(c.verdicts, {"close"})

    def test_a_running_orchestrator_without_a_framing_is_framing(self):
        self.arm()
        self.session("s1", f"card-{ID}", "running", started=170)
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c["who"], c["run"]["id"]), ("dropped", "Cadrage : l'orchestrateur la cadre", "guildery", "s1"))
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
        self.assertEqual((c["stage"], c["why"], c["who"]), ("building", "validée : l'orchestrateur la prépare pour la livraison", "guildery"))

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
        self.assertEqual((c["stage"], c["why"], c.step, c["done_at"]), ("delivered", "livrée", "delivered", ago(minutes=20)))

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
        # an old journal's classic armed line (card_log: a fault) adds no card
        self.put("memory/log/cards/c1.jsonl", json.dumps({"at": "2026-11-04T10:00:00+01:00", "from": "engine", "kind": "armed", "mode": "classic", "idea": "x", "context": ""}) + "\n")
        self.assertEqual([c.id for c in self.flow.board()], ["a1"])


class ProductGit(JournalGit):
    """The Git of the product checkout: a fetch and a worktree, nothing runs."""

    def fetch(self, *refs):
        self.calls.append(("fetch", refs))


class ContextCard(Case):
    """A card whose journal is armed with a context (Tempo): it ends in a PR to the context's base, the Director merges it; no land.ok is its."""

    def setUp(self):
        super().setUp()
        (self.home / "clone").mkdir()   # the product checkout (INKLYNE_DIR): a context card is built there, in <id>-<tag>-<slug>
        self.put("contexts/tempo.json", json.dumps({**TEMPO, "status": "wired", "branches": {**TEMPO["branches"], "tag": "g2"}}))
        self.gh.rest["repos/acme/shop/issues?state=open&per_page=60"] = []
        env = {"INSTANCE_DIR": str(self.home), "INKLYNE_DIR": str(self.home / "clone")}
        self.journal = CardJournal(self.home, StateStore(self.home, clock=lambda: self.at), Settings.load(self.home, environ=env), JournalGit(),
                                   clock=lambda: self.at, environ=env, git_for=lambda checkout: ProductGit())

    def ready_card(self):
        self.write("armed", "engine", mode="orchestrated", idea="Une idée Tempo", context="tempo")
        self.frame(context="tempo")
        self.go()
        self.session("s1", f"card-{ID}", "done", started=100, ended=5)
        self.branch = self.journal.build(ID).name   # what the build cut: <id>-g2-<title slug>
        self.write("ready")

    def pr(self, state="OPEN", head=None, **extra):
        head = head or self.branch
        self.gh._prs.append({"number": 8, "title": "PR", "state": state, "baseRefName": "staging", "createdAt": ago(hours=2), "headRefName": head, **extra})
        self.flow.read_context("tempo")

    def test_ready_without_a_pr_says_the_pr_is_to_open_and_is_never_the_ticks_landing(self):
        self.ready_card()
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c["who"], c.step), ("building", "prête : PR vers staging à ouvrir", "guildery", "building"))
        self.flow.read_context("tempo")   # read, no PR of the card
        self.assertEqual(self.card()["why"], "prête : PR vers staging à ouvrir")

    def test_an_open_pr_of_the_cards_branch_is_the_landing_step_and_the_merge_is_the_directors(self):
        self.ready_card()
        self.pr()
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c["who"], c.step), ("delivering", "PR vers staging : le merge est au Directeur", "director", "delivering"))
        self.assertEqual(c.verdicts, {"close"})

    def test_a_merged_pr_delivers_the_card_on_its_merge_date(self):
        self.ready_card()
        self.pr("MERGED", mergedAt=ago(hours=1))
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c.step, c["done_at"]), ("delivered", "livrée sur staging", "delivered", ago(hours=1)))

    def test_a_pr_closed_without_merge_is_rejected(self):
        self.ready_card()
        self.pr("CLOSED", closedAt=ago(hours=1))
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c.step), ("rejected", "PR vers staging fermée sans fusion", "rejected"))

    def test_a_land_ok_of_the_branch_never_delivers_a_context_card(self):
        self.ready_card()
        self.put(f"memory/log/events/{DAY}.jsonl", json.dumps({"ts": ago(minutes=1), "kind": "land.ok", "slug": f"improve-{ID}", "commits": ["x"], "checks": []}) + "\n")
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c.step), ("building", "prête : PR vers staging à ouvrir", "building"))

    def test_a_card_without_context_keeps_the_ticks_landing(self):
        self.arm()
        self.frame()
        self.go()
        self.session("s1", f"card-{ID}", "done", started=100, ended=5)
        self.journal.build(ID)
        self.write("ready")
        self.gh._prs.append({"number": 8, "title": "PR", "state": "OPEN", "baseRefName": "staging", "createdAt": ago(hours=2), "headRefName": ID})
        self.flow.read_context("tempo")
        self.assertEqual((self.card()["stage"], self.card()["why"]), ("building", "prête : le tick la lande (bin/land)"))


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

    def test_no_improve_holds_the_guildery_card_only_an_inklyne_card_still_takes_go_and_reframe(self):
        self.put("contexts/inklyne.json", {**TEMPO, "id": "inklyne", "status": "wired", "board": {"cards": "orchestrated"}})
        self.write("armed", "engine", pid="i1", mode="orchestrated", idea="une idée d'Inklyne", context="inklyne")
        self.frame("i1")
        self.arm()
        self.frame()
        self.put("operating/NO_IMPROVE", "pause\n")
        self.assertIn("go", self.card("i1").verdicts)
        self.assertNotIn("go", self.card().verdicts)
        self.flow.decide("i1", "reframe", "autrement")
        self.flow.decide("i1", "go")
        self.assertEqual([(a["verdict"], a.get("text")) for a in self.answers("i1")], [("reframe", "autrement"), ("go", None)])
        with self.assertRaises(FlowRefused):
            self.flow.decide(ID, "go")
        self.assertEqual(self.answers(), [])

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


class ArchivedVerdicts(Case):
    """A verdict on a card without a journal goes to its journal: a Go on a framed retro, production or ux proposal arms one, a close
    arms then closes it; every other archived card is read-only. Never a message in bridge/inbox."""

    def setUp(self):
        super().setUp()
        self.put("core/prompts/orchestrator.md", "# orchestrator\n")

    def auto(self, pid="r1", source="retro", week="2026-10-30", **extra):
        self.put(f"memory/log/proposals/{pid}-doc.json", {"source": source, "week_ending": week, "proposals": [
            {"id": pid, "title": "Borner bin/test", "kind": "process", "problem": "il dépasse dix minutes",
             "change": "ajouter un timeout par fichier", **extra}]})

    def lines(self, pid="r1"):
        return [json.loads(x) for x in (self.home / f"memory/log/cards/{pid}.jsonl").read_text().splitlines()]

    def refused(self, *args, **kw):
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide(*args, **kw)
        return e.exception

    def test_a_go_on_a_framed_retro_arms_one_card_with_the_proposals_source_and_writes_no_message(self):
        for source in ("retro", "production", "ux"):
            with self.subTest(source=source):
                pid = f"p-{source}"
                self.auto(pid, source)
                self.assertEqual(self.card(pid)["stage"], "framed")
                self.woke.clear()
                out = self.flow.decide(pid, "go")
                (line,) = self.lines(pid)
                self.assertEqual((line["from"], line["kind"], line["mode"], line["source"], line["context"]), ("engine", "armed", "orchestrated", source, ""))
                self.assertIn("Borner bin/test", line["idea"])
                self.assertIn("ajouter un timeout par fichier", line["idea"])
                self.assertEqual(out, f"card-{pid}@{line['at']}")
                self.assertEqual((self.inbox(), self.woke), ([], [1]))
                self.assertEqual(self.card(pid)["mode"], "orchestrated")
                self.assertEqual(self.card(pid)["source"], source)

    def test_a_close_arms_then_closes_the_card_and_wakes_the_tick_once_after_both_lines(self):
        self.auto()
        woken_with = []
        self.flow._wake = lambda: woken_with.append([e["kind"] for e in self.lines()])
        self.flow.decide("r1", "close", "pas le moment")
        self.assertEqual([(e["kind"], e.get("verdict"), e.get("text")) for e in self.lines()], [("armed", None, None), ("answer", "close", "pas le moment")])
        self.assertEqual(woken_with, [["armed", "answer"]])
        c = self.card("r1")
        self.assertEqual((c["stage"], c.verdicts), ("closed", set()))
        self.assertEqual(self.inbox(), [])

    def test_later_and_reframe_on_a_framed_proposal_are_refused_and_write_nothing(self):
        self.auto()
        for verdict in ("later", "reframe"):
            with self.subTest(verdict=verdict):
                e = self.refused("r1", verdict, "une note")
                self.assertEqual(e.kind, "conflict")
                self.assertIn("carte archivée", str(e))
        self.assertFalse((self.home / "memory/log/cards").exists())
        self.assertEqual((self.inbox(), self.woke), ([], []))

    def test_a_landed_or_closed_classic_card_is_archived_for_advance_and_every_verdict(self):
        self.proposal("a1")
        self.put(f"memory/log/events/{DAY}.jsonl", json.dumps({"ts": ago(minutes=20), "kind": "land.ok", "slug": "improve-a1"}) + "\n")
        self.proposal("a2")
        self.answer("a2", "close")
        for pid in ("a1", "a2"):
            for verdict in ("go", "later", "reframe", "close"):
                with self.subTest(pid=pid, verdict=verdict):
                    e = self.refused(pid, verdict, "une note")
                    self.assertEqual(e.kind, "conflict")
                    self.assertIn("carte archivée", str(e))
            with self.subTest(pid=pid, verb="advance"), self.assertRaises(FlowRefused) as e:
                self.flow.advance(pid)
            self.assertEqual(e.exception.kind, "conflict")
            self.assertIn("carte archivée", str(e.exception))
        self.assertFalse((self.home / "memory/log/cards").exists())
        self.assertEqual((self.inbox(), self.woke), ([], []))

    def test_an_expired_proposal_is_archived_too(self):
        self.auto(week="2026-10-20")
        e = self.refused("r1", "go")
        self.assertIn("carte archivée", str(e))
        self.assertFalse((self.home / "memory/log/cards").exists())

    def test_a_go_needs_the_orchestrator_prompt_where_cloud_is_refused_and_nothing_is_written(self):
        self.auto()
        self.assertEqual((self.refused("r1", "go", where="cloud").kind, self.refused("r1", "go", where="cloud").field), ("invalid", "where"))
        (self.home / "core/prompts/orchestrator.md").unlink()
        e = self.refused("r1", "go")
        self.assertEqual(e.kind, "conflict")
        self.assertIn("core/prompts/orchestrator.md", str(e))
        self.assertFalse((self.home / "memory/log/cards").exists())
        self.assertEqual((self.inbox(), self.woke), ([], []))

    def test_no_improve_refuses_the_go_and_takes_the_close(self):
        self.auto()
        self.put("operating/NO_IMPROVE", "pause\n")
        self.assertEqual(self.refused("r1", "go").kind, "conflict")
        self.assertFalse((self.home / "memory/log/cards").exists())
        self.flow.decide("r1", "close")
        self.assertEqual([e["kind"] for e in self.lines()], ["armed", "answer"])

    def test_an_unwritable_journal_is_unavailable_and_wakes_nobody(self):
        self.auto()
        self.put("memory/log/cards", "a file where the folder should be")
        self.assertEqual(self.refused("r1", "go").kind, "unavailable")
        self.assertEqual(self.woke, [])


class Arming(Case):
    """An idea of the Guildery's board arms a card (a journal line) instead of writing to AIOps."""

    def setUp(self):
        super().setUp()
        self.put("core/prompts/orchestrator.md", "# orchestrator\n")

    def lines(self, pid):
        return [json.loads(x) for x in (self.home / f"memory/log/cards/{pid}.jsonl").read_text().splitlines()]

    def test_an_orchestrated_idea_is_an_armed_line_and_wakes_the_tick(self):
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

    def test_a_declared_context_is_refused_and_nothing_is_written(self):
        for kw in ({}, {"mode": "orchestrated"}):
            with self.subTest(kw=kw), self.assertRaises(FlowRefused) as e:
                self.flow.idea("x", context="tempo", **kw)
            self.assertEqual((e.exception.kind, str(e.exception)), ("conflict", "ce board n'a pas encore de chemin orchestré"))
        self.assertEqual(self.inbox(), [])
        self.assertFalse((self.home / "memory/log/cards").exists())
        self.assertEqual(self.woke, [])

    def test_the_classic_card_mode_key_is_ignored_and_still_arms_a_journal(self):
        self.put("operating/workers.json", {"card_mode": "classic"})
        pid = self.flow.idea("idée malgré la clef")
        (line,) = self.lines(pid)
        self.assertEqual((line["kind"], line["mode"]), ("armed", "orchestrated"))
        self.assertEqual(self.inbox(), [])

    def test_without_the_orchestrator_prompt_an_idea_is_refused_and_nothing_is_written(self):
        (self.home / "core/prompts/orchestrator.md").unlink()
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("sans prompt")
        self.assertEqual(e.exception.kind, "conflict")
        self.assertIn("core/prompts/orchestrator.md", str(e.exception))
        self.assertEqual(self.inbox(), [])
        self.assertFalse((self.home / "memory/log/cards").exists())
        self.assertEqual(self.woke, [])

    def test_an_idea_without_mode_or_with_the_orchestrated_mode_arms_a_card(self):
        for kw in ({}, {"mode": None}, {"mode": "orchestrated"}):
            with self.subTest(kw=kw):
                (line,) = self.lines(self.flow.idea(f"idée {kw}", **kw))
                self.assertEqual((line["kind"], line["mode"]), ("armed", "orchestrated"))
        self.assertEqual(self.inbox(), [])

    def test_the_classic_mode_and_an_unknown_mode_are_invalid(self):
        for mode in ("classic", "fancy"):
            with self.subTest(mode=mode), self.assertRaises(FlowRefused) as e:
                self.flow.idea("x", mode=mode)
            self.assertEqual((e.exception.kind, e.exception.field), ("invalid", "mode"))
        self.assertEqual(self.inbox(), [])
        self.assertFalse((self.home / "memory/log/cards").exists())

    def test_an_idea_on_a_wired_board_arms_a_card_of_that_context(self):
        self.put("contexts/tempo.json", {**TEMPO, "status": "wired"})
        pid = self.flow.idea("x", context="tempo")
        (line,) = self.lines(pid)
        self.assertEqual((line["kind"], line["mode"], line["context"]), ("armed", "orchestrated", "tempo"))
        self.assertEqual(self.inbox(), [])
        self.assertEqual(self.lines(self.flow.idea("y", context="tempo", mode="orchestrated"))[0]["context"], "tempo")
        self.put("contexts/tempo.json", {**TEMPO, "status": "wired", "board": {"cards": "classic"}})   # a stray card mode is ignored
        self.assertEqual(self.lines(self.flow.idea("z", context="tempo"))[0]["context"], "tempo")
        self.assertEqual((self.inbox(), len(list((self.home / "memory/log/cards").glob("*.jsonl")))), ([], 3))

    def test_an_idea_on_a_context_that_is_not_wired_or_unknown_is_refused_and_nothing_is_written(self):
        self.put("contexts/tempo.json", {**TEMPO, "status": "declared-not-wired"})
        for kw in ({"context": "tempo"}, {"context": "tempo", "mode": "orchestrated"}, {"context": "nope"},
                   {"context": "tempo", "source": "boardmaster"}):
            with self.subTest(kw=kw):
                with self.assertRaises(FlowRefused) as e:
                    self.flow.idea("x", **kw)
                self.assertEqual((e.exception.kind, str(e.exception)), ("conflict", "ce board n'a pas encore de chemin orchestré"))
        self.assertEqual(self.inbox(), [])
        self.assertFalse((self.home / "memory/log/cards").exists())

    def test_an_intake_go_on_a_wired_orchestrated_board_gives_an_item_launched_by_the_armed_card(self):
        gh = ProjectGithub("acme/shop", [plain("acme/shop", 3, title="Exporter les heures")])
        self.flow = ProposalFlow(self.home, StateStore(self.home, clock=lambda: NOW), Settings.load(self.home, environ={}), self.git, lambda repo: gh,
                                 wake=lambda: self.woke.append(1), warn=lambda what, **f: self.warned.append((what, f)), clock=lambda: NOW)
        self.put("contexts/tempo.json", {**TEMPO_INTAKE, "status": "wired", "board": {"issues": False, "cards": "orchestrated"}})
        pid = self.flow.intakes.go("tempo", "acme/shop#3")
        (line,) = self.lines(pid)
        self.assertEqual((line["kind"], line["context"]), ("armed", "tempo"))
        self.assertEqual(self.inbox(), [])
        self.assertEqual([(i.ref, i.card) for i in self.flow.intakes.items("tempo")], [("acme/shop#3", pid)])
        with self.assertRaises(FlowRefused) as e:
            self.flow.intakes.go("tempo", "acme/shop#3")
        self.assertEqual(e.exception.kind, "conflict")

    def test_a_board_master_idea_is_an_armed_line_with_its_source_and_an_automatic_card(self):
        pid = self.flow.idea("Borner bin/test", mode="orchestrated", source="boardmaster")
        (line,) = self.lines(pid)
        self.assertEqual((line["kind"], line["mode"], line["source"]), ("armed", "orchestrated", "boardmaster"))
        c = self.card(pid)
        self.assertEqual((c["source"], c["origin"]), ("boardmaster", "auto"))
        self.assertNotIn("source", self.lines(self.flow.idea("une idée du Directeur", mode="orchestrated"))[0])

    def test_a_source_off_the_orchestrated_path_or_unknown_is_invalid(self):
        for kw in ({"mode": "classic", "source": "boardmaster"}, {"mode": "orchestrated", "source": "fancy"}):
            with self.subTest(kw=kw):
                with self.assertRaises(FlowRefused) as e:
                    self.flow.idea("x", **kw)
                self.assertEqual(e.exception.kind, "invalid")
        self.assertEqual(self.inbox(), [])
        self.assertFalse((self.home / "memory/log/cards").exists())

    def test_ids_count_the_journals(self):
        self.assertEqual((self.flow.idea("a"), self.flow.idea("b"), self.flow.idea("c")), (f"{DAY}-d1", f"{DAY}-d2", f"{DAY}-d3"))

    def test_the_same_orchestrated_idea_twice_within_five_minutes_is_refused(self):
        self.flow.idea("x")
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("x")
        self.assertEqual(e.exception.kind, "conflict")
        self.assertEqual(len(list((self.home / "memory/log/cards").glob("*.jsonl"))), 1)

    def test_no_improve_refuses_without_a_journal(self):
        self.put("operating/NO_IMPROVE", "pause\n")
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("x")
        self.assertEqual(e.exception.kind, "conflict")
        self.assertFalse((self.home / "memory/log/cards").exists())

    def test_no_improve_arms_an_idea_of_an_inklyne_board_and_refuses_the_guildery_one(self):
        self.put("contexts/inklyne.json", {**TEMPO, "id": "inklyne", "status": "wired", "board": {"cards": "orchestrated"}})
        self.put("operating/NO_IMPROVE", "pause\n")
        (line,) = self.lines(self.flow.idea("x", context="inklyne"))
        self.assertEqual((line["kind"], line["context"]), ("armed", "inklyne"))
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("y")
        self.assertEqual(e.exception.kind, "conflict")
        self.assertEqual(len(list((self.home / "memory/log/cards").glob("*.jsonl"))), 1)


if __name__ == "__main__":
    unittest.main()


class Splitting(Case):
    """`idea(parent=)` arms a child card of an armed mother card and records it on the mother's journal (a méta card)."""

    def setUp(self):
        super().setUp()
        self.put("core/prompts/orchestrator.md", "# orchestrator\n")
        self.put("operating/workers.json", {"card_mode": "classic"})   # a child is orchestrated whatever the board's default
        self.arm()

    def lines(self, pid):
        return [json.loads(x) for x in (self.home / f"memory/log/cards/{pid}.jsonl").read_text().splitlines()]

    def refused(self, kind, **kw):
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea(**{"text": "sous-carte"} | kw)
        self.assertEqual(e.exception.kind, kind)

    def test_a_child_is_armed_with_its_parent_and_listed_on_the_mother(self):
        self.woke.clear()
        a, b = self.flow.idea("première", parent=ID), self.flow.idea("seconde", parent=ID)
        self.assertEqual((a, b), (f"{DAY}-d1", f"{DAY}-d2"))
        (line,) = self.lines(a)
        self.assertEqual((line["kind"], line["mode"], line["parent"], line["idea"]), ("armed", "orchestrated", ID, "première"))
        self.assertEqual([(e["from"], e["id"]) for e in self.lines(ID) if e["kind"] == "child"], [("engine", a), ("engine", b)])
        self.assertEqual((self.journal.journals()[ID].children, self.inbox(), self.woke), ((a, b), [], [1, 1]))

    def test_a_split_after_a_go_on_a_child_or_on_an_unknown_card_is_refused_and_arms_nothing(self):
        child = self.flow.idea("première", parent=ID)
        self.refused("conflict", parent=child)
        self.refused("conflict", parent="nope")
        self.go()
        self.refused("conflict", parent=ID)
        self.assertEqual(len(list((self.home / "memory/log/cards").glob("*.jsonl"))), 2)

    def test_a_sixth_child_is_refused_with_no_orphan_journal(self):
        for i in range(5):
            self.flow.idea(f"fille {i}", parent=ID)
        self.refused("conflict", parent=ID)
        self.assertEqual((len(self.journal.journals()[ID].children), len(list((self.home / "memory/log/cards").glob("*.jsonl")))), (5, 6))

    def test_a_parent_needs_the_orchestrated_path_and_improvement_not_paused(self):
        self.refused("invalid", parent=ID, context="tempo")
        self.refused("invalid", parent=ID, mode="classic")
        self.put("operating/NO_IMPROVE", "pause\n")
        self.refused("conflict", parent=ID)
        self.assertEqual(self.journal.journals()[ID].children, ())

    def mother(self):
        """The mother split in two children, a validation asked; returns the children."""
        a, b = self.flow.idea("première", parent=ID), self.flow.idea("seconde", parent=ID)
        self.write("ask", id="v1", text="valides-tu ?", options=[{"id": "a", "label": "valider"}, {"id": "b", "label": "refuser"}],
                   recommendation={"option": "a", "why": "w"}, validate=True)
        return a, b

    def land(self, child):
        self.frame(child)
        self.go(child)
        self.journal.build(child)
        self.put(f"memory/log/events/{DAY}.jsonl", json.dumps({"ts": ago(minutes=20), "kind": "land.ok", "slug": f"improve-{child}", "commits": ["x"], "checks": []}) + "\n")

    def test_a_mother_card_counts_its_delivered_children_and_takes_close_only(self):
        a, b = self.mother()
        c = self.card()
        self.assertEqual((c["stage"], c["why"], c.verdicts), ("building", "méta : 0/2 livrées", frozenset({"close"})))
        self.land(a)
        self.assertEqual(self.card()["why"], "méta : 1/2 livrées")
        self.write("answer", "director", pid=b, verdict="close")   # a closed child counts as done
        self.assertEqual((self.card()["stage"], self.card().step), ("validate", "validation"))

    def test_a_go_on_a_mother_to_validate_is_the_answer_alone_and_the_card_is_landed(self):
        a, b = self.mother()
        self.land(a)
        self.write("answer", "director", pid=b, verdict="close")
        self.flow.decide(ID, "go")
        (last,) = [e for e in self.lines(ID) if e["kind"] == "answer"]
        self.assertEqual(last["verdict"], "validate")
        self.assertFalse((self.home / f"runtime/land.valid/improve-{ID}").exists())
        c = self.card()
        self.assertEqual((c["stage"], c["why"], moment.parse(c["done_at"])), ("delivered", "livrée", moment.parse(last["at"])))

    def test_closing_a_mother_leaves_its_children_open(self):
        a, _ = self.mother()
        self.flow.decide(ID, "close")
        self.assertEqual((self.card()["stage"], self.card(a)["stage"]), ("closed", "dropped"))

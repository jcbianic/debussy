"""guildery.service.card_journal on a throwaway home: the writes, their guards, their files and events; a FakeGit for the worktree."""
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import card_log  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.card_journal import CardJournal, CardRefused  # noqa: E402
from guildery.service.custody import Custody  # noqa: E402
from guildery.service.switches import Switches  # noqa: E402
from tests.guildery.test_framing import CARD, doc, proposal  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
NOW = datetime(2026, 11, 4, 23, 30, 0, tzinfo=PARIS)   # 22:30 UTC: still the 4th in Paris, the 4th in UTC too
ID = "d1"


class FakeGit:
    def __init__(self):
        self.calls = []

    def worktree(self, path, rev, **kw):
        self.calls.append((path, rev, kw))
        return path


class Case(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="cardj-")).resolve()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.git = FakeGit()
        self.j = CardJournal(self.home, StateStore(self.home, clock=lambda: NOW), Settings.load(self.home, environ={}), self.git, clock=lambda: NOW)
        (self.home / "operating").mkdir(); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
        (self.home / "core/etc/improvement-themes.json").write_text(json.dumps({"themes": [{"id": "console", "label": "Console"}]}))

    def arm(self, cid=ID, mode="orchestrated", context=""):
        return self.j.record(cid, "armed", sender="engine", mode=mode, idea="une idée", context=context)

    def go(self, cid=ID):
        return self.j.record(cid, "answer", sender="director", verdict="go")

    def lines(self, cid=ID):
        return [json.loads(x) for x in (self.home / f"memory/log/cards/{cid}.jsonl").read_text().splitlines()]

    def events(self):
        f = self.home / "memory/log/events/2026-11-04.jsonl"
        return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []

    def refused(self, fn, *a, **kw) -> CardRefused:
        with self.assertRaises(CardRefused) as c:
            fn(*a, **kw)
        return c.exception

    def sample(self, name="shot.png", data=b"png"):
        p = self.home / "tmp-src" / name
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(data)
        return p


class Recording(Case):
    PHASES = ("cadrage", "conception", "plan", "implémentation", "revue", "preuves", "validation", "atterrissage")

    def test_armed_creates_the_journal_one_line_and_an_event(self):
        e = self.arm()
        self.assertEqual(self.lines(), [e])
        self.assertEqual((e["at"], e["from"], e["kind"], e["mode"]), ("2026-11-04T23:30:00+01:00", "engine", "armed", "orchestrated"))
        self.assertEqual(self.events(), [{"ts": "2026-11-04T23:30:00+01:00", "kind": "card.armed", "card": ID, "from": "engine", "mode": "orchestrated"}])

    def test_say_without_a_journal_is_unknown_and_a_classic_line_arms_nothing(self):
        self.assertEqual(self.refused(self.j.record, ID, "say", type="update", text="x").code, 1)
        self.assertEqual(self.refused(self.arm, mode="classic").code, 2)   # the only mode is orchestrated
        self.assertEqual(self.refused(self.j.record, ID, "say", type="update", text="x").code, 1)
        self.assertFalse((self.home / f"memory/log/cards/{ID}.jsonl").exists())

    def test_a_say_is_cleaned_and_logged(self):
        self.arm()
        e = self.j.record(ID, "say", type="plan", text="  hello \n")
        self.assertEqual(e["text"], "hello")
        self.assertEqual(self.events()[-1]["kind"], "card.say")
        self.assertEqual(self.events()[-1]["type"], "plan")

    def test_each_kind_has_its_writer(self):
        self.assertEqual(self.refused(self.j.record, ID, "armed", sender="orchestrator", mode="orchestrated", idea="i", context="").code, 2)
        self.arm()
        self.assertEqual(self.refused(self.j.record, ID, "answer", sender="orchestrator", verdict="go").code, 2)
        self.assertEqual(self.refused(self.j.record, ID, "say", sender="director", type="update", text="x").code, 2)
        self.assertEqual(len(self.lines()), 1)

    def test_an_invalid_line_is_refused_with_its_faults(self):
        self.arm()
        e = self.refused(self.j.record, ID, "say", type="chat", text="x")
        self.assertEqual((e.code, e.lines[0].split(":")[0]), (2, "type"))
        self.assertEqual(self.refused(self.j.record, "../x", "say", type="update", text="x").code, 2)
        self.assertEqual(len(self.lines()), 1)

    def test_no_improve_refuses_the_orchestrator_without_writing(self):
        self.arm()
        (self.home / "operating/NO_IMPROVE").write_text("on respire\n")
        e = self.refused(self.j.record, ID, "say", type="update", text="x")
        self.assertEqual((e.code, str(e)), (3, Switches(self.home, Settings.load(self.home, environ={})).refusal("NO_IMPROVE")))
        self.assertEqual(len(self.lines()), 1)
        self.assertEqual(len(self.j.thread(ID)), 1)   # reading goes on

    def test_no_improve_lets_an_inklyne_card_take_the_orchestrators_say_agent_and_ask_lines(self):
        self.arm(context="inklyne")
        (self.home / "operating/NO_IMPROVE").write_text("on respire\n")
        self.j.record(ID, "say", type="update", text="x")
        self.j.record(ID, "agent", role="implementer", state="start")
        q = self.j.record(ID, "ask", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], recommendation={"option": "a", "why": "w"}, validate=False)
        self.assertEqual([x["kind"] for x in self.lines()], ["armed", "say", "agent", "ask"])
        self.assertEqual(q["id"], "q1")

    def test_no_improve_refuses_an_unknown_card_with_3_and_writes_nothing(self):
        (self.home / "operating/NO_IMPROVE").write_text("on respire\n")
        e = self.refused(self.j.record, "zz", "say", type="update", text="x")
        self.assertEqual(e.code, 3)
        self.assertFalse((self.home / "memory/log/cards/zz.jsonl").exists())

    def test_no_improve_refuses_a_card_whose_context_is_doubtful_like_the_guildery_s(self):
        self.arm(context="Inklyne!")
        (self.home / "operating/NO_IMPROVE").write_text("on respire\n")
        self.assertEqual(self.refused(self.j.record, ID, "say", type="update", text="x").code, 3)
        self.assertEqual(len(self.lines()), 1)

    def test_ask_gets_a_free_question_id_and_a_closed_card_refuses_it(self):
        self.arm()
        q = dict(text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], recommendation={"option": "a", "why": "w"}, validate=False)
        self.assertEqual(self.j.record(ID, "ask", **q)["id"], "q1")
        self.assertEqual(self.j.record(ID, "ask", **q)["id"], "q2")
        self.j.record(ID, "answer", sender="director", verdict="close")
        self.assertEqual(self.refused(self.j.record, ID, "ask", **q).code, 3)
        self.j.record(ID, "say", type="update", text="still free")   # say stays open on a closed card

    def test_a_run_line_is_the_engines_and_logged(self):
        self.arm()
        e = self.j.record(ID, "run", sender="engine", event="held", run="r2", why="pool plein")
        self.assertEqual((e["from"], e["kind"], e["event"], e["run"], e["why"]), ("engine", "run", "held", "r2", "pool plein"))
        self.assertEqual(self.lines()[-1], e)
        self.assertEqual(self.events()[-1], {"ts": "2026-11-04T23:30:00+01:00", "kind": "card.run", "card": ID, "from": "engine", "event": "held", "run": "r2"})
        self.assertEqual(self.refused(self.j.record, ID, "run", event="start").code, 2)   # the orchestrator may not write a run
        self.assertEqual(self.refused(self.j.record, ID, "run", sender="engine", event="stop").code, 2)
        self.assertEqual(len(self.lines()), 2)
        self.assertEqual([x["kind"] for x in self.j.thread(ID)], ["armed", "run"])   # and the thread carries it

    def test_run_needs_an_armed_card_and_no_switch_holds_the_engine(self):
        self.assertEqual(self.refused(self.j.record, ID, "run", sender="engine", event="start").code, 1)
        self.arm("d2")
        (self.home / "operating/NO_IMPROVE").write_text("on respire\n")
        self.j.record("d2", "run", sender="engine", event="start")   # NO_IMPROVE holds the orchestrator, not the engine
        self.assertEqual(self.refused(self.j.record, "d2", "agent", role="po", state="start").code, 3)

    def test_agent_and_check_lines_are_the_orchestrators_and_logged(self):
        self.arm()
        a = self.j.record(ID, "agent", role="implementer", state="end", cost_usd=1.25, note=" slice 1 ")
        self.assertEqual((a["role"], a["state"], a["cost_usd"], a["note"]), ("implementer", "end", 1.25, "slice 1"))
        c = self.j.record(ID, "check", what="tests", ok=False, text="2 failed")
        self.assertEqual(self.events()[-2:], [
            {"ts": "2026-11-04T23:30:00+01:00", "kind": "card.agent", "card": ID, "from": "orchestrator", "role": "implementer", "state": "end"},
            {"ts": "2026-11-04T23:30:00+01:00", "kind": "card.check", "card": ID, "from": "orchestrator", "what": "tests", "ok": False}])
        self.assertEqual(self.lines()[1:], [a, c])
        self.assertEqual(self.refused(self.j.record, ID, "agent", sender="engine", role="po", state="start").code, 2)
        self.assertEqual(self.refused(self.j.record, ID, "agent", role="boss", state="start").code, 2)
        self.assertEqual(self.refused(self.j.record, ID, "check", what="tests", ok="yes", text="x").code, 2)
        self.assertEqual(len(self.lines()), 3)

    def test_a_new_phase_must_be_in_the_closed_list(self):
        self.arm()
        for label in ("cadrage", "conception", "plan", "implémentation", "revue", "preuves", "validation", "atterrissage"):
            self.assertEqual(self.j.record(ID, "phase", label=f" {label} ")["label"], label)
        e = self.refused(self.j.record, ID, "phase", label="truc")
        self.assertEqual(e.code, 2)
        self.assertEqual(e.lines, (f"label: one of {'|'.join(self.PHASES)}",))
        self.assertEqual(self.refused(self.j.record, ID, "phase", label="Plan").code, 2)
        self.assertEqual(self.refused(self.j.record, ID, "phase", label="").code, 2)
        self.assertEqual(len(self.lines()), 9)
        self.assertEqual(self.j.journals()[ID].phase, "atterrissage")

    def test_an_old_journal_with_a_free_phase_still_reads(self):
        self.arm()
        with open(self.home / f"memory/log/cards/{ID}.jsonl", "a") as f:
            f.write(json.dumps({"at": "2026-11-04T23:31:00+01:00", "from": "orchestrator", "kind": "phase", "label": "truc"}) + "\n")
        self.assertEqual(self.j.journals()[ID].phase, "truc")
        self.assertEqual(self.j.thread(ID)[-1]["label"], "truc")

    def test_a_design_question_carries_its_topic_in_the_line_and_the_event(self):
        self.arm()
        q = dict(text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], recommendation={"option": "a", "why": "w"}, validate=False)
        self.assertEqual(self.j.record(ID, "ask", topic="conception", **q)["topic"], "conception")
        self.assertEqual(self.lines()[-1]["topic"], "conception")
        self.assertEqual(self.events()[-1]["topic"], "conception")
        self.assertEqual(self.refused(self.j.record, ID, "ask", topic="autre", **q).code, 2)
        self.assertNotIn("topic", self.j.record(ID, "ask", **q))

    def test_the_directors_answer_must_name_an_open_question_and_a_closed_card_takes_none(self):
        self.arm()
        q = dict(text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], recommendation={"option": "a", "why": "w"}, validate=False)
        self.j.record(ID, "ask", **q)
        self.j.record(ID, "answer", sender="director", question="q1", option="a")
        self.assertEqual(self.refused(self.j.record, ID, "answer", sender="director", question="q1", option="b").code, 3)   # answered
        self.assertEqual(self.refused(self.j.record, ID, "answer", sender="director", question="q9", option="b").code, 3)    # unknown
        self.assertEqual(self.j.record(ID, "answer", sender="director", text="fais plutôt ainsi")["text"], "fais plutôt ainsi")   # his own message
        self.assertEqual(self.refused(self.j.record, ID, "answer", sender="director").code, 2)   # nothing to say
        self.j.record(ID, "answer", sender="director", verdict="close")
        self.assertEqual(self.refused(self.j.record, ID, "answer", sender="director", text="encore").code, 3)


class Splitting(Case):
    def child(self, n):
        return self.j.record(ID, "child", sender="engine", id=f"2026-11-06-d{n}")

    def test_a_child_line_is_the_engines_and_logged_with_its_id(self):
        self.arm()
        e = self.child(1)
        self.assertEqual((e["from"], e["kind"], e["id"]), ("engine", "child", "2026-11-06-d1"))
        self.assertEqual(self.lines()[-1], e)
        self.assertEqual(self.events()[-1], {"ts": "2026-11-04T23:30:00+01:00", "kind": "card.child", "card": ID, "from": "engine", "id": "2026-11-06-d1"})
        self.assertEqual(self.j.journals()[ID].children, ("2026-11-06-d1",))

    def test_the_orchestrator_does_not_write_a_child_line(self):
        self.arm()
        self.assertEqual(self.refused(self.j.record, ID, "child", id="2026-11-06-d1").code, 2)
        self.assertEqual(len(self.lines()), 1)

    def test_a_sixth_child_a_child_card_and_a_card_after_its_go_are_refused(self):
        self.arm()
        for n in range(1, 6):
            self.child(n)
        self.assertEqual(self.refused(self.child, 6).code, 3)
        self.assertEqual(len(self.lines()), 6)
        self.arm("d2")
        self.go("d2")
        self.assertEqual(self.refused(self.j.record, "d2", "child", sender="engine", id="x1").code, 3)

    def test_a_mother_asks_for_its_validation_without_go_nor_proof(self):
        self.arm()
        self.child(1)
        self.j.record(ID, "ask", sender="orchestrator", validate=True, text="valides-tu ?", options=[{"id": "a", "label": "Valider"}, {"id": "b", "label": "Refuser"}],
                      recommendation={"option": "a", "why": "w"})
        self.assertTrue(self.j.journals()[ID].validating)


class Framing(Case):
    def test_frame_writes_the_proposal_in_place_and_the_line(self):
        self.arm()
        p = self.j.frame(ID, doc(proposal(id=ID, questions=[{"id": "portee", "text": "?", "options": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                                                          "recommendation": {"option": "a", "why": "w"}}])))
        self.assertEqual(p, self.home / f"memory/log/proposals/{ID}.json")
        written = json.loads(p.read_text())
        self.assertEqual((written["framed_at"], written["source"], written["proposals"][0]["id"]), ("2026-11-04", "director", ID))
        last = self.lines()[-1]
        self.assertEqual((last["kind"], last["file"], last["title"], last["questions"]), ("frame", f"memory/log/proposals/{ID}.json", "Show the journal", ["portee"]))
        self.j.frame(ID, doc(proposal(id=ID, title="Second")))   # in place the second time
        self.assertEqual(json.loads(p.read_text())["proposals"][0]["title"], "Second")
        self.assertEqual(len(list((self.home / "memory/log/proposals").glob("*"))), 1)
        self.assertEqual([e["kind"] for e in self.events()].count("card.frame"), 2)

    def test_a_faulty_document_writes_nothing(self):
        self.arm()
        e = self.refused(self.j.frame, ID, doc(proposal(id=ID, theme="nope", size="XL")))
        self.assertEqual(e.code, 2)
        self.assertEqual(sorted(e.lines), ["size: one of S|M|L", "theme: not a known theme"])
        self.assertFalse((self.home / "memory/log/proposals").exists())
        self.assertEqual(len(self.lines()), 1)

    def test_frame_after_a_go_is_refused(self):
        self.arm()
        self.go()
        self.assertEqual(self.refused(self.j.frame, ID, doc(proposal(id=ID))).code, 3)
        self.assertFalse((self.home / "memory/log/proposals").exists())


class Building(Case):
    def test_build_needs_a_go_then_makes_the_worktree(self):
        self.arm()
        self.assertEqual(self.refused(self.j.build, ID).code, 3)
        self.assertEqual(self.git.calls, [])
        self.go()
        path = self.j.build(ID)
        self.assertEqual(path, self.home / ".worktrees/improve-d1")
        self.assertEqual(self.git.calls, [(path, "improve-d1", {"branch": True, "base": "main"})])
        self.assertEqual(self.lines()[-1]["worktree"], ".worktrees/improve-d1")

    def test_a_git_failure_is_unavailable_and_writes_no_line(self):
        from guildery.repository.git import GitError
        self.arm()
        self.go()
        self.git.worktree = lambda *a, **k: (_ for _ in ()).throw(GitError("boom"))
        self.assertEqual(self.refused(self.j.build, ID).code, 4)
        self.assertEqual(len(self.lines()), 2)


class BuildingAContextCard(Case):
    """A card of a wired production context is built in the product's checkout (INKLYNE_DIR), from origin/<pr_target>, fetch only."""

    def sh(self, cwd, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    def setUp(self):
        super().setUp()
        self.origin, self.clone = self.home / "origin.git", self.home / "inklyne"
        self.sh(self.home, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.sh(self.home, "clone", "-q", str(self.origin), str(self.clone))
        self.sh(self.clone, "commit", "-q", "--allow-empty", "-m", "start")
        self.sh(self.clone, "push", "-q", "origin", "HEAD:main", "HEAD:release/x")
        self.sh(self.clone, "commit", "-q", "--allow-empty", "-m", "later on main")   # the clone's own HEAD is not the release
        (self.home / "contexts").mkdir()
        self.context({"id": "inklyne", "status": "wired", "branches": {"tag": "g2", "pr_target": "release/x"}})

    def context(self, doc):
        (self.home / "contexts/inklyne.json").write_text(json.dumps(doc))

    def journal(self, inklyne=None):
        env = {"INSTANCE_DIR": str(self.home), "INKLYNE_DIR": str(self.clone) if inklyne is None else inklyne}
        self.j = CardJournal(self.home, StateStore(self.home, clock=lambda: NOW), Settings.load(self.home, environ=env), self.git,
                             clock=lambda: NOW, environ=env)

    def ready(self):
        self.j.record(ID, "armed", sender="engine", mode="orchestrated", idea="une idée", context="inklyne")
        self.j.frame(ID, doc(proposal(id=ID)))
        self.go()

    def test_the_worktree_is_in_the_product_checkout_on_a_g2_branch_from_the_release(self):
        self.journal()
        self.ready()
        path = self.j.build(ID)
        self.assertEqual(path, self.clone / ".worktrees/d1-g2-show-the-journal")
        self.assertEqual(self.sh(path, "branch", "--show-current"), "d1-g2-show-the-journal")
        self.assertEqual(self.sh(path, "rev-parse", "HEAD"), self.sh(self.clone, "rev-parse", "origin/release/x"))
        self.assertEqual(self.git.calls, [])   # nothing in the home
        self.assertEqual(self.sh(self.origin, "for-each-ref", "--format=%(refname:short)", "refs/heads").split(), ["main", "release/x"])   # nothing pushed
        last = self.lines()[-1]
        self.assertEqual((last["kind"], last["branch"], last["worktree"]), ("build", "d1-g2-show-the-journal", str(path)))

    def test_an_unwired_context_or_one_without_tag_or_target_refuses_and_writes_no_line(self):
        self.journal()
        self.ready()
        for doc_ in ({"status": "declared-not-wired", "branches": {"tag": "g2", "pr_target": "release/x"}},
                     {"status": "wired", "branches": {"pr_target": "release/x"}}, {"status": "wired", "branches": {"tag": "g2"}}):
            self.context(doc_)
            self.assertEqual(self.refused(self.j.build, ID).code, 3)
        self.assertEqual([l["kind"] for l in self.lines()], ["armed", "frame", "answer"])
        self.assertFalse((self.clone / ".worktrees").exists())

    def test_no_product_checkout_is_unavailable_and_writes_no_line(self):
        self.journal(inklyne="")
        self.ready()
        self.assertEqual(self.refused(self.j.build, ID).code, 4)
        self.journal(inklyne=str(self.home / "absent"))
        self.assertEqual(self.refused(self.j.build, ID).code, 4)
        self.assertEqual(len(self.lines()), 3)

    def test_a_self_card_is_unchanged_whatever_the_product_settings(self):
        self.journal()
        self.arm()
        self.go()
        self.assertEqual(self.j.build(ID), self.home / ".worktrees/improve-d1")
        self.assertEqual(self.git.calls, [(self.home / ".worktrees/improve-d1", "improve-d1", {"branch": True, "base": "main"})])


class Proofs(Case):
    def test_a_note_is_improve_id_md_and_a_png_carries_its_name(self):
        self.arm()
        self.assertEqual(self.refused(self.j.proof, ID, self.sample("n.md", b"note"), note=True).code, 3)   # no Go yet
        self.go()
        note = self.j.proof(ID, self.sample("n.md", b"note"), note=True, caption="  la note ")
        self.assertEqual((note, note.read_bytes()), (self.home / "bridge/review/improve-d1.md", b"note"))
        png = self.j.proof(ID, self.sample("Écran Avant 1.PNG", b"\x89"))
        self.assertEqual(png.name, "improve-d1-cran-avant-1.png")
        self.assertEqual(png.read_bytes(), b"\x89")
        l = self.lines()
        self.assertEqual((l[-2]["note"], l[-2]["caption"], l[-1]["note"], l[-1]["file"]), (True, "la note", False, "bridge/review/improve-d1-cran-avant-1.png"))
        self.assertEqual(self.j.journals()[ID].proofs, 2)

    def test_a_proto_screen_is_no_proof_so_a_validation_request_is_refused(self):
        self.arm()
        self.go()
        dest = self.j.proof(ID, self.sample("proto-a.png"))
        self.assertEqual(dest.name, "improve-d1-proto-a.png")
        self.assertEqual(self.j.journals()[ID].proofs, 0)
        e = self.refused(self.j.record, ID, "ask", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                         recommendation={"option": "a", "why": "w"}, validate=True)
        self.assertEqual((e.code, str(e)), (3, "pas de preuve déposée depuis le Go"))

    def test_invalid_proofs(self):
        self.arm()
        self.go()
        self.assertEqual(self.refused(self.j.proof, ID, self.sample("a.exe")).code, 2)
        self.assertEqual(self.refused(self.j.proof, ID, self.sample("a.png"), note=True).code, 2)
        self.assertEqual(self.refused(self.j.proof, ID, self.home / "absent.png").code, 2)
        self.assertFalse((self.home / "bridge/review").exists())
        self.assertEqual(len(self.lines()), 2)

    def test_ready_needs_the_note_when_the_framing_asks_a_proof(self):
        self.arm()
        self.j.frame(ID, doc(proposal(id=ID)))   # proof types: smoke
        self.go()
        self.j.build(ID)
        e = self.refused(self.j.record, ID, "ready")
        self.assertEqual((e.code, str(e)), (3, "preuve manquante"))
        self.j.proof(ID, self.sample("n.md"), note=True)
        self.j.record(ID, "ready")
        self.assertTrue(self.j.journals()[ID].ready)

    def test_ready_needs_a_build_and_no_proof_when_the_framing_does_not_ask(self):
        self.arm()
        self.j.frame(ID, doc(proposal(id=ID, kind="process", proof=None)))
        self.go()
        self.assertEqual(str(self.refused(self.j.record, ID, "ready")), "pas de build depuis le Go")
        self.j.build(ID)
        self.j.record(ID, "ready")

    def test_delivered_needs_ready_once_and_logs_the_delivered_event(self):
        self.arm()
        self.j.frame(ID, doc(proposal(id=ID, kind="process", proof=None)))
        self.go()
        self.j.build(ID)
        self.assertIn("pas prête", str(self.refused(self.j.record, ID, "delivered")))   # built, not ready: nothing delivers
        self.j.record(ID, "ready")
        e = self.j.record(ID, "delivered", ref="abc1234")
        self.assertEqual((e["kind"], e["ref"]), ("delivered", "abc1234"))
        self.assertIn("déjà livrée", str(self.refused(self.j.record, ID, "delivered")))
        ev = [x for x in self.events() if x["kind"] == "card.delivered"]
        self.assertEqual([(x["card"], x["slug"], x["ref"]) for x in ev], [(ID, f"improve-{ID}", "abc1234")])   # slug: what the readers group by
        self.assertEqual([x for x in self.events() if x["kind"] == "land.ok"], [])                              # the old lander's event is not written
        self.assertTrue(card_log.fold(self.j.thread(ID)).delivered)


NOTE = dict(text="le run tourne en rond depuis 20 min", topic="flag")


class SupervisorNotes(Case):
    """A `note` is the taskmaster's: signed by the journal from the calling session (the signer), never by the caller."""

    def signed(self, by="boardmaster"):
        seen = []
        self.j = CardJournal(self.home, StateStore(self.home, clock=lambda: NOW), Settings.load(self.home, environ={}), self.git,
                             clock=lambda: NOW, signer=lambda cid: seen.append(cid) or by)
        return seen

    def test_a_signed_note_is_written_by_the_taskmaster_with_the_signers_name_and_logged(self):
        self.arm()
        seen = self.signed("tm-self-1")
        e = self.j.record(ID, "note", sender="taskmaster", episode="e-1", **NOTE)
        self.assertEqual(seen, [ID])
        self.assertEqual((e["from"], e["kind"], e["by"], e["topic"], e["episode"]), ("taskmaster", "note", "tm-self-1", "flag", "e-1"))
        self.assertEqual(self.lines()[-1], e)
        self.assertEqual(self.events()[-1], {"ts": "2026-11-04T23:30:00+01:00", "kind": "card.note", "card": ID, "from": "taskmaster",
                                             "topic": "flag", "by": "tm-self-1"})

    def test_a_note_moves_nothing_of_the_cards_state(self):
        self.arm()
        self.j.record(ID, "ask", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                      recommendation={"option": "a", "why": "w"}, validate=False)
        before = self.j.journals()[ID]
        self.signed()
        self.j.record(ID, "note", sender="taskmaster", **NOTE)
        self.assertEqual(self.j.journals()[ID], before)

    def test_only_the_taskmaster_writes_a_note_and_never_signs_it_itself(self):
        self.arm()
        self.signed()
        self.assertEqual(self.refused(self.j.record, ID, "note", sender="orchestrator", **NOTE).code, 2)
        self.assertEqual(self.refused(self.j.record, ID, "note", **NOTE).code, 2)
        self.assertEqual(self.refused(self.j.record, ID, "say", sender="taskmaster", type="update", text="x").code, 2)
        e = self.refused(self.j.record, ID, "note", sender="taskmaster", by="tm-self-9", **NOTE)
        self.assertEqual((e.code, e.lines), (2, ("by: set by the journal from the calling session",)))
        self.assertEqual(len(self.lines()), 1)

    def test_no_signer_or_a_refusing_one_is_3_and_writes_nothing(self):
        self.arm()
        self.assertEqual(self.refused(self.j.record, ID, "note", sender="taskmaster", **NOTE).code, 3)   # the default: no signer
        self.signed(None)
        self.assertEqual(self.refused(self.j.record, ID, "note", sender="taskmaster", **NOTE).code, 3)   # outside custody
        self.assertEqual(len(self.lines()), 1)

    def test_no_improve_still_refuses_a_note_on_an_inklyne_card(self):
        self.arm(context="inklyne")
        self.signed()
        (self.home / "operating/NO_IMPROVE").write_text("on respire\n")
        self.assertEqual(self.refused(self.j.record, ID, "note", sender="taskmaster", **NOTE).code, 3)
        self.assertEqual(len(self.lines()), 1)

    def test_a_closed_card_and_no_improve_refuse_a_note(self):
        self.arm()
        self.signed()
        (self.home / "operating/NO_IMPROVE").write_text("on respire\n")
        e = self.refused(self.j.record, ID, "note", sender="taskmaster", **NOTE)
        self.assertEqual((e.code, str(e)), (3, Switches(self.home, Settings.load(self.home, environ={})).refusal("NO_IMPROVE")))
        (self.home / "operating/NO_IMPROVE").unlink()
        self.go()
        self.j.record(ID, "answer", sender="director", verdict="close")
        self.assertEqual(str(self.refused(self.j.record, ID, "note", sender="taskmaster", **NOTE)), "carte fermée")
        self.assertEqual([x["kind"] for x in self.lines()], ["armed", "answer", "answer"])

    def test_an_invalid_note_is_2_with_its_faults(self):
        self.arm()
        self.signed()
        e = self.refused(self.j.record, ID, "note", sender="taskmaster", text="x", topic="chat")
        self.assertEqual((e.code, e.lines), (2, ("topic: one of flag|diagnosis|act|escalated",)))


class SessionSigner(unittest.TestCase):
    """CardJournal.for_tree signs a note from the calling session's record: runtime/sessions/<GUILDERY_SESSION_ID>.json."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="cardj-")).resolve()
        self.addCleanup(shutil.rmtree, self.home, True)
        boot = CardJournal.for_tree(self.home, {"GUILDERY_HOME": str(self.home)})
        boot.record(ID, "armed", sender="engine", mode="orchestrated", idea="une idée", context="")

    def session(self, sid, role):
        (self.home / "runtime/sessions").mkdir(parents=True, exist_ok=True)
        (self.home / f"runtime/sessions/{sid}.json").write_text(json.dumps({"id": sid, "role": role}))

    def note(self, sid=None):
        env = {"GUILDERY_HOME": str(self.home)} | ({"GUILDERY_SESSION_ID": sid} if sid is not None else {})
        return CardJournal.for_tree(self.home, env).record(ID, "note", sender="taskmaster", **NOTE)

    def code(self, sid=None):
        with self.assertRaises(CardRefused) as c:
            self.note(sid)
        return c.exception.code

    def test_the_board_master_signs_boardmaster(self):
        self.session("bm-1", "boardmaster")
        self.assertEqual(self.note("bm-1")["by"], "boardmaster")

    def test_the_inklyne_board_master_signs_its_own_role(self):
        self.session("bm-2", "boardmaster-inklyne")
        self.assertEqual(self.note("bm-2")["by"], "boardmaster-inklyne")

    def test_no_session_an_unknown_one_or_another_role_is_refused(self):
        self.session("card-d1-1", "card-d1")
        self.session("tm-1", "tm-self-1")   # a task-master, no registry yet: the card is in no custody
        for sid in (None, "", "nope", "../x", "card-d1-1", "tm-1"):
            self.assertEqual(self.code(sid), 3, sid)

    def custody(self, *verdicts):
        """Settle the custody registry with the card given a Go, then `verdicts`."""
        at = "2026-11-05T10:00:00+01:00"
        lines = [{"at": at, "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "i", "context": ""}]
        lines += [{"at": at, "from": "director", "kind": "answer", "verdict": v} for v in ("go", *verdicts)]
        Custody(self.home, StateStore(self.home)).settle({ID: card_log.fold(lines)}, [])

    def test_the_task_master_holding_the_card_signs_with_its_instance(self):
        self.custody()
        self.session("tm-1", "tm-self-1")
        self.session("tm-2", "tm-self-2")
        self.assertEqual(self.note("tm-1")["by"], "tm-self-1")
        self.assertEqual(self.code("tm-2"), 3)

    def test_once_the_cards_slot_ended_its_task_master_may_not_sign(self):
        self.custody()
        self.custody("close")
        self.session("tm-1", "tm-self-1")
        self.assertEqual(self.code("tm-1"), 3)


class Reading(Case):
    def test_concurrent_records_write_whole_lines(self):
        self.arm()
        ts = [threading.Thread(target=lambda n=n: [self.j.record(ID, "say", type="update", text=f"{n}-{i}" + "é" * 2000) for i in range(10)]) for n in range(4)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(len(self.lines()), 41)
        self.assertEqual(len(self.j.thread(ID)), 41)

    def test_journals_fold_all_and_skip_a_cut_line(self):
        self.arm()
        self.go()
        (self.home / "memory/log/cards/d2.jsonl").write_text('{"at": "2026-11-04T10:00:00+01:00", "from": "engine", "kind": "armed", "mode": "classic", "idea": "i", "context": ""}\n')
        (self.home / "memory/log/cards/d3.jsonl").write_text('{"at": "2026-11-04T10:00:00+01:00", "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "i", "context": ""}\n{"at": "2026')
        (self.home / "memory/log/cards/none.jsonl").write_text("garbage\n")
        js = self.j.journals()
        self.assertEqual(sorted(js), ["d1", "d3"])   # an old classic line is a fault: that file arms no card
        self.assertEqual((js["d1"].verdict, js["d3"].mode), ("go", "orchestrated"))
        self.go("d3")
        self.assertEqual(self.j.journals()["d3"].verdict, "go")   # the cache sees the file change

    def test_thread_needs_an_armed_card(self):
        self.assertEqual(self.refused(self.j.thread, ID).code, 1)



class SupervisorCaller(Case):
    """An `answer` is the Director's: a supervisor's session (GUILDERY_SESSION_ID naming a tm-*, boardmaster or dispatch-* record)
    never writes one. The environment is passed explicitly."""

    def journal(self, sid):
        rec = self.home / "runtime/sessions" / f"{sid}.json"
        rec.parent.mkdir(parents=True, exist_ok=True)
        rec.write_text(json.dumps({"id": sid, "role": {"S-tm": "tm-self-1", "S-bm": "boardmaster", "S-card": "card-x"}[sid]}))
        return CardJournal(self.home, StateStore(self.home, clock=lambda: NOW), Settings.load(self.home, environ={}), self.git,
                           clock=lambda: NOW, environ={"GUILDERY_SESSION_ID": sid})

    def test_a_supervisor_cannot_answer_for_the_director(self):
        self.arm()
        for sid in ("S-tm", "S-bm"):
            with self.subTest(sid=sid), self.assertRaises(CardRefused) as caught:
                self.journal(sid).record(ID, "answer", sender="director", verdict="go")
            self.assertEqual(caught.exception.code, 3)
        self.assertEqual([e["kind"] for e in self.j.thread(ID)], ["armed"])

    def test_a_card_session_still_writes_its_own_lines(self):
        self.arm()
        self.go()
        self.journal("S-card").record(ID, "say", type="update", text="ça avance")
        self.assertEqual([e["kind"] for e in self.j.thread(ID)], ["armed", "answer", "say"])

if __name__ == "__main__":
    unittest.main()

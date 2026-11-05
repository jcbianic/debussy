"""guildery.service.card_journal on a throwaway home: the writes, their guards, their files and events; a FakeGit for the worktree."""
import json
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.card_journal import CardJournal, CardRefused  # noqa: E402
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
        (self.home / "operating").mkdir()
        (self.home / "operating/improvement-themes.json").write_text(json.dumps({"themes": [{"id": "console", "label": "Console"}]}))

    def arm(self, cid=ID, mode="orchestrated"):
        return self.j.record(cid, "armed", sender="engine", mode=mode, idea="une idée", context="")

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
    def test_armed_creates_the_journal_one_line_and_an_event(self):
        e = self.arm()
        self.assertEqual(self.lines(), [e])
        self.assertEqual((e["at"], e["from"], e["kind"], e["mode"]), ("2026-11-04T23:30:00+01:00", "engine", "armed", "orchestrated"))
        self.assertEqual(self.events(), [{"ts": "2026-11-04T23:30:00+01:00", "kind": "card.armed", "card": ID, "from": "engine", "mode": "orchestrated"}])

    def test_say_without_a_journal_is_unknown_and_a_classic_card_refuses(self):
        self.assertEqual(self.refused(self.j.record, ID, "say", type="update", text="x").code, 1)
        self.arm(mode="classic")
        e = self.refused(self.j.record, ID, "say", type="update", text="x")
        self.assertEqual((e.code, str(e)), (3, "carte en mode classic : pas d'orchestrateur"))
        self.assertEqual(len(self.lines()), 1)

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

    def test_ask_gets_a_free_question_id_and_a_closed_card_refuses_it(self):
        self.arm()
        q = dict(text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], recommendation={"option": "a", "why": "w"}, validate=False)
        self.assertEqual(self.j.record(ID, "ask", **q)["id"], "q1")
        self.assertEqual(self.j.record(ID, "ask", **q)["id"], "q2")
        self.j.record(ID, "answer", sender="director", verdict="close")
        self.assertEqual(self.refused(self.j.record, ID, "ask", **q).code, 3)
        self.j.record(ID, "say", type="update", text="still free")   # say stays open on a closed card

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
        self.arm("d2", "classic")
        self.go()
        (self.home / "memory/log/cards/d3.jsonl").write_text('{"at": "2026-11-04T10:00:00+01:00", "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "i", "context": ""}\n{"at": "2026')
        (self.home / "memory/log/cards/none.jsonl").write_text("garbage\n")
        js = self.j.journals()
        self.assertEqual(sorted(js), ["d1", "d2", "d3"])
        self.assertEqual((js["d1"].verdict, js["d2"].mode, js["d3"].mode), ("go", "classic", "orchestrated"))
        self.go("d3")
        self.assertEqual(self.j.journals()["d3"].verdict, "go")   # the cache sees the file change

    def test_thread_needs_an_orchestrated_card(self):
        self.assertEqual(self.refused(self.j.thread, ID).code, 1)
        self.arm(mode="classic")
        self.assertEqual(self.refused(self.j.thread, ID).code, 3)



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

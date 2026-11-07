"""service/identities: Identities on a real Sessions, a real StateStore in a throwaway home, the FakeAgent the only double
(docs/operating/session-module.md § 11.2, the scenarios of slice 1: I1-I20). The fixture is test_sessions' Case."""
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.settings import Settings  # noqa: E402
from guildery.service.identities import Charter, Identities  # noqa: E402
from guildery.service.sessions import SessionError  # noqa: E402
from tests.guildery.test_sessions import CONF, NOW, POLICY, Case  # noqa: E402

CARD = Charter(cwd="/h", items=("proposal-d1",), dept="ops", run_budget_usd=20)


class Ids(Case):
    environ: dict = {}

    def build(self, conf: str = CONF, policy=POLICY):
        super().build(conf, policy)
        settings = Settings.load(self.home, {}, now=NOW.timestamp())
        self.ids = Identities(self.svc, self.store, settings, home=self.home, clock=lambda: self.now, environ=self.environ)

    def ident(self, name, closed=False):
        p = self.home / "memory/log/identities" / ("closed" if closed else "") / f"{name}.json"
        return json.loads(p.read_text()) if p.exists() else None

    def started(self, name="card-d1", text="P", **kw):
        sent = self.ids.send(name, text, charter=kw.pop("charter", CARD), **kw)
        self.assertEqual(sent.outcome, "started", sent)
        return sent

    def idle(self, name="card-d1"):
        """An identity whose first run ran and ended, its transcript known (a resume is a real one)."""
        sent = self.started(name)
        self.agent.progress(sent.run, cost_est=0.1, transcript=f"/t/{sent.run}.jsonl")
        self.agent.finish(sent.run, result="ok", cost=0.1)
        self.svc.wait(sent.run)
        return sent

    def code(self, call):
        with self.assertRaises(SessionError) as c:
            call()
        return c.exception.code, c.exception.cause

    def events(self, kind):
        d = self.home / "memory/log/events"
        return [e for f in sorted(d.glob("*.jsonl")) for e in map(json.loads, f.read_text().splitlines()) if e["kind"] == kind] if d.is_dir() else []

    def queued(self, session):
        return sorted((self.home / "runtime/tell" / session).glob("*.md"))

    def written(self):
        """Every file the module may write: the identity files, the inboxes, the queues."""
        return sorted(str(p) for d in ("memory/log/identities", "runtime/identities", "runtime/tell")
                      for p in (self.home / d).rglob("*") if p.is_file() and p.suffix != ".lock")


class Send(Ids):
    def test_i1_a_first_send_with_a_charter_starts_the_identity(self):
        sent = self.started(text="Run the card")
        rec = self.record(sent.run)
        self.assertEqual((rec["role"], rec["identity"], rec["scope"], rec["budget_usd"], rec["cwd"]),
                         ("card-d1", "card-d1", {"items": ["proposal-d1"], "dept": "ops"}, 20, "/h"))
        doc = self.ident("card-d1")
        self.assertEqual((doc["state"], doc["charter"]["items"], doc["adopted"]), ("open", ["proposal-d1"], False))
        launch, resumes = self.agent.launches[-1]
        self.assertIsNone(resumes)
        self.assertEqual(launch.prompt_file.read_text(), "Run the card\n")
        v = self.ids.read("card-d1")
        self.assertEqual((v.state, v.activity, v.runs, v.generation, v.pending), ("open", "running", 1, 1, 0))

    def test_i2_no_charter_no_run_is_unknown_and_writes_nothing(self):
        self.assertEqual(self.code(lambda: self.ids.send("card-d2", "x"))[0], 1)
        self.assertEqual(self.written(), [])

    def test_i3_a_run_of_before_the_module_is_adopted_and_resumed(self):
        self.put("runtime/sessions/old.json", {"id": "old", "role": "card-d3", "agent": "claude", "status": "done", "session": "S3",
                                               "started_at": "2026-11-02T09:00:00+01:00", "scope": {"items": ["proposal-d3"]}, "cwd": "/h",
                                               "transcript": "/t/S3.jsonl", "cost_usd": 1.5, "result": "fini"})
        v = self.ids.read("card-d3")
        self.assertEqual((v.adopted, v.state, v.activity, v.cost_usd, v.result, v.session), (True, "open", "idle", 1.5, "fini", "S3"))
        self.assertEqual(self.written(), [])
        sent = self.ids.send("card-d3", "x")
        self.assertEqual(sent.outcome, "resumed")
        self.assertEqual(self.agent.launches[-1][1], "S3")
        self.assertEqual(self.record(sent.run)["resumed_from"], "old")
        self.assertTrue(self.ident("card-d3")["adopted"])
        self.assertEqual(len(self.events("session.adopted")), 1)

    def test_i4_a_message_to_a_running_identity_waits_for_the_end_of_its_run(self):
        first = self.started()
        self.assertEqual(self.ids.send("card-d1", "also this").outcome, "queued")
        self.assertEqual(self.ids.read("card-d1").pending, 1)
        self.agent.finish(first.run, result="ok")
        self.svc.wait(first.run)
        launch, _ = self.agent.launches[-1]
        self.assertIn("also this", launch.prompt_file.read_text())
        self.assertEqual(self.ids.read("card-d1").activity, "running")

    def test_i5_a_message_to_an_idle_identity_resumes_its_claude_session(self):
        first = self.idle()
        sent = self.ids.send("card-d1", "one more")
        self.assertEqual((sent.outcome, self.agent.launches[-1][1]), ("resumed", first.run))
        self.assertEqual(self.ids.read("card-d1").session, first.run)

    def test_i6_a_held_message_stays_and_tend_delivers_it(self):
        self.idle()
        self.put("operating/PAUSE", "")
        sent = self.ids.send("card-d1", "later")
        self.assertEqual((sent.outcome, sent.cause), ("held", "PAUSE"))
        self.assertEqual((self.ids.read("card-d1").pending, self.ids.read("card-d1").activity), (1, "held"))
        (self.home / "operating/PAUSE").unlink()
        [change] = self.ids.tend()
        self.assertEqual((change.name, change.what), ("card-d1", "delivered"))
        self.assertIn("later", self.agent.launches[-1][0].prompt_file.read_text())
        self.assertEqual(self.ids.tend(), [])

    def test_i7_a_held_first_send_waits_in_the_inbox_once(self):
        self.put("operating/NO_IMPROVE", "pause\n")
        a = self.ids.send("card-d1", "Run the card", charter=CARD, key="start")
        b = self.ids.send("card-d1", "Run the card", charter=CARD, key="start")
        self.assertEqual((a.outcome, a.cause, a.duplicate), ("held", "NO_IMPROVE", False))
        self.assertEqual((b.outcome, b.duplicate), ("held", True))
        self.assertEqual(len(list((self.home / "runtime/identities/card-d1.inbox").glob("*.md"))), 1)
        self.assertEqual(self.agent.launches, [])
        (self.home / "operating/NO_IMPROVE").unlink()
        [change] = self.ids.tend()
        self.assertEqual(change.what, "started")
        self.assertEqual(self.agent.launches[-1][0].prompt_file.read_text(), "Run the card\n")
        self.assertEqual(self.ids.read("card-d1").pending, 0)

    def test_i8_a_key_already_seen_adds_no_message(self):
        first = self.idle()
        self.assertFalse(self.ids.send("card-d1", "answers", key="answers-1").duplicate)
        dup = self.ids.send("card-d1", "answers", key="answers-1")
        self.assertTrue(dup.duplicate)
        self.assertEqual(len(list((self.home / "runtime/tell" / first.run).rglob("*.md"))), 1)

    def test_i9_an_awaited_message_lifts_the_pace(self):
        self.idle()
        self.put("runtime/usage.json", {"fetched_at": NOW.timestamp(),
                                        "five_hour": {"utilization": 10.0, "resets_at": (NOW + timedelta(hours=2)).isoformat()},
                                        "seven_day": {"utilization": 70.0, "resets_at": (NOW + timedelta(hours=100)).isoformat()}})
        self.assertEqual(self.ids.send("card-d1", "nudge").outcome, "held")
        self.assertEqual(self.ids.send("card-d1", "the Director", awaited=True).outcome, "resumed")

    def test_i18_a_frozen_field_given_otherwise_is_invalid_an_evolving_one_is_taken(self):
        self.put("operating/PAUSE", "")
        self.assertEqual(self.ids.send("card-d1", "P", charter=CARD, key="start").outcome, "held")
        self.assertEqual(self.code(lambda: self.ids.send("card-d1", "P", charter=Charter(cwd="/else", items=("proposal-d1",), dept="ops")))[0], 2)
        self.ids.send("card-d1", "P", charter=Charter(cwd="/h", items=("proposal-d1",), dept="ops", run_budget_usd=30), key="start")
        (self.home / "operating/PAUSE").unlink()
        [change] = self.ids.tend()
        self.assertEqual(self.record(change.run)["budget_usd"], 30)

    def test_i19_a_supervisor_never_speaks_as_the_director(self):
        self.idle()
        self.put("runtime/sessions/S-tm.json", {"id": "S-tm", "role": "tm-self-1", "agent": "claude", "status": "done", "session": "S-tm",
                                                "started_at": "2026-11-03T09:00:00+01:00", "scope": {}, "cwd": "/x"})
        settings = Settings.load(self.home, {}, now=NOW.timestamp())
        ids = Identities(self.svc, self.store, settings, home=self.home, clock=lambda: self.now, environ={"GUILDERY_SESSION_ID": "S-tm"})
        before = self.written()
        self.assertEqual(self.code(lambda: ids.send("card-d1", "Go", sender="director")), (3, "supervisor"))
        self.assertEqual(self.written(), before)

    def test_i20_a_sender_the_charter_does_not_list_is_invalid(self):
        self.put("operating/PAUSE", "")
        self.ids.send("card-d1", "P", charter=Charter(cwd="/h", senders=("engine",)))
        self.assertEqual(self.code(lambda: self.ids.send("card-d1", "x", sender="director"))[0], 2)
        self.assertEqual(self.code(lambda: self.ids.send("card-d1", "x", sender="nobody"))[0], 2)
        self.assertEqual(self.code(lambda: self.ids.send("card-d1", "  "))[0], 2)
        self.assertEqual(self.code(lambda: self.ids.send("Card/x", "x"))[0], 2)


class Close(Ids):
    def test_i10_a_closed_identity_refuses_every_message(self):
        self.idle("card-d4")
        done = self.ids.close("card-d4", "delivered", by="tick", note="bin/land ok")
        self.assertEqual((done.state, done.closure.reason, done.closure.by, done.unsent, done.already), ("closed", "delivered", "tick", (), False))
        self.assertIsNone(self.ident("card-d4"))
        self.assertEqual(self.ident("card-d4", closed=True)["state"], "closed")
        [e] = self.events("session.closed")
        self.assertEqual((e["name"], e["reason"], e["by"], e["runs"]), ("card-d4", "delivered", "tick", 1))
        before = self.written()
        self.assertEqual(self.code(lambda: self.ids.send("card-d4", "x")), (3, "CLOSED"))
        self.assertEqual(self.written(), before)
        self.assertEqual(self.ids.read("card-d4").state, "closed")

    def test_i11_the_old_paths_respect_the_closure(self):
        first = self.idle("card-d4")
        self.ids.close("card-d4", "delivered", by="tick")
        n = len(self.agent.launches)
        for call in (lambda: self.svc.tell(first.run, "x"), lambda: self.svc.open("card-d4", "x", resume=first.run),
                     lambda: self.svc.open("card-d4", "x")):
            self.assertEqual(self.code(call), (3, "CLOSED"))
        self.assertEqual((len(self.agent.launches), self.queued(first.run)), (n, []))

    def test_i12_closing_now_stops_the_run_and_gives_back_what_waited(self):
        first = self.started("card-d5")
        self.ids.send("card-d5", "one", sender="director")
        self.ids.send("card-d5", "two")
        done = self.ids.close("card-d5", "abandoned", by="tick")
        self.assertEqual((done.state, done.stopped), ("closed", first.run))
        self.assertEqual([r.id for r in self.agent.stopped], [first.run])
        self.assertEqual([(m.sender, m.text) for m in done.unsent], [("director", "one"), ("engine", "two")])
        self.assertTrue(all(m.at for m in done.unsent))
        self.assertEqual(len(list((self.home / "memory/log/identities/closed/card-d5.unsent").glob("*.md"))), 2)
        self.assertEqual(self.queued(first.run), [])
        self.svc.control.finish(first.run, 143, runner_pid=4242)
        self.assertIn((first.run, 4242), self.agent.reaped)

    def test_i13_a_drain_finishes_what_was_accepted_then_closes(self):
        first = self.started("card-d6")
        self.ids.send("card-d6", "landed: post your last update")
        done = self.ids.close("card-d6", "delivered", by="tick", drain=True)
        self.assertEqual(done.state, "closing")
        self.assertEqual(self.code(lambda: self.ids.send("card-d6", "late")), (3, "CLOSED"))
        self.agent.finish(first.run, result="ok")
        self.svc.wait(first.run)
        resume = self.agent.launches[-1][0]
        self.assertIn("landed: post your last update", resume.prompt_file.read_text())
        self.assertEqual(self.ids.tend(), [])           # its last run goes: nothing yet
        self.agent.finish(resume.id, result="updated")
        self.svc.wait(resume.id)
        [change] = self.ids.tend()
        self.assertEqual(change.what, "closed")
        self.assertEqual(self.ident("card-d6", closed=True)["closed"]["reason"], "delivered")
        self.assertEqual(self.agent.stopped, [])

    def test_i13_an_idle_drain_closes_at_once(self):
        self.idle("card-d6")
        self.assertEqual(self.ids.close("card-d6", "delivered", by="tick", drain=True).state, "closed")

    def test_i14_closing_twice_changes_nothing(self):
        self.idle("card-d7")
        self.ids.close("card-d7", "delivered", by="tick")
        again = self.ids.close("card-d7", "abandoned", by="director")
        self.assertEqual((again.already, again.closure.reason, again.closure.by), (True, "delivered", "tick"))
        self.assertEqual(len(self.events("session.closed")), 1)

    def test_i15_unknown_name_or_reason(self):
        self.assertEqual(self.code(lambda: self.ids.close("card-zz", "delivered", by="tick"))[0], 1)
        self.idle("card-d8")
        self.assertEqual(self.code(lambda: self.ids.close("card-d8", "fini", by="tick"))[0], 2)

    def test_i16_tend_stops_a_stray_run_of_a_closed_identity(self):
        self.idle("card-d9")
        self.ids.close("card-d9", "delivered", by="tick")
        self.put("runtime/sessions/stray.json", {"id": "stray", "role": "card-d9", "agent": "claude", "status": "running", "session": "S9",
                                                 "started_at": "2026-11-03T13:00:00+01:00", "scope": {}, "cwd": "/h", "pid": 77})
        [change] = self.ids.tend()
        self.assertEqual((change.name, change.what, change.run), ("card-d9", "stopped", "stray"))
        self.assertEqual(self.record("stray")["status"], "stopped")
        self.assertEqual(self.ids.tend(), [])


class Read(Ids):
    def test_i17_steps_a_run_prefix_and_waiting(self):
        first = self.started()
        for i in range(5):
            self.agent.say(first.run, f"step {i}")
        v = self.ids.read("card-d1", steps=3)
        self.assertEqual([s.text for s in v.steps], ["step 2", "step 3", "step 4"])
        self.assertEqual(self.ids.read(first.run[:8]).name, "card-d1")
        self.agent.finish(first.run, result="ok", cost=0.4)
        v = self.ids.read("card-d1", wait_s=60)
        self.assertEqual((v.activity, v.result, v.cost_usd, v.last.id), ("idle", "ok", 0.4, first.run))

    def test_an_unknown_name_is_1(self):
        self.assertEqual(self.code(lambda: self.ids.read("card-none"))[0], 1)


class ForTree(unittest.TestCase):
    def test_the_factory_reads_the_identities_of_the_state(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            ids = Identities.for_tree(ROOT, {"GUILDERY_HOME": str(home), "HOME": str(home)}, supervised=False)
            with self.assertRaises(SessionError):
                ids.read("card-none")
            (home / "runtime/sessions").mkdir(parents=True)
            (home / "runtime/sessions/a.json").write_text(json.dumps({"id": "a", "role": "card-a", "agent": "claude", "status": "done",
                                                                      "session": "a", "started_at": "2026-11-03T09:00:00+01:00", "scope": {}, "cwd": "/x"}))
            self.assertEqual(ids.read("card-a").runs, 1)


if __name__ == "__main__":
    unittest.main()

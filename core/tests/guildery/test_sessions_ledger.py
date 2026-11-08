"""`Sessions` keeps the session ledger (ADR 0012) as it starts, resumes, settles, stops and loses runs. The run files stay the
authority for now: the ledger is a best-effort mirror, so a ledger that cannot be written never stops a run."""
import sys
import unittest

from tests.guildery.test_sessions import Case, ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.domain.session_ledger import Caller  # noqa: E402
from guildery.service.session_ledger import SessionLedger  # noqa: E402


class Mirror(Case):
    def ledger(self) -> SessionLedger:
        return SessionLedger.for_tree(self.home, readonly=True)

    def test_a_start_creates_the_session_and_its_first_run(self):
        s = self.svc.open("review-12", "go", cwd="/wt", items=("pr-12",), release="v1.3", budget_usd=7, dept="ops", thread="proposal-d18")
        entry = self.ledger().get(s.id)
        self.assertEqual((entry.role, entry.kind, entry.backend, entry.status, entry.cwd, entry.budget_usd),
                         ("review-12", "other", "claude", "running", "/wt", 7))
        self.assertEqual((entry.release, entry.dept, entry.thread, "pr-12" in entry.items), ("v1.3", "ops", "proposal-d18", True))
        self.assertEqual(entry.requester, Caller())   # nobody declared itself
        (run,) = self.ledger().runs(s.id)
        self.assertEqual((run.id, run.n, run.status, run.pid), (s.id, 1, "running", self.record(s.id)["pid"]))

    def test_an_ended_run_settles_with_its_cost_and_result(self):
        s = self.svc.open("review-1", "go")
        self.end(s, result="Review posted.", cost=0.5, turns=2)
        entry = self.ledger().get(s.id)
        self.assertEqual((entry.status, entry.cost_usd, entry.ended_at is not None), ("done", 0.5, True))
        (run,) = self.ledger().runs(s.id)
        self.assertEqual((run.status, run.turns, run.result), ("done", 2, "Review posted."))
        failed = self.end(self.svc.open("b", "p"), result="x", rc=1)
        self.assertEqual(self.ledger().get(failed.id).status, "failed")

    def test_a_resume_is_the_next_run_of_the_same_session(self):
        first = self.svc.open("review-12", "go")
        self.agent.progress(first.id, cost_est=0.1, transcript="/t/x.jsonl")
        self.end(first, result="ok", cost=0.25)
        second = self.svc.open("review-12", "again", resume=first.id[:8], force=True)
        self.end(second, result="ok2", cost=0.5)
        ledger = self.ledger()
        self.assertEqual([e.id for e in ledger.list()], [first.id])   # one session, not two
        self.assertEqual([(r.id, r.n, r.resumed_from) for r in ledger.runs(first.id)], [(first.id, 1, ""), (second.id, 2, first.id)])
        self.assertEqual((ledger.get(first.id).status, ledger.get(first.id).cost_usd), ("done", 0.75))

    def test_the_declared_session_is_the_requester(self):
        parent = self.svc.open("card-d18", "orchestre")
        self.build_as(parent.id)
        child = self.svc.open("review-1", "go")
        entry = self.ledger().get(child.id)
        self.assertEqual(entry.requester, Caller("session", session=parent.id, role="card-d18"))
        self.assertEqual(self.ledger().get(parent.id).kind, "orchestrator")

    def test_the_requester_is_the_parent_session_even_on_its_second_run(self):
        parent = self.svc.open("card-d18", "orchestre")
        self.agent.progress(parent.id, cost_est=0.1, transcript="/t/p.jsonl")   # a transcript: the resume continues the same session
        self.end(parent, result="ok", cost=0.1)
        second = self.svc.open("card-d18", "encore", resume=parent.id[:8], force=True)   # the parent's run 2: its run id is not its session id
        self.build_as(second.id)
        child = self.svc.open("review-1", "go")
        self.assertNotEqual(second.id, parent.id)
        self.assertEqual(self.ledger().get(child.id).requester, Caller("session", session=parent.id, role="card-d18"))
        self.assertEqual([e.id for e in self.ledger().list(requester_session=parent.id)], [child.id])

    def test_a_ledger_failure_is_warned_once_and_the_next_write_tries_again(self):
        db = self.home / "memory/log/sessions.sqlite"
        db.mkdir(parents=True)
        a = self.svc.open("x", "p")
        self.assertEqual(len([w for w in self.warned if "session ledger" in w]), 1)
        db.rmdir()
        b = self.svc.open("y", "p")
        self.assertEqual(len([w for w in self.warned if "session ledger" in w]), 1)   # still one warning
        self.assertIsNone(self.ledger().get(a.id))
        self.assertEqual(self.ledger().get(b.id).status, "running")   # a transient failure did not silence the mirror for good

    def test_stop_and_a_vanished_process_end_the_session(self):
        a = self.svc.open("x", "p")
        self.svc.stop(a.id)
        self.assertEqual(self.ledger().get(a.id).status, "stopped")
        b = self.svc.open("y", "p")
        self.agent.vanish(b.id)
        self.svc.reconcile()
        self.assertEqual(self.ledger().get(b.id).status, "lost")

    def test_a_ledger_that_cannot_be_written_is_warned_once_and_never_in_the_way(self):
        (self.home / "memory/log/sessions.sqlite").mkdir(parents=True)   # a directory where the database should be
        s = self.svc.open("x", "p")
        self.end(s, result="ok")
        self.assertEqual(self.record(s.id)["status"], "done")
        self.assertEqual(len([w for w in self.warned if "session ledger" in w]), 1)

    def build_as(self, session_id):
        """The same service for a caller that declared itself the session `session_id`."""
        self.svc._environ = {"GUILDERY_SESSION_ID": session_id}
        self.svc._mirror = type(self.svc._mirror)(self.svc)


if __name__ == "__main__":
    unittest.main()

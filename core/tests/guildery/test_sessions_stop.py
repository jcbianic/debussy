"""Sessions.stop (ADR 0013 D1): the latest run signalled and settled `stopped`, never settled again; the session stays resumable
unless a reason closes it; drain reads what was accepted, then closes; a cloud session's URL goes to the governor."""
import unittest

from tests.guildery.session_fixture import CLOUD_SESSION, Case, FakeGit

from guildery.service.sessions import SessionError


class Stop(Case):
    def test_stop_signals_the_latest_run_settles_it_stopped_and_the_session_resumes_later(self):
        first = self.start("card-12")
        v = self.svc.stop("card-12")
        self.assertEqual([r.run for r in self.agent.stopped], [first.run])
        self.assertEqual((v.run.status, v.entry.status, v.entry.closed, v.running), ("stopped", "stopped", False, False))
        self.assertEqual(self.svc.tell("card-12", "go on").outcome, "resumed")

    def test_a_run_that_ended_is_never_settled_again(self):
        first = self.start("card-12")
        self.svc.stop("card-12")
        self.agent.finish(first.run, result="late", cost=1.0)
        self.assertEqual(self.core.settle(first.run, 0).status, "stopped")
        v = self.svc.get("card-12")
        self.assertEqual((v.run.status, v.run.result, v.run.cost_usd), ("stopped", "stopped", None))
        done = self.svc.tell("card-12", "next")
        self.end(done, result="ok")
        self.svc.stop("card-12")   # nothing goes: nothing is signalled, nothing changes
        self.assertEqual((self.svc.get("card-12").run.status, len(self.agent.stopped)), ("done", 1))

    def test_a_reason_closes_the_session(self):
        self.start("card-12")
        v = self.svc.stop("card-12", reason="director")
        self.assertEqual((v.entry.closed_reason, v.run.status), ("director", "stopped"))
        self.assertEqual(self.events("session.close")[-1][:2], ("session.close", "director"))
        with self.assertRaises(SessionError) as c:
            self.svc.tell("card-12", "more")
        self.assertEqual(c.exception.code, 3)

    def test_drain_reads_what_was_accepted_then_the_session_is_closed(self):
        first = self.start("card-12")
        self.svc.tell("card-12", "last words")
        v = self.svc.stop("card-12", reason="delivered", drain=True)
        self.assertEqual((v.entry.closed_reason, v.running, self.agent.stopped), ("delivered", True, []))
        with self.assertRaises(SessionError):
            self.svc.tell("card-12", "too late")
        v = self.end(first, result="ok")
        self.assertEqual((v.run.n, v.running, v.pending), (2, True, ()))
        self.assertIn("last words", self.prompt(v.run.id))

    def test_an_unknown_session_is_1(self):
        with self.assertRaises(SessionError) as c:
            self.svc.stop("nope")
        self.assertEqual(c.exception.code, 1)


class CloudStop(Case):
    def test_only_the_watcher_stops_and_the_governor_gets_the_url_to_archive(self):
        self.branches["/wt"] = FakeGit("7-fix")
        first = self.start("build-7", cwd="/wt", cloud=True)
        v = self.svc.stop("build-7")
        self.assertEqual(([r.run for r in self.cloud.stopped], v.run.status, v.entry.closed), ([first.run], "stopped", False))
        [mail] = self.mails(pat="*-cloud-open-*.md")
        self.assertIn(f"https://claude.ai/code/{CLOUD_SESSION}", mail.read_text())
        self.assertEqual(len(self.warned), 1)
        self.svc.stop("build-7", reason="archived")   # archived: closed, its branch free again
        self.assertEqual(self.start("build-8", cwd="/wt", cloud=True).outcome, "started")


if __name__ == "__main__":
    unittest.main()

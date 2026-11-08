"""`debussy session start`, `resume`, `stop` and `reconcile` are no supervisor's, as `bin/guildery spawn` and `stop` are not (tests/bin/test_guildery_guards.py,
the same cases): a tm-*, boardmaster or dispatch-* caller gets 3, nothing done, whichever command it goes through. The guard is
`guildery.service.switches.supervisor_refusal`, shared by both CLIs."""
import io

from tests.guildery.test_supervisor_runtime import Sup
from guildery.api.cli import debussy


class RawVerbs(Sup):
    def setUp(self):
        super().setUp()
        self.put("runtime/sessions/S-tm.json", {"id": "S-tm", "role": "tm-self-1", "status": "running", "started_at": "2026-11-03T09:00:00+01:00"})
        self.put("runtime/sessions/S-card.json", {"id": "S-card", "role": "card-c1", "status": "running", "started_at": "2026-11-03T09:00:00+01:00"})
        self.victim = self.svc.open("card-c2", "go")

    def cli(self, *args, sid="", ancestors=None):
        out, err = io.StringIO(), io.StringIO()
        env = {"GUILDERY_SESSION_ID": sid} if sid else {}
        code = debussy.main(list(args), home=self.home, environ=env, out=out, err=err, sessions=self.svc,
                            ancestors=(lambda: list(ancestors or ())))
        return code, out.getvalue(), err.getvalue()

    def test_a_supervisor_s_stop_is_3_and_the_run_goes_on(self):
        code, out, err = self.cli("session", "stop", "--id", self.victim.id, sid="S-tm")
        self.assertEqual((code, out), (3, ""))
        self.assertIn("tm-self-1", err)
        self.assertIn("debussy session stop", err)
        self.assertEqual(self.record(self.victim.id)["status"], "running")

    def test_a_supervisor_s_spawn_is_3_and_starts_nothing(self):
        before = len(self.agent.launches)
        for role in ("card-c1", "tm-self-2"):
            with self.subTest(role=role):
                code, out, err = self.cli("session", "start", "--role", role, "go", sid="S-tm")
                self.assertEqual((code, out), (3, ""))
                self.assertIn("supervise", err)
                self.assertIn("debussy session start", err)
        self.assertEqual(len(self.agent.launches), before)

    def test_a_supervisor_s_resume_and_reconcile_are_3(self):
        for argv in (("session", "resume", "--id", self.victim.id, "go"), ("session", "reconcile")):
            with self.subTest(argv=argv):
                code, out, err = self.cli(*argv, sid="S-tm")
                self.assertEqual((code, out), (3, ""))
                self.assertIn(f"debussy session {argv[1]}", err)
        self.assertEqual(self.record(self.victim.id)["status"], "running")

    def test_the_help_of_a_guarded_verb_is_no_act(self):
        for verb in ("start", "resume", "stop", "reconcile"):
            with self.subTest(verb=verb):
                code, out, err = self.cli("session", verb, "--help", sid="S-tm")
                self.assertEqual((code, err), (0, ""))
                self.assertIn("Usage", out)

    def test_a_supervisor_found_by_its_ancestors_is_3(self):
        """The environment is the caller's to unset or forge: its ancestors are not."""
        code, out, err = self.cli("session", "stop", "--id", self.victim.id, ancestors=["S-tm"])
        self.assertEqual((code, out), (3, ""))
        self.assertEqual(self.record(self.victim.id)["status"], "running")

    def test_another_session_or_no_session_is_not_concerned(self):
        self.assertEqual(self.cli("session", "start", "--role", "review-1", "go", sid="S-card")[0], 0)
        self.assertEqual(self.cli("session", "stop", "--id", self.victim.id, sid="S-card")[:2], (0, f"stopped {self.victim.id}\n"))
        other = self.svc.open("card-c3", "go")
        self.assertEqual(self.cli("session", "stop", "--id", other.id)[0], 0)

    def test_a_supervisor_keeps_the_read_verbs(self):
        self.assertEqual(self.cli("session", "list", sid="S-tm")[0], 0)
        self.assertEqual(self.cli("session", "logs", "--id", self.victim.id, sid="S-tm")[0], 0)

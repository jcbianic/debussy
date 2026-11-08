"""`debussy session stop`, and a `tell` that starts or reopens a session (start options, `--fresh`), are no supervisor's, as
`bin/guildery spawn` and `stop` were (ported from the same cases): a tm-*, boardmaster or dispatch-* caller gets 3, nothing done.
A plain `tell` and the reads stay open (Sessions.tell guards the sender). The help of a guarded verb is no act. The supervisor is
found by the declared session or run, or by an ancestor process's: the ledger tells its role."""
import io

from tests.guildery.session_fixture import Case

from guildery.api.cli import debussy


class Guards(Case):
    def setUp(self):
        super().setUp()
        self.tm = self.start("tm-self-1")
        self.victim = self.start("card-c2")

    def cli(self, *args, sid="", run="", ancestors=None):
        out, err = io.StringIO(), io.StringIO()
        env = {k: v for k, v in (("GUILDERY_SESSION_ID", sid), ("GUILDERY_RUN_ID", run)) if v}
        self.build(environ=env)
        code = debussy.main(list(args), home=self.home, environ=env, out=out, err=err, sessions=self.svc,
                            ancestors=(lambda: list(ancestors or ())))
        return code, out.getvalue(), err.getvalue()

    def test_a_supervisor_s_stop_is_3_and_the_run_goes_on(self):
        code, out, err = self.cli("session", "stop", "--name", "card-c2", sid=self.tm.session)
        self.assertEqual((code, out), (3, ""))
        self.assertIn("tm-self-1", err)
        self.assertIn("debussy session stop", err)
        self.assertTrue(self.svc.get("card-c2").running)

    def test_a_supervisor_s_run_id_is_as_good_as_its_session_id(self):
        self.assertEqual(self.cli("session", "stop", "--name", "card-c2", run=self.tm.run)[0], 3)

    def test_a_supervisor_s_start_and_fresh_are_3_and_start_nothing(self):
        before = len(self.agent.launches)
        for argv in (("--name", "card-c1", "--role", "card-c1", "go"), ("--name", "tm-self-2", "--role", "tm-self-2", "go"),
                     ("--name", "card-c2", "--fresh", "go"), ("--name", "card-c2", "--cwd", "/w", "go")):
            with self.subTest(argv=argv):
                code, out, err = self.cli("session", "tell", *argv, sid=self.tm.session)
                self.assertEqual((code, out), (3, ""))
                self.assertIn("supervise", err)
                self.assertIn("debussy session tell", err)
        self.assertEqual(len(self.agent.launches), before)

    def test_the_help_of_a_guarded_verb_is_no_act(self):
        for verb in ("tell", "stop"):
            with self.subTest(verb=verb):
                code, out, err = self.cli("session", verb, "--help", sid=self.tm.session)
                self.assertEqual((code, err), (0, ""))
                self.assertIn("Usage", out)

    def test_a_supervisor_found_by_its_ancestors_is_3(self):
        """The environment is the caller's to unset or forge: its ancestors are not."""
        code, out, err = self.cli("session", "stop", "--name", "card-c2", ancestors=["not-a-session", self.tm.session])
        self.assertEqual((code, out), (3, ""))
        self.assertTrue(self.svc.get("card-c2").running)

    def test_another_session_or_no_session_is_not_concerned(self):
        other = self.start("card-c1")
        self.assertEqual(self.cli("session", "tell", "--name", "review-1", "--role", "review-1", "go", sid=other.session)[0], 0)
        code, out, _ = self.cli("session", "stop", "--name", "card-c2", sid=other.session)
        self.assertEqual((code, out.split()[0]), (0, "stopped"))
        self.start("card-c3")
        self.assertEqual(self.cli("session", "stop", "--name", "card-c3")[0], 0)

    def test_a_supervisor_keeps_a_plain_tell_and_the_reads(self):
        self.assertEqual(self.cli("session", "tell", "--name", "card-c2", "salut", sid=self.tm.session)[0], 0)
        self.assertEqual(self.cli("session", "list", sid=self.tm.session)[0], 0)
        self.assertEqual(self.cli("session", "show", "--name", "card-c2", sid=self.tm.session)[0], 0)
        self.assertEqual(self.cli("whoami", sid=self.tm.session)[0], 0)

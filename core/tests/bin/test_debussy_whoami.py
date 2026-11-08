"""bin/debussy whoami (ADR 0013): the session this process declared, from the ledger; 3 when none. And `session list` end to end
through bin/debussy on a throwaway home."""
import io
import os
import subprocess
import unittest

from tests.guildery.session_fixture import Case
from tests.support import ROOT, tmp_home

from guildery.api.cli import debussy


class Whoami(Case):
    def cli(self, environ):
        out, err = io.StringIO(), io.StringIO()
        code = debussy.main(["whoami"], home=self.home, environ=environ, out=out, err=err, sessions=self.svc)
        return code, out.getvalue(), err.getvalue()

    def test_the_declared_session(self):
        t = self.start("review-1")
        code, out, err = self.cli({"GUILDERY_SESSION_ID": t.session})
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.splitlines(), [f"session {t.session}", "name review-1", "role review-1", "kind worker", "status running",
                                            f"run {t.run}", "requester unknown - -"])

    def test_the_declared_run_wins(self):
        t = self.start("review-2")
        self.assertEqual(self.cli({"GUILDERY_RUN_ID": t.run})[1].splitlines()[0], f"session {t.session}")

    def test_none_declared_is_3(self):
        code, out, err = self.cli({})
        self.assertEqual((code, out), (3, ""))
        self.assertIn("no declared session", err)

    def test_an_unknown_declaration_is_3(self):
        code, out, err = self.cli({"GUILDERY_SESSION_ID": "nope"})
        self.assertEqual((code, out), (3, ""))
        self.assertIn("not in the ledger", err)

    def test_session_whoami_is_gone(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(debussy.main(["session", "whoami"], home=self.home, environ={}, out=out, err=err, sessions=self.svc), 2)


class Script(unittest.TestCase):
    def test_list_and_whoami_through_the_script(self):
        home = tmp_home(self)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GUILDERY_SESSION", "GUILDERY_RUN"))} | {
            "GUILDERY_HOME": str(home), "GUILDERY_CACHE": str(home / "absent/cache"), "SECRETS_FILE": str(home / "absent.env")}
        r = subprocess.run([str(ROOT / "bin/debussy"), "session", "list"], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("ID"))
        self.assertIn("capacity workers 0/", r.stdout)
        r = subprocess.run([str(ROOT / "bin/debussy"), "whoami"], env=env, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (3, ""))
        self.assertIn("no declared session", r.stderr)


if __name__ == "__main__":
    unittest.main()

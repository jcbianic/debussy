"""bin/guildery's raw session verbs are no supervisor's: `spawn`, `stop` and `archived` from a tm-*, boardmaster or dispatch-*
session are 3, nothing done (its own verbs, `supervise stop` and the wake, hold the caps and guards); any other caller is not
concerned (review round 1, Y1)."""
import io

from tests.guildery.test_supervisor_runtime import Sup
from guildery.api.cli import guildery as cli


class RawVerbs(Sup):
    def setUp(self):
        super().setUp()
        self.put("runtime/sessions/S-tm.json", {"id": "S-tm", "role": "tm-self-1", "status": "running", "started_at": "2026-11-03T09:00:00+01:00"})
        self.put("runtime/sessions/S-card.json", {"id": "S-card", "role": "card-c1", "status": "running", "started_at": "2026-11-03T09:00:00+01:00"})
        self.victim = self.svc.open("card-c2", "go")

    def cli(self, *args, sid=""):
        out, err = io.StringIO(), io.StringIO()
        env = {"GUILDERY_SESSION_ID": sid} if sid else {}
        code = cli.main(list(args), home=self.home, environ=env, out=out, err=err, sessions=self.svc)
        return code, out.getvalue(), err.getvalue()

    def test_a_supervisor_s_stop_is_3_and_the_run_goes_on(self):
        code, out, err = self.cli("stop", self.victim.id, sid="S-tm")
        self.assertEqual((code, out), (3, ""))
        self.assertIn("tm-self-1", err)
        self.assertEqual(self.record(self.victim.id)["status"], "running")

    def test_a_supervisor_s_spawn_is_3_and_starts_nothing(self):
        before = len(self.agent.launches)
        for role in ("card-c1", "tm-self-2"):
            with self.subTest(role=role):
                code, out, err = self.cli("spawn", role, "--", "go", sid="S-tm")
                self.assertEqual((code, out), (3, ""))
                self.assertIn("supervise", err)
        self.assertEqual(len(self.agent.launches), before)

    def test_a_supervisor_s_archived_is_3(self):
        self.assertEqual(self.cli("archived", self.victim.id, sid="S-tm")[0], 3)

    def test_another_session_or_no_session_is_not_concerned(self):
        self.assertEqual(self.cli("spawn", "review-1", "--", "go", sid="S-card")[0], 0)
        self.assertEqual(self.cli("stop", self.victim.id, sid="S-card")[:2], (0, f"stopped {self.victim.id}\n"))
        other = self.svc.open("card-c3", "go")
        self.assertEqual(self.cli("stop", other.id)[0], 0)

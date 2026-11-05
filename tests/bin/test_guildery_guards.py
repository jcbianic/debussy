"""bin/guildery's raw session verbs are no supervisor's: `spawn`, `stop`, `archived`, `send`, `reconcile`, `card-mode` and
`improve-where` from a tm-*, boardmaster or dispatch-* session are 3, nothing done (its own verbs, `supervise stop` and the
wake, hold the caps and guards); the runner's internal verbs (`_watch`, `_finish`, `_reap`, `_cloudwatch`) are 3 unless they
name the caller's own run, told by the process tree: the run's runner (its record's pid) is the caller's parent (`_watch`,
`_finish`) or the caller itself (`_cloudwatch`, which keeps the id of its environment while its record has no pid yet); any
other caller is not concerned (review round 1, Y1; round 2, Q3; round 3, S2.1)."""
import io
import os

from tests.guildery.test_supervisor_runtime import Sup
from guildery.api.cli import guildery as cli


class RawVerbs(Sup):
    def setUp(self):
        super().setUp()
        self.put("runtime/sessions/S-tm.json", {"id": "S-tm", "role": "tm-self-1", "status": "running", "started_at": "2026-11-03T09:00:00+01:00"})
        self.put("runtime/sessions/S-card.json", {"id": "S-card", "role": "card-c1", "status": "running", "started_at": "2026-11-03T09:00:00+01:00"})
        self.victim = self.svc.open("card-c2", "go")

    def cli(self, *args, sid="", ancestors=None):
        out, err = io.StringIO(), io.StringIO()
        env = {"GUILDERY_SESSION_ID": sid} if sid else {}
        code = cli.main(list(args), home=self.home, environ=env, out=out, err=err, sessions=self.svc,
                        ancestors=(lambda: list(ancestors or ())))
        return code, out.getvalue(), err.getvalue()

    def runner(self, run, pid):
        """The record of `run` says its runner is `pid`."""
        rec = self.record(run)
        rec["pid"] = pid
        self.put(f"runtime/sessions/{run}.json", rec)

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

    def test_a_supervisor_s_other_raw_verbs_are_3(self):
        """Review 2, Q3: `send`, `reconcile`, `card-mode` and `improve-where` skip the supervise verbs' caps too."""
        for args in (("send", "governor", "hello"), ("reconcile",), ("card-mode",), ("card-mode", "classic"),
                     ("improve-where",), ("improve-where", "cloud")):
            with self.subTest(args=args):
                code, out, err = self.cli(*args, sid="S-tm")
                self.assertEqual((code, out), (3, ""))
                self.assertIn("tm-self-1", err)
        self.assertFalse((self.home / "operating/workers.json").exists())

    def test_a_supervisor_s_internal_verbs_on_another_run_are_3_and_the_run_goes_on(self):
        """Review 2, Q3: `_reap <card run>` would kill the card's claude, `_finish <card run>` would settle its record."""
        for args in (("_reap", self.victim.id, "1"), ("_finish", self.victim.id, "0", "1"), ("_watch", self.victim.id, "1"),
                     ("_cloudwatch", self.victim.id)):
            with self.subTest(args=args):
                code, out, err = self.cli(*args, sid="S-tm")
                self.assertEqual((code, out), (3, ""))
                self.assertIn("tm-self-1", err)
        self.assertEqual(self.record(self.victim.id)["status"], "running")

    def test_a_supervisor_s_runner_still_settles_its_own_run(self):
        own = self.svc.open("tm-self-1", "wake")
        self.runner(own.id, os.getppid())
        code, _, err = self.cli("_finish", own.id, "0", "4242", sid=own.id, ancestors=[own.id])
        self.assertEqual(code, 0, err)
        self.assertNotEqual(self.record(own.id)["status"], "running")

    def test_a_supervisor_naming_another_run_in_its_environment_is_still_3(self):
        """Review 3, S2.1: `GUILDERY_SESSION_ID=<card run> bin/guildery _reap <card run> <pid>` from a supervisor's Bash: the
        environment is the caller's to forge, its ancestors are not."""
        for args in (("_reap", self.victim.id, "1"), ("_finish", self.victim.id, "0", "1"), ("_watch", self.victim.id, "1")):
            with self.subTest(args=args):
                code, out, err = self.cli(*args, sid=self.victim.id, ancestors=["S-tm"])
                self.assertEqual((code, out), (3, ""))
                self.assertIn("tm-self-1", err)
        self.assertEqual(self.record(self.victim.id)["status"], "running")

    def test_a_card_run_resumed_by_a_nudge_settles_itself_under_the_supervisor_s_tree(self):
        """Its runner was started by `bin/guildery supervise`, under the task-master's claude: the walk finds the task-master,
        but the runner is the caller's parent."""
        self.runner(self.victim.id, os.getppid())
        code, _, err = self.cli("_finish", self.victim.id, "0", "4242", sid=self.victim.id, ancestors=[self.victim.id, "S-tm"])
        self.assertEqual(code, 0, err)
        self.assertNotEqual(self.record(self.victim.id)["status"], "running")

    def test_a_cloud_watcher_is_its_own_run_or_names_it_while_its_record_has_no_pid(self):
        cloud = self.svc.open("card-c4", "go")
        rec = self.record(cloud.id)
        rec.update(status="stopped", pid=None)   # the watcher returns at once on a run no longer running
        self.put(f"runtime/sessions/{cloud.id}.json", rec)
        self.assertEqual(self.cli("_cloudwatch", cloud.id, sid=cloud.id, ancestors=["S-tm"])[0], 0)
        self.assertEqual(self.cli("_cloudwatch", cloud.id, sid="S-card", ancestors=["S-tm"])[0], 3)
        self.runner(cloud.id, os.getpid())
        self.assertEqual(self.cli("_cloudwatch", cloud.id, sid="S-card", ancestors=["S-tm"])[0], 0)
        self.runner(cloud.id, 1)
        self.assertEqual(self.cli("_cloudwatch", cloud.id, sid=cloud.id, ancestors=["S-tm"])[0], 3)

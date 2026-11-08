"""The supervision's real wiring, nothing injected (review 2, R3): `bin/guildery supervise look` on the services that
SupervisorVerbs.for_tree builds itself (the `ideas` closure included), and the caller found by the /proc ancestor walk of a
real process tree whose child unset GUILDERY_SESSION_ID. A throwaway home; no agent is started, no network."""
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.api.cli import guildery as cli  # noqa: E402
from tests.guildery.test_supervision_scan import Gather, use  # noqa: E402


class Wired(Gather):
    """c1 armed with a Go, its run R1 going, in tm-self-1's custody; S-tm is a session of tm-self-1."""

    def setUp(self):
        super().setUp()
        self.card()
        self.put_run()
        self.files(3, use("t1", "Bash", 3))
        self.write("runtime/supervision/tm/tm-self-1.json", json.dumps(
            {"id": "tm-self-1", "board": "self", "created_at": "2026-11-01T09:00:00+01:00",
             "slots": [{"card": "c1", "assigned_at": "2026-11-01T09:00:00+01:00"}], "failures": 0}))
        self.write("runtime/sessions/S-tm.json", json.dumps(
            {"id": "S-tm", "role": "tm-self-1", "agent": "claude", "model": "m", "status": "running",
             "started_at": "2026-11-05T13:00:00+00:00", "session": "S-tm", "cwd": str(self.home), "title": "t", "scope": {},
             "worker": False, "pid": 1}))

    def ledger(self):
        p = self.home / "runtime/supervision/actions.jsonl"
        return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []


class LookOnTheRealServices(Wired):
    def look(self, env):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["supervise", "look", "c1"], home=self.home, environ=env, out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def test_a_task_master_s_look_runs_through_for_tree(self):
        code, out, err = self.look({**self.env, "GUILDERY_SESSION_ID": "S-tm"})
        self.assertEqual((code, err), (0, ""))
        self.assertIn("run R1 running", out)
        [line] = self.ledger()
        self.assertEqual((line["by"], line["verb"], line["card"]), ("tm-self-1", "look", "c1"))
        self.assertTrue(line["result"].startswith("ok"), line)

    def test_no_supervisor_session_is_refused_3_by_the_real_guards(self):
        code, out, err = self.look({**self.env, "GUILDERY_SESSION_ID": "S-nobody"})
        self.assertEqual((code, out), (3, ""))
        self.assertTrue(err.strip())


class PostmortemOnTheRealServices(Wired):
    """SUP-17: `supervise postmortem -- <json>` through for_tree: 3 from a live instance, 0 from the retired one on its report."""

    def call(self, sid, text):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["supervise", "postmortem", "--", text], home=self.home, environ={**self.env, "GUILDERY_SESSION_ID": sid},
                        out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def test_a_live_instance_is_refused_and_the_retired_one_judges_its_report(self):
        judgment = json.dumps({"worked": [{"text": "c9 landed", "evidence": ["c9"]}]})
        code, _, err = self.call("S-tm", judgment)
        self.assertEqual(code, 3)
        self.assertIn("not retired", err)
        at = "2026-11-02T09:00:00+01:00"
        self.write("runtime/supervision/tm/tm-self-2.json", json.dumps(
            {"id": "tm-self-2", "board": "self", "created_at": at, "retired_at": at, "failures": 0,
             "slots": [{"card": "c9", "assigned_at": at, "ended_at": at, "outcome": "landed"}]}))
        self.write("runtime/sessions/S-tm2.json", json.dumps(
            {"id": "S-tm2", "role": "tm-self-2", "agent": "claude", "model": "m", "status": "running",
             "started_at": "2026-11-05T13:00:00+00:00", "session": "S-tm2", "cwd": str(self.home), "title": "t", "scope": {},
             "worker": False, "pid": 1}))
        from guildery.service.postmortems import Postmortems
        Postmortems.for_tree(self.home, self.env).record_facts("tm-self-2")
        code, out, err = self.call("S-tm2", judgment)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("postmortem tm-self-2 judged", out)
        doc = json.loads((self.home / "memory/log/supervision/postmortems/tm-self-2.json").read_text())
        self.assertEqual((doc["status"], doc["judgment"]["run"]), ("judged", "S-tm2"))


@unittest.skipUnless(Path("/proc/self/environ").exists(), "no /proc: the ancestor walk reads nothing here")
class AncestorWalk(Wired):
    """A supervisor's Bash that unsets GUILDERY_SESSION_ID still runs under a process that carries it: the walk finds it."""

    CHILD = ("import os, sys; sys.path.insert(0, sys.argv[2]); from guildery.service.switches import supervisor_caller; "
             "print(repr(os.environ.get('GUILDERY_SESSION_ID')), supervisor_caller(sys.argv[1], os.environ) or '-')")

    def run_under(self, parent_env):
        # the parent shell stays (`; exit`), so the child's parent is the process whose environment carries the id
        script = 'env -u GUILDERY_SESSION_ID "$0" -c "$1" "$2" "$3"; exit $?'
        r = subprocess.run(["sh", "-c", script, sys.executable, self.CHILD, str(self.home), str(ROOT / "core/src")],
                           env=parent_env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()

    def base_env(self):
        return {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"}

    def test_the_child_without_the_variable_is_found_through_its_parent(self):
        self.assertEqual(self.run_under({**self.base_env(), "GUILDERY_SESSION_ID": "S-tm"}), ["None", "tm-self-1"])

    def test_no_ancestor_carrying_a_supervisor_id_is_no_supervisor(self):
        self.assertEqual(self.run_under(self.base_env()), ["None", "-"])
        self.assertEqual(self.run_under({**self.base_env(), "GUILDERY_SESSION_ID": "S-nobody"}), ["None", "-"])


if __name__ == "__main__":
    unittest.main()

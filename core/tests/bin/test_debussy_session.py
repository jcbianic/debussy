"""bin/debussy session (ADR 0011, 0012): the typer command group over `Sessions` (the acts) and the session ledger (the reads).
The grammar is `debussy session <verb> --id ID`; `Sessions` is stubbed in-process, the ledger is a real file in a throwaway home,
and `list` also runs end to end through bin/debussy."""
import io
import json
import os
import subprocess
import sys
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace as NS

from tests.support import ROOT, tmp_home

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.api.cli import debussy  # noqa: E402
from guildery.domain.moment import PARIS  # noqa: E402
from guildery.domain.session_ledger import Caller, engine  # noqa: E402
from guildery.service.session_ledger import SessionLedger  # noqa: E402
from guildery.service.sessions import SessionError  # noqa: E402


class Fake:
    """The part of `Sessions` the agent verbs use; every call is recorded."""
    def __init__(self):
        self.calls = []
        self.control = NS(stderr_tail=lambda sid: "boom" if sid == "run-1" else "")

    def open(self, role, prompt, **kw):
        self.calls.append(("open", role, prompt, kw))
        if role == "busy":
            raise SessionError("spawn of busy en attente", 3, "QUEUED")
        return NS(id="run-1")

    def output(self, id, **kw):
        if id == "nope":
            raise SessionError("no such session: nope", 1)
        return NS(session=NS(id="run-1", role="dev", status=getattr(self, "status", "running"), raw={"id": "run-1", "role": "dev"}))

    def tell(self, id, message):
        self.calls.append(("tell", id, message))
        return NS(outcome="queued", session="claude-9", run="")

    def stop(self, id):
        self.calls.append(("stop", id))
        return NS(id="run-1")

    def wait(self, id, timeout_s=None):
        self.calls.append(("wait", id, timeout_s))
        return NS(status="done", id="run-1", result="fini\n")

    def reconcile(self):
        self.calls.append(("reconcile",))
        return ["run-x", "run-y"]


class Agent(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.svc = Fake()

    def run_cli(self, *argv, svc=None, environ=None):
        out, err = io.StringIO(), io.StringIO()
        rc = debussy.main(list(argv), home=self.home, environ=environ or {}, out=out, err=err, sessions=svc or self.svc)
        return rc, out.getvalue(), err.getvalue()

    def test_spawn_prints_the_id_and_passes_the_options(self):
        rc, out, err = self.run_cli("session", "start", "--role", "dev", "--model", "slow", "--effort", "high", "--budget", "2.5",
                                    "--item", "pr-1", "--item", "pr-2", "--release", "release/v1", "fais", "ceci")
        self.assertEqual((rc, out, err), (0, "run-1\n", ""))
        _, role, prompt, kw = self.svc.calls[-1]
        self.assertEqual((role, prompt), ("dev", "fais ceci"))
        self.assertEqual((kw["model"], kw["effort"], kw["budget_usd"], kw["items"], kw["release"]),
                         ("slow", "high", 2.5, ("pr-1", "pr-2"), "v1"))

    def test_spawn_replay_is_the_old_commands_words(self):
        self.run_cli("session", "start", "--role", "dev", "--model", "slow", "--item", "pr-1", "go")
        self.assertEqual(self.svc.calls[-1][3]["replay"], ("--model", "slow", "--item", "pr-1"))

    def test_spawn_bad_amounts_are_2_and_start_nothing(self):
        for flag in ("--budget", "--alert-usd"):
            for amount in ("nan", "inf", "-inf", "-1", "-0.5", "beaucoup"):
                with self.subTest(flag=flag, amount=amount):
                    rc, out, err = self.run_cli("session", "start", "--role", "dev", flag, amount, "go")
                    self.assertEqual((rc, out), (2, ""))
                    self.assertTrue(err)
        self.assertEqual(self.svc.calls, [])

    def test_spawn_alert_usd_keeps_the_old_syntax(self):
        """`bin/guildery spawn --alert-usd` took digits with an optional fraction and nothing else."""
        for amount in ("1e3", ".5", "+1", "0x10", "1,5"):
            with self.subTest(amount=amount):
                self.assertEqual(self.run_cli("session", "start", "--role", "dev", "--alert-usd", amount, "go")[0], 2)
        self.assertEqual(self.svc.calls, [])
        self.assertEqual(self.run_cli("session", "start", "--role", "dev", "--alert-usd", "0.75", "--budget", "0", "go")[0], 0)
        kw = self.svc.calls[-1][3]
        self.assertEqual((kw["alert_usd"], kw["budget_usd"]), (0.75, 0.0))

    def test_spawn_an_empty_tools_list_is_kept_and_replayed(self):
        """`--tools ""` is « no tools », not « all » (None): it reaches the service and the words a queued start is replayed with."""
        self.run_cli("session", "start", "--role", "dev", "--tools", "", "go")
        kw = self.svc.calls[-1][3]
        self.assertEqual((kw["tools"], kw["replay"]), ("", ("--tools", "")))
        self.run_cli("session", "start", "--role", "dev", "go")
        kw = self.svc.calls[-1][3]
        self.assertEqual((kw["tools"], kw["replay"]), (None, ()))
        self.run_cli("session", "start", "--role", "dev", "--tools", "read,write", "go")
        self.assertEqual(self.svc.calls[-1][3]["replay"], ("--tools", "read,write"))

    def test_spawn_replay_is_never_forced_and_makes_a_relative_cwd_absolute(self):
        self.run_cli("session", "start", "--role", "dev", "--force", "--force-unknown", "--cloud", "--cwd", "sub", "--dept", "ops", "go")
        replay = self.svc.calls[-1][3]["replay"]
        self.assertNotIn("--force", replay)
        self.assertEqual(replay, ("--dept", "ops", "--cwd", f"{os.getcwd()}/sub", "--cloud", "--force-unknown"))
        self.assertIs(self.svc.calls[-1][3]["force"], True)

    def test_spawn_queued_is_accepted_hidden_and_passed_through(self):
        rc, out, err = self.run_cli("session", "start", "--role", "dev", "--queued", "entry-7", "go")
        self.assertEqual((rc, out, err), (0, "run-1\n", ""))
        kw = self.svc.calls[-1][3]
        self.assertEqual(kw["queued"], "entry-7")
        self.assertNotIn("--queued", kw["replay"])
        self.assertNotIn("--queued", self.run_cli("session", "start", "--help")[1])

    def test_spawn_role_starting_with_a_dash_is_refused(self):
        for role in ("-x", "--force"):
            with self.subTest(role=role):
                rc, out, err = self.run_cli("session", "start", f"--role={role}", "go")
                self.assertEqual((rc, out), (2, ""))
                self.assertIn("role", err)
        self.assertEqual(self.svc.calls, [])

    def test_spawn_strips_the_release_prefix_once(self):
        self.run_cli("session", "start", "--role", "dev", "--release", "release/v2", "go")
        self.assertEqual(self.svc.calls[-1][3]["release"], "v2")
        self.assertEqual(self.svc.calls[-1][3]["replay"], ("--release", "v2"))

    def test_spawn_request_is_one_shape_for_every_entry(self):
        from guildery.service.agent_ops import Spawn
        schema = Spawn.model_json_schema()
        self.assertEqual((schema["required"], schema["additionalProperties"]), (["role"], False))
        self.assertEqual(Spawn.model_validate_json('{"role": "dev", "release": "release/v3", "tools": ""}').release, "v3")
        for bad in ('{"role": "dev", "oops": 1}', '{"role": ""}', '{"role": "dev", "budget": -1}', '{"role": "dev", "effort": "enorme"}'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Spawn.model_validate_json(bad)

    def test_spawn_prompt_file(self):
        f = self.home / "p.txt"
        f.write_text("depuis un fichier")
        self.assertEqual(self.run_cli("session", "start", "--role", "dev", "--prompt-file", str(f))[0], 0)
        self.assertEqual(self.svc.calls[-1][2], "depuis un fichier")

    def test_spawn_invalid_is_2_and_starts_nothing(self):
        for argv in (("session", "start", "go"), ("session", "start", "--role", "dev", "--effort", "enorme", "go"),
                     ("session", "start", "--role", "dev", "--budget", "beaucoup", "go"), ("session", "bogus")):
            with self.subTest(argv=argv):
                rc, _, err = self.run_cli(*argv)
                self.assertEqual(rc, 2, err)
                self.assertTrue(err)
        self.assertEqual(self.svc.calls, [])

    def test_a_refusal_keeps_its_code_and_message(self):
        rc, out, err = self.run_cli("session", "start", "--role", "busy", "go")
        self.assertEqual((rc, out, err), (3, "", "spawn of busy en attente\n"))

    def test_tell_stop_wait_take_the_id_as_an_option(self):
        self.assertEqual(self.run_cli("session", "tell", "--id", "run-1", "bonjour", "toi"), (0, "queued claude-9\n", ""))
        self.assertEqual(self.svc.calls[-1], ("tell", "run-1", "bonjour toi"))
        self.assertEqual(self.run_cli("session", "stop", "--id", "run-1"), (0, "stopped run-1\n", ""))
        self.assertEqual(self.run_cli("session", "wait", "--id", "run-1", "--timeout", "5"), (0, "done run-1\nfini\n", ""))
        self.assertEqual(self.svc.calls[-1], ("wait", "run-1", 5.0))
        self.assertEqual(self.run_cli("session", "stop")[0], 2)   # --id is required

    def test_tell_is_validated_by_the_shared_request(self):
        before = len(self.svc.calls)
        for message in ("", "   "):
            with self.subTest(message=message):
                rc, out, err = self.run_cli("session", "tell", "--id", "run-1", message)
                self.assertEqual((rc, out, err), (2, "", "message: must not be blank\n"))
        self.assertEqual(len(self.svc.calls), before)

    def test_tell_request_is_one_shape_for_every_entry(self):
        from guildery.service.agent_ops import Tell
        schema = Tell.model_json_schema()
        self.assertEqual((sorted(schema["required"]), schema["additionalProperties"]), (["id", "message"], False))
        self.assertEqual(Tell.model_validate_json('{"id": "run-1", "message": "salut"}'), Tell(id="run-1", message="salut"))
        with self.assertRaises(ValueError):
            Tell.model_validate_json('{"id": "run-1", "message": "x", "oops": 1}')

    def test_logs_prints_the_record_and_the_stderr_tail(self):
        rc, out, _ = self.run_cli("session", "logs", "--id", "run-1")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out.split("--- stderr")[0]), {"id": "run-1", "role": "dev"})
        self.assertTrue(out.endswith("--- stderr\nboom\n"))
        self.assertEqual(self.run_cli("session", "logs", "--id", "nope")[0], 1)

    def test_reconcile_prints_the_lost_runs(self):
        self.assertEqual(self.run_cli("session", "reconcile"), (0, "lost run-x\nlost run-y\n", ""))

    def test_resume_is_the_next_run_of_the_sessions_own_role(self):
        rc, out, err = self.run_cli("session", "resume", "--id", "run-1", "--item", "pr-9", "--force", "continue")
        self.assertEqual((rc, out, err), (0, "run-1\n", ""))
        _, role, prompt, kw = self.svc.calls[-1]
        self.assertEqual((role, prompt, kw["resume"], kw["items"], kw["force"]), ("dev", "continue", "run-1", ("pr-9",), True))

    def test_help_exits_0_on_our_streams(self):
        rc, out, err = self.run_cli("session", "--help")
        self.assertEqual((rc, err), (0, ""))
        for verb in ("start", "resume", "list", "show", "runs", "whoami", "tell", "logs", "stop", "wait", "reconcile"):
            self.assertIn(verb, out)
        self.assertEqual(self.run_cli()[:2], (0, self.run_cli("--help")[1]))   # no arguments: the help, not an error


class Reads(Agent):
    """The ledger's verbs, on a real ledger file. S-orch asked for S-w (two runs: R-w1 done, R-w2 running); S-old is done."""

    def setUp(self):
        super().setUp()
        t = [datetime(2026, 11, 8, 10, 0, 0, tzinfo=PARIS)]

        def clock():
            t[0] += timedelta(minutes=1)
            return t[0]
        led = SessionLedger.for_tree(self.home, clock=clock)
        orch = Caller("session", "S-orch", "card-d18")
        led.create(Caller(), id="S-old", run_id="R-old", role="review", title="vieux")
        led.settle_run(Caller(), "R-old", "done", cost_usd=0.5)
        led.create(engine("tick"), id="S-orch", run_id="R-orch", role="card-d18", title="orchestre")
        led.start_run(orch, "R-orch", pid=1)
        led.create(orch, id="S-w", run_id="R-w1", role="dev", title="travaille", context="card-d18")
        led.settle_run(orch, "R-w1", "done", cost_usd=0.25)
        led.open_run(orch, "S-w", "R-w2", resumed_from="R-w1")
        led.start_run(orch, "R-w2", pid=2)

    def ids(self, *argv):
        rc, out, err = self.run_cli("session", "list", *argv)
        self.assertEqual((rc, err), (0, ""))
        return [line.split()[0] for line in out.splitlines()[1:]]

    def test_list_is_the_active_sessions_then_all_or_filtered(self):
        self.assertEqual(self.ids(), ["S-w", "S-orch"])
        self.assertEqual(self.ids("-a"), ["S-w", "S-orch", "S-old"])
        self.assertEqual(self.ids("--status", "done"), ["S-old"])
        self.assertEqual(self.ids("--kind", "orchestrator"), ["S-orch"])
        self.assertEqual(self.ids("--requester", "S-orch"), ["S-w"])
        self.assertEqual(self.ids("--context", "card-d18", "-a"), ["S-w"])
        for bad in (("--kind", "bogus"), ("--status", "bogus")):   # an enumeration is checked, not silently empty
            self.assertEqual(self.run_cli("session", "list", *bad)[0], 2, bad)
        rc, out, _ = self.run_cli("session", "list", "-a", "--json")
        self.assertEqual([e["id"] for e in json.loads(out)], ["S-w", "S-orch", "S-old"])
        self.assertEqual(json.loads(out)[0]["requester"]["session"], "S-orch")

    def test_list_header_and_columns(self):
        _, out, _ = self.run_cli("session", "list", "-a")
        head, first = out.splitlines()[:2]
        self.assertEqual(head.split(), ["ID", "ROLE", "KIND", "STATUS", "COST", "STARTED", "BY", "TITLE"])
        self.assertEqual(first.split()[:5], ["S-w", "dev", "other", "running", "0.25"])
        self.assertIn("S-orch", first)   # BY: who asked for it

    def test_show_and_runs(self):
        rc, out, _ = self.run_cli("session", "show", "--id", "S-w")
        doc = json.loads(out)
        self.assertEqual((rc, doc["session"]["role"], doc["session"]["status"], [r["id"] for r in doc["runs"]]), (0, "dev", "running", ["R-w1", "R-w2"]))
        rc, out, _ = self.run_cli("session", "runs", "--id", "S-w")
        self.assertEqual([line.split()[:3] for line in out.splitlines()[1:]], [["1", "R-w1", "done"], ["2", "R-w2", "running"]])
        self.assertEqual(json.loads(self.run_cli("session", "runs", "--id", "S-w", "--json")[1])[1]["resumed_from"], "R-w1")
        self.assertEqual(self.run_cli("session", "show", "--id", "nope")[0], 1)

    def test_an_id_is_a_session_a_prefix_or_one_of_its_runs(self):
        for id in ("S-w", "R-w1", "R-w2"):
            self.assertEqual(json.loads(self.run_cli("session", "show", "--id", id)[1])["session"]["id"], "S-w", id)
        rc, out, err = self.run_cli("session", "show", "--id", "S-or")
        self.assertEqual((rc, json.loads(out)["session"]["id"]), (0, "S-orch"))
        rc, out, err = self.run_cli("session", "show", "--id", "S-")   # too short for a prefix
        self.assertEqual(rc, 1)

    def test_an_ambiguous_prefix_is_refused(self):
        led = SessionLedger.for_tree(self.home)
        led.create(Caller(), id="S-orch2", run_id="R-orch2", role="x")
        rc, _, err = self.run_cli("session", "show", "--id", "S-orch")
        self.assertEqual(rc, 0)   # an exact id wins over the prefix
        rc, _, err = self.run_cli("session", "show", "--id", "S-orc")
        self.assertEqual(rc, 2)
        self.assertIn("2 sessions", err)

    def test_acts_go_to_the_latest_run_of_the_session(self):
        self.run_cli("session", "tell", "--id", "S-w", "salut")
        self.assertEqual(self.svc.calls[-1], ("tell", "R-w2", "salut"))
        self.run_cli("session", "stop", "--id", "S-w")
        self.assertEqual(self.svc.calls[-1], ("stop", "R-w2"))
        self.svc.status = "done"   # the run files say no run goes: nothing to stop, nothing signalled
        before = len(self.svc.calls)
        rc, _, err = self.run_cli("session", "stop", "--id", "S-w")
        self.assertEqual((rc, len(self.svc.calls) == before, "no run going" in err), (1, True, True))
        self.svc.status = "running"
        self.run_cli("session", "wait", "--id", "R-w1")   # a run's id reaches its session's latest run
        self.assertEqual(self.svc.calls[-1], ("wait", "R-w2", None))
        self.run_cli("session", "stop", "--id", "unknown-run")   # not in the ledger: Sessions is asked as it was
        self.assertEqual(self.svc.calls[-1], ("stop", "unknown-run"))

    def test_whoami_is_the_declared_session_from_the_ledger(self):
        rc, out, _ = self.run_cli("session", "whoami", environ={"GUILDERY_SESSION_ID": "R-w2"})
        self.assertEqual(rc, 0)
        self.assertEqual(out.splitlines(), ["session S-w", "role dev", "kind other", "status running", "run R-w2", "requester session S-orch card-d18"])
        self.assertEqual(self.run_cli("session", "whoami", environ={"GUILDERY_SESSION_ID": "S-orch"})[1].splitlines()[0], "session S-orch")
        rc, out, err = self.run_cli("session", "whoami")
        self.assertEqual((rc, out), (3, ""))
        self.assertEqual(self.run_cli("session", "whoami", environ={"GUILDERY_SESSION_ID": "ghost"})[0], 3)

    def test_an_empty_ledger_is_empty_not_an_error(self):
        other = tmp_home(self)
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(debussy.main(["session", "list"], home=other, environ={}, out=out, err=err, sessions=self.svc), 0)
        self.assertEqual(len(out.getvalue().splitlines()), 1)   # the header only
        self.assertFalse((other / "memory/log/sessions.sqlite").exists())   # a read creates nothing


class EndToEnd(unittest.TestCase):
    def test_list_through_the_script(self):
        home = tmp_home(self)
        SessionLedger.for_tree(home).create(Caller(), id="ops-1", run_id="ops-1", role="ops", title="fini")
        env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(home), "GUILDERY_CACHE": str(home / "absent/cache"), "SECRETS_FILE": str(home / "absent.env")}
        r = subprocess.run([str(ROOT / "bin/debussy"), "session", "list"], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ops-1", r.stdout)


if __name__ == "__main__":
    unittest.main()

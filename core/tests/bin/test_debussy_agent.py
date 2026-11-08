"""bin/debussy agent (ADR 0011): the first typer command group, over `Sessions`. The grammar is `debussy agent <verb> --id ID`;
the services are stubbed in-process, `ps` also runs end to end through bin/debussy on a throwaway home."""
import io
import json
import os
import subprocess
import sys
import unittest
from types import SimpleNamespace as NS

from tests.support import ROOT, tmp_home

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.api.cli import debussy  # noqa: E402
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
        return NS(session=NS(id="run-1", raw={"id": "run-1", "role": "dev"}))

    def tell(self, id, message):
        self.calls.append(("tell", id, message))
        return NS(outcome="queued", session="claude-9", run="")

    def stop(self, id):
        self.calls.append(("stop", id))
        return NS(id="run-1")

    def wait(self, id, timeout_s=None):
        self.calls.append(("wait", id, timeout_s))
        return NS(status="done", id="run-1", result="fini\n")

    def ps(self, every=False, workers=False):
        self.calls.append(("ps", every, workers))
        return ["run-1 line"]


class Agent(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.svc = Fake()

    def run_cli(self, *argv, svc=None):
        out, err = io.StringIO(), io.StringIO()
        rc = debussy.main(list(argv), home=self.home, environ={}, out=out, err=err, sessions=svc or self.svc)
        return rc, out.getvalue(), err.getvalue()

    def test_spawn_prints_the_id_and_passes_the_options(self):
        rc, out, err = self.run_cli("agent", "spawn", "--role", "dev", "--model", "slow", "--effort", "high", "--budget", "2.5",
                                    "--item", "pr-1", "--item", "pr-2", "--release", "release/v1", "fais", "ceci")
        self.assertEqual((rc, out, err), (0, "run-1\n", ""))
        _, role, prompt, kw = self.svc.calls[-1]
        self.assertEqual((role, prompt), ("dev", "fais ceci"))
        self.assertEqual((kw["model"], kw["effort"], kw["budget_usd"], kw["items"], kw["release"]),
                         ("slow", "high", 2.5, ("pr-1", "pr-2"), "v1"))

    def test_spawn_replay_is_the_old_commands_words(self):
        self.run_cli("agent", "spawn", "--role", "dev", "--model", "slow", "--item", "pr-1", "go")
        self.assertEqual(self.svc.calls[-1][3]["replay"], ("--model", "slow", "--item", "pr-1"))

    def test_spawn_bad_amounts_are_2_and_start_nothing(self):
        for flag in ("--budget", "--alert-usd"):
            for amount in ("nan", "inf", "-inf", "-1", "-0.5", "beaucoup"):
                with self.subTest(flag=flag, amount=amount):
                    rc, out, err = self.run_cli("agent", "spawn", "--role", "dev", flag, amount, "go")
                    self.assertEqual((rc, out), (2, ""))
                    self.assertTrue(err)
        self.assertEqual(self.svc.calls, [])

    def test_spawn_alert_usd_keeps_the_old_syntax(self):
        """`bin/guildery spawn --alert-usd` took digits with an optional fraction and nothing else."""
        for amount in ("1e3", ".5", "+1", "0x10", "1,5"):
            with self.subTest(amount=amount):
                self.assertEqual(self.run_cli("agent", "spawn", "--role", "dev", "--alert-usd", amount, "go")[0], 2)
        self.assertEqual(self.svc.calls, [])
        self.assertEqual(self.run_cli("agent", "spawn", "--role", "dev", "--alert-usd", "0.75", "--budget", "0", "go")[0], 0)
        kw = self.svc.calls[-1][3]
        self.assertEqual((kw["alert_usd"], kw["budget_usd"]), (0.75, 0.0))

    def test_spawn_an_empty_tools_list_is_kept_and_replayed(self):
        """`--tools ""` is « no tools », not « all » (None): it reaches the service and the words a queued start is replayed with."""
        self.run_cli("agent", "spawn", "--role", "dev", "--tools", "", "go")
        kw = self.svc.calls[-1][3]
        self.assertEqual((kw["tools"], kw["replay"]), ("", ("--tools", "")))
        self.run_cli("agent", "spawn", "--role", "dev", "go")
        kw = self.svc.calls[-1][3]
        self.assertEqual((kw["tools"], kw["replay"]), (None, ()))
        self.run_cli("agent", "spawn", "--role", "dev", "--tools", "read,write", "go")
        self.assertEqual(self.svc.calls[-1][3]["replay"], ("--tools", "read,write"))

    def test_spawn_replay_is_never_forced_and_makes_a_relative_cwd_absolute(self):
        self.run_cli("agent", "spawn", "--role", "dev", "--force", "--force-unknown", "--cloud", "--cwd", "sub", "--dept", "ops", "go")
        replay = self.svc.calls[-1][3]["replay"]
        self.assertNotIn("--force", replay)
        self.assertEqual(replay, ("--dept", "ops", "--cwd", f"{os.getcwd()}/sub", "--cloud", "--force-unknown"))
        self.assertIs(self.svc.calls[-1][3]["force"], True)

    def test_spawn_queued_is_accepted_hidden_and_passed_through(self):
        rc, out, err = self.run_cli("agent", "spawn", "--role", "dev", "--queued", "entry-7", "go")
        self.assertEqual((rc, out, err), (0, "run-1\n", ""))
        kw = self.svc.calls[-1][3]
        self.assertEqual(kw["queued"], "entry-7")
        self.assertNotIn("--queued", kw["replay"])
        self.assertNotIn("--queued", self.run_cli("agent", "spawn", "--help")[1])

    def test_spawn_role_starting_with_a_dash_is_refused(self):
        for role in ("-x", "--force"):
            with self.subTest(role=role):
                rc, out, err = self.run_cli("agent", "spawn", f"--role={role}", "go")
                self.assertEqual((rc, out), (2, ""))
                self.assertIn("role", err)
        self.assertEqual(self.svc.calls, [])

    def test_spawn_strips_the_release_prefix_once(self):
        self.run_cli("agent", "spawn", "--role", "dev", "--release", "release/v2", "go")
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
        self.assertEqual(self.run_cli("agent", "spawn", "--role", "dev", "--prompt-file", str(f))[0], 0)
        self.assertEqual(self.svc.calls[-1][2], "depuis un fichier")

    def test_spawn_invalid_is_2_and_starts_nothing(self):
        for argv in (("agent", "spawn", "go"), ("agent", "spawn", "--role", "dev", "--effort", "enorme", "go"),
                     ("agent", "spawn", "--role", "dev", "--budget", "beaucoup", "go"), ("agent", "bogus")):
            with self.subTest(argv=argv):
                rc, _, err = self.run_cli(*argv)
                self.assertEqual(rc, 2, err)
                self.assertTrue(err)
        self.assertEqual(self.svc.calls, [])

    def test_a_refusal_keeps_its_code_and_message(self):
        rc, out, err = self.run_cli("agent", "spawn", "--role", "busy", "go")
        self.assertEqual((rc, out, err), (3, "", "spawn of busy en attente\n"))

    def test_tell_stop_wait_take_the_id_as_an_option(self):
        self.assertEqual(self.run_cli("agent", "tell", "--id", "run-1", "bonjour", "toi"), (0, "queued claude-9\n", ""))
        self.assertEqual(self.svc.calls[-1], ("tell", "run-1", "bonjour toi"))
        self.assertEqual(self.run_cli("agent", "stop", "--id", "run-1"), (0, "stopped run-1\n", ""))
        self.assertEqual(self.run_cli("agent", "wait", "--id", "run-1", "--timeout", "5"), (0, "done run-1\nfini\n", ""))
        self.assertEqual(self.svc.calls[-1], ("wait", "run-1", 5.0))
        self.assertEqual(self.run_cli("agent", "stop")[0], 2)   # --id is required

    def test_tell_is_validated_by_the_shared_request(self):
        before = len(self.svc.calls)
        for message in ("", "   "):
            with self.subTest(message=message):
                rc, out, err = self.run_cli("agent", "tell", "--id", "run-1", message)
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
        rc, out, _ = self.run_cli("agent", "logs", "--id", "run-1")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out.split("--- stderr")[0]), {"id": "run-1", "role": "dev"})
        self.assertTrue(out.endswith("--- stderr\nboom\n"))
        self.assertEqual(self.run_cli("agent", "logs", "--id", "nope")[0], 1)

    def test_ps_flags(self):
        rc, out, _ = self.run_cli("agent", "ps", "-a", "--workers")
        self.assertEqual(rc, 0)
        self.assertEqual(out.splitlines()[1:], ["run-1 line"])
        self.assertEqual(self.svc.calls[-1], ("ps", True, True))

    def test_help_exits_0_on_our_streams(self):
        rc, out, err = self.run_cli("agent", "--help")
        self.assertEqual((rc, err), (0, ""))
        for verb in ("spawn", "ps", "tell", "logs", "stop", "wait"):
            self.assertIn(verb, out)
        self.assertEqual(self.run_cli()[:2], (0, self.run_cli("--help")[1]))   # no arguments: the help, not an error


class EndToEnd(unittest.TestCase):
    def test_ps_through_the_script(self):
        home = tmp_home(self)
        (home / "runtime/sessions/ops-1.json").write_text(json.dumps(
            {"id": "ops-1", "role": "ops", "status": "done", "model": "sonnet", "started_at": "2026-10-19T08:30:00Z", "title": "fini"}))
        env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(home), "GUILDERY_CACHE": str(home / "absent/cache"), "SECRETS_FILE": str(home / "absent.env")}
        r = subprocess.run([str(ROOT / "bin/debussy"), "agent", "ps", "-a"], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ops-1", r.stdout)


if __name__ == "__main__":
    unittest.main()

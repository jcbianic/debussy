"""bin/debussy session (ADR 0013): tell, show, list, stop over a REAL `Sessions` (FakeAgent, a throwaway ledger); the grammar of
every verb, the outputs and the exit codes (SessionError's). The supervisor guard is in test_debussy_guards.py, whoami in
test_debussy_whoami.py, the end-to-end call in test_debussy_whoami.py too."""
import io
import json
import unittest

from tests.guildery.session_fixture import CONF, Case

from debussy.api.cli import debussy


class Cli(Case):
    def cli(self, *args, environ=None, ancestors=None):
        out, err = io.StringIO(), io.StringIO()
        code = debussy.main(list(args), home=self.home, environ=environ or {}, out=out, err=err, sessions=self.svc,
                            ancestors=(lambda: list(ancestors or ())))
        return code, out.getvalue(), err.getvalue()

    def told(self, *args):
        code, out, err = self.cli("session", "tell", *args)
        self.assertEqual((code, err), (0, ""), out)
        return out.split()


class Tell(Cli):
    def test_a_new_name_with_a_role_starts_and_prints_one_line(self):
        outcome, session, run = self.told("--name", "review-1", "--role", "review-1", "--cwd", "/w", "--model", "slow", "--effort", "high",
                                          "--budget", "2.5", "--item", "pr-1", "--item", "pr-2", "--release", "release/v1", "do", "this")
        self.assertEqual(outcome, "started")
        e = self.entry("review-1")
        self.assertEqual((e.id, e.cwd, e.model_role, e.effort, e.budget_usd, e.items, e.release),
                         (session, "/w", "slow", "high", 2.5, ("pr-1", "pr-2"), "v1"))
        self.assertEqual(self.prompt(run).strip().splitlines()[-1], "do this")

    def test_the_id_spelling_is_the_same_option(self):
        self.assertEqual(self.told("--id", "review-2", "--role", "review-2", "go")[0], "started")

    def test_a_missing_name_is_2(self):
        code, out, err = self.cli("session", "tell", "go")
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err)

    def test_an_unknown_name_without_options_is_1_and_starts_nothing(self):
        code, out, err = self.cli("session", "tell", "--name", "review-9", "go")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("no session review-9", err)
        self.assertEqual(len(self.agent.launches), 0)

    def test_an_idle_session_resumes(self):
        t = self.start("card-3")
        self.end(t)
        outcome, session, run = self.told("--name", "card-3", "encore")
        self.assertEqual((outcome, session), ("resumed", t.session))
        self.assertNotEqual(run, t.run)

    def test_a_name_resolves_by_prefix_and_by_run_id(self):
        t = self.start("card-4")
        self.end(t)
        self.assertEqual(self.told("--name", t.session[:6], "x")[0], "resumed")
        run = self.svc.get(t.session).run.id
        self.agent.finish(run)
        self.svc.get(t.session, wait_s=0)
        self.assertEqual(self.told("--name", run, "y")[0], "resumed")

    def test_a_running_session_queues(self):
        t = self.start("review-5")
        outcome, session, run = self.told("--name", "review-5", "plus tard")
        self.assertEqual((outcome, session, run), ("queued", t.session, t.run))

    def test_a_held_start_is_exit_0_with_an_empty_run(self):
        self.build(conf=CONF.replace('SPAWN_GAP_S="0"', 'SPAWN_GAP_S="600"'))
        self.start("review-6a")
        code, out, err = self.cli("session", "tell", "--name", "review-6b", "--role", "review-6b", "go")
        self.assertEqual((code, err), (0, ""))
        words = out.split()
        self.assertEqual((words[0], len(words)), ("held", 2))
        self.assertTrue(out.endswith(words[1] + "\n"))

    def test_start_options_for_an_existing_session_are_2(self):
        self.start("review-7")
        code, out, err = self.cli("session", "tell", "--name", "review-7", "--role", "review-7", "go")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("options apply at start only", err)

    def test_fresh_opens_a_new_session_under_the_name(self):
        t = self.start("review-8")
        self.end(t)
        outcome, session, _ = self.told("--name", "review-8", "--fresh", "--role", "review-8", "autre")
        self.assertEqual(outcome, "started")
        self.assertNotEqual(session, t.session)
        self.assertEqual(self.entry("review-8").id, session)

    def test_fresh_while_a_run_goes_is_4(self):
        self.start("review-8b")
        code, _, err = self.cli("session", "tell", "--name", "review-8b", "--fresh", "go")
        self.assertEqual(code, 4, err)

    def test_options_without_a_role_are_2(self):
        for flag in (("--cwd", "/w"), ("--cloud",), ("--item", "pr-1")):
            with self.subTest(flag=flag):
                code, out, err = self.cli("session", "tell", "--name", "review-10", *flag, "go")
                self.assertEqual((code, out), (2, ""))
                self.assertIn("role", err)
        self.assertEqual(len(self.agent.launches), 0)

    def test_the_gate_flags_are_no_start_options(self):
        """--force and --force-unknown are about the gates, for a resume as much as for a start: alone they start nothing (1)."""
        for flag in ("--force", "--force-unknown"):
            code, out, err = self.cli("session", "tell", "--name", "review-11", flag, "go")
            self.assertEqual((code, out), (1, ""), flag)
            self.assertIn("give the start options", err)
        self.assertEqual(len(self.agent.launches), 0)

    def test_bad_values_are_2(self):
        for flag, value in (("--budget", "-1"), ("--budget", "nan"), ("--alert-usd", "beaucoup"), ("--alert-usd", "1e3"),
                            ("--effort", "enorme"), ("--role", "-x")):
            with self.subTest(flag=flag, value=value):
                args = ["--name", "review-11", "--role", "review-11", "go"] if flag != "--role" else ["--name", "review-11", "go"]
                code, out, err = self.cli("session", "tell", *args, f"{flag}={value}")
                self.assertEqual((code, out), (2, ""))
                self.assertTrue(err)
        self.assertEqual(len(self.agent.launches), 0)

    def test_an_empty_tools_list_is_none_and_zero_amounts_are_kept(self):
        self.told("--name", "review-12", "--role", "review-12", "--tools", "", "--budget", "0", "--alert-usd", "0.75", "go")
        e = self.entry("review-12")
        self.assertEqual((e.tools, e.budget_usd, e.alert_usd), ((), 0.0, 0.75))

    def test_a_blank_text_is_2(self):
        self.start("review-13")
        for text in ("", "   "):
            with self.subTest(text=text):
                code, out, err = self.cli("session", "tell", "--name", "review-13", text)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("text", err)

    def test_the_text_from_a_file(self):
        f = self.home / "p.txt"
        f.write_text("depuis un fichier")
        _, _, run = self.told("--name", "review-14", "--role", "review-14", "--prompt-file", str(f))
        self.assertIn("depuis un fichier", self.prompt(run))
        code, _, err = self.cli("session", "tell", "--name", "review-14", "--prompt-file", str(self.home / "absent"))
        self.assertEqual(code, 1, err)

    def test_no_await_is_kept_on_the_message(self):
        self.start("review-15")
        self.told("--name", "review-15", "--no-await", "fyi")
        self.assertEqual([bool(m.awaited) for m in self.svc.get("review-15").pending], [False])

    def test_a_refusal_keeps_its_code_and_message(self):
        self.put("operating/PAUSE", "x")
        code, out, err = self.cli("session", "tell", "--name", "review-16", "--role", "review-16", "go")
        self.assertEqual((code, out), (3, ""))
        self.assertTrue(err)

    def test_no_argument_is_2(self):
        self.assertEqual(self.cli("session", "tell", "--name")[0], 2)


class Show(Cli):
    def test_show_a_session(self):
        t = self.start("review-20", cwd="/w")
        code, out, err = self.cli("session", "show", "--name", "review-20")
        self.assertEqual((code, err), (0, ""))
        lines = out.splitlines()
        self.assertEqual(lines[0], f"session {t.session}")
        for expected in ("name review-20", "role review-20", "status running", "cwd /w", f"run {t.run} 1 running", "pending 0"):
            self.assertIn(expected, lines)

    def test_show_the_result_and_the_runs(self):
        t = self.start("review-21")
        self.end(t, result="fini")
        code, out, _ = self.cli("session", "show", "--id", "review-21", "--runs")
        self.assertEqual(code, 0)
        self.assertIn("--- result\nfini\n", out)
        self.assertEqual(sum(1 for line in out.splitlines() if line.startswith("run 1 ")), 1)

    def test_show_pending_messages(self):
        self.start("review-22")
        self.told_to("review-22", "un", "deux")
        self.assertIn("pending 1", self.cli("session", "show", "--name", "review-22")[1])

    def told_to(self, name, *text):
        self.assertEqual(self.cli("session", "tell", "--name", name, *text)[0], 0)

    def test_show_wait_settles_a_finished_run(self):
        t = self.start("review-23")
        self.agent_of(t).finish(t.run, result="ok")
        code, out, _ = self.cli("session", "show", "--name", "review-23", "--wait", "0")
        self.assertEqual(code, 0)
        self.assertIn("status done", out)
        self.assertIn("--- result\nok", out)

    def test_show_json(self):
        t = self.start("review-24")
        code, out, _ = self.cli("session", "show", "--name", "review-24", "--json")
        doc = json.loads(out)
        self.assertEqual((code, doc["entry"]["id"], doc["run"]["id"], doc["running"]), (0, t.session, t.run, True))

    def test_show_unknown_is_1(self):
        code, out, err = self.cli("session", "show", "--name", "nope")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("no session nope", err)

    def test_show_without_a_name_is_the_declared_session(self):
        t = self.start("review-25")
        self.build(environ={"GUILDERY_SESSION_ID": t.session})
        code, out, _ = self.cli("session", "show", environ={"GUILDERY_SESSION_ID": t.session})
        self.assertEqual((code, out.splitlines()[0]), (0, f"session {t.session}"))
        code, out, _ = self.cli("session", "show", environ={"GUILDERY_RUN_ID": t.run})
        self.assertEqual((code, out.splitlines()[0]), (0, f"session {t.session}"))

    def test_show_without_a_name_nor_declaration_is_3(self):
        self.assertEqual(self.cli("session", "show")[::2], (3, "no session: give --name, or declare one (GUILDERY_SESSION_ID)\n"))

    def test_show_bad_numbers_are_2(self):
        self.start("review-26")
        for flag, v in (("--steps", "-1"), ("--steps", "x"), ("--wait", "-1")):
            self.assertEqual(self.cli("session", "show", "--name", "review-26", flag, v)[0], 2)


class List(Cli):
    def listing(self, *args):
        code, out, err = self.cli("session", "list", *args)
        self.assertEqual((code, err), (0, ""))
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("ID"))
        self.assertTrue(lines[-1].startswith("capacity "))
        return [line.split()[1] for line in lines[1:-1]], lines[-1]

    def test_the_active_sessions_then_the_capacity(self):
        self.start("review-30")
        done = self.start("review-31")
        self.end(done)
        names, cap = self.listing()
        self.assertEqual(names, ["review-30"])
        self.assertRegex(cap, r"^capacity workers 1/\d+ waiting 0 saturation ")
        self.assertEqual(sorted(self.listing("-a")[0]), ["review-30", "review-31"])

    def test_the_filters(self):
        self.start("review-32", role="review", cwd="/a")
        self.start("grill-1", role="grill", cwd="/b")
        self.assertEqual(self.listing("--role", "grill")[0], ["grill-1"])
        self.assertEqual(self.listing("--cwd", "/a")[0], ["review-32"])
        self.assertEqual(len(self.listing("--status", "running", "--limit", "1")[0]), 1)
        self.assertEqual(self.listing("--kind", "builder")[0], [])

    def test_json(self):
        t = self.start("review-33")
        code, out, _ = self.cli("session", "list", "--json")
        doc = json.loads(out)
        self.assertEqual((code, [v["entry"]["id"] for v in doc["sessions"]], doc["capacity"]["workers"]), (0, [t.session], 1))

    def test_bad_filters_are_2(self):
        for argv in (("--status", "bogus"), ("--kind", "bogus"), ("--limit", "-1")):
            with self.subTest(argv=argv):
                code, out, err = self.cli("session", "list", *argv)
                self.assertEqual((code, out), (2, ""))
                self.assertTrue(err)

    def test_nothing_running_is_a_header_and_the_capacity(self):
        code, out, _ = self.cli("session", "list")
        self.assertEqual((code, len(out.splitlines())), (0, 2))


class Stop(Cli):
    def test_stop_a_running_session(self):
        t = self.start("review-40")
        self.assertEqual(self.cli("session", "stop", "--name", "review-40"), (0, f"stopped {t.session} {t.run}\n", ""))
        self.assertEqual(self.svc.get("review-40").entry.status, "stopped")
        self.assertFalse(self.entry("review-40").closed)

    def test_reason_and_drain_close_it(self):
        self.start("review-41")
        self.assertEqual(self.cli("session", "stop", "--name", "review-41", "--reason", "plus besoin")[0], 0)
        self.assertTrue(self.entry("review-41").closed)
        self.start("review-42")
        self.assertEqual(self.cli("session", "stop", "--name", "review-42", "--drain")[0], 0)
        self.assertTrue(self.entry("review-42").closed)

    def test_unknown_is_1_and_no_name_is_2(self):
        self.assertEqual(self.cli("session", "stop", "--name", "nope")[0], 1)
        self.assertEqual(self.cli("session", "stop")[0], 2)


class Grammar(Cli):
    def test_the_help_of_every_verb(self):
        for verb in ("tell", "show", "list", "stop"):
            with self.subTest(verb=verb):
                code, out, err = self.cli("session", verb, "--help")
                self.assertEqual((code, err), (0, ""))
                self.assertIn("Usage", out)
        self.assertEqual(self.cli("session", "--help")[0], 0)
        self.assertEqual(self.cli("whoami", "--help")[0], 0)

    def test_the_tell_help_names_the_start_options(self):
        out = self.cli("session", "tell", "--help")[1]
        for opt in ("--name", "--id", "--fresh", "--no-await", "--role", "--cwd", "--model", "--effort", "--budget", "--alert-usd",
                    "--tools", "--thread", "--item", "--release", "--dept", "--context", "--board", "--cloud", "--force",
                    "--force-unknown", "--prompt-file"):
            self.assertIn(opt, out)

    def test_the_old_verbs_are_gone(self):
        for verb in ("start", "resume", "wait", "logs", "runs", "reconcile", "whoami"):
            with self.subTest(verb=verb):
                self.assertEqual(self.cli("session", verb)[0], 2)


if __name__ == "__main__":
    unittest.main()

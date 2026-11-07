"""bin/guildery supervise scan [--json]: one row per live orchestrated card, its class and signals; read-only (SUP-1).
bin/guildery supervise wake <instance> --reason R --brief-file F: a thin parse over Supervision.wake (SUP-7)."""
import io
import json
import sys

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.api.cli import _supervise as cli_supervise  # noqa: E402
from guildery.api.cli import guildery as cli  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.sessions import Sessions  # noqa: E402
from guildery.service.supervision import Supervision  # noqa: E402
from tests.guildery.test_supervision_scan import NOW, Gather, ago, use  # noqa: E402
from tests.guildery import test_supervisor_runtime as runtime  # noqa: E402
from tests.guildery.test_supervisor_runtime import Sup  # noqa: E402
from tests.guildery.test_supervise_verbs import Verbs  # noqa: E402


class Supervise(Gather):
    def cli(self, *args, inject: bool = True):
        out, err = io.StringIO(), io.StringIO()
        sup = Supervision(self.home, StateStore(self.home), Settings.load(self.home, self.env), CardJournal.for_tree(self.home, self.env),
                          Sessions.for_tree(self.home, self.env, supervised=False), clock=lambda: NOW) if inject else None
        code = cli.main(["supervise", *args], home=self.home, environ=self.env, out=out, err=err, supervision=sup)
        return code, out.getvalue(), err.getvalue()

    def busy(self):
        """c1 runs, its main thread quiet 30 min with a Bash call 12 min old in a live sub-agent written 3 min ago."""
        self.card()
        self.put_run()
        self.files(30, use("tA", "Agent", 30))
        self.subagent("a1", 3, finished=False, body=use("b1", "Bash", 12))

    def snapshot(self):
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in self.home.rglob("*")}

    def test_a_row_says_the_class_the_run_and_its_signals(self):
        self.busy()
        code, out, _ = self.cli("scan")
        self.assertEqual(code, 0)
        self.assertEqual(out, "c1  moving  run R1 running · activité 3 min · outil Bash 12 min · sous-agents 1\n")

    def test_a_judgment_class_is_marked_and_a_wait_shown(self):
        self.card()
        self.put_run(status="done")
        self.line("c1", "ask", 41, id="q2", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                  recommendation={"option": "a", "why": "w"}, validate=False)
        self.write("runtime/presence.json", json.dumps({"span_start": "2026-11-05T13:40:00Z", "last_active_at": "2026-11-05T13:59:00Z"}))
        code, out, _ = self.cli("scan")
        self.assertEqual(out, "c1  director-overdue !  run R1 done · activité 60 min · attente 41 min (q2)\n")

    def test_json_rows(self):
        self.busy()
        code, out, _ = self.cli("scan", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [{"card": "c1", "class": "moving", "key": "R1", "since": "2026-11-05T13:00:00Z", "judgment": False,
                                            "run": "R1", "status": "running", "activity_age_s": 180, "tool": "Bash", "tool_age_s": 720,
                                            "subagents_live": 1, "awaiting": None, "wait_age_s": None}])

    def test_no_live_card(self):
        self.assertEqual(self.cli("scan"), (0, "aucune carte orchestrée\n", ""))
        self.assertEqual(self.cli("scan", "--json")[:2], (0, "[]\n"))

    def test_usage(self):
        code, _, err = self.cli("bogus")
        self.assertEqual(code, 2)
        self.assertIn("supervise", err)
        self.assertEqual(self.cli("scan", "--yaml")[0], 2)
        self.assertEqual(self.cli()[0], 2)

    def test_scan_writes_nothing_and_lists_the_live_orchestrated_cards_only(self):
        for cid in ("c1", "c2", "c3", "c4"):
            self.card(cid)
        self.line("c4", "answer", 5, "director", verdict="close")
        self.card("c5", mode="classic")
        self.put_run(cid="c1")
        self.files(25, use("t1", "Bash", 25))
        self.put_run(id="R2", cid="c2", status="failed", started=80)
        before = self.snapshot()
        code, out, _ = self.cli("scan", inject=False)
        self.assertEqual(code, 0)
        self.assertEqual([line.split()[0] for line in out.splitlines()], ["c1", "c2", "c3"])
        code, out, _ = self.cli("scan", "--json", inject=False)
        self.assertEqual([r["card"] for r in json.loads(out)], ["c1", "c2", "c3"])
        self.assertEqual(self.snapshot(), before)

    def test_a_landed_card_is_not_listed(self):
        self.card()
        self.line("c1", "build", 60, worktree="w", branch="improve-c1")
        self.line("c1", "ready", 55)
        self.put_run(status="done")
        self.write(f"memory/log/events/{ago(0).date()}.jsonl", json.dumps({"ts": ago(10).isoformat(), "kind": "land.ok", "slug": "improve-c1"}) + "\n")
        self.assertEqual(self.cli("scan"), (0, "aucune carte orchestrée\n", ""))


class SuperviseWake(Sup):
    """exit 0 opened (the run on stdout), 3 held or refused (the cause on stderr), 2 invalid; the ledger's `by` is the
    dispatcher's session when one calls, else director."""

    def cli(self, *args, environ=None):
        out, err = io.StringIO(), io.StringIO()
        env = {} if environ is None else environ
        code = cli.main(["supervise", *args], home=self.home, environ=env, out=out, err=err, supervision=self.sup(environ=env))
        return code, out.getvalue(), err.getvalue()

    def conf_with_wake_on(self):
        from tests.guildery.test_supervisor_runtime import SUP_CONF
        return SUP_CONF + 'SUP_WAKE="on"\n'

    def brief(self, text="- c1 · class run-silent · run R1 running"):
        self.put("brief.md", text)
        return str(self.home / "brief.md")

    def ledger(self):
        return [json.loads(l) for l in (self.home / "runtime/supervision/actions.jsonl").read_text().splitlines()]

    def test_a_wake_opens_and_says_its_run(self):
        code, out, err = self.cli("wake", "tm-self-1", "--reason", "changed cards", "--brief-file", self.brief())
        self.assertEqual((code, err), (0, ""))
        [(launch, _)] = self.agent.launches
        self.assertEqual(out, f"{launch.id}\n")
        self.assertIn("- c1 · class run-silent · run R1 running", launch.prompt_file.read_text())
        self.assertIn("reason: changed cards", launch.prompt_file.read_text())
        self.assertEqual([(l["by"], l["verb"]) for l in self.ledger()], [("director", "wake")])

    def test_a_wake_fed_to_a_resident_is_0_and_says_its_run(self):
        self.build(runtime.SUP_CONF + 'SUP_RESIDENT="on"\n')
        self.feed_fn = lambda fifo, text, **kw: True
        code, first, _ = self.cli("wake", "tm-self-1", "--reason", "r", "--brief-file", self.brief())
        code2, out, err = self.cli("wake", "tm-self-1", "--reason", "again", "--brief-file", self.brief())
        self.assertEqual((code, code2, err), (0, 0, ""))
        self.assertEqual(out, first)   # the same run: the resident
        self.assertEqual(len(self.agent.launches), 1)

    def test_deliver_shows_the_inbox_now_and_says_its_run(self):
        self.build(self.conf_with_wake_on())
        self.put("runtime/supervision/tm/tm-self-1.json", {"id": "tm-self-1", "board": "self", "created_at": "2026-11-01T09:00:00+01:00",
                                                           "slots": [], "failures": 0})
        self.sup().post("tm-self-1", "look at c2", sender="director")
        code, out, err = self.cli("deliver", "tm-self-1")
        self.assertEqual((code, err), (0, ""))
        [(launch, _)] = self.agent.launches
        self.assertEqual(out, f"{launch.id}\n")
        self.assertIn("reason: inbox (1)", launch.prompt_file.read_text())
        self.assertEqual([(l["by"], l["verb"], l["reason"]) for l in self.ledger()], [("director", "wake", "inbox (1)")])

    def test_a_held_delivery_is_3_with_its_cause_and_a_bad_call_is_usage(self):
        code, out, err = self.cli("deliver", "tm-self-1")      # SUP_WAKE is not on here: the tick is the only waker
        self.assertEqual((code, out), (3, ""))
        self.assertIn("SUP_WAKE", err)
        self.assertEqual(self.agent.launches, [])
        for bad in ((), ("boardmaster",), ("tm-self-1", "x"), ("--x",)):
            with self.subTest(bad=bad), self.assertRaises(cli_supervise.Usage):
                cli_supervise.main(["deliver", *bad], io.StringIO(), lambda supervised: self.sup())

    def test_a_held_wake_is_3_with_its_cause(self):
        self.put("operating/NO_IMPROVE", "pause\n")
        code, out, err = self.cli("wake", "tm-self-1", "--reason", "r", "--brief-file", self.brief())
        self.assertEqual((code, out), (3, ""))
        self.assertIn("NO_IMPROVE", err)
        self.assertEqual(self.agent.launches, [])

    def test_a_supervisor_caller_is_3_and_a_dispatcher_signs_the_ledger(self):
        self.put("runtime/sessions/S-tm.json", {"id": "S-tm", "role": "tm-self-2", "status": "done", "started_at": "2026-11-03T09:00:00+01:00"})
        self.put("runtime/sessions/S-dis.json", {"id": "S-dis", "role": "dispatch-self", "status": "done", "started_at": "2026-11-03T09:00:00+01:00"})
        code, _, err = self.cli("wake", "tm-self-1", "--reason", "r", "--brief-file", self.brief(), environ={"GUILDERY_SESSION_ID": "S-tm"})
        self.assertEqual(code, 3)
        self.assertIn("caller", err)
        code, _, _ = self.cli("wake", "tm-self-1", "--reason", "r", "--brief-file", self.brief(), environ={"GUILDERY_SESSION_ID": "S-dis"})
        self.assertEqual(code, 0)
        self.assertEqual([l["by"] for l in self.ledger()], ["dispatch-self"])

    def test_another_session_signs_with_its_role_never_as_the_director(self):
        """Review 1, Y5: an orchestrator or the governor is not the Director; an id with no record is « manual »."""
        self.put("runtime/sessions/S-gov.json", {"id": "S-gov", "role": "governor", "status": "done", "started_at": "2026-11-03T09:00:00+01:00"})
        self.cli("wake", "tm-self-1", "--reason", "r", "--brief-file", self.brief(), environ={"GUILDERY_SESSION_ID": "S-gov"})
        self.end(self.svc.list(status="running")[0], cost=0.1)
        self.cli("wake", "tm-self-1", "--reason", "r", "--brief-file", self.brief(), environ={"GUILDERY_SESSION_ID": "S-gone"})
        self.assertEqual([l["by"] for l in self.ledger()], ["governor", "manual"])

    def test_an_instance_s_records_are_read_where_its_conf_puts_them(self):
        """Review 1, Y5: GUILDERY_STATE_DIR moves runtime/sessions/; the caller is looked up there."""
        state = self.home / "state"
        self.put("guildery.conf", (self.home / "guildery.conf").read_text() + 'SESSIONS="$GUILDERY_STATE_DIR/runtime/sessions"\n')
        self.put("state/runtime/sessions/S-dis.json", {"id": "S-dis", "role": "dispatch-self", "status": "done", "started_at": "2026-11-03T09:00:00+01:00"})
        code, _, _ = self.cli("wake", "tm-self-1", "--reason", "r", "--brief-file", self.brief(),
                              environ={"GUILDERY_SESSION_ID": "S-dis", "GUILDERY_STATE_DIR": str(state)})
        self.assertEqual(code, 0)
        self.assertEqual([l["by"] for l in self.ledger()], ["dispatch-self"])

    def test_invalid_arguments_are_2_and_start_nothing(self):
        f = self.brief()
        for args in (("wake",), ("wake", "tm-self-1", "--brief-file", f), ("wake", "tm-self-1", "--reason", "r"),
                     ("wake", "tm-self-1", "--reason", "", "--brief-file", f), ("wake", "tm-self-1", "--reason", "r", "--brief-file", f, "x"),
                     ("wake", "card-c1", "--reason", "r", "--brief-file", f),
                     ("wake", "tm-self-1", "--reason", "r", "--brief-file", str(self.home / "missing.md"))):
            with self.subTest(args=args):
                self.assertEqual(self.cli(*args)[0], 2)
        self.assertEqual(self.agent.launches, [])


class SuperviseVerbs(Verbs):
    """bin/guildery supervise <verb> [<card>] [--topic T] [--run R] [--to X] [-- text…]: a thin parse over SupervisorVerbs.call;
    its code is the exit code, its text on stdout, why on stderr."""

    def cli(self, *args, environ=None):
        out, err = io.StringIO(), io.StringIO()
        env = self.tm if environ is None else environ
        code = cli.main(["supervise", *args], home=self.home, environ=env, out=out, err=err, verbs=self.verbs(env))
        return code, out.getvalue(), err.getvalue()

    def test_look_prints_the_card(self):
        run = self.card()
        code, out, err = self.cli("look", "c1")
        self.assertEqual((code, err), (0, ""))
        self.assertIn(f"run {run.id} running", out)

    def test_a_refusal_is_3_with_why_on_stderr(self):
        self.card("c2")
        code, out, err = self.cli("look", "c2")
        self.assertEqual((code, out), (3, ""))
        self.assertIn("custody", err)

    def test_invalid_arguments_are_2(self):
        self.card()
        for args in (("look",), ("look", "c1", "c2"), ("look", "c1", "--run"), ("look", "c1", "--color", "red"), ("propose", "--", "{}")):
            with self.subTest(args=args):
                self.assertEqual(self.cli(*args)[0], 2)
        self.assertFalse((self.home / "runtime/supervision/actions.jsonl").exists())

    def test_a_note_and_a_memo_take_their_text_after_the_double_dash(self):
        self.card()
        self.assertEqual(self.cli("note", "c1", "--topic", "flag", "--", "Le", "Director", "doit", "trancher.")[0], 0)
        last = json.loads((self.home / "memory/log/cards/c1.jsonl").read_text().splitlines()[-1])
        self.assertEqual((last["topic"], last["text"]), ("flag", "Le Director doit trancher."))
        self.assertEqual(self.cli("memo", "--", "fini")[0], 0)
        self.assertEqual((self.home / "memory/log/supervision/tm-self-1.md").read_text(), "fini\n")

    def test_reassign_takes_its_destination_and_stop_its_run(self):
        self.card()
        code, out, _ = self.cli("reassign", "c1", "--to", "new", environ=self.bm)
        self.assertEqual(code, 0)
        self.assertIn("tm-self-3", out)
        code, _, err = self.cli("stop", "c1", "--run", "R-none", environ=self.bm)
        self.assertEqual(code, 3)
        self.assertIn("task-master", err)

    def test_message_takes_its_task_master_and_the_help_lists_it(self):
        code, out, _ = self.cli("message", "--to", "tm-self-1", "--", "Regarde", "c1.", environ=self.bm)
        self.assertEqual(code, 0)
        self.assertIn("told tm-self-1", out)
        self.assertEqual(self.cli("message", "--to", "new", "--", "x", environ=self.bm)[0], 2)
        self.assertIn("message", cli_supervise.USAGE)

    def test_an_aside_prints_the_answer(self):
        self.card()
        self.assertEqual(self.cli("aside", "c1", "--", "Pourquoi", "?"), (0, "fake answer\n", ""))
        self.assertEqual(self.asker.asks[0].question.rstrip().splitlines()[-1], "Pourquoi ?")

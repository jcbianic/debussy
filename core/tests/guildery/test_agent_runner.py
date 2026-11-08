"""agent_runner: the AgentRunner port (launch, send, observe, kill), ClaudeLocal's command line, its supervisor's reports
and its reading of a stream and a transcript, and the FakeAgent that stands in for it; one contract suite runs on both.

ClaudeLocal runs a stub script (written here), never `claude`. Every run id is fresh: the supervisor reaps what carries
its GUILDERY_RUN_ID in its cgroup, and tests run side by side.
"""
import json
import os
import stat
import sys
import tempfile
import time
import unittest
import uuid
from unittest import mock
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository import agent_runner  # noqa: E402
from guildery.repository.agent_fake import FakeAgent  # noqa: E402
from guildery.repository.agent_runner import AgentRunner, ClaudeLocal, CloudError, Context, Launch, Ref, Subagent  # noqa: E402

SID = "11111111-2222-3333-4444-555555555555"
PRICES = {"claude-sonnet-5-5": {"in": 2, "out": 10, "cacheRead": 0.1, "cacheWrite5m": 2.5, "cacheWrite1h": 4},
          "*": {"in": 4, "out": 20, "cacheRead": 0.2, "cacheWrite5m": 5, "cacheWrite1h": 8}}


def assistant(msg_id, text="hi", model="claude-sonnet-5-5", out=100, parent=None, tool=None):
    content = [{"type": "text", "text": text}] + ([{"type": "tool_use", "name": "Bash", "input": {"command": tool}}] if tool else [])
    return {"type": "assistant", "parent_tool_use_id": parent, "timestamp": "2026-11-03T10:00:00Z",
            "message": {"id": msg_id, "model": model, "content": content,
                        "usage": {"input_tokens": 10, "output_tokens": out, "cache_read_input_tokens": 1000,
                                  "cache_creation_input_tokens": 500}}}


def jl(*docs):
    return "".join(json.dumps(d) + "\n" for d in docs)


def wait_for(cond, what: str, timeout: float = 15):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        got = cond()
        if got:
            return got
        time.sleep(0.02)
    raise AssertionError(f"timed out: {what}")


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.logs = self.tmp / "logs"
        self.claude_dir = self.tmp / "claude"
        self.stub = self.tmp / "claude-stub"
        self.run_id = f"run-{uuid.uuid4().hex[:12]}"
        self.cli = ClaudeLocal(self.logs, self.claude_dir, PRICES, claude=str(self.stub))
        self.addCleanup(self.settle)

    def settle(self):
        """Every supervisor this test started has ended (killed if still there): none outlives its test."""
        for proc in self.cli._procs.values():
            if proc.poll() is None:
                self.cli.kill(Ref("", proc.pid))
            proc.wait(timeout=20)

    def stub_prints(self, stream: str, rc: int = 0):
        (self.tmp / "stream.jsonl").write_text(stream)
        self.stub.write_text('#!/bin/sh\nd=$(dirname "$0")\nfor a in "$@"; do printf "%s\\n" "$a"; done > "$d/argv"\n'
                             'env | grep "^GUILDERY_" | sort > "$d/env"\n'
                             f'cat > "$d/stdin"\ncat "$d/stream.jsonl"\nexit {rc}\n')
        self.stub.chmod(self.stub.stat().st_mode | stat.S_IXUSR)

    def launch(self, **kw) -> Launch:
        prompt = self.tmp / "p.md"
        prompt.write_text("do the thing\n")
        return Launch(**{"session": SID, "run": self.run_id, "prompt_file": prompt, "cwd": str(self.tmp),
                         "model": "claude-sonnet-5-5", "home": "/guildery", **kw})

    def run_to_end(self, ref: Ref):
        return wait_for(lambda: (ev := self.cli.observe(ref)) and not ev.alive and ev.exit_code is not None and ev,
                        "the stub did not end")


# ---------------------------------------------------------------- the contract, on both adapters

class Contract:
    """What the Sessions module relies on, whichever adapter: `runner()` builds it, `end(runner, ref)` makes the run end
    (or waits for it), `running(launch)` the launch of a run that keeps going until killed."""

    def runner(self) -> AgentRunner: ...
    def end(self, runner, ref) -> None: ...
    def running(self) -> Launch: ...

    def test_launch_observe_kill(self):
        r, l = self.runner(), self.running()
        ref = r.launch(l)
        self.assertEqual((ref.run, ref.session), (l.run, l.session))
        self.assertIsNotNone(ref.pid)
        self.assertTrue(r.observe(ref).alive)
        r.kill(ref)
        wait_for(lambda: not r.observe(ref).alive, "the run outlived its kill")

    def test_send_resumes_an_existing_session(self):
        r, l = self.runner(), self.running()
        ref = r.send("aaaa-session", l)
        self.assertEqual((ref.run, ref.session), (l.run, "aaaa-session"))
        self.assertEqual(r.observe(ref).session, "aaaa-session")
        r.kill(ref)
        wait_for(lambda: not r.observe(ref).alive, "the run outlived its kill")

    def test_an_unknown_run_reads_gone(self):
        ev = self.runner().observe(Ref("never-started", None, "s"))
        self.assertFalse(ev.alive)
        self.assertIsNone(ev.exit_code)

    def test_steps_only_when_asked(self):
        r, l = self.runner(), self.running()
        ref = r.launch(l)
        self.assertEqual(r.observe(ref).steps, ())
        r.kill(ref)
        wait_for(lambda: not r.observe(ref).alive, "the run outlived its kill")


class FakeContract(Contract, unittest.TestCase):
    def runner(self):
        return FakeAgent()

    def running(self):
        return Launch(SID, f"run-{uuid.uuid4().hex[:8]}", Path("/p"), "/cwd", "m", "/h")


class LocalContract(Contract, Case):
    def runner(self):
        self.stub.write_text('#!/bin/sh\nexec sleep 30\n')
        self.stub.chmod(0o755)
        return self.cli

    def running(self):
        return self.launch()


# ---------------------------------------------------------------- ClaudeLocal

class ClaudeLocalRun(Case):
    def test_a_new_session_gets_the_options_and_the_ledgers_uuid(self):
        self.stub_prints("")
        ref = self.cli.launch(self.launch(effort="high", budget_usd=30, tools="read,write,Bash"))
        self.run_to_end(ref)
        self.assertEqual((self.tmp / "argv").read_text().split("\n")[:-1], [
            "-p", "--output-format", "stream-json", "--verbose", "--model", "claude-sonnet-5-5",
            "--permission-mode", "bypassPermissions", "--add-dir", "/guildery", "--setting-sources", "project,local",
            "--strict-mcp-config", "--settings", '{"autoMemoryEnabled": false, "disableAllHooks": true}',
            "--effort", "high", "--tools", "Read,Write,Bash", "--max-budget-usd", "30", "--session-id", SID])
        self.assertEqual((self.tmp / "stdin").read_text(), "do the thing\n")   # the prompt is stdin
        self.assertEqual((ref.run, ref.session), (self.run_id, SID))
        self.assertTrue((self.logs / f"{self.run_id}.jsonl").exists())     # the run's files are named after the run

    def test_the_process_gets_the_session_and_the_run_in_its_environment(self):
        self.stub_prints("")
        self.run_to_end(self.cli.send("aaaa", self.launch()))
        env = dict(line.split("=", 1) for line in (self.tmp / "env").read_text().splitlines())
        self.assertEqual((env["GUILDERY_SESSION_ID"], env["GUILDERY_RUN_ID"]), (SID, self.run_id))

    def test_a_message_resumes_the_session_and_unset_options_are_left_out(self):
        self.stub_prints("")
        ref = self.cli.send("aaaa", self.launch())
        self.run_to_end(ref)
        argv = (self.tmp / "argv").read_text().split("\n")
        self.assertEqual(argv[-3:-1], ["--resume", "aaaa"])
        for flag in ("--effort", "--tools", "--max-budget-usd", "--session-id"):
            self.assertNotIn(flag, argv)
        self.assertEqual(ref.session, "aaaa")

    def test_permissions_are_merged_into_the_settings_and_none_leaves_the_args_as_they_were(self):
        perms = {"deny": ["Bash(git push:*)", "Bash(gh pr merge:*)"], "additionalDirectories": ["/product"]}
        args = agent_runner._arguments(self.launch(permissions=perms))
        self.assertEqual(json.loads(args[args.index("--settings") + 1]),
                         {"autoMemoryEnabled": False, "disableAllHooks": True, "permissions": perms})
        self.assertEqual(agent_runner._arguments(self.launch())[-1], agent_runner.SETTINGS)

    def test_no_tools_is_an_empty_tools_option(self):
        self.stub_prints("")
        self.run_to_end(self.cli.launch(self.launch(tools="")))
        argv = (self.tmp / "argv").read_text().split("\n")
        self.assertEqual(argv[argv.index("--tools") + 1], "")

    def test_the_exit_code_is_read_and_a_missing_claude_is_127(self):
        self.stub_prints("", rc=3)
        self.assertEqual(self.run_to_end(self.cli.launch(self.launch())).exit_code, 3)
        self.stub.unlink()
        self.assertEqual(self.run_to_end(self.cli.launch(self.launch())).exit_code, 127)

    def test_kill_ends_the_process_group(self):
        self.stub.write_text('#!/bin/sh\ntouch "$(dirname "$0")/started"\nexec sleep 30\n')
        self.stub.chmod(0o755)
        ref = self.cli.launch(self.launch())
        wait_for(lambda: (self.tmp / "started").exists(), "the stub started")   # the TERM goes to a run under way
        self.assertTrue(self.cli.observe(ref).alive)
        self.cli.kill(ref)
        self.assertNotEqual(self.run_to_end(ref).exit_code, 0)   # sleep took the TERM and the supervisor recorded it

    def test_what_the_run_left_running_is_reaped_before_its_end(self):
        # the stub detaches a sleeper (out of the supervisor's lineage: its parent exits) and exits at once
        self.stub.write_text('#!/bin/sh\nd=$(dirname "$0")\n(sleep 60 & echo $! > "$d/left.pid")\nexit 0\n')
        self.stub.chmod(0o755)
        self.run_to_end(self.cli.launch(self.launch()))
        pid = int((self.tmp / "left.pid").read_text())
        wait_for(lambda: not agent_runner._alive(pid) or _zombie(pid), "the leftover was not reaped")
        self.assertIn("reaped", (self.logs / f"{self.run_id}.err").read_text())

    def test_the_legacy_names_still_import(self):
        self.assertIs(agent_runner.ClaudeCli, ClaudeLocal)   # LEGACY: removed with the old Sessions
        self.assertEqual((self.launch().id, Ref("r1").id), (self.run_id, "r1"))


def _zombie(pid: int) -> bool:
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] == "Z"
    except (OSError, IndexError):
        return True


class ClaudeLocalResident(Case):
    """A resident run: claude reads stream-json user lines from a FIFO the supervisor owns; `feed` writes one."""

    def resident_stub(self):
        self.stub.write_text('#!/bin/sh\nd=$(dirname "$0")\nfor a in "$@"; do printf "%s\\n" "$a"; done > "$d/argv"\n'
                             'while IFS= read -r line; do printf "%s\\n" "$line" >> "$d/stdin.lines"; done\n')
        self.stub.chmod(0o755)

    def lines(self, n):
        path = self.tmp / "stdin.lines"
        got = wait_for(lambda: (x := path.read_text().splitlines() if path.exists() else []) and len(x) >= n and x,
                       f"fewer than {n} stdin lines")
        return [json.loads(x) for x in got]

    def user(self, doc):
        self.assertEqual((doc["type"], doc["message"]["role"]), ("user", "user"))
        return doc["message"]["content"][0]["text"]

    def start(self):
        self.resident_stub()
        self.fifo = self.tmp / "resident" / "tm.fifo"   # its folder does not exist yet: the runner makes it
        return self.cli.launch(self.launch(resident=str(self.fifo)))

    def test_the_prompt_is_the_first_user_line_then_feed_adds_one_and_the_run_outlives_its_writer(self):
        ref = self.start()
        self.assertEqual(self.user(self.lines(1)[0]), "do the thing\n")
        argv = (self.tmp / "argv").read_text().split("\n")
        self.assertEqual(argv[argv.index("--input-format") + 1], "stream-json")
        self.assertTrue(stat.S_ISFIFO(self.fifo.stat().st_mode))
        self.assertTrue(agent_runner.feed(str(self.fifo), "second turn"))
        self.assertEqual(self.user(self.lines(2)[1]), "second turn")
        time.sleep(0.2)   # the writer is closed: the run must not see an end of input
        self.assertTrue(self.cli.observe(ref).alive)
        self.assertTrue(agent_runner.feed(str(self.fifo), "third"))
        self.assertEqual(self.user(self.lines(3)[2]), "third")
        self.cli.kill(ref)

    def test_a_one_shot_run_has_no_input_format(self):
        self.stub_prints("")
        self.run_to_end(self.cli.launch(self.launch()))
        self.assertNotIn("--input-format", (self.tmp / "argv").read_text().split("\n"))

    def test_kill_ends_the_run_writes_rc_and_removes_the_fifo(self):
        self.stub.write_text('#!/bin/sh\nd=$(dirname "$0")\ntouch "$d/started"\nexec sleep 30\n')
        self.stub.chmod(0o755)
        self.fifo = self.tmp / "resident" / "tm.fifo"
        ref = self.cli.launch(self.launch(resident=str(self.fifo)))
        wait_for(lambda: (self.tmp / "started").exists(), "the stub started")
        self.cli.kill(ref)
        ev = self.run_to_end(ref)
        self.assertIsNotNone(ev.exit_code)
        self.assertFalse(self.fifo.exists())
        self.assertFalse(agent_runner.feed(str(self.fifo), "late"))

    def test_a_stale_fifo_is_replaced(self):
        self.resident_stub()
        fifo = self.tmp / "resident" / "tm.fifo"
        fifo.parent.mkdir()
        os.mkfifo(fifo)
        ref = self.cli.launch(self.launch(resident=str(fifo)))
        self.lines(1)
        self.assertTrue(agent_runner.feed(str(fifo), "x"))
        self.cli.kill(ref)

    def test_feed_is_false_for_a_missing_path_a_fifo_nobody_reads_and_a_regular_file(self):
        self.assertFalse(agent_runner.feed(str(self.tmp / "nope.fifo"), "x"))
        dead = self.tmp / "dead.fifo"
        os.mkfifo(dead)
        self.assertFalse(agent_runner.feed(str(dead), "x"))
        regular = self.tmp / "regular"
        regular.write_text("")
        self.assertFalse(agent_runner.feed(str(regular), "x"))
        self.assertEqual(regular.read_text(), "")


class ClaudeLocalReports(Case):
    """The supervisor reports to the control argv (ADR 0013 D8): `started <run> <its pid>` once claude is up,
    `ended <run> <rc> <its pid>` once, last, its `.rc` already written."""

    def setUp(self):
        super().setUp()
        self.control = self.tmp / "control"
        self.control.write_text('#!/bin/sh\nd=$(dirname "$0")\nprintf "%s\\n" "$*" >> "$d/control.calls"\n'
                                'case $2 in ended) cat "$d/logs/$3.rc" > "$d/rc.at.end" ;; esac\n')
        self.control.chmod(0o755)
        self.cli = ClaudeLocal(self.logs, self.claude_dir, PRICES, claude=str(self.stub), control=[str(self.control), "--x"])

    def calls(self) -> list:
        path = self.tmp / "control.calls"
        return wait_for(lambda: (x := path.read_text().splitlines() if path.exists() else []) and any(" ended " in f" {l} " for l in x) and x,
                        "the supervisor never reported ended")

    def test_started_then_ended_once_with_the_runners_pid_and_the_rc_written_first(self):
        self.stub_prints("", rc=3)
        ref = self.cli.launch(self.launch())
        self.run_to_end(ref)
        lines = self.calls()
        time.sleep(0.2)   # nothing more comes
        lines = (self.tmp / "control.calls").read_text().splitlines()
        self.assertEqual(lines, [f"--x started {self.run_id} {ref.pid}", f"--x ended {self.run_id} 3 {ref.pid}"])
        self.assertEqual((self.tmp / "rc.at.end").read_text().strip(), "3")

    def test_a_missing_claude_is_still_ended(self):
        self.cli.launch(self.launch())   # no claude at that path
        self.assertIn(f"--x ended {self.run_id} 127", "\n".join(self.calls()))

    def test_a_killed_run_is_ended_once(self):
        self.stub.write_text('#!/bin/sh\nexec sleep 30\n')
        self.stub.chmod(0o755)
        ref = self.cli.launch(self.launch())
        wait_for(lambda: (self.tmp / "control.calls").exists(), "started was reported")
        self.cli.kill(ref)
        ended = [l for l in self.calls() if " ended " in f" {l} "]
        self.assertEqual(len(ended), 1)
        self.assertNotEqual(ended[0].split()[3], "0")

    def test_without_a_control_argv_only_the_exit_code_is_written(self):
        self.stub_prints("")
        cli = ClaudeLocal(self.logs, self.claude_dir, PRICES, claude=str(self.stub))
        ref = cli.launch(self.launch())
        wait_for(lambda: cli.observe(ref).exit_code is not None, "the exit code")
        self.assertEqual(cli.observe(ref).exit_code, 0)
        self.assertFalse((self.tmp / "control.calls").exists())


# ---------------------------------------------------------------- reading
class ClaudeLocalReading(Case):
    def events(self, stream: str, **ref):
        (self.logs).mkdir(parents=True, exist_ok=True)
        (self.logs / f"{SID}.jsonl").write_text(stream)
        return self.cli.observe(Ref(SID, None, "", **ref))

    def test_a_finished_run_reports_what_claude_says(self):
        init = {"type": "system", "subtype": "init", "session_id": SID}
        result = {"type": "result", "subtype": "success", "is_error": False, "result": "all done", "num_turns": 4, "total_cost_usd": 1.25,
                  "modelUsage": {"claude-sonnet-5-5": {"inputTokens": 30, "outputTokens": 300, "cacheReadInputTokens": 3000,
                                                       "cacheCreationInputTokens": 1500, "costUSD": 1.25, "contextWindow": 1000000}}}
        ev = self.events(jl(init, assistant("m1", out=100), assistant("m1", out=100), assistant("m2", out=200), result))
        s = ev.summary
        self.assertEqual((s.cost, s.turns, s.error, s.capped, s.result), (1.25, 4, False, False, "all done"))
        self.assertEqual(s.usage["models"], {"claude-sonnet-5-5": {"costUsd": 1.25, "in": 30, "out": 300}})
        self.assertEqual((s.usage["in"], s.usage["out"], s.usage["cacheRead"], s.usage["cacheWrite"]), (30, 300, 3000, 1500))
        # est: two API messages (m1 once, not once per content block) at the sonnet price
        per = lambda out: (10 * 2 + out * 10 + 1000 * 0.1 + 500 * 2.5) / 1e6
        self.assertAlmostEqual(s.cost_est, per(100) + per(200))
        self.assertEqual(ev.session, SID)
        self.assertEqual(ev.context, Context(tokens=10 + 1000 + 500 + 200, model="claude-sonnet-5-5", window=1000000))
        self.assertEqual(ev.last_event, "result")

    def test_without_a_result_the_run_is_priced_from_its_messages(self):
        ev = self.events(jl(assistant("m1", text="first"), assistant("m2", text="last words"), assistant("sub", parent="t1")))
        self.assertEqual((ev.summary.turns, ev.summary.result), (3, "last words"))   # a subagent's message counts for cost, not for the answer... except it is last
        self.assertAlmostEqual(ev.summary.cost, ev.summary.cost_est)
        self.assertGreater(ev.summary.cost, 0)
        self.assertEqual(ev.summary.usage["models"]["claude-sonnet-5-5"]["out"], 300)

    def test_the_budget_cap_and_errors_are_flagged_and_unknown_models_use_the_star_price(self):
        ev = self.events(jl({"type": "result", "subtype": "error_max_budget_usd", "is_error": True, "total_cost_usd": 5.2,
                             "num_turns": 9, "errors": ["a", "b"]}))
        self.assertEqual((ev.summary.capped, ev.summary.error, ev.summary.result, ev.summary.cost), (True, True, "a\nb", 5.2))
        priced = self.events(jl(assistant("m1", model="claude-x-1-20260101", out=100)))
        self.assertAlmostEqual(priced.summary.cost_est, (10 * 4 + 100 * 20 + 1000 * 0.2 + 500 * 5) / 1e6)

    def test_a_launch_that_died_has_no_turns_and_a_garbled_stream_is_skipped(self):
        ev = self.events("not json\n" + jl({"type": "result", "is_error": True, "result": "boom", "modelUsage": {}, "num_turns": 1}))
        self.assertEqual((ev.summary.turns, ev.summary.usage, ev.summary.result), (0, None, "boom"))
        self.assertEqual(self.cli.observe(Ref("nothing")).summary.cost, 0)

    def transcript(self, n: int, session: str = SID) -> Path:
        path = self.claude_dir / "projects" / "-slug" / f"{session}.jsonl"
        path.parent.mkdir(parents=True)
        docs = [{"type": "user", "timestamp": "t0", "message": {"content": "the prompt"}}]
        docs += [assistant(f"m{i}", text=f"étape {i}", tool=f"echo {i}") for i in range(n)]
        docs += [{"type": "user", "message": {"content": [{"type": "tool_result", "content": [{"type": "text", "text": "out"}], "is_error": True}]}}]
        path.write_text(jl(*docs))
        return path

    def test_the_transcript_is_found_by_session_and_read_as_steps(self):
        path = self.transcript(2)
        ev = self.cli.observe(Ref(SID, None, SID), steps=50)
        self.assertEqual(ev.transcript, str(path))
        self.assertEqual([(s.kind, s.text) for s in ev.steps],
                         [("prompt", "the prompt"), ("say", "étape 0"), ("tool", "Bash: echo 0"), ("say", "étape 1"),
                          ("tool", "Bash: echo 1"), ("error", "out")])
        self.assertEqual(self.cli.observe(Ref(SID, None, SID)).steps, ())   # steps only when asked
        self.assertIsNone(self.cli.observe(Ref("x", None, "not-a-uuid")).transcript)

    def test_only_the_last_steps_in_the_last_bytes_are_read(self):
        path = self.transcript(250)
        ev = self.cli.observe(Ref(SID, None, SID), steps=200)
        self.assertEqual((len(ev.steps), ev.steps[-1].kind, ev.steps[-2].text), (200, "error", "Bash: echo 249"))
        small = self.cli.observe(Ref(SID, None, SID), steps=200, tail_bytes=3000)
        self.assertLess(len(small.steps), 20)
        self.assertEqual(small.steps[-1].kind, "error")   # the first (cut) line is dropped, not misread
        self.assertTrue(path.stat().st_size > 3000)

    def test_a_growing_transcript_is_read_again_and_an_unchanged_one_is_not(self):
        path = self.transcript(2)
        ref = Ref(SID, None, SID)
        self.assertEqual(len(self.cli.observe(ref, steps=200).steps), 6)
        with path.open("a") as f:
            f.write(jl(assistant("late", text="étape tardive")))
        self.assertEqual(self.cli.observe(ref, steps=200).steps[-1].text, "étape tardive")
        self.assertEqual(self.cli.observe(ref, steps=200).steps, self.cli.observe(ref, steps=200).steps)

    def test_the_records_own_transcript_wins_when_it_is_still_there(self):
        other = self.tmp / "mine.jsonl"
        other.write_text(jl({"type": "user", "message": {"content": "hello"}}))
        ev = self.cli.observe(Ref(SID, None, SID, str(other)), steps=5)
        self.assertEqual((ev.transcript, ev.steps[0].text), (str(other), "hello"))


class ClaudeLocalSubagents(Case):
    def _side(self, typ, content, ts, aid="a1", **kw):
        return {"type": typ, "isSidechain": True, "agentId": aid, "sessionId": SID, "timestamp": ts,
                "message": {"role": typ, "id": kw.get("id"), "content": content}}

    def subagent_files(self, aid: str, ts: str, tool_use_id: str, n_tools: int = 1, **meta):
        """<SID>/subagents/agent-<aid>.{jsonl,meta.json} next to a transcript (created when missing)."""
        t = self.claude_dir / "projects" / "-slug" / f"{SID}.jsonl"
        t.parent.mkdir(parents=True, exist_ok=True)
        t.touch()
        d = t.with_suffix("") / "subagents"
        d.mkdir(parents=True, exist_ok=True)
        docs = [self._side("user", f"task {aid}", ts, aid)]
        docs += [self._side("assistant", [{"type": "tool_use", "name": "Read", "id": f"{aid}-{i}", "input": {"file_path": "f"}}], ts, aid, id=f"m{i}")
                 for i in range(n_tools)]
        (d / f"agent-{aid}.jsonl").write_text(jl(*docs))
        (d / f"agent-{aid}.meta.json").write_text(json.dumps({"agentType": "reader", "toolUseId": tool_use_id, "finished": False, **meta}))
        return d

    def test_the_agent_tool_names_are_passed_to_claude(self):
        self.stub_prints(jl({"type": "result", "result": "x"}))
        ref = self.cli.launch(self.launch(tools="read,agent,task"))
        self.run_to_end(ref)
        argv = (self.tmp / "argv").read_text().split("\n")
        self.assertEqual(argv[argv.index("--tools") + 1], "Read,Agent,Task")

    def test_the_subagents_of_a_session_are_read_in_the_order_they_started(self):
        self.subagent_files("b2", "2026-11-04T10:00:05Z", "toolu_b")
        self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        subs = self.cli.observe(Ref(SID, None, SID), steps=50).subagents
        self.assertEqual([(s.agent_id, s.tool_use_id, s.agent_type, s.tools) for s in subs],
                         [("a1", "toolu_a", "reader", (("Read", 1),)), ("b2", "toolu_b", "reader", (("Read", 1),))])
        self.assertIsInstance(subs[0], Subagent)

    def usage_line(self, aid: str, mid: str, **usage):
        doc = self._side("assistant", [{"type": "text", "text": "x"}], "2026-11-04T10:00:02Z", aid, id=mid)
        doc["message"].update(model="claude-sonnet-5-5", usage=usage)
        return json.dumps(doc)

    def test_a_subagents_usage_is_priced_with_the_cli_prices(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        with (d / "agent-a1.jsonl").open("a") as f:
            f.write(self.usage_line("a1", "m1", input_tokens=1000, output_tokens=200, cache_read_input_tokens=5000) + "\n")
        (sub,) = self.cli.observe(Ref(SID, None, SID), steps=5).subagents
        self.assertEqual((sub.usage["in"], sub.usage["out"], sub.usage["cacheRead"]), (1000, 200, 5000))
        self.assertAlmostEqual(sub.usage["costUsd"], 0.0045)   # 1000*2 + 200*10 + 5000*0.1 = 4500 per million

    def test_a_partial_file_still_carries_usage(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a", n_tools=400)
        with (d / "agent-a1.jsonl").open("a") as f:
            f.write(self.usage_line("a1", "m1", output_tokens=100) + "\n")
        size = (d / "agent-a1.jsonl").stat().st_size
        with mock.patch.object(agent_runner, "SUBAGENT_BYTES", size // 4):
            (sub,) = self.cli.observe(Ref(SID, None, SID), steps=5).subagents
        self.assertTrue(sub.partial)
        self.assertEqual(sub.usage["out"], 100)

    def test_no_subagents_folder_no_subagents(self):
        t = self.claude_dir / "projects" / "-slug" / f"{SID}.jsonl"
        t.parent.mkdir(parents=True)
        t.write_text(jl({"type": "user", "message": {"content": "p"}}))
        self.assertEqual(self.cli.observe(Ref(SID, None, SID), steps=50).subagents, ())

    def test_without_steps_the_subagents_are_not_read(self):
        self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        self.assertEqual(self.cli.observe(Ref(SID, None, SID)).subagents, ())

    def test_a_transcript_given_elsewhere_has_no_subagents_and_no_error(self):
        other = self.tmp / "else" / "t.jsonl"
        other.parent.mkdir()
        other.write_text(jl({"type": "user", "message": {"content": "p"}}))
        self.assertEqual(self.cli.observe(Ref(SID, None, SID, str(other)), steps=5).subagents, ())

    def test_a_meta_alone_is_a_subagent_with_nothing_read(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        (d / "agent-a1.jsonl").unlink()
        (sub,) = self.cli.observe(Ref(SID, None, SID), steps=5).subagents
        self.assertEqual((sub.agent_id, sub.tool_use_id, sub.steps, sub.tools, sub.finished), ("a1", "toolu_a", (), (), False))

    def test_a_meta_rewritten_under_an_unchanged_file_is_read_again(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        self.assertIs(self.cli.observe(Ref(SID, None, SID), steps=5).subagents[0].finished, False)
        (d / "agent-a1.meta.json").write_text(json.dumps({"agentType": "reader", "toolUseId": "toolu_a", "finished": True, "model": "sonnet"}))
        self.assertIs(self.cli.observe(Ref(SID, None, SID), steps=5).subagents[0].finished, True)

    def test_an_unreadable_meta_gives_empty_meta_fields(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        (d / "agent-a1.meta.json").write_text("{")
        (sub,) = self.cli.observe(Ref(SID, None, SID), steps=5).subagents
        self.assertEqual((sub.agent_type, sub.tool_use_id, sub.finished, sub.prompt, sub.tools), ("", "", None, "task a1", (("Read", 1),)))

    def test_a_huge_file_is_read_by_its_head_and_tail(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a", n_tools=400)
        size = (d / "agent-a1.jsonl").stat().st_size
        with mock.patch.object(agent_runner, "SUBAGENT_BYTES", size // 4):
            (sub,) = self.cli.observe(Ref(SID, None, SID), steps=5).subagents
        self.assertTrue(sub.partial)
        self.assertEqual(sub.prompt, "task a1")
        self.assertIn("Read", sub.steps[-1].text)
        self.assertLess(sub.tools[0][1], 400)
        (sub2,) = self.cli.observe(Ref(SID, None, SID), steps=5).subagents
        self.assertFalse(sub2.partial)

    def test_a_subagents_steps_are_capped(self):
        self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a", n_tools=60)
        self.assertEqual(len(self.cli.observe(Ref(SID, None, SID), steps=500).subagents[0].steps), agent_runner.SUBAGENT_STEPS)
        self.assertEqual(len(self.cli.observe(Ref(SID, None, SID), steps=3).subagents[0].steps), 3)



# ---------------------------------------------------------------- FakeAgent's own script

class Fake(unittest.TestCase):
    def test_the_fake_plays_subagents(self):
        agent = FakeAgent()
        ref = agent.launch(Launch(SID, "r1", Path("/p"), "/cwd", "m", "/h"))
        agent.subagent("r1", Subagent("a1", tool_use_id="t"))
        self.assertEqual(agent.observe(ref, steps=5).subagents, (Subagent("a1", tool_use_id="t"),))
        self.assertEqual(agent.observe(ref).subagents, ())

    def test_the_fake_plays_a_script_through_the_port(self):
        agent, launch = FakeAgent(), Launch(SID, "r1", Path("/p"), "/cwd", "m", "/h")
        ref = agent.launch(launch)
        self.assertTrue(agent.observe(ref).alive)
        agent.say("r1", "working")
        agent.progress("r1", cost_est=0.2, transcript="/t.jsonl")
        self.assertEqual((agent.observe(ref).summary.cost_est, agent.observe(ref).transcript), (0.2, "/t.jsonl"))
        agent.finish("r1", result="ok", cost=0.5, turns=2, context=Context(10, "m", 100))
        ev = agent.observe(ref, steps=5)
        self.assertEqual((ev.alive, ev.exit_code, ev.summary.result, ev.summary.cost, [s.text for s in ev.steps]), (False, 0, "ok", 0.5, ["working"]))
        agent.send("sess", Launch(SID, "r2", Path("/p"), "/cwd", "m", "/h"))
        self.assertEqual([(l.run, s) for l, s in agent.launches], [("r1", None), ("r2", "sess")])
        agent.vanish("r2")
        self.assertEqual((agent.observe(Ref("r2")).alive, agent.observe(Ref("r2")).exit_code), (False, None))
        agent.kill(ref)
        self.assertEqual(agent.stopped, [ref])

    def test_a_refusing_fake_starts_nothing(self):
        agent = FakeAgent()
        agent.refuse = "no cloud session URL in the CLI's output"
        with self.assertRaises(CloudError):
            agent.launch(Launch(SID, "r1", Path("/p"), "/cwd", "m", "/h"))
        self.assertEqual(agent.launches, [])


if __name__ == "__main__":
    unittest.main()

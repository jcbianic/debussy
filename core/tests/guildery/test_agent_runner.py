"""agent_runner: ClaudeCli's command line, its reading of a stream and a transcript, and the FakeAgent that stands in for it.

ClaudeCli runs a stub script (written here), never `claude`.
"""
import json
import os
import stat
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository import agent_runner  # noqa: E402
from guildery.repository.agent_fake import FakeAgent  # noqa: E402
from guildery.repository.agent_runner import CloudError, ClaudeCli, Context, Launch, Ref, Subagent  # noqa: E402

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


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.logs = self.tmp / "logs"
        self.claude_dir = self.tmp / "claude"
        self.stub = self.tmp / "claude-stub"
        self.cli = ClaudeCli(self.logs, self.claude_dir, PRICES, claude=str(self.stub))

    def stub_prints(self, stream: str, rc: int = 0):
        (self.tmp / "stream.jsonl").write_text(stream)
        self.stub.write_text('#!/bin/sh\nd=$(dirname "$0")\nfor a in "$@"; do printf "%s\\n" "$a"; done > "$d/argv"\n'
                             f'cat > "$d/stdin"\ncat "$d/stream.jsonl"\nexit {rc}\n')
        self.stub.chmod(self.stub.stat().st_mode | stat.S_IXUSR)

    def launch(self, **kw) -> Launch:
        prompt = self.tmp / "p.md"
        prompt.write_text("do the thing\n")
        return Launch(**{"id": SID, "prompt_file": prompt, "cwd": str(self.tmp), "model": "claude-sonnet-5-5",
                         "home": "/guildery", **kw})

    def run_to_end(self, ref: Ref):
        end = time.monotonic() + 15
        while time.monotonic() < end:
            ev = self.cli.events(ref)
            if not ev.alive and ev.exit_code is not None:
                return ev
            time.sleep(0.02)
        self.fail("the stub did not end")


class ClaudeCliRun(Case):
    def test_a_new_session_gets_the_options_bin_guildery_passes(self):
        self.stub_prints("")
        ref = self.cli.start(self.launch(effort="high", budget_usd=30, tools="read,write,Bash"))
        self.run_to_end(ref)
        self.assertEqual((self.tmp / "argv").read_text().split("\n")[:-1], [
            "-p", "--output-format", "stream-json", "--verbose", "--model", "claude-sonnet-5-5",
            "--permission-mode", "bypassPermissions", "--add-dir", "/guildery", "--setting-sources", "project,local",
            "--strict-mcp-config", "--settings", '{"autoMemoryEnabled": false, "disableAllHooks": true}',
            "--effort", "high", "--tools", "Read,Write,Bash", "--max-budget-usd", "30", "--session-id", SID])
        self.assertEqual((self.tmp / "stdin").read_text(), "do the thing\n")   # the prompt is stdin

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
        self.run_to_end(self.cli.start(self.launch(tools="")))
        argv = (self.tmp / "argv").read_text().split("\n")
        self.assertEqual(argv[argv.index("--tools") + 1], "")

    def test_the_exit_code_is_read_and_a_missing_claude_is_127(self):
        self.stub_prints("", rc=3)
        self.assertEqual(self.run_to_end(self.cli.start(self.launch())).exit_code, 3)
        self.stub.unlink()
        self.assertEqual(self.run_to_end(self.cli.start(self.launch())).exit_code, 127)

    def test_stop_ends_the_process_group(self):
        self.stub.write_text('#!/bin/sh\ntouch "$(dirname "$0")/started"\nexec sleep 30\n')
        self.stub.chmod(0o755)
        ref = self.cli.start(self.launch())
        end = time.monotonic() + 15
        while not (self.tmp / "started").exists() and time.monotonic() < end:
            time.sleep(0.02)   # the TERM goes to a run that is under way: the supervisor holds it, claude takes it
        self.assertTrue(self.cli.events(ref).alive)
        self.cli.stop(ref)
        self.assertNotEqual(self.run_to_end(ref).exit_code, 0)   # sleep took the TERM and the supervisor recorded it


class ClaudeCliResident(Case):
    """A resident run: claude reads stream-json user lines from a FIFO the supervisor owns; `feed` writes one."""

    def resident_stub(self):
        self.stub.write_text('#!/bin/sh\nd=$(dirname "$0")\nfor a in "$@"; do printf "%s\\n" "$a"; done > "$d/argv"\n'
                             'while IFS= read -r line; do printf "%s\\n" "$line" >> "$d/stdin.lines"; done\n')
        self.stub.chmod(0o755)

    def lines(self, n):
        end = time.monotonic() + 15
        path = self.tmp / "stdin.lines"
        while time.monotonic() < end:
            got = path.read_text().splitlines() if path.exists() else []
            if len(got) >= n:
                return [json.loads(x) for x in got]
            time.sleep(0.02)
        self.fail(f"fewer than {n} stdin lines")

    def user(self, doc):
        self.assertEqual((doc["type"], doc["message"]["role"]), ("user", "user"))
        return doc["message"]["content"][0]["text"]

    def start(self):
        self.resident_stub()
        self.fifo = self.tmp / "resident" / "tm.fifo"   # its folder does not exist yet: the runner makes it
        return self.cli.start(self.launch(resident=str(self.fifo)))

    def test_the_prompt_is_the_first_user_line_then_feed_adds_one_and_the_run_outlives_its_writer(self):
        ref = self.start()
        self.assertEqual(self.user(self.lines(1)[0]), "do the thing\n")
        argv = (self.tmp / "argv").read_text().split("\n")
        self.assertEqual(argv[argv.index("--input-format") + 1], "stream-json")
        self.assertTrue(stat.S_ISFIFO(self.fifo.stat().st_mode))
        self.assertTrue(agent_runner.feed(str(self.fifo), "second turn"))
        self.assertEqual(self.user(self.lines(2)[1]), "second turn")
        time.sleep(0.2)   # the writer is closed: the run must not see an end of input
        self.assertTrue(self.cli.events(ref).alive)
        self.assertTrue(agent_runner.feed(str(self.fifo), "third"))
        self.assertEqual(self.user(self.lines(3)[2]), "third")
        self.cli.stop(ref)

    def test_a_one_shot_run_has_no_input_format(self):
        self.stub_prints("")
        self.run_to_end(self.cli.start(self.launch()))
        self.assertNotIn("--input-format", (self.tmp / "argv").read_text().split("\n"))

    def test_stop_ends_the_run_writes_rc_and_removes_the_fifo(self):
        self.stub.write_text('#!/bin/sh\nd=$(dirname "$0")\ntouch "$d/started"\nexec sleep 30\n')
        self.stub.chmod(0o755)
        self.fifo = self.tmp / "resident" / "tm.fifo"   # its folder does not exist yet: the runner makes it
        ref = self.cli.start(self.launch(resident=str(self.fifo)))
        end = time.monotonic() + 15
        while not (self.tmp / "started").exists() and time.monotonic() < end:
            time.sleep(0.02)
        self.cli.stop(ref)
        ev = self.run_to_end(ref)
        self.assertIsNotNone(ev.exit_code)
        self.assertFalse(self.fifo.exists())
        self.assertFalse(agent_runner.feed(str(self.fifo), "late"))

    def test_a_stale_fifo_is_replaced(self):
        self.resident_stub()
        fifo = self.tmp / "resident" / "tm.fifo"
        fifo.parent.mkdir()
        os.mkfifo(fifo)
        ref = self.cli.start(self.launch(resident=str(fifo)))
        self.lines(1)
        self.assertTrue(agent_runner.feed(str(fifo), "x"))
        self.cli.stop(ref)

    def test_feed_is_false_for_a_missing_path_a_fifo_nobody_reads_and_a_regular_file(self):
        self.assertFalse(agent_runner.feed(str(self.tmp / "nope.fifo"), "x"))
        dead = self.tmp / "dead.fifo"
        os.mkfifo(dead)
        self.assertFalse(agent_runner.feed(str(dead), "x"))
        regular = self.tmp / "regular"
        regular.write_text("")
        self.assertFalse(agent_runner.feed(str(regular), "x"))
        self.assertEqual(regular.read_text(), "")


class ClaudeCliControl(Case):
    """The supervisor settles the end of a run itself: `<control> _watch <id> <claude pid>` next to claude, `<control> _finish
    <id> <rc> <its pid>` once claude has exited, its `.rc` already written."""

    def setUp(self):
        super().setUp()
        self.control = self.tmp / "control"
        self.control.write_text('#!/bin/sh\nd=$(dirname "$0")\nprintf "%s\\n" "$*" >> "$d/control.calls"\n'
                                'case $1 in _finish) cat "$d/logs/$2.rc" > "$d/rc.at.finish" ;; esac\n')
        self.control.chmod(0o755)
        self.cli = ClaudeCli(self.logs, self.claude_dir, PRICES, claude=str(self.stub), control=[str(self.control)])

    def calls(self) -> list:
        end = time.monotonic() + 15
        while time.monotonic() < end:
            try:
                lines = (self.tmp / "control.calls").read_text().splitlines()
            except OSError:
                lines = []
            if any(l.startswith("_finish") for l in lines):
                return lines
            time.sleep(0.02)
        self.fail("the supervisor never called _finish")

    def test_a_run_is_watched_and_finished_by_its_own_supervisor(self):
        self.stub_prints("", rc=3)
        ref = self.cli.start(self.launch())
        lines = self.calls()
        self.assertEqual(sorted(l.split()[0] for l in lines), ["_finish", "_watch"])
        finish = next(l for l in lines if l.startswith("_finish")).split()
        self.assertEqual(finish[:3], ["_finish", SID, "3"])
        self.assertEqual(int(finish[3]), ref.pid)   # the runner's pid, the one the record keeps
        watch = next(l for l in lines if l.startswith("_watch")).split()
        self.assertEqual(watch[1], SID)
        self.assertTrue(watch[2].isdigit() and int(watch[2]) != ref.pid)   # claude's
        end = time.monotonic() + 15
        while not (self.tmp / "rc.at.finish").exists() and time.monotonic() < end:
            time.sleep(0.02)
        time.sleep(0.1)
        self.assertEqual((self.tmp / "rc.at.finish").read_text().strip(), "3")

    def test_a_missing_claude_is_still_finished(self):
        self.cli.start(self.launch())   # no claude at that path
        self.assertIn(f"_finish {SID} 127", "\n".join(self.calls()))

    def test_without_a_control_command_only_the_exit_code_is_written(self):
        self.stub_prints("")
        cli = ClaudeCli(self.logs, self.claude_dir, PRICES, claude=str(self.stub))
        ref = cli.start(self.launch())
        end = time.monotonic() + 15
        while cli.events(ref).exit_code is None and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual(cli.events(ref).exit_code, 0)
        self.assertFalse((self.tmp / "control.calls").exists())

    def test_the_cloud_watcher_is_detached_through_the_control_command(self):
        pid = self.cli.watch_cloud(SID)
        self.assertGreater(pid, 0)
        end = time.monotonic() + 15
        while not (self.tmp / "control.calls").exists() and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual((self.tmp / "control.calls").read_text().strip(), f"_cloudwatch {SID}")
        with self.assertRaises(CloudError):
            ClaudeCli(self.logs, self.claude_dir, PRICES).watch_cloud(SID)


class ClaudeCliCloud(Case):
    def test_a_message_is_queued_into_a_cloud_session_or_refused_with_what_the_cli_said(self):
        self.stub.write_text('#!/bin/sh\nd=$(dirname "$0")\nprintf "%s\\n" "$@" > "$d/argv"\ncat > "$d/stdin"\n'
                             'echo \'{"ok":true,"session_id":"s"}\'\n')
        self.stub.chmod(0o755)
        self.cli.cloud_send("session_01X", "hello")
        self.assertEqual((self.tmp / "argv").read_text().split(), ["-p", "--cloud", "session_01X", "--output-format", "json"])
        self.assertEqual((self.tmp / "stdin").read_text(), "hello")
        self.stub.write_text('#!/bin/sh\ncat > /dev/null\necho "Error: not logged in" >&2\nexit 1\n')
        with self.assertRaises(CloudError) as c:
            self.cli.cloud_send("session_01X", "hello")
        self.assertIn("message not sent: Error: not logged in", c.exception.why)

    def test_the_launch_without_a_terminal_session_url_is_refused(self):
        prompt = self.tmp / "p.md"
        prompt.write_text("task")
        self.stub.write_text("#!/bin/sh\necho 'Error: cloud sessions are not enabled'\nexit 1\n")
        self.stub.chmod(0o755)
        with self.assertRaises(CloudError) as c:
            self.cli.cloud_launch(SID, str(self.tmp), prompt)
        self.assertEqual(c.exception.why, "no cloud session URL in the CLI's output")
        self.assertIn("cloud sessions are not enabled", (self.logs / f"{SID}.err").read_text())
        self.stub.write_text("#!/bin/sh\nprintf 'View: https://claude.ai/code/session_01Abc?from=cli\\r\\n'\n")
        self.assertEqual(self.cli.cloud_launch(SID, str(self.tmp), prompt),
                         ("session_01Abc", "https://claude.ai/code/session_01Abc"))


class ClaudeCliReading(Case):
    def events(self, stream: str, **ref):
        (self.logs).mkdir(parents=True, exist_ok=True)
        (self.logs / f"{SID}.jsonl").write_text(stream)
        return self.cli.events(Ref(SID, None, "", **ref))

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
        self.assertEqual(self.cli.events(Ref("nothing")).summary.cost, 0)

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
        ev = self.cli.events(Ref(SID, None, SID), steps=50)
        self.assertEqual(ev.transcript, str(path))
        self.assertEqual([(s.kind, s.text) for s in ev.steps],
                         [("prompt", "the prompt"), ("say", "étape 0"), ("tool", "Bash: echo 0"), ("say", "étape 1"),
                          ("tool", "Bash: echo 1"), ("error", "out")])
        self.assertEqual(self.cli.events(Ref(SID, None, SID)).steps, ())   # steps only when asked
        self.assertIsNone(self.cli.events(Ref("x", None, "not-a-uuid")).transcript)

    def test_only_the_last_steps_in_the_last_bytes_are_read(self):
        path = self.transcript(250)
        ev = self.cli.events(Ref(SID, None, SID), steps=200)
        self.assertEqual((len(ev.steps), ev.steps[-1].kind, ev.steps[-2].text), (200, "error", "Bash: echo 249"))
        small = self.cli.events(Ref(SID, None, SID), steps=200, tail_bytes=3000)
        self.assertLess(len(small.steps), 20)
        self.assertEqual(small.steps[-1].kind, "error")   # the first (cut) line is dropped, not misread
        self.assertTrue(path.stat().st_size > 3000)

    def test_a_growing_transcript_is_read_again_and_an_unchanged_one_is_not(self):
        path = self.transcript(2)
        ref = Ref(SID, None, SID)
        self.assertEqual(len(self.cli.events(ref, steps=200).steps), 6)
        with path.open("a") as f:
            f.write(jl(assistant("late", text="étape tardive")))
        self.assertEqual(self.cli.events(ref, steps=200).steps[-1].text, "étape tardive")
        self.assertEqual(self.cli.events(ref, steps=200).steps, self.cli.events(ref, steps=200).steps)

    def test_the_records_own_transcript_wins_when_it_is_still_there(self):
        other = self.tmp / "mine.jsonl"
        other.write_text(jl({"type": "user", "message": {"content": "hello"}}))
        ev = self.cli.events(Ref(SID, None, SID, str(other)), steps=5)
        self.assertEqual((ev.transcript, ev.steps[0].text), (str(other), "hello"))


class ClaudeCliSubagents(Case):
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
        self.cli.start(self.launch(tools="read,agent,task"))
        self.run_to_end(Ref(SID, None, SID))
        argv = (self.tmp / "argv").read_text().split("\n")
        self.assertEqual(argv[argv.index("--tools") + 1], "Read,Agent,Task")

    def test_the_subagents_of_a_session_are_read_in_the_order_they_started(self):
        self.subagent_files("b2", "2026-11-04T10:00:05Z", "toolu_b")
        self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        subs = self.cli.events(Ref(SID, None, SID), steps=50).subagents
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
        (sub,) = self.cli.events(Ref(SID, None, SID), steps=5).subagents
        self.assertEqual((sub.usage["in"], sub.usage["out"], sub.usage["cacheRead"]), (1000, 200, 5000))
        self.assertAlmostEqual(sub.usage["costUsd"], 0.0045)   # 1000*2 + 200*10 + 5000*0.1 = 4500 per million

    def test_a_partial_file_still_carries_usage(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a", n_tools=400)
        with (d / "agent-a1.jsonl").open("a") as f:
            f.write(self.usage_line("a1", "m1", output_tokens=100) + "\n")
        size = (d / "agent-a1.jsonl").stat().st_size
        with mock.patch.object(agent_runner, "SUBAGENT_BYTES", size // 4):
            (sub,) = self.cli.events(Ref(SID, None, SID), steps=5).subagents
        self.assertTrue(sub.partial)
        self.assertEqual(sub.usage["out"], 100)

    def test_no_subagents_folder_no_subagents(self):
        t = self.claude_dir / "projects" / "-slug" / f"{SID}.jsonl"
        t.parent.mkdir(parents=True)
        t.write_text(jl({"type": "user", "message": {"content": "p"}}))
        self.assertEqual(self.cli.events(Ref(SID, None, SID), steps=50).subagents, ())

    def test_without_steps_the_subagents_are_not_read(self):
        self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        self.assertEqual(self.cli.events(Ref(SID, None, SID)).subagents, ())

    def test_a_transcript_given_elsewhere_has_no_subagents_and_no_error(self):
        other = self.tmp / "else" / "t.jsonl"
        other.parent.mkdir()
        other.write_text(jl({"type": "user", "message": {"content": "p"}}))
        self.assertEqual(self.cli.events(Ref(SID, None, SID, str(other)), steps=5).subagents, ())

    def test_a_meta_alone_is_a_subagent_with_nothing_read(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        (d / "agent-a1.jsonl").unlink()
        (sub,) = self.cli.events(Ref(SID, None, SID), steps=5).subagents
        self.assertEqual((sub.agent_id, sub.tool_use_id, sub.steps, sub.tools, sub.finished), ("a1", "toolu_a", (), (), False))

    def test_a_meta_rewritten_under_an_unchanged_file_is_read_again(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        self.assertIs(self.cli.events(Ref(SID, None, SID), steps=5).subagents[0].finished, False)
        (d / "agent-a1.meta.json").write_text(json.dumps({"agentType": "reader", "toolUseId": "toolu_a", "finished": True, "model": "sonnet"}))
        self.assertIs(self.cli.events(Ref(SID, None, SID), steps=5).subagents[0].finished, True)

    def test_an_unreadable_meta_gives_empty_meta_fields(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a")
        (d / "agent-a1.meta.json").write_text("{")
        (sub,) = self.cli.events(Ref(SID, None, SID), steps=5).subagents
        self.assertEqual((sub.agent_type, sub.tool_use_id, sub.finished, sub.prompt, sub.tools), ("", "", None, "task a1", (("Read", 1),)))

    def test_a_huge_file_is_read_by_its_head_and_tail(self):
        d = self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a", n_tools=400)
        size = (d / "agent-a1.jsonl").stat().st_size
        with mock.patch.object(agent_runner, "SUBAGENT_BYTES", size // 4):
            (sub,) = self.cli.events(Ref(SID, None, SID), steps=5).subagents
        self.assertTrue(sub.partial)
        self.assertEqual(sub.prompt, "task a1")
        self.assertIn("Read", sub.steps[-1].text)
        self.assertLess(sub.tools[0][1], 400)
        (sub2,) = self.cli.events(Ref(SID, None, SID), steps=5).subagents
        self.assertFalse(sub2.partial)

    def test_a_subagents_steps_are_capped(self):
        self.subagent_files("a1", "2026-11-04T10:00:01Z", "toolu_a", n_tools=60)
        self.assertEqual(len(self.cli.events(Ref(SID, None, SID), steps=500).subagents[0].steps), agent_runner.SUBAGENT_STEPS)
        self.assertEqual(len(self.cli.events(Ref(SID, None, SID), steps=3).subagents[0].steps), 3)


class Fake(unittest.TestCase):
    def test_the_fake_plays_subagents(self):
        agent = FakeAgent()
        ref = agent.start(Launch("r1", Path("/p"), "/cwd", "m", "/h"))
        agent.subagent("r1", Subagent("a1", tool_use_id="t"))
        self.assertEqual(agent.events(ref, steps=5).subagents, (Subagent("a1", tool_use_id="t"),))
        self.assertEqual(agent.events(ref).subagents, ())

    def test_the_fake_plays_a_script_through_the_port(self):
        agent, launch = FakeAgent(), Launch("r1", Path("/p"), "/cwd", "m", "/h")
        ref = agent.start(launch)
        self.assertTrue(agent.events(ref).alive)
        agent.say("r1", "working")
        agent.finish("r1", result="ok", cost=0.5, turns=2, context=Context(10, "m", 100))
        ev = agent.events(ref, steps=5)
        self.assertEqual((ev.alive, ev.exit_code, ev.summary.result, ev.summary.cost, [s.text for s in ev.steps]), (False, 0, "ok", 0.5, ["working"]))
        agent.send("sess", Launch("r2", Path("/p"), "/cwd", "m", "/h"))
        self.assertEqual([(l.id, s) for l, s in agent.launches], [("r1", None), ("r2", "sess")])
        agent.stop(ref)
        self.assertEqual(agent.stopped, [ref])


if __name__ == "__main__":
    unittest.main()

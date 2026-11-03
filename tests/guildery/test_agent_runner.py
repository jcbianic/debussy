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
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.repository.agent_fake import FakeAgent  # noqa: E402
from guildery.repository.agent_runner import ClaudeCli, Context, Launch, Ref  # noqa: E402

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


class Fake(unittest.TestCase):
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

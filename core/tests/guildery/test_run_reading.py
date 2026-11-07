"""run_reading: what a stream-json and a transcript say, from plain lines and plain prices (no file, no process, no agent)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain.run_reading import FILES_MAX, TEXT_MAX, Context, Step, Subagent, steps, subagent, summarize  # noqa: E402

PRICES = {"claude-sonnet-5-5": {"in": 2, "out": 10, "cacheRead": 0.1, "cacheWrite5m": 2.5, "cacheWrite1h": 4},
          "*": {"in": 4, "out": 20, "cacheRead": 0.2, "cacheWrite5m": 5, "cacheWrite1h": 8}}


def asst(msg_id, text="hi", model="claude-sonnet-5-5", out=100, parent=None, usage=None):
    usage = {"input_tokens": 10, "output_tokens": out, "cache_read_input_tokens": 1000, "cache_creation_input_tokens": 500} \
        if usage is None else usage
    return {"type": "assistant", "parent_tool_use_id": parent,
            "message": {"id": msg_id, "model": model, "content": [{"type": "text", "text": text}], "usage": usage}}


def jl(*docs):
    return [json.dumps(d) for d in docs]


def worth(out, i=10, read=1000, write=500, q=PRICES["claude-sonnet-5-5"]):
    return (i * q["in"] + out * q["out"] + read * q["cacheRead"] + write * q["cacheWrite5m"]) / 1e6


class Summarize(unittest.TestCase):
    def test_an_empty_stream_says_nothing(self):
        s = summarize([], PRICES)
        self.assertEqual((s.summary.cost, s.summary.turns, s.summary.result, s.summary.usage), (0, 0, "", None))
        self.assertEqual((s.context, s.session, s.last_event), (None, "", ""))

    def test_the_stream_unpacks_as_summary_context_session_last_event(self):
        summary, context, session, last = summarize(jl({"type": "system", "subtype": "init", "session_id": "S"}, asst("m1")), PRICES)
        self.assertEqual((session, last, context.model, summary.turns), ("S", "assistant", "claude-sonnet-5-5", 1))

    def test_a_result_gives_the_cost_the_turns_the_answer_and_the_usage_per_model(self):
        result = {"type": "result", "subtype": "success", "is_error": False, "result": "all done", "num_turns": 4, "total_cost_usd": 1.25,
                  "modelUsage": {"claude-sonnet-5-5": {"inputTokens": 30, "outputTokens": 300, "cacheReadInputTokens": 3000,
                                                       "cacheCreationInputTokens": 1500, "costUSD": 1.25, "contextWindow": 1000000}}}
        s, ctx, _, last = summarize(jl(asst("m1", out=100), asst("m1", out=100), asst("m2", out=200), result), PRICES)
        self.assertEqual((s.cost, s.turns, s.error, s.capped, s.result, last), (1.25, 4, False, False, "all done", "result"))
        self.assertEqual(s.usage, {"in": 30, "out": 300, "cacheRead": 3000, "cacheWrite": 1500, "costUsd": 1.25, "turns": 4,
                                   "models": {"claude-sonnet-5-5": {"costUsd": 1.25, "in": 30, "out": 300}}})
        self.assertAlmostEqual(s.cost_est, worth(100) + worth(200))   # m1 once: stream-json repeats a message per content block
        self.assertEqual(ctx, Context(tokens=10 + 1000 + 500 + 200, model="claude-sonnet-5-5", window=1000000))

    def test_without_a_result_the_run_is_worth_its_messages_and_the_answer_is_the_last_main_text(self):
        s, _, _, last = summarize(jl(asst("m1", text="first"), asst("m2", text="last words"), asst("sub", text="sub", parent="t1")), PRICES)
        self.assertEqual((s.turns, s.result, last), (3, "last words", "assistant"))   # the subagent's message counts as a turn, not as the answer
        self.assertAlmostEqual(s.cost, s.cost_est)
        self.assertAlmostEqual(s.cost, 3 * worth(100))
        self.assertEqual(s.usage, {"in": 30, "out": 300, "cacheRead": 3000, "cacheWrite": 1500, "costUsd": s.cost, "turns": 3,
                                   "models": {"claude-sonnet-5-5": {"costUsd": s.cost, "in": 30, "out": 300}}})

    def test_synthetic_messages_and_messages_without_usage_are_neither_priced_nor_counted(self):
        s, ctx, _, _ = summarize(jl(asst("m1"), asst("syn", model="<synthetic>"), {"type": "assistant", "message": {"id": "x", "content": []}}), PRICES)
        self.assertEqual(s.turns, 1)
        self.assertAlmostEqual(s.cost_est, worth(100))
        self.assertEqual(ctx.model, "claude-sonnet-5-5")

    def test_only_the_main_agents_last_message_tells_the_context(self):
        _, ctx, _, _ = summarize(jl(asst("m1", out=1), asst("sub", out=999, parent="t")), PRICES)
        self.assertEqual(ctx.tokens, 10 + 1000 + 500 + 1)
        self.assertIsNone(summarize(jl(asst("sub", parent="t")), PRICES)[1])

    def test_the_context_window_is_found_by_model_or_by_a_dated_alias(self):
        def window(model_usage):
            return summarize(jl(asst("m1", model="claude-x-1"), {"type": "result", "modelUsage": model_usage}), PRICES)[1].window
        self.assertEqual(window({"claude-x-1": {"contextWindow": 200000}}), 200000)
        self.assertEqual(window({"claude-x-1[1m]": {"contextWindow": 1000000}}), 1000000)
        self.assertIsNone(window({"other": {"contextWindow": 5}}))
        self.assertIsNone(window({"claude-x-1": {"contextWindow": "big"}}))

    def test_the_budget_cap_and_errors_are_flagged_and_their_messages_are_the_answer(self):
        s = summarize(jl({"type": "result", "subtype": "error_max_budget_usd", "is_error": True, "total_cost_usd": 5.2,
                          "num_turns": 9, "errors": ["a", "b"]}), PRICES)[0]
        self.assertEqual((s.capped, s.error, s.result, s.cost, s.turns), (True, True, "a\nb", 5.2, 9))
        self.assertFalse(summarize(jl({"type": "result", "is_error": "yes"}), PRICES)[0].error)   # only a real True is an error

    def test_a_launch_that_died_has_no_turns_and_no_usage(self):
        s = summarize(["not json", *jl({"type": "result", "is_error": True, "result": "boom", "modelUsage": {}, "num_turns": 1})], PRICES)[0]
        self.assertEqual((s.turns, s.usage, s.result), (0, None, "boom"))

    def test_lines_that_are_not_json_objects_are_skipped(self):
        s, _, session, last = summarize(["", "garbled {", "[1, 2]", "3", *jl({"type": "system", "subtype": "init", "session_id": "S"})], PRICES)
        self.assertEqual((session, last, s.turns), ("S", "system", 0))

    def test_numbers_that_are_not_numbers_count_for_nothing(self):
        s = summarize(jl({"type": "result", "num_turns": True, "total_cost_usd": "1.5"}), PRICES)[0]
        self.assertEqual((s.turns, s.cost), (0, 0))


class Price(unittest.TestCase):
    """What a message is worth, seen through `cost_est`."""

    def est(self, model, **usage):
        return summarize(jl(asst("m", model=model, usage=usage)), PRICES)[0].cost_est

    def test_the_model_the_dated_model_then_the_star_price(self):
        usage = {"input_tokens": 100, "output_tokens": 10}
        self.assertAlmostEqual(self.est("claude-sonnet-5-5", **usage), (100 * 2 + 10 * 10) / 1e6)
        self.assertAlmostEqual(self.est("claude-sonnet-5-5-20260101", **usage), (100 * 2 + 10 * 10) / 1e6)
        self.assertAlmostEqual(self.est("claude-x-1-20260101", **usage), (100 * 4 + 10 * 20) / 1e6)
        self.assertEqual(summarize(jl(asst("m", model="claude-x-1", usage=usage)), {})[0].cost_est, 0)   # no price at all: free, not an error

    def test_one_hour_cache_writes_are_priced_apart_from_the_five_minute_ones(self):
        usage = {"cache_creation_input_tokens": 1000, "cache_creation": {"ephemeral_1h_input_tokens": 400}}
        self.assertAlmostEqual(self.est("claude-sonnet-5-5", **usage), (600 * 2.5 + 400 * 4) / 1e6)


class OmpStream(unittest.TestCase):
    """A record started before 2026-10-31: omp's json mode (no system, assistant or result event)."""

    def message(self, text="done", **kw):
        return {"type": "message_end", "message": {"role": "assistant", "model": "m", "content": [{"type": "text", "text": text}],
                                                    "usage": {"input": 1, "output": 2, "cacheRead": 3, "cacheWrite": 4, "cost": {"total": 0.5}}, **kw}}

    def test_the_cost_is_the_one_omp_wrote_and_there_is_no_context(self):
        s, ctx, session, last = summarize(jl({"type": "session", "id": "sid"}, self.message("one"), {"type": "turn_end"},
                                              self.message("two"), {"type": "turn_end"}), PRICES)
        self.assertEqual((s.cost, s.cost_est, s.turns, s.result, s.error, s.capped), (1.0, 1.0, 2, "two", False, False))
        self.assertEqual(s.usage, {"in": 2, "out": 4, "cacheRead": 6, "cacheWrite": 8, "costUsd": 1.0, "turns": 2,
                                   "models": {"m": {"costUsd": 1.0, "in": 2, "out": 4}}})
        self.assertEqual((ctx, session, last), (None, "sid", "turn_end"))

    def test_an_error_message_is_the_answer(self):
        s = summarize(jl({"type": "session", "id": "s"}, {"type": "message_end", "message": {"role": "assistant", "stopReason": "error",
                                                                                              "errorMessage": "overloaded"}}), PRICES)[0]
        self.assertEqual((s.error, s.result, s.usage), (True, "overloaded", None))
        s = summarize(jl({"type": "turn_end"}, {"type": "message_end", "message": {"role": "assistant", "stopReason": "error"}}), PRICES)[0]
        self.assertEqual(s.result, "error")

    def test_a_stream_with_a_claude_event_is_not_omp(self):
        s = summarize(jl({"type": "session", "id": "s"}, {"type": "result", "result": "claude", "total_cost_usd": 2}), PRICES)[0]
        self.assertEqual((s.result, s.cost), ("claude", 2))


class Steps(unittest.TestCase):
    def test_what_was_asked_said_called_and_returned(self):
        lines = jl({"type": "user", "timestamp": "t0", "message": {"content": "the  prompt\n here"}},
                   {"type": "user", "isMeta": True, "message": {"content": "meta"}},
                   {"type": "assistant", "timestamp": "t1", "message": {"content": [
                       {"type": "text", "text": "  "}, {"type": "text", "text": "étape"},
                       {"type": "tool_use", "name": "Bash", "input": {"command": "echo 1", "description": "say one"}}]}},
                   {"type": "user", "timestamp": "t2", "message": {"content": [
                       {"type": "tool_result", "content": [{"type": "text", "text": "out"}, "x", {"type": "text", "text": "put"}]},
                       {"type": "tool_result", "content": "plain", "is_error": True},
                       {"type": "text", "text": "follow-up"}]}})
        self.assertEqual(steps(lines, 50), [
            Step("t0", "prompt", "the prompt here"), Step("t1", "say", "étape"), Step("t1", "tool", "Bash: say one"),
            Step("t2", "result", "out put"), Step("t2", "error", "plain"), Step("t2", "prompt", "follow-up")])

    def test_only_the_last_steps_are_kept(self):
        lines = jl(*({"type": "assistant", "message": {"content": [{"type": "text", "text": f"s{i}"}]}} for i in range(10)))
        self.assertEqual([s.text for s in steps(lines, 3)], ["s7", "s8", "s9"])
        self.assertEqual(len(steps(lines, 50)), 10)

    def test_a_tool_call_is_told_by_its_first_known_argument_and_a_long_one_is_cut(self):
        def tool(name, inp):
            return steps(jl({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}}), 1)[0].text
        self.assertEqual(tool("Read", {"file_path": "/a/b", "path": "/c"}), "Read: /a/b")
        self.assertEqual(tool("Grep", {"pattern": "x", "query": "y"}), "Grep: x")
        self.assertEqual(tool("Task", {"unknown": 1}), "Task")
        self.assertEqual(tool("Task", "not a dict"), "Task")
        self.assertEqual(tool("Bash", {"command": "x" * 500}), "Bash: " + "x" * 160)
        self.assertEqual(steps(jl({"type": "assistant", "message": {"content": [{"type": "tool_use", "input": {}}]}}), 1)[0].text, "?")

    def test_a_long_say_is_cut_at_400_and_a_long_result_at_160(self):
        lines = jl({"type": "assistant", "message": {"content": [{"type": "text", "text": "w " * 500}]}},
                   {"type": "user", "message": {"content": [{"type": "tool_result", "content": "r" * 500}]}})
        say, result = steps(lines, 5)
        self.assertEqual((len(say.text), len(result.text)), (400, 160))

    def test_lines_that_are_not_events_with_content_are_skipped(self):
        lines = ["", "garbled {", "[1]", "7", *jl({"type": "summary"}, {"type": "user"}, {"type": "assistant", "message": {}},
                                                   {"type": "user", "message": {"content": "kept"}})]
        self.assertEqual([s.text for s in steps(lines, 5)], ["kept"])
        self.assertEqual(steps([], 5), [])

    def test_omp_message_lines(self):
        lines = jl({"type": "message", "timestamp": "t1", "message": {"role": "user", "content": "go"}},
                   {"type": "message", "timestamp": "t2", "message": {"role": "assistant", "content": [
                       {"type": "text", "text": "ok"}, {"type": "toolCall", "name": "bash", "arguments": {"command": "ls"}}]}},
                   {"type": "message", "timestamp": "t3", "message": {"role": "toolResult", "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]}},
                   {"type": "message", "timestamp": "t4", "message": {"role": "toolResult", "isError": True, "content": [{"type": "text", "text": "no"}]}},
                   {"type": "message", "message": {"role": "developer", "content": "hidden"}},
                   {"type": "message", "message": {"role": "user", "content": 5}})
        self.assertEqual(steps(lines, 50), [Step("t1", "prompt", "go"), Step("t2", "say", "ok"), Step("t2", "tool", "bash: ls"),
                                            Step("t3", "result", "a b"), Step("t4", "error", "no")])


def tool_use(name, tid, **inp):
    return {"type": "assistant", "timestamp": "t1", "message": {"role": "assistant", "content": [{"type": "tool_use", "name": name, "id": tid, "input": inp}]}}


class AgentSteps(unittest.TestCase):
    def test_an_agent_or_task_call_carries_its_tool_use_id_as_ref(self):
        for name in ("Agent", "Task"):
            lines = [json.dumps(tool_use(name, "toolu_1", description="Read data.txt", subagent_type="x", prompt="..."))]
            self.assertEqual(steps(lines, 5), [Step("t1", "tool", f"{name}: Read data.txt", "toolu_1")])

    def test_another_tool_has_no_ref(self):
        self.assertEqual(steps([json.dumps(tool_use("Bash", "toolu_2", command="ls"))], 5), [Step("t1", "tool", "Bash: ls", "")])


SUB = "a1"


def side(typ, content, ts=None, **kw):
    d = {"type": typ, "isSidechain": True, "agentId": SUB, "sessionId": "S",
         "message": {"role": typ, "id": kw.pop("id", None), "content": content}}
    if ts:
        d["timestamp"] = ts
    d.update(kw)
    return json.dumps(d)


def fixture():
    use_b = side("assistant", [{"type": "tool_use", "name": "Bash", "id": "toolu_B", "input": {"command": "ls"}}], "2026-11-04T21:02:47.000Z", id="msg2")
    return [
        side("user", "Read data.txt and report", "2026-11-04T21:02:45.977Z"),
        json.dumps({"type": "attachment"}),
        json.dumps({"type": "api-request-blob", "agentId": SUB, "message": {"content": [{"type": "tool_use", "name": "Read", "id": "toolu_R"}]}}),
        side("assistant", [{"type": "thinking", "thinking": "hmm"}], "2026-11-04T21:02:46.000Z", id="msg1"),
        side("assistant", [{"type": "tool_use", "name": "Read", "id": "toolu_R", "input": {"file_path": "data.txt"}}], "2026-11-04T21:02:46.500Z", id="msg1"),
        side("user", [{"type": "tool_result", "tool_use_id": "toolu_R", "content": "x"}], "2026-11-04T21:02:46.700Z"),
        use_b,
        use_b,
        side("assistant", [{"type": "text", "text": "done"}], "2026-11-04T21:02:49.184Z", id="msg3"),
    ]


class Subagents(unittest.TestCase):
    def test_the_meta_fields_are_taken(self):
        m = {"agentType": "spike-reader", "description": "Read it", "toolUseId": "toolu_x", "model": "m", "spawnDepth": 2, "finished": True}
        a = subagent(SUB, m, [], 5)
        self.assertEqual((a.agent_id, a.agent_type, a.description, a.tool_use_id, a.model, a.spawn_depth, a.finished),
                         (SUB, "spike-reader", "Read it", "toolu_x", "m", 2, True))

    def test_finished_is_true_false_or_unknown_and_depth_defaults_to_1(self):
        self.assertEqual([subagent(SUB, {"finished": f}, [], 5).finished for f in (True, False, None, "yes")], [True, False, None, None])
        self.assertEqual(subagent(SUB, {"spawnDepth": "2"}, [], 5).spawn_depth, 1)
        self.assertEqual(subagent(SUB, {}, [], 5), Subagent(SUB))

    def test_the_tools_are_counted_once_per_id_most_called_first_and_foreign_lines_are_ignored(self):
        a = subagent(SUB, {}, fixture(), 50)
        self.assertEqual(a.tools, (("Bash", 1), ("Read", 1)))
        lines = [side("assistant", [{"type": "tool_use", "name": n, "id": i}], id="m") for n, i in (("Grep", "1"), ("Read", "2"), ("Read", "3"))]
        self.assertEqual(subagent(SUB, {}, lines, 5).tools, (("Read", 2), ("Grep", 1)))
        noid = side("assistant", [{"type": "tool_use", "name": "Read"}])
        self.assertEqual(subagent(SUB, {}, [noid, noid], 5).tools, (("Read", 2),))

    def test_the_prompt_is_the_first_plain_user_text(self):
        lines = [side("user", "meta", isMeta=True), side("user", "  the   task\nnow "), side("user", "later")]
        self.assertEqual(subagent(SUB, {}, lines, 5).prompt, "the task now")
        self.assertEqual(subagent(SUB, {}, fixture(), 5).prompt, "Read data.txt and report")

    def test_the_brief_is_the_first_plain_user_text_whole_with_its_line_breaks(self):
        lines = [side("user", "meta", isMeta=True), side("user", "\n the task\n\n- one\n- two \n"), side("user", "later")]
        a = subagent(SUB, {}, lines, 5)
        self.assertEqual(a.brief, "the task\n\n- one\n- two")
        self.assertEqual(a.prompt, "the task - one - two")
        long = subagent(SUB, {}, [side("user", "x" * (TEXT_MAX + 50))], 5)
        self.assertEqual((len(long.brief), long.brief[-1]), (TEXT_MAX, "…"))
        self.assertEqual(len(long.prompt), 400)

    def test_the_reply_is_the_last_assistant_text_whole(self):
        self.assertEqual(subagent(SUB, {}, fixture(), 5).reply, "done")
        lines = [side("assistant", [{"type": "text", "text": "say"}], id="m1"),
                 side("assistant", [{"type": "thinking", "thinking": "hmm"}, {"type": "text", "text": "first\n- a"}, {"type": "text", "text": " second "}], id="m2"),
                 side("assistant", [{"type": "thinking", "thinking": "later"}], id="m3"),
                 side("assistant", [{"type": "tool_use", "name": "Read", "id": "t1"}], id="m4")]
        self.assertEqual(subagent(SUB, {}, lines, 5).reply, "first\n- a\nsecond")
        long = subagent(SUB, {}, [side("assistant", [{"type": "text", "text": "y" * (TEXT_MAX + 50)}], id="m")], 5)
        self.assertEqual((len(long.reply), long.reply[-1]), (TEXT_MAX, "…"))

    def test_the_files_are_those_written_or_edited_once_in_order(self):
        def use(name, i, **inp):
            return side("assistant", [{"type": "tool_use", "name": name, "id": i, "input": inp}], id="m" + i)
        lines = [use("Write", "1", file_path="a.py"), use("Edit", "2", file_path="b.py"), use("MultiEdit", "3", file_path="a.py"),
                 use("NotebookEdit", "4", notebook_path="n.ipynb"), use("Read", "5", file_path="c.py"), use("Write", "1", file_path="z.py")]
        self.assertEqual(subagent(SUB, {}, lines, 5).files, ("a.py", "b.py", "n.ipynb"))
        many = [use("Write", str(i), file_path=f"f{i}.py") for i in range(FILES_MAX + 10)]
        self.assertEqual(subagent(SUB, {}, many, 5).files, tuple(f"f{i}.py" for i in range(FILES_MAX)))
        self.assertEqual(subagent(SUB, {}, [], 5).files, ())

    def test_the_steps_are_the_last_ones(self):
        a = subagent(SUB, {}, fixture(), 2)
        self.assertEqual([s.kind for s in a.steps], ["tool", "say"])
        self.assertEqual(a.steps[-1].text, "done")

    def test_the_times_and_the_duration_come_from_the_messages(self):
        a = subagent(SUB, {}, fixture(), 5)
        self.assertEqual((a.started_at, a.ended_at), ("2026-11-04T21:02:45.977Z", "2026-11-04T21:02:49.184Z"))
        self.assertAlmostEqual(a.duration_s, 3.207, places=3)

    def test_an_unreadable_or_missing_timestamp_gives_no_duration(self):
        self.assertIsNone(subagent(SUB, {}, [side("user", "p", "garbage"), side("assistant", [], "also bad")], 5).duration_s)
        self.assertIsNone(subagent(SUB, {}, [side("user", "p")], 5).duration_s)

    def test_empty_or_unreadable_lines_give_nothing(self):
        a = subagent(SUB, {}, ["", "{", "[1]", "null"], 5)
        self.assertEqual((a.tools, a.steps, a.prompt, a.started_at), ((), (), "", None))

    def test_partial_is_passed_on_and_lines_may_be_a_generator(self):
        self.assertTrue(subagent(SUB, {}, iter(fixture()), 5, partial=True).partial)
        self.assertFalse(subagent(SUB, {}, [], 5).partial)


    def test_the_usage_sums_each_message_once_and_prices_it(self):
        def used(mid, **u):
            line = json.loads(side("assistant", [{"type": "text", "text": "x"}], id=mid))
            line["message"].update(model="claude-sonnet-5-5", usage=u)
            return json.dumps(line)
        m1 = used("m1", input_tokens=1000, output_tokens=200, cache_read_input_tokens=5000)
        lines = [side("user", "p"), m1, m1, used("m2", output_tokens=100)]
        prices = {"*": {"in": 3, "out": 15, "cacheRead": 0.3, "cacheWrite5m": 3.75, "cacheWrite1h": 6}}
        u = subagent(SUB, {}, lines, 5, prices=prices).usage
        self.assertEqual({k: u[k] for k in ("in", "out", "cacheRead", "cacheWrite")}, {"in": 1000, "out": 300, "cacheRead": 5000, "cacheWrite": 0})
        self.assertAlmostEqual(u["costUsd"], 0.009)
        self.assertEqual(subagent(SUB, {}, lines, 5).usage["costUsd"], 0)   # no prices, no cost, tokens still counted

    def test_no_usage_line_gives_no_usage_and_a_synthetic_message_is_ignored(self):
        self.assertIsNone(subagent(SUB, {}, fixture(), 5).usage)
        syn = json.loads(side("assistant", [], id="s"))
        syn["message"].update(model="<synthetic>", usage={"input_tokens": 9, "output_tokens": 9})
        self.assertIsNone(subagent(SUB, {}, [json.dumps(syn)], 5, prices=PRICES).usage)


if __name__ == "__main__":
    unittest.main()

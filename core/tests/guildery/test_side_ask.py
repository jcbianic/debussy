"""repository/side_ask.py: a side question to Claude Code, one no-tools turn that never touches a session (SUP-10, design § 9).

ClaudeAsk runs a stub script written here (it records its argv, stdin and cwd, then prints what the test gives it), never
`claude`. FakeAsk, the test double, records each Ask and answers from its script."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.agent_runner import SETTINGS  # noqa: E402
from guildery.repository.side_ask import Answer, Ask, ClaudeAsk  # noqa: E402
from guildery.repository.side_ask_fake import FakeAsk  # noqa: E402

PRICES = {"claude-haiku-4-5": {"in": 1, "out": 5, "cacheRead": 0.1, "cacheWrite5m": 1.25, "cacheWrite1h": 2}}
RESULT = {"type": "result", "subtype": "success", "is_error": False, "result": "It retried bin/test because of a flaky port.",
          "session_id": "s", "num_turns": 1, "total_cost_usd": 0.0123,
          "modelUsage": {"claude-haiku-4-5": {"inputTokens": 12000, "outputTokens": 60, "costUSD": 0.0123}}}


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.cwd = self.tmp / "work"
        self.cwd.mkdir()
        self.stub = self.tmp / "claude-stub"
        self.asker = ClaudeAsk(PRICES, claude=str(self.stub))

    def prints(self, doc=RESULT, rc=0, before=""):
        (self.tmp / "out").write_text(json.dumps(doc) + "\n" if isinstance(doc, dict) else doc)
        self.stub.write_text('#!/bin/sh\nd=$(dirname "$0")\nfor a in "$@"; do printf "%s\\n" "$a"; done > "$d/argv"\n'
                             f'cat > "$d/stdin"\npwd > "$d/cwd"\n{before}cat "$d/out"\nexit {rc}\n')
        self.stub.chmod(0o755)

    def argv(self):
        return (self.tmp / "argv").read_text().split("\n")[:-1]

    def ask(self, **kw):
        return self.asker.ask(Ask(**{"question": "Why did it retry?", "model": "claude-haiku-4-5", "budget_usd": 0.5,
                                     "cwd": str(self.cwd), **kw}))


class Digest(Case):
    def test_a_digest_ask_is_one_no_tools_turn_of_no_session(self):
        self.prints()
        self.ask()
        self.assertEqual(self.argv(), ["-p", "--output-format", "json", "--model", "claude-haiku-4-5", "--tools", "",
                                       "--no-session-persistence", "--max-budget-usd", "0.5", "--setting-sources", "local",
                                       "--strict-mcp-config", "--settings", SETTINGS])
        self.assertEqual((self.tmp / "stdin").read_text(), "Why did it retry?")
        self.assertEqual((self.tmp / "cwd").read_text().strip(), str(self.cwd))

    def test_the_answer_is_the_result_and_its_cost(self):
        self.prints()
        self.assertEqual(self.ask(), Answer(0, "It retried bin/test because of a flaky port.", 0.0123, False))


class Fork(Case):
    def test_a_fork_ask_resumes_the_session_as_a_fork(self):
        self.prints()
        self.ask(resume="11111111-2222-3333-4444-555555555555", model="claude-sonnet-5-5")
        argv = self.argv()
        self.assertEqual(argv[-3:], ["--resume", "11111111-2222-3333-4444-555555555555", "--fork-session"])
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "project,local")   # the run's own folder, its settings
        self.assertIn("--no-session-persistence", argv)
        self.assertEqual(argv[argv.index("--tools") + 1], "")


class Failures(Case):
    def test_a_capped_turn_says_so_with_its_cost(self):
        self.prints({**RESULT, "subtype": "error_max_budget_usd", "is_error": True, "result": None, "total_cost_usd": 0.61,
                     "errors": ["budget"]}, rc=1)
        a = self.ask()
        self.assertEqual((a.code, a.cost_usd, a.capped), (1, 0.61, True))

    def test_an_error_result_with_exit_0_is_not_an_answer(self):
        self.prints({**RESULT, "is_error": True, "subtype": "error_during_execution", "result": "boom"})
        a = self.ask()
        self.assertEqual((a.code, a.text, a.cost_usd), (1, "boom", 0.0123))

    def test_a_failure_without_a_result_has_no_known_cost(self):
        self.prints("Error: not logged in\n", rc=1)
        a = self.ask()
        self.assertEqual((a.code, a.cost_usd), (1, None))
        self.assertIn("not logged in", a.text)

    def test_a_result_without_a_finite_cost_has_no_known_cost(self):
        # review 2 P3: NaN, a missing or a negative total_cost_usd is no cost (None), never nan or 0
        for doc in ('{"type": "result", "subtype": "success", "is_error": false, "result": "a", "total_cost_usd": NaN}\n',
                    json.dumps({k: v for k, v in RESULT.items() if k != "total_cost_usd"}) + "\n",
                    json.dumps({**RESULT, "total_cost_usd": -1}) + "\n",
                    json.dumps({**RESULT, "total_cost_usd": "0.2"}) + "\n"):
            with self.subTest(doc=doc[:80]):
                self.prints(doc)
                a = self.ask()
                self.assertEqual((a.code, a.text, a.cost_usd), (0, "a" if "NaN" in doc else RESULT["result"], None))

    def test_a_timeout_is_124_its_cost_unknown(self):
        self.prints(before="sleep 5\n")
        a = self.ask(timeout_s=0.3)
        self.assertEqual((a.code, a.cost_usd), (124, None))

    def test_a_missing_binary_is_127(self):
        a = ClaudeAsk(PRICES, claude=str(self.tmp / "nope")).ask(Ask("q", "m", 0.5, str(self.cwd)))
        self.assertEqual((a.code, a.cost_usd), (127, None))


class Fake(unittest.TestCase):
    def test_the_fake_records_each_ask_and_plays_its_script(self):
        fake = FakeAsk(Answer(1, "", 0.0), Answer(0, "second", 0.02))
        q1, q2, q3 = (Ask(f"q{n}", "m", 0.5, "/x") for n in range(3))
        self.assertEqual([fake.ask(q).text for q in (q1, q2, q3)], ["", "second", "second"])
        self.assertEqual(fake.asks, [q1, q2, q3])

    def test_the_fake_answers_by_default(self):
        self.assertEqual(FakeAsk().ask(Ask("q", "m", 0.5, "/x")).code, 0)


if __name__ == "__main__":
    unittest.main()

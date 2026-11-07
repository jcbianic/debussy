"""bin/guildery _finish writes the run's tokens into its record (proposal
2026-10-31-d13): run_summary sums, over the same assistant messages as the cost,
usage.input/output/cacheRead/cacheWrite and per model (cost, in, out); the omp
branch sets .usage = {in, out, cacheRead, cacheWrite, costUsd, turns, models},
the Claude Code branch maps its result's usage.*_tokens. No message with a usage,
or an events file run_summary cannot read: no .usage (absent, never zero), and
the session still ends. usage.costUsd is cost_usd: a double count would show."""
import json
import os
import subprocess
import unittest

from tests.support import ROOT, tmp_home

SID = "0123abcd-0000-4000-8000-0123456789ab"


def assistant(model, inp, out, cr, cw, cost, text="", stop="stop"):
    return {"type": "message_end", "message": {
        "role": "assistant", "model": model, "stopReason": stop, "content": [{"type": "text", "text": text}],
        "usage": {"input": inp, "output": out, "cacheRead": cr, "cacheWrite": cw, "totalTokens": inp + out + cr + cw,
                  "cost": {"total": cost}}}}


EVENTS = [
    {"type": "session", "id": "omp-session-1"},
    {"type": "message_end", "message": {"role": "user", "content": [{"type": "text", "text": "go"}],
                                        "usage": {"input": 999, "output": 999, "cost": {"total": 9}}}},   # not the agent's
    assistant("claude-opus-5-5", 4, 235, 11140, 5273, 0.5),
    {"type": "turn_end"},
    assistant("claude-sonnet-5-5", 2, 15, 100, 0, 0.25),
    {"type": "turn_end"},
    assistant("claude-opus-5-5", 2, 415, 16413, 1013, 0.125, text="Fini."),
    {"type": "turn_end"},
]


class FinishUsage(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "runtime/logs").mkdir()
        self.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(self.home), "SECRETS_FILE": str(self.home / "no-secrets.env"),
            "GUILDERY_CACHE": str(self.home / "cache"), "PI_CODING_AGENT_DIR": str(self.home / "omp"),
            "TICK_DRY_RUN": "1", "TZ": "UTC"}

    def finish(self, events: str | None = None, result: dict | None = None, **rec) -> dict:
        logs = self.home / "runtime/logs"
        if events is not None:
            (logs / f"{SID}.jsonl").write_text(events)
        if result is not None:
            (logs / f"{SID}.json").write_text(json.dumps(result))
        f = self.home / f"runtime/sessions/{SID}.json"
        f.write_text(json.dumps({"id": SID, "role": "improve-2026-10-31-x1", "status": "running",
                                 "started_at": "2026-10-31T12:00:05+00:00", **rec}))
        r = subprocess.run([str(ROOT / "bin/guildery"), "_finish", SID, "0"], capture_output=True, text=True,
                           env=self.env, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(f.read_text())

    def test_omp_run_records_its_tokens_per_model(self):
        rec = self.finish("".join(json.dumps(e) + "\n" for e in EVENTS), agent="omp")
        self.assertEqual(rec["status"], "done")
        self.assertEqual(rec["result"], "Fini.")
        self.assertEqual(rec["usage"], {
            "in": 8, "out": 665, "cacheRead": 27653, "cacheWrite": 6286, "costUsd": 0.875, "turns": 3,
            "models": {"claude-opus-5-5": {"costUsd": 0.625, "in": 6, "out": 650},
                       "claude-sonnet-5-5": {"costUsd": 0.25, "in": 2, "out": 15}}})
        self.assertEqual((rec["cost_usd"], rec["turns"]), (rec["usage"]["costUsd"], rec["usage"]["turns"]))

    def test_no_usage_in_the_events_leaves_none(self):
        bare = {"type": "message_end", "message": {"role": "assistant", "stopReason": "stop",
                                                   "content": [{"type": "text", "text": "ok"}]}}
        cases = {"messages without usage": json.dumps(bare) + "\n" + json.dumps({"type": "turn_end"}) + "\n",
                 "no assistant message": json.dumps(EVENTS[1]) + "\n",
                 "unreadable events": "{not json\n"}
        for name, events in cases.items():
            with self.subTest(name):
                rec = self.finish(events, agent="omp")
                self.assertNotIn("usage", rec)
                self.assertIn(rec["status"], ("done", "failed"))   # still closed
                self.assertIn("ended_at", rec)

    def test_claude_code_run_maps_its_result_usage(self):
        rec = self.finish(result={"is_error": False, "result": "ok", "total_cost_usd": 1.5, "num_turns": 7,
                                  "usage": {"input_tokens": 12, "output_tokens": 3400, "cache_read_input_tokens": 50000,
                                            "cache_creation_input_tokens": 2100}})
        self.assertEqual(rec["usage"], {"in": 12, "out": 3400, "cacheRead": 50000, "cacheWrite": 2100,
                                        "costUsd": 1.5, "turns": 7})
        self.assertEqual(rec["cost_usd"], 1.5)
        rec = self.finish(result={"is_error": False, "result": "ok", "total_cost_usd": 0.2, "num_turns": 1})
        self.assertNotIn("usage", rec)


if __name__ == "__main__":
    unittest.main()

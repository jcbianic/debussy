"""launch_watch (proposal 2026-10-31-d7): a role whose last 3 sessions died at
launch with one error is in outage; the next try backs off 5, 10, then 15 min.
A Claude Code session (proposal 2026-10-31-d14) says its launch error in its
stream-json's failed result, its .err empty: « Not logged in » is an outage too."""
import json
import os
import unittest
from datetime import datetime, timezone

from tests import support
import launch_watch as W

T0 = 1_793_000_000   # the first start of each scenario
ERR = ("489672 |         throw new Error(`No API key found for ${this.model.provider}.\n"
       "                       ^\n"
       "error: No API key found for anthropic.\n\n"
       "Use /login, set an API key environment variable, or create /x/agent.db\n"
       "      at #Jo (/$bunfs/root/omp-linux-x64:489672:15)\n")
HELP = "Use /login, set an API key environment variable, or create /x/agent.db"
NOT_LOGGED_IN = "Not logged in · Please run /login"


def claude_stream(text=NOT_LOGGED_IN, is_error=True) -> str:
    """What `claude -p --output-format stream-json` writes when no model answers."""
    return "".join(json.dumps(e) + "\n" for e in (
        {"type": "system", "subtype": "init", "session_id": "x"},
        {"type": "assistant", "parent_tool_use_id": None, "message": {
            "model": "<synthetic>", "role": "assistant", "content": [{"type": "text", "text": text}]}},
        {"type": "result", "subtype": "success", "is_error": is_error, "num_turns": 1, "total_cost_usd": 0,
         "modelUsage": {}, "result": text}))


class LaunchWatch(unittest.TestCase):
    def setUp(self):
        self.home = support.tmp_home(self)
        (self.home / "runtime/sessions").mkdir(parents=True, exist_ok=True)
        (self.home / "runtime/logs").mkdir(parents=True, exist_ok=True)
        self.n = 0

    def session(self, at: int, role="governor", status="failed", turns=0, lasted=1, err=ERR, agent=None,
                events=None, **drop):
        """A record started at `at`, its .err (and its stream, `events`); `drop`: fields to leave out."""
        self.n += 1
        sid = f"s{self.n:03d}"
        iso = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat()
        r = {"id": sid, "role": role, "status": status, "started_at": iso(at),
             "ended_at": iso(at + lasted), "turns": turns, "cost_usd": 0}
        if agent:
            r["agent"] = agent
        for k in drop:
            r.pop(k)
        p = self.home / f"runtime/sessions/{sid}.json"
        p.write_text(json.dumps(r))
        os.utime(p, (at + lasted,) * 2)
        if err is not None:
            (self.home / f"runtime/logs/{sid}.err").write_text(err)
        if events is not None:
            (self.home / f"runtime/logs/{sid}.jsonl").write_text(events)
        return p

    def deaths(self, n: int, start=T0, every=150, **kw):
        for i in range(n):
            self.session(start + i * every, **kw)
        return start + (n - 1) * every   # the last one's start

    def outages(self, now: float) -> list[dict]:
        return W.outages(self.home, now)

    def test_two_deaths_are_no_outage(self):
        last = self.deaths(2)
        self.assertEqual(self.outages(last + 60), [])

    def test_three_deaths_are_an_outage_with_backing_off_tries(self):
        last = self.deaths(3)
        [o] = self.outages(last + 60)
        self.assertEqual((o["role"], o["deaths"]), ("governor", 3))
        # The error is omp's `error:` line, not the bundle excerpt above it; its help follows.
        self.assertEqual((o["error"], o["help"]), ("error: No API key found for anthropic.", HELP))
        self.assertEqual((o["since"], o["last"]), (T0 + 1, last + 1))
        self.assertEqual(o["next_try"], last + 1 + 5 * 60)
        for prev, n, wait in ((3, 4, 10), (4, 5, 15), (5, 9, 15)):
            with self.subTest(deaths=n):
                last = self.deaths(n - prev, start=last + 400)
                [o] = self.outages(last + 60)
                self.assertEqual((o["deaths"], o["next_try"]), (n, last + 1 + wait * 60))

    def test_without_error_line_the_last_non_empty_line(self):
        last = self.deaths(3, err="boom\nKilled\n\n")
        [o] = self.outages(last + 60)
        self.assertEqual((o["error"], o["help"]), ("Killed", ""))

    def test_a_session_that_held_resets_the_count(self):
        self.deaths(2)
        self.session(T0 + 400, turns=1, lasted=85, status="failed")
        last = self.deaths(2, start=T0 + 600)
        self.assertEqual(self.outages(last + 60), [])
        last = self.deaths(1, start=last + 150)
        [o] = self.outages(last + 60)
        self.assertEqual((o["deaths"], o["since"]), (3, T0 + 601))

    def test_a_running_session_resets_the_count(self):
        last = self.deaths(3)
        self.session(last + 150, status="running", ended_at=None)
        self.assertEqual(self.outages(last + 200), [])

    def test_another_error_resets_the_count(self):
        self.deaths(2)
        last = self.deaths(1, start=T0 + 400, err="error: prompt file missing\n")
        self.assertEqual(self.outages(last + 60), [])

    def test_over_ten_seconds_is_no_death(self):
        self.deaths(2)
        last = self.deaths(1, start=T0 + 400, lasted=11)
        self.assertEqual(self.outages(last + 60), [])
        last = self.deaths(3, start=last + 150, lasted=10)
        self.assertEqual(len(self.outages(last + 60)), 1)

    def test_record_without_ended_at_or_broken_is_no_outage(self):
        last = self.deaths(2)
        self.session(last + 150, ended_at=None)
        self.assertEqual(self.outages(last + 200), [])
        last = self.deaths(3, start=last + 300)
        self.assertEqual(len(self.outages(last + 60)), 1)
        broken = self.home / "runtime/sessions/zz.json"
        broken.write_text('{"id": "zz", "role": "gov')
        os.utime(broken, (last,) * 2)
        self.assertEqual(self.outages(last + 60), [])

    def test_other_roles_and_the_window(self):
        last = self.deaths(3)
        self.session(last + 10, role="sync-1.6.0")
        self.session(last + 20, role="dept-ops", err="error: other\n")
        [o] = self.outages(last + 60)
        # Touched: the roles whose last sessions died of that error, not of another.
        self.assertEqual(o["touched"], [{"role": "governor", "deaths": 3}, {"role": "sync-1.6.0", "deaths": 1}])
        # Replayed before the third death ended: not yet; two hours after: out of the window.
        self.assertEqual(self.outages(last), [])
        self.assertEqual(self.outages(T0 + W.WINDOW_H * 3600 + 1), [])

    def test_claude_code_not_logged_in_is_an_outage(self):
        last = self.deaths(3, agent="claude", err="", events=claude_stream())
        [o] = self.outages(last + 60)
        self.assertEqual((o["error"], o["help"], o["deaths"]), (NOT_LOGGED_IN, "", 3))

    def test_claude_code_error_result_wins_over_stderr_noise(self):
        last = self.deaths(3, agent="claude", err="warning: something\n", events=claude_stream())
        [o] = self.outages(last + 60)
        self.assertEqual(o["error"], NOT_LOGGED_IN)

    def test_claude_code_without_an_error_result_reads_its_err(self):
        last = self.deaths(3, agent="claude", err="error: unknown option '--plan'\n", events="")
        [o] = self.outages(last + 60)
        self.assertEqual(o["error"], "error: unknown option '--plan'")
        # Nothing on either side: no death, no outage.
        self.assertEqual(self.outages(self.deaths(3, start=T0 + 1000, agent="claude", err="", events="") + 60), [])


if __name__ == "__main__":
    unittest.main()

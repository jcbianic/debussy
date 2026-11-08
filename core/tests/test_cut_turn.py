"""A governor conversation turn stopped by its budget cap (improve-2026-10-22-g1):
its messages stay in bridge/inbox/to-governor/, in the tick's seen list, so no
turn takes them again. bin/guildery _finish leaves one mail in the governor's
box naming the session, the thread and those messages, so the next ops run
gives the reply the turn owed (governor.md § Ops runs).
Since proposal 2026-10-31-d14 the cap is Claude Code's (--max-budget-usd): its
stream-json result says it (subtype error_max_budget_usd) and _finish records
budget_exceeded from it; a Claude run's cost, turns, result, tokens and context
come from that stream. A record `agent: omp`, its run started before the
switch, is still closed from omp's events, and a message the Director left it
is delivered as a new Claude Code session carrying its omp transcript."""
import json
import os
import subprocess
import time
import unittest

from tests.support import ROOT, tmp_home
from tests.test_doctor import farm, stub

SID = "0123abcd-0000-4000-8000-0123456789ab"


def lines(*events) -> str:
    return "".join(json.dumps(e) + "\n" for e in events)


def init(sid=SID):
    return {"type": "system", "subtype": "init", "session_id": sid, "model": "claude-sonnet-5-5"}


def said(text, model="claude-sonnet-5-5-20260601", msg="msg_1", inp=3, out=7, cr=20000, cw=4000, parent=None):
    """A Claude Code stream-json assistant event (one per content block, the message's usage on each)."""
    return {"type": "assistant", "parent_tool_use_id": parent, "session_id": SID, "message": {
        "id": msg, "model": model, "role": "assistant", "content": [{"type": "text", "text": text}],
        "usage": {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": cr,
                  "cache_creation_input_tokens": cw}}}


def result(**kw):
    return {"type": "result", "subtype": "success", "is_error": False, "num_turns": 2, "total_cost_usd": 0.42,
            "result": "Fait.", "session_id": SID,
            "modelUsage": {"claude-sonnet-5-5": {"inputTokens": 5, "outputTokens": 900, "cacheReadInputTokens": 40000,
                                                 "cacheCreationInputTokens": 6000, "costUSD": 0.4, "contextWindow": 1000000},
                           "claude-haiku-4-5": {"inputTokens": 1, "outputTokens": 50, "cacheReadInputTokens": 0,
                                                "cacheCreationInputTokens": 900, "costUSD": 0.02, "contextWindow": 200000}},
            **kw}


class Finish(unittest.TestCase):
    """bin/guildery _finish on a record of a throwaway home."""

    def setUp(self):
        self.home = tmp_home(self)
        h = self.home
        (h / "runtime/logs").mkdir()
        (h / f"runtime/logs/{SID}.jsonl").write_text("")
        box = h / "bridge/inbox/to-governor"
        box.mkdir()
        (box / "20261022T120000-a.md").write_text(
            "---\nfrom: director\nthread: card-x\nchannel: console\nmessage_id: 20261022T120000-a\n---\nRenomme-la.\n")
        (box / "20261022T120100-b.md").write_text(
            "---\nfrom: director\nthread: dept-governor\nmessage_id: 20261022T120100-b\n---\nEt la release ?\n")
        # The followup tick bin/guildery runs for a governor run: dry, and stopped at step 3.
        (h / "operating/PAUSE").write_text("test\n")
        self.env = {**os.environ, "GUILDERY_HOME": str(h), "SECRETS_FILE": str(h / "no-secrets.env"),
                    "GUILDERY_CACHE": str(h / "cache"), "PI_CODING_AGENT_DIR": str(h / "omp"),
                    "CLAUDE_CONFIG_DIR": str(h / "claude"), "TICK_DRY_RUN": "1", "TZ": "UTC"}
        self.env.pop("GUILDERY_SESSION_ID", None)

    def finish(self, agent="omp", rc="143", **rec) -> list:
        (self.home / f"runtime/sessions/{SID}.json").write_text(json.dumps(
            {"id": SID, "role": "governor", "agent": agent, "thread": "card-x", "status": "running",
             "budget_usd": 5, "started_at": "2026-10-22T12:00:05+00:00", **rec}))
        r = subprocess.run([str(ROOT / "bin/guildery"), "_finish", SID, rc], capture_output=True, text=True,
                           env=self.env, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return sorted((self.home / "runtime/mailboxes/governor").glob("*.md"))

    def record(self) -> dict:
        return json.loads((self.home / f"runtime/sessions/{SID}.json").read_text())


class CutTurn(Finish):
    def test_cut_before_filing_leaves_one_mail(self):
        mails = self.finish(budget_exceeded=5.13)
        self.assertEqual(len(mails), 1)
        text = mails[0].read_text()
        self.assertIn("from: budget", text)
        self.assertIn(SID[:8], text)
        self.assertIn("`card-x`", text)
        self.assertIn("bridge/inbox/to-governor/20261022T120000-a.md", text)
        self.assertIn("message_id: 20261022T120000-a, channel: console", text)
        self.assertNotIn("20261022T120100-b", text)   # another thread's message: not this turn's

    def test_claude_code_cap_cuts_the_turn(self):
        """Claude Code stopped the run at --max-budget-usd: the record says so, the governor gets its mail."""
        (self.home / f"runtime/logs/{SID}.jsonl").write_text(lines(
            init(), said("Je regarde."),
            {"type": "result", "subtype": "error_max_budget_usd", "is_error": True, "num_turns": 9,
             "total_cost_usd": 5.07, "session_id": SID, "modelUsage": {}, "errors": ["budget"]}))
        mails = self.finish(agent="claude", rc="1", session=SID)
        rec = self.record()
        self.assertEqual((rec["status"], rec["budget_exceeded"], rec["cost_usd"]), ("failed", 5.07, 5.07))
        self.assertTrue(rec["result"].startswith("Stopped: budget cap reached ($5.07 of $5)."), rec["result"])
        self.assertEqual(len(mails), 1)
        self.assertIn("bridge/inbox/to-governor/20261022T120000-a.md", mails[0].read_text())

    def test_no_mail_when_nothing_is_owed(self):
        cases = {"not cut": {}, "a department's turn": {"role": "dept-tech", "budget_exceeded": 5.13},
                 "an ops run": {"thread": None, "budget_exceeded": 5.13}}
        for name, rec in cases.items():
            with self.subTest(name):
                self.assertEqual(self.finish(**rec), [])
        # Cut after filing its messages: its reply came before the mv.
        (self.home / "bridge/inbox/to-governor/20261022T120000-a.md").rename(
            self.home / "bridge/inbox/processed/20261022T120000-a.md")
        self.assertEqual(self.finish(budget_exceeded=5.13), [])


class ClaudeFinish(Finish):
    """A Claude Code run's end, read from its stream-json (runtime/logs/<id>.jsonl)."""

    def test_cost_turns_result_tokens_and_context_from_the_stream(self):
        tr = self.home / "claude/projects/-slug-" / f"{SID}.jsonl"
        tr.parent.mkdir(parents=True)
        tr.write_text("{}\n")
        (self.home / f"runtime/logs/{SID}.jsonl").write_text(lines(
            init(), said("Je regarde."), said("Sous-agent.", model="claude-haiku-4-5-20251001", msg="msg_s", parent="toolu_1"),
            said("Fait.", msg="msg_2", inp=2, out=30, cr=30000, cw=1500), result()))
        self.finish(agent="claude", rc="0", session=SID, thread=None)
        rec = self.record()
        self.assertEqual((rec["status"], rec["cost_usd"], rec["turns"], rec["result"]), ("done", 0.42, 2, "Fait."))
        self.assertEqual(rec["transcript"], str(tr))
        self.assertEqual(rec["usage"], {
            "in": 6, "out": 950, "cacheRead": 40000, "cacheWrite": 6900, "costUsd": 0.42, "turns": 2,
            "models": {"claude-sonnet-5-5": {"costUsd": 0.4, "in": 5, "out": 900},
                       "claude-haiku-4-5": {"costUsd": 0.02, "in": 1, "out": 50}}})
        # The main agent's last message: what a resume re-reads; the window of its model.
        self.assertEqual((rec["context_tokens"], rec["model_id"], rec["context_window"]),
                         (31532, "claude-sonnet-5-5-20260601", 1000000))

    def test_not_logged_in_is_a_failed_run_without_a_turn(self):
        (self.home / f"runtime/logs/{SID}.jsonl").write_text(lines(
            init(), said("Not logged in · Please run /login", model="<synthetic>", inp=0, out=0, cr=0, cw=0),
            {"type": "result", "subtype": "success", "is_error": True, "num_turns": 1, "total_cost_usd": 0,
             "modelUsage": {}, "result": "Not logged in · Please run /login", "session_id": SID}))
        self.finish(agent="claude", rc="1", session=SID, thread=None)
        rec = self.record()
        self.assertEqual((rec["status"], rec["turns"], rec["cost_usd"], rec["result"]),
                         ("failed", 0, 0, "Not logged in · Please run /login"))
        self.assertNotIn("usage", rec)

    def test_killed_without_a_result_prices_its_messages(self):
        """No result event (the run was killed): its messages, once each, at MODEL_PRICES (sonnet 2/10/0.1/2.5 $ per Mtok)."""
        (self.home / f"runtime/logs/{SID}.jsonl").write_text(lines(
            init(), said("Je regarde."), said("Je regarde.")))   # one message, two content blocks
        self.finish(agent="claude", rc="137", session=SID, thread=None)
        rec = self.record()
        self.assertEqual((rec["status"], rec["turns"], rec["result"]), ("failed", 1, "Je regarde."))
        self.assertAlmostEqual(rec["cost_usd"], (3 * 2 + 7 * 10 + 20000 * 0.1 + 4000 * 2.5) / 1e6)


class OmpRecordAfterTheSwitch(Finish):
    """An omp run started before the switch ends through the new bin/guildery."""

    def test_closed_from_omp_events_and_its_message_delivered_on_claude(self):
        otr = self.home / "omp/sessions/-slug-/2026-10-31T23-00-00-000Z_omp-s1.jsonl"
        otr.parent.mkdir(parents=True)
        otr.write_text("{}\n")
        (self.home / f"runtime/logs/{SID}.jsonl").write_text(lines(
            {"type": "session", "id": "omp-s1"},
            {"type": "message_end", "message": {"role": "assistant", "stopReason": "stop", "model": "claude-opus-5-5",
                                                "content": [{"type": "text", "text": "Réponse postée."}],
                                                "usage": {"input": 4, "output": 90, "cacheRead": 1000, "cacheWrite": 200,
                                                          "cost": {"total": 0.75}}}},
            {"type": "turn_end"}))
        # The Director wrote to it while it ran (guildery tell): its end delivers it.
        tell = self.home / "runtime/tell/omp-s1"
        tell.mkdir(parents=True)
        (tell / "20261031T230500000000000.md").write_text("---\nfrom: director\nat: x\nto: x\n---\nEt ensuite ?\n")
        now = time.time()
        (self.home / "runtime/usage.json").write_text(json.dumps({
            "fetched_at": int(now), "five_hour": {"utilization": 10, "resets_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + 7200))},
            "seven_day": {"utilization": 10, "resets_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + 3 * 86400))}}))
        path = farm(self.home / "path", {"omp", "claude", "curl", "gh"})
        stub(path, "claude", f'printf "%s\\n" "$@" > "{self.home}/claude.args"; cat > "{self.home}/claude.stdin"')
        self.env |= {"PATH": str(path), "CLAUDE_CREDENTIALS": str(self.home / "none.json"),
                     "PRODUCT_DIR": str(self.home / "absent/inklyne")}
        (self.home / "operating/PAUSE").unlink()   # the resume starts
        self.finish(agent="omp", rc="0", session="omp-s1", transcript=str(otr), thread=None, role="compact-daily",
                    cwd=str(self.home), model_role="default")
        rec = self.record()
        self.assertEqual((rec["status"], rec["cost_usd"], rec["turns"], rec["result"]), ("done", 0.75, 1, "Réponse postée."))
        self.assertEqual(rec["usage"]["costUsd"], 0.75)
        [new] = [json.loads(p.read_text()) for p in (self.home / "runtime/sessions").glob("*.json")
                 if p.stem != SID]
        for _ in range(150):   # the resumed run ends before the home goes
            if json.loads((self.home / f"runtime/sessions/{new['id']}.json").read_text())["status"] != "running":
                break
            time.sleep(0.1)
        self.assertEqual((new["agent"], new["resumed_from"], new["session"]), ("claude", SID, new["id"]))
        stdin = (self.home / "claude.stdin").read_text()
        self.assertIn(f"transcript is {otr}", stdin)
        self.assertIn("Et ensuite ?", stdin)
        self.assertEqual(list(tell.glob("*.md")), [])   # delivered: moved to sent/


if __name__ == "__main__":
    unittest.main()

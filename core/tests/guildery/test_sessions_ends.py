"""The end of a run, settled by the run's supervisor (`control.finish`) with no reader: the record, what the session left
running, its place in the pool, the Director's warnings, the messages that waited, the tick's follow-up, the review of a
builder; and the watcher next to it, `send`, and `reconcile`'s lost cause."""
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.agent_runner import Context  # noqa: E402
from guildery.service.sessions import SessionError  # noqa: E402

from tests.guildery.test_sessions import CONF, Case  # noqa: E402

EXTRA = '''CONTEXT_WARN_PCT="50"
THREAD_AGENT_MAX="2" GOV_THREAD_MAX="2"
INKLYNE_DIR="/inklyne" INKLYNE_REPO="o/inklyne"
'''


class Ends(Case):
    def setUp(self):
        super().setUp()
        self.build(CONF + EXTRA + f'ROSTER="{self.home}/departments/roster.json"\n')
        self.put("departments/roster.json", {"departments": [{"id": "ops"}, {"id": "product"}, {"id": "governor"}]})

    def finish(self, s, rc=0, runner=4001, **kw):
        self.agent.finish(s.id, **kw)
        self.svc.control.finish(s.id, rc, runner)
        return self.record(s.id)

    def mails(self, box="governor", pat="*.md"):
        return sorted((self.home / "runtime/mailboxes" / box).glob(pat))

    # ------------------------------------------------------------------ the record, the reaping

    def test_the_end_is_settled_with_no_reader_and_what_the_session_left_running_is_reaped(self):
        s = self.svc.open("compact-1", "go")
        self.agent.reap_result = [{"pid": 77, "cmd": "make qa", "signal": "KILL"}]
        r = self.finish(s, result="Fait.", cost=0.5, turns=3)
        self.assertEqual((r["status"], r["cost_usd"], r["turns"], r["result"], r["exit_code"]), ("done", 0.5, 3, "Fait.", 0))
        self.assertEqual(self.agent.reaped, [(s.id, 4001)])
        [ev] = [json.loads(l) for l in (self.home / "memory/log/events/2026-11-03.jsonl").read_text().splitlines()]
        self.assertEqual((ev["kind"], ev["id"], ev["role"], ev["pid"], ev["cmd"], ev["signal"]), ("session.reaped", s.id[:8], "compact-1", 77, "make qa", "KILL"))
        self.assertEqual(self.shells, [])   # an upkeep run: no follow-up tick

    def test_a_stopped_record_is_left_and_nothing_follows(self):
        s = self.svc.open("governor", "go")
        self.svc.stop(s.id)
        r = self.finish(s, rc=143, result="x")
        self.assertEqual((r["status"], r.get("cost_usd")), ("stopped", None))
        self.assertEqual(self.shells, [])

    def test_the_cap_the_cost_and_the_exit_code(self):
        s = self.svc.open("compact-1", "go", budget_usd=5)
        r = self.finish(s, rc=1, cost=5.07, capped=True, error=True, result="budget")
        self.assertEqual((r["status"], r["budget_exceeded"]), ("failed", 5.07))
        self.assertTrue(r["result"].startswith("Stopped: budget cap reached ($5.07 of $5)."))

    # ------------------------------------------------------------------ followups

    def test_the_tick_follows_up_a_run_the_director_waits_on(self):
        for role in ("governor", "dept-ops", "committee"):
            self.shells.clear()
            self.finish(self.svc.open(role, "go"))
            self.assertEqual(self.shells, [[str(self.home / "bin/tick"), "--followup"]], role)

    def test_a_governor_turn_cut_at_its_cap_leaves_one_mail_naming_the_messages(self):
        box = self.home / "bridge/inbox/to-governor"
        self.put("bridge/inbox/to-governor/a.md", "---\nfrom: director\nthread: card-x\nchannel: console\nmessage_id: m-a\n---\nRenomme-la.\n")
        self.put("bridge/inbox/to-governor/b.md", "---\nfrom: director\nthread: dept-governor\nmessage_id: m-b\n---\nEt la release ?\n")
        s = self.svc.open("governor", "go", thread="card-x", budget_usd=5)
        self.finish(s, rc=1, cost=5.13, capped=True, error=True)
        [mail] = self.mails()
        text = mail.read_text()
        self.assertTrue(mail.name.endswith(f"-turn-cut-{s.id[:8]}.md"))
        self.assertIn("from: budget", text)
        self.assertIn(f"session {s.id} (5.13 $ sur 5 $), fil `card-x`", text)
        self.assertIn("- `bridge/inbox/to-governor/a.md` (message_id: m-a, channel: console)", text)
        self.assertNotIn("m-b", text)
        # Its reply came first: the messages were filed.
        (self.home / "bridge/inbox/processed").mkdir(parents=True, exist_ok=True)
        (box / "a.md").rename(self.home / "bridge/inbox/processed/a.md")
        self.finish(self.svc.open("governor", "go", thread="card-x", budget_usd=5), rc=1, cost=5.13, capped=True, error=True)
        self.assertEqual(len(self.mails()), 1)

    def test_the_director_is_warned_once_when_a_conversation_fills_its_context(self):
        self.put("bridge/inbox/processed/m1.md", "---\nfrom: director\nthread: card-x\nchannel: console\n---\nhello\n")
        window = Context(600_000, "claude-sonnet-5-5-20260601", 1_000_000)
        s = self.svc.open("dept-ops", "go", thread="card-x")
        self.finish(s, context=window)
        [warn] = (self.home / "bridge/outbox").glob("*-context-warning.md")
        text = warn.read_text()
        self.assertIn("from: guildery\nthread: card-x\nchannel: console\nping: false\ncontext: 60\n---\n", text)
        self.assertIn("remplit 60 % du contexte de claude-sonnet-5-5-20260601 (600k sur 1000k tokens)", text)
        self.assertIn("Démarre une nouvelle conversation (＋ Nouvelle conversation).", text)
        # The next turn of it, already past the threshold at its start: no second warning.
        self.agent.finish(s.id, result="ok", context=window)
        s2 = self.svc.open("dept-ops", "again", thread="card-x", resume=s.id)
        self.finish(s2, context=Context(700_000, "m", 1_000_000))
        self.assertEqual(len(list((self.home / "bridge/outbox").glob("*-context-warning.md"))), 1)
        # A conversation not from the console is told to write /new.
        s3 = self.svc.open("dept-ops", "x", thread="elsewhere-1")
        self.finish(s3, context=window)
        self.assertTrue(any("écris `/new` ici" in p.read_text() and "channel:" not in p.read_text() for p in (self.home / "bridge/outbox").glob("*.md")))

    def test_what_the_director_wrote_while_it_ran_is_delivered_as_one_resume(self):
        s = self.svc.open("dept-qa", "go")
        self.agent.progress(s.id, cost_est=0, transcript="/t/a.jsonl")
        self.svc.tell(s.id, "one more thing")
        self.finish(s, result="ok")
        self.assertEqual(len(self.agent.launches), 2)
        self.assertEqual(self.agent.launches[-1][1], s.id)
        self.assertIn("one more thing", self.agent.launches[-1][0].prompt_file.read_text())

    def test_deliver_serves_a_queue_no_end_will_serve_as_one_resume_or_leaves_it_while_a_run_goes(self):
        s = self.svc.open("dept-qa", "go")
        self.agent.progress(s.id, cost_est=0, transcript="/t/a.jsonl")
        self.finish(s, result="ok")
        for n in (1, 2):
            self.put(f"runtime/tell/{s.id}/2026110312000{n}.md", f"---\nfrom: director\nat: 2026-11-03 12:00:0{n}\nto: {s.id}\n---\nmessage {n}\n")
        told = self.svc.control.deliver(s.id)
        self.assertEqual((told.outcome, len(self.agent.launches)), ("resumed", 2))
        prompt = self.agent.launches[-1][0].prompt_file.read_text()
        self.assertTrue("message 1" in prompt and "message 2" in prompt)
        self.assertEqual(list((self.home / f"runtime/tell/{s.id}").glob("*.md")), [])
        self.assertEqual(len(list((self.home / f"runtime/tell/{s.id}/sent").glob("*.md"))), 2)
        self.put(f"runtime/tell/{s.id}/20261103120009.md", "---\nfrom: director\nat: 2026-11-03 12:00:09\nto: x\n---\nlate\n")
        self.assertEqual(self.svc.control.deliver(s.id).outcome, "queued")   # the resume's run goes: it stays
        self.assertEqual(len(list((self.home / f"runtime/tell/{s.id}").glob("*.md"))), 1)

    # ------------------------------------------------------------------ the review of a builder

    def builder(self, branch="7-fix", **rec):
        s = self.svc.open("build-7", "go", cwd=f"/inklyne/.claude/worktrees/{branch}", force=True)
        self.github._prs[:] = [{"number": 12, "state": "OPEN", "headRefName": branch, "baseRefName": "release/1.5",
                                "commits": [{"committedDate": "2026-11-03T10:00:00Z"}], "comments": []}]
        self.shell_answers["pr-review"] = (0, "starting\nabcdef1234567890\n")
        return s

    def notes(self):
        return (self.home / "runtime/logs/tick.log").read_text().splitlines() if (self.home / "runtime/logs/tick.log").exists() else []

    def test_a_builder_done_gets_its_pr_reviewed_now(self):
        s = self.builder()
        self.finish(s, result="ok")
        self.assertEqual(self.shells, [[str(self.home / "bin/pr-review"), "12"]])
        self.assertIn("review.auto: build " + s.id[:8] + " (7-fix): PR #12 unreviewed since 2026-11-03T10:00:00Z: bin/pr-review 12 → review-12 abcdef12", self.notes()[-1])
        [ev] = [json.loads(l) for l in (self.home / "memory/log/events/2026-11-03.jsonl").read_text().splitlines()]
        self.assertEqual((ev["kind"], ev["pr"], ev["branch"], ev["build"], ev["session"], ev["commit_at"]),
                         ("review.auto", 12, "7-fix", s.id, "abcdef1234567890", "2026-11-03T10:00:00Z"))

    def test_it_starts_nothing_when_the_pr_is_reviewed_the_cap_is_full_or_gh_fails(self):
        s = self.builder()
        self.github._prs[0]["comments"] = [{"body": "## Guildery review\nok", "createdAt": "2026-11-03T11:00:00Z"}]
        self.finish(s)
        self.assertIn("PR #12 already reviewed since its last commit", self.notes()[-1])
        s = self.builder()
        self.github.fail = "boom"
        self.finish(s)
        self.assertIn("gh pr list failed, left to bin/sweep", self.notes()[-1])
        self.github.fail = ""
        s = self.builder()
        self.github._prs[0]["baseRefName"] = "main"
        self.finish(s)
        self.assertIn("no open PR onto release/*", self.notes()[-1])
        self.assertEqual([c for c in self.shells if c[0].endswith("pr-review")], [])
        s = self.builder()
        self.shell_answers["pr-review"] = (3, "refused: PAUSE\n")
        self.finish(s)
        self.assertIn("bin/pr-review 12 refused, left to bin/sweep: refused: PAUSE", self.notes()[-1])

    def test_a_worktree_outside_bin_builds_is_none_of_its_business(self):
        s = self.svc.open("build-7", "go", cwd="/elsewhere", force=True)
        self.finish(s)
        self.assertEqual(self.shells, [])

    # ------------------------------------------------------------------ the watcher next to claude

    def test_the_watcher_learns_the_transcript_and_alerts_once_while_claude_lives(self):
        s = self.svc.open("build-7", "go", force=True)
        self.live.add(9)
        beats = []

        def sleep(n):
            beats.append(n)
            if len(beats) == 1:
                self.agent.progress(s.id, cost_est=12.0, transcript="/t/a.jsonl")
            if len(beats) == 3:
                self.live.discard(9)
        self.svc._sleep = sleep
        self.svc.control.watch(s.id, 9)
        r = self.record(s.id)
        self.assertEqual((r["transcript"], r["budget_alert"]), ("/t/a.jsonl", 12.0))
        self.assertEqual(beats, [1, 10, 10])   # a second until the transcript is known, then ten
        self.assertEqual(len(self.mails()), 1)

    # ------------------------------------------------------------------ send

    def send(self, *a, **kw):
        return self.svc.control.send(*a, pid=4242, **kw)

    def test_only_the_governors_mailbox_is_read(self):
        path = Path(self.send("governor", "budget relu"))
        self.assertEqual(path.read_text(), "---\nfrom: director\nat: 2026-11-03T13:00:00+01:00\n---\nbudget relu\n")
        self.assertEqual(path.name, "20261103T130000-4242.md")
        with self.assertRaises(SessionError) as c:
            self.send("ops", "x")
        self.assertEqual(c.exception.code, 2)
        self.assertIn("refused: nobody reads ops's mailbox", str(c.exception))
        self.svc._environ = {"GUILDERY_SESSION_ID": "abc"}
        self.assertIn("from: abc\n", Path(self.send("governor", "x")).read_text())

    def test_a_thread_message_reaches_a_department_through_the_inbox_within_its_cap(self):
        path = Path(self.send("ops", "à relire", thread="proposal-x"))
        text = path.read_text()
        self.assertTrue(path.parent == self.home / "bridge/inbox" and path.name == "20261103T120000-director-to-ops-4242.md")
        self.assertIn("from: director\nto: ops\nthread: proposal-x\nchannel: console\nmessage_id: 20261103T120000-director-4242\n", text)
        # The agents' own messages since the Director's last one count: THREAD_AGENT_MAX 2.
        self.put("runtime/sessions/sec.json", {"id": "sec", "role": "dept-product", "scope": {"dept": "product"}})
        self.svc._environ = {"GUILDERY_SESSION_ID": "sec"}
        self.send("ops", "un", thread="proposal-x")
        self.put("bridge/inbox/processed/z.md", "---\nfrom: product\nthread: proposal-x\n---\nautre\n")
        with self.assertRaises(SessionError) as c:
            self.send("ops", "deux", thread="proposal-x")
        self.assertEqual((c.exception.code, str(c.exception)), (3, "refused: 2 agent messages in proposal-x since the Director's last one (THREAD_AGENT_MAX)"))

    def test_thread_refusals(self):
        self.put("runtime/sessions/gov.json", {"id": "gov", "role": "governor"})
        cases = [({}, "ops", "gov-ops", "is the governor's thread with ops"), ({"GUILDERY_SESSION_ID": "gov"}, "product", "gov-ops", "is the governor's thread"),
                 ({}, "nobody", "scope-1", "unknown agent: nobody"), ({}, "ops", "Bad", "invalid thread: Bad"),
                 ({"GUILDERY_SESSION_ID": "gov"}, "governor", "scope-1", "a message to yourself")]
        for env, to, thread, said in cases:
            with self.subTest(to=to, thread=thread):
                self.svc._environ = env
                with self.assertRaises(SessionError) as c:
                    self.send(to, "x", thread=thread)
                self.assertEqual(c.exception.code, 2)
                self.assertIn(said, str(c.exception))

    def test_the_governors_thread_counts_the_paris_day(self):
        self.put("runtime/sessions/gov.json", {"id": "gov", "role": "governor"})
        self.svc._environ = {"GUILDERY_SESSION_ID": "gov"}
        old = self.home / "bridge/inbox/processed/old.md"
        self.put("bridge/inbox/processed/old.md", "---\nfrom: governor\nthread: gov-ops\n---\nhier\n")
        import os
        yesterday = (self.now - timedelta(days=1)).timestamp()
        os.utime(old, (yesterday, yesterday))
        self.put("bridge/inbox/processed/today.md", "---\nfrom: governor\nthread: gov-ops\n---\nhier\n")
        self.send("ops", "la dernière du jour", thread="gov-ops")
        with self.assertRaises(SessionError) as c:
            self.send("ops", "une de trop", thread="gov-ops")
        self.assertIn("agent messages in gov-ops today (Paris) since the Director's last one (GOV_THREAD_MAX)", str(c.exception))

    # ------------------------------------------------------------------ reconcile

    def test_a_vanished_run_says_why(self):
        s = self.svc.open("compact-1", "go")
        self.put(f"runtime/logs/{s.id}.jsonl", json.dumps({"type": "assistant"}) + "\n")
        self.put(f"runtime/logs/{s.id}.err", "a\nb\nboom\n")
        self.agent.vanish(s.id)
        self.host.booted = datetime(2026, 11, 3, 12, 30, tzinfo=timezone.utc)
        [lost] = self.svc.list(status="lost")
        self.assertTrue(lost.raw["lost_cause"].startswith("host rebooted at 2026-11-03 "), lost.raw["lost_cause"])
        self.assertTrue(lost.raw["lost_cause"].endswith("stderr: b boom"))
        self.assertIn("last claude event", lost.raw["lost_cause"])


if __name__ == "__main__":
    unittest.main()

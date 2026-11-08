"""The reactions to a run's end, a table by role (service/_aftermath, ADR 0013 D10), driven through the settle of a run: the
budget alert, the context warning, the governor's cut turn, the tick's follow-up, the review of a builder."""
import json
import unittest

from tests.guildery.session_fixture import Case, FakeGit

from guildery.repository.agent_runner import Context
from guildery.service import _aftermath


class Alert(Case):
    def test_a_run_past_its_alert_mails_the_governor_once_while_it_goes_and_not_again_at_its_end(self):
        first = self.start("governor", alert_usd=2)
        self.agent.progress(first.run, cost_est=3.0, transcript="/t/g.jsonl")
        self.core.check(first.run)
        self.core.check(first.run)
        [mail] = self.mails(pat="*-budget-alert-*.md")
        self.assertIn("a passé 2 $, à 3 $", mail.read_text())
        self.assertEqual((self.svc.get("governor").run.budget_alert, self.svc.get("governor").run.transcript), (3.0, "/t/g.jsonl"))
        self.end(first, cost=4.0)
        self.assertEqual(len(self.mails(pat="*-budget-alert-*.md")), 1)

    def test_a_run_that_ends_past_its_alert_unseen_mails_at_its_end(self):
        first = self.start("build-7", "go")
        self.end(first, cost=12.0)   # BUILD_ALERT_USD 10
        self.assertEqual(len(self.mails(pat="*-budget-alert-*.md")), 1)


class Conversation(Case):
    def setUp(self):
        super().setUp()
        self.put("bridge/inbox/processed/m1.md", "---\nthread: t1\nchannel: console\n---\nhi\n")

    def test_the_director_is_warned_once_when_a_conversation_fills_its_context(self):
        first = self.start("dept-ops@t1", role="dept-ops", thread="t1")
        self.end(first, context=Context(600_000, "claude-sonnet-5-5", 1_000_000))
        [w] = sorted((self.home / "bridge/outbox").glob("*context-warning.md"))
        text = w.read_text()
        self.assertIn("remplit 60 % du contexte de claude-sonnet-5-5", text)
        self.assertIn("channel: console", text)
        again = self.svc.tell("dept-ops@t1", "more")
        self.end(again, context=Context(700_000, "claude-sonnet-5-5", 1_000_000))
        self.assertEqual(len(list((self.home / "bridge/outbox").glob("*context-warning.md"))), 1)   # already past it before

    def test_a_governor_turn_cut_at_its_cap_names_its_messages_and_the_tick_follows_up(self):
        self.put("bridge/inbox/to-governor/m2.md", "---\nthread: t1\nmessage_id: m-2\n---\nplease\n")
        first = self.start("governor@t1", role="governor", thread="t1", budget=1)
        self.end(first, cost=1.2, capped=True, rc=1)
        [cut] = self.mails(pat="*-turn-cut-*.md")
        self.assertIn("message_id: m-2", cut.read_text())
        self.assertEqual(self.shells, [[str(self.home / "bin/tick"), "--followup"]])
        self.assertTrue(self.svc.get("governor@t1").result.startswith("Stopped: budget cap reached ($1.2 of $1)"))


class Review(Case):
    def builder(self, branch="7-fix", **opts):
        told = self.start("build-7", "go", cwd=f"/inklyne/.claude/worktrees/{branch}", **opts)
        self.github._prs[:] = [{"number": 12, "state": "OPEN", "headRefName": branch, "baseRefName": "release/1.5",
                                "commits": [{"committedDate": "2026-11-03T10:00:00Z"}], "comments": []}]
        self.shell_answers["pr-review"] = (0, "starting\nabcdef1234567890\n")
        return told

    def notes(self):
        log = self.home / "runtime/logs/tick.log"
        return log.read_text().splitlines() if log.exists() else []

    def test_a_builder_done_gets_its_pr_reviewed_now(self):
        told = self.builder()
        self.end(told, result="ok")
        self.assertEqual(self.shells, [[str(self.home / "bin/pr-review"), "12"]])
        self.assertIn(f"review.auto: build {told.session[:8]} (7-fix): PR #12 unreviewed since 2026-11-03T10:00:00Z", self.notes()[-1])
        [ev] = [json.loads(l) for l in (self.home / "memory/log/events/2026-11-03.jsonl").read_text().splitlines()]
        self.assertEqual((ev["kind"], ev["pr"], ev["build"], ev["session"]), ("review.auto", 12, told.session, "abcdef1234567890"))

    def test_it_starts_nothing_when_reviewed_failed_or_elsewhere(self):
        told = self.builder()
        self.github._prs[0]["comments"] = [{"body": "## Guildery review\nok", "createdAt": "2026-11-03T11:00:00Z"}]
        self.end(told)
        self.assertIn("PR #12 already reviewed since its last commit", self.notes()[-1])
        again = self.svc.tell("build-7", "more")
        self.end(again, rc=1)   # failed: no review
        other = self.start("build-8", "go", cwd="/elsewhere")
        self.end(other)
        self.assertEqual(self.shells, [])

    def test_a_cloud_builder_follows_origin_first_and_one_that_cannot_is_not_reviewed(self):
        wt = "/inklyne/.claude/worktrees/7-fix"
        self.branches[wt] = FakeGit("7-fix", why="diverged")
        told = self.builder(cloud=True)
        self.end(told, result="PR #12 prête")
        self.assertEqual((self.branches[wt].followed, self.shells), (["7-fix"], []))
        self.assertIn("diverged: no review, left to bin/sweep", self.notes()[-1])


class Table(Case):
    def test_a_reaction_that_fails_is_one_warning_and_the_others_run(self):
        names = [n for n, _, _ in _aftermath.REACTIONS]
        self.assertEqual(names, ["budget-alert", "context-warning", "turn-cut", "tick-followup", "auto-review"])
        self.shell_answers["tick"] = OSError("no bin/tick")
        first = self.start("governor", alert_usd=1)
        self.end(first, cost=2.0)
        self.assertEqual(len(self.mails(pat="*-budget-alert-*.md")), 1)
        self.assertTrue(any("tick-followup" in w and "no bin/tick" in w for w in self.warned), self.warned)


if __name__ == "__main__":
    unittest.main()

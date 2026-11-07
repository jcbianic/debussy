"""Builders in Claude Code's cloud through Sessions: `open(cloud=True)`, the watcher that reads their end on GitHub, a tell, a
stop and the archive that frees their branch (proposal 2026-10-22-d3)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.service.sessions import SessionError  # noqa: E402

from tests.guildery.test_sessions import CONF, Case, FakeGit  # noqa: E402

PULLS = "repos/o/inklyne/pulls?head=o:7-fix&state=open"
COMMENTS = "repos/o/inklyne/issues/7/comments?since=2026-11-03T12:00:00Z&per_page=100"


class CloudCase(Case):
    def setUp(self):
        super().setUp()
        self.build(CONF + 'INKLYNE_REPO="o/inklyne"\nCLOUD_POLL_S="120" CLOUD_TIMEOUT_S="600"\nINKLYNE_DIR="/inklyne"\n')
        self.branches["/wt"] = FakeGit("7-fix")

    def start(self, **kw):
        return self.svc.open("build-7", "Build #7", cwd="/wt", cloud=True, items=("issue-7",), **kw)

    def mails(self):
        return [p.read_text() for p in sorted((self.home / "runtime/mailboxes/governor").glob("*-cloud-open-*.md"))]


class Start(CloudCase):
    def test_the_record_is_a_running_chantier_whose_watcher_is_detached(self):
        self.last = self.put("runtime/sessions/0000aaaa.json", {"id": "0000aaaa", "role": "build-6", "status": "done", "worker": True,
                                                                  "started_at": self.now.isoformat()})
        s = self.start(budget_usd=9, effort="high")   # the gap, the cap and the effort do not apply
        r = self.record(s.id)
        self.assertEqual((r["agent"], r["status"], r["worker"], r["model"], r["session"], r["where"], r["branch"], r["cloud_open"]),
                         ("claude-cloud", "running", True, "cloud", "session_01Fake", "cloud", "7-fix", True))
        self.assertEqual((r["cloud_url"], r["result"], r["budget_usd"], r["pid"]), ("https://claude.ai/code/session_01Fake", "En cloud : https://claude.ai/code/session_01Fake", None, 4001))
        self.assertNotIn("effort", r)
        self.assertEqual(r["scope"], {"items": ["issue-7"]})
        self.assertEqual(self.agent.cloud_launches, [(s.id, "/wt", "Build #7\n")])
        self.assertEqual((self.agent.watchers, self.agent.launches), ([s.id], []))   # nothing runs on the machine

    def test_a_launch_that_started_nothing_ends_the_record_failed(self):
        self.agent.cloud_start = None
        with self.assertRaises(SessionError) as c:
            self.start()
        self.assertEqual(c.exception.code, 1)
        self.assertIn("claude --cloud started no session", str(c.exception))
        [r] = [json.loads(p.read_text()) for p in (self.home / "runtime/sessions").glob("*.json")]
        self.assertEqual(r["status"], "failed")
        self.assertIn("cloud sessions are not enabled", r["result"])

    def test_a_cloud_session_is_not_resumed_and_its_branch_is_held_until_archived(self):
        s = self.start()
        with self.assertRaises(SessionError) as c:
            self.svc.open("build-7", "go on", resume=s.id, force=True)
        self.assertEqual(c.exception.code, 2)
        self.assertIn(f"guildery tell {s.id}", str(c.exception))
        with self.assertRaises(SessionError) as c:
            self.start()
        self.assertEqual(c.exception.code, 4)
        self.assertIn(f"the cloud session of record {s.id[:8]} may still live", str(c.exception))
        self.assertIn(f"then guildery archived {s.id[:8]}", str(c.exception))
        self.svc.stop(s.id)
        with self.assertRaises(SessionError):
            self.start()   # stopped here, maybe alive there
        self.assertEqual(self.svc.control.archived(s.id[:8]), s.id)
        self.assertTrue(self.start().running)

    def test_archiving_what_is_not_a_cloud_session(self):
        s = self.svc.open("compact-1", "go")
        with self.assertRaises(SessionError) as c:
            self.svc.control.archived(s.id)
        self.assertEqual(c.exception.code, 2)


class Stop(CloudCase):
    def test_stop_tells_the_governor_the_url_to_archive(self):
        s = self.start()
        self.svc.stop(s.id)
        [mail] = self.mails()
        self.assertIn("from: cloud\n", mail)
        self.assertIn("son enregistrement est fermé (arrêtée par stop), pas la session", mail)
        self.assertIn("à archiver sur claude.ai/code, https://claude.ai/code/session_01Fake", mail)
        self.assertIn(f"bin/guildery archived {s.id[:8]}", mail)
        self.assertIn("Dis-le au Director maintenant", mail)
        self.assertEqual(self.warned[-1].count("\n"), 0)   # the same text, for the caller's stderr
        self.assertIn("Seul l'archivage la coupe", self.warned[-1])

    def test_a_lost_watcher_says_so_too(self):
        self.start()   # its watcher is a process of this life the fake never ran: gone
        self.assertEqual(self.svc.list()[0].status, "lost")
        self.assertIn("son veilleur a disparu (lost)", self.mails()[0])

    def test_a_session_that_reported_its_end_holds_nothing(self):
        s = self.start()
        self.svc._update(s.id, lambda r: r.update(status="done", cloud_open=False))
        self.svc.stop(s.id)
        self.assertEqual(self.mails(), [])


class Tell(CloudCase):
    def test_a_message_is_queued_into_the_cloud_session_at_once_and_holds_the_branch_again(self):
        s = self.start()
        self.svc._update(s.id, lambda r: r.update(status="done", cloud_open=False))
        told = self.svc.tell(s.id, "Rebase sur la release.")
        self.assertEqual((told.outcome, told.session), ("queued", "session_01Fake"))
        [(session, text)] = self.agent.cloud_sent
        self.assertEqual(session, "session_01Fake")
        self.assertTrue(text.startswith("The Director wrote to you from the console (2026-11-03T13:00:00+01:00)."))
        self.assertTrue(text.endswith("\n\nRebase sur la release.\n"))
        self.assertTrue(self.record(s.id)["cloud_open"])
        [sent] = (self.home / "runtime/tell/session_01Fake/sent").glob("*.md")
        self.assertEqual(sent.read_text(), f"---\nfrom: director\nat: 2026-11-03T13:00:00+01:00\nto: {s.id}\n---\nRebase sur la release.\n")
        self.assertEqual(len(sent.stem), len("20261103T130000") + 9)

    def test_an_engine_relay_says_whence_it_comes_in_the_text_and_the_copy(self):
        s = self.start()
        self.svc.tell(s.id, "Le Go est donné.", sender="engine")
        [(_, text)] = self.agent.cloud_sent
        self.assertTrue(text.startswith("Engine relay, not the Director (2026-11-03T13:00:00+01:00)"), text)
        [sent] = (self.home / "runtime/tell/session_01Fake/sent").glob("*.md")
        self.assertTrue(sent.read_text().startswith("---\nfrom: engine\n"))

    def test_a_message_that_was_not_taken_fails_and_changes_nothing(self):
        s = self.start()
        self.agent.cloud_refuses = "not logged in"
        with self.assertRaises(SessionError) as c:
            self.svc.tell(s.id, "x")
        self.assertEqual(c.exception.code, 1)
        self.assertIn("cloud session session_01Fake: message not sent: not logged in", str(c.exception))
        self.assertEqual(list((self.home / "runtime/tell").glob("**/*.md")), [])


class Watch(CloudCase):
    def run_watch(self):
        s = self.start()
        self.svc.control.cloudwatch(s.id)
        return s, self.record(s.id)

    def test_a_ready_pr_ends_it_done_takes_it_out_of_draft_and_starts_the_review(self):
        self.github.rest[PULLS] = [{"number": 12, "draft": True, "labels": [{"name": "auto"}, {"name": "pr:ready-for-review"}]}]
        self.github._prs[:] = [{"number": 12, "state": "OPEN", "isDraft": True}]
        s, r = self.run_watch()
        self.assertEqual((r["status"], r["result"], r["cloud_open"]), ("done", "PR #12 prête (pr:ready-for-review)", False))
        self.assertIn(("ready", 12), self.github.calls)
        self.assertEqual(self.branches["/wt"].followed, ["7-fix"])
        self.assertEqual(self.mails(), [])   # it reported its end: nothing left open

    def test_a_worktree_that_cannot_follow_origin_is_left_to_the_sweep(self):
        self.github.rest[PULLS] = [{"number": 12, "draft": False, "labels": [{"name": "pr:ready-for-review"}]}]
        self.branches["/wt"] = FakeGit("7-fix", why="7-fix: the worktree and origin/7-fix have diverged")
        self.run_watch()
        self.assertIn("review.auto: build", (self.home / "runtime/logs/tick.log").read_text())
        self.assertIn("diverged: no review, left to bin/sweep", (self.home / "runtime/logs/tick.log").read_text())

    def test_a_label_missing_keeps_polling_and_a_blocked_comment_ends_it_with_its_text(self):
        self.github.rest[PULLS] = [{"number": 12, "draft": True, "labels": [{"name": "pr:in-progress"}]}]
        beats = []

        def sleep(n):
            beats.append(n)
            if len(beats) == 2:
                self.github.rest[COMMENTS] = [{"body": "Scope noted."}, {"body": "BLOCKED: the fix needs a migration.\nDone: tests."}]
            self.now += __import__("datetime").timedelta(seconds=n)
        self.svc._sleep = sleep
        s, r = self.run_watch()
        self.assertEqual(beats, [120, 120])
        self.assertEqual((r["status"], r["result"]), ("done", "BLOCKED: the fix needs a migration.\nDone: tests."))
        self.assertNotIn(("ready", 12), self.github.calls)

    def test_nothing_before_the_timeout_fails_it_and_tells_the_governor(self):
        self.svc._sleep = lambda n: setattr(self, "now", self.now + __import__("datetime").timedelta(seconds=n))
        s, r = self.run_watch()
        self.assertEqual(r["status"], "failed")
        self.assertIn("Aucune PR prête ni BLOCKED après 10 min", r["result"])
        self.assertIn("https://claude.ai/code/session_01Fake", r["result"])
        [mail] = self.mails()
        self.assertIn("délai de 10 min sans PR prête ni BLOCKED", mail)
        self.assertTrue(self.record(s.id)["cloud_open"])   # the session may still be working

    def test_a_record_stopped_meanwhile_ends_the_watch_untouched(self):
        s = self.start()
        self.svc.stop(s.id)
        self.github.rest[PULLS] = [{"number": 12, "draft": False, "labels": [{"name": "pr:ready-for-review"}]}]
        self.svc.control.cloudwatch(s.id)
        self.assertEqual(self.record(s.id)["status"], "stopped")


if __name__ == "__main__":
    unittest.main()

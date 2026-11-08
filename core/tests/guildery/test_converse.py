"""Converse: what an agent reads (a conversation, the mail waiting), a conversation turn's prompt and what it tells the session module,
the committee, the asks' readers. On a throwaway home, the sessions on a FakeAgent and the ledger in its SQLite file."""
import json
import os
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain.policy import Policy  # noqa: E402
from guildery.repository.agent_fake import FakeAgent  # noqa: E402
from guildery.repository.host_fake import FakeHost  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.converse import Converse, ConverseError  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402
from guildery.service.sessions import Sessions  # noqa: E402
from guildery.service.talk import Talk  # noqa: E402
import tests.guildery.test_talk as tt  # noqa: E402

CONF = '''MODEL_default="claude-sonnet-5-5"
SESSION_BUDGET_USD="5"
DEPT_BUDGET_USD="3"
PRODUCT_REPO="o/inklyne"
PRODUCT_DIR="/x/inklyne"
RELEASE_BRANCH="release/1.0"
CLAUDE_DIR="{home}/claude"
CONVERSE_RESUME_MAX_TOKENS="150000"
CONVERSE_RESUME_MAX_BYTES="600000"
CONVERSE_RESUME_MAX_AGE_H="5"
MODEL_scout="claude-haiku-4-5"
MODEL_slow="claude-opus-5-5"
SPAWN_GAP_S="0"
POOL_MAX="13"
'''
USAGE = {"fetched_at": tt.NOW.timestamp(), "five_hour": {"utilization": 10.0, "resets_at": (tt.NOW + timedelta(hours=2)).isoformat()},
         "seven_day": {"utilization": 20.0, "resets_at": (tt.NOW + timedelta(hours=100)).isoformat()}}


class Case(tt.Case):
    def setUp(self):
        super().setUp()
        self.put("guildery.conf", CONF.format(home=self.home))
        for p in ("governor", "department", "conversation", "committee", "director-reader"):
            self.put(f"core/prompts/{p}.md", f"PROMPT {p}\n")
        self.put("memory/journal/2026-11-02.md", "# j\n")
        settings = Settings.load(self.home, {}, now=tt.NOW.timestamp())
        store = StateStore(self.home, clock=lambda: self.now)
        self.put("runtime/usage.json", USAGE)
        (self.home / "runtime/verify/queue").mkdir(parents=True, exist_ok=True)
        self.agent = FakeAgent()
        self.sessions = Sessions(self.db, store, settings, self.agent, spend=Ledger(store, settings, home=self.home, clock=lambda: self.now),
                                 home=self.home, host=FakeHost(), clock=lambda: self.now, sleep=lambda s: None,
                                 policy=Policy.from_docs({"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}}, {}))
        talk = Talk(store, settings, self.sessions, home=self.home, clock=lambda: self.now)
        self.said = []
        self.cv = Converse(talk, store, settings, self.sessions, home=self.home, say=self.said.append, clock=lambda: self.now)

    def told(self):
        """What was launched, oldest first: (the session's view, the Launch, the session it resumes, the text it was told)."""
        out = []
        for launch, resumes in self.agent.launches:
            v = self.sessions.get(launch.run)
            out.append((v, launch, resumes, launch.prompt_file.read_text()))
        return out

    def end(self, name):
        """The agent finishes the run of `name` (a reader then settles it)."""
        self.agent.finish(self.sessions.get(name).run.id)
        return self.sessions.get(name, wait_s=0)

    def waiting(self, agent="product", thread="dept-product", body="bonjour", **extra):
        meta = {"from": "director", "thread": thread} | extra
        return self.msg(f"bridge/inbox/to-{agent}/20261103T110000-director.md", meta, body, tt.NOW - timedelta(minutes=5))

    def previous(self, *, tokens=40000, ago_min=30, thread="dept-product", role="dept-product"):
        sid = "5e55102d-0000-4000-8000-000000000001"
        (self.home / "claude/projects/-slug").mkdir(parents=True, exist_ok=True)
        tr = self.home / f"claude/projects/-slug/{sid}.jsonl"
        tr.write_text("{}\n")
        end = tt.NOW - timedelta(minutes=ago_min)
        self.session("prev1", role, thread, end - timedelta(minutes=2), name=f"{role}@{thread}", ended_at=end.astimezone(tt.PARIS).isoformat(),
                     context_tokens=tokens, transcript=str(tr))


class Reading(Case):
    def test_history_lists_the_handled_messages_of_one_thread_oldest_first(self):
        self.msg("bridge/inbox/processed/a.md", {"from": "director", "thread": "dept-product", "message_id": "m1", "to": "product"}, "question", tt.NOW - timedelta(hours=2))
        self.msg("bridge/outbox/sent/b.md", {"from": "product", "thread": "dept-product"}, "réponse", tt.NOW - timedelta(hours=1))
        self.msg("bridge/outbox/sent/other.md", {"from": "tech", "thread": "dept-tech"}, "ailleurs", tt.NOW)
        self.waiting()
        out = self.cv.history("dept-product")
        self.assertEqual(out.count("\n\n["), 1)
        self.assertTrue(out.startswith("[Director → product · message_id m1, Tue 2026-11-03 "), out)
        self.assertLess(out.index("question"), out.index("réponse"))
        self.assertNotIn("ailleurs", out)
        self.assertNotIn("bonjour", out)   # waiting in to-product: it is the turn's new message, not history
        self.assertEqual(self.cv.history("dept-product", last=1).count("réponse"), 1)
        self.assertNotIn("question", self.cv.history("dept-product", last=1))

    def test_since_cuts_the_agents_own_posts_and_names_the_file(self):
        self.msg("bridge/outbox/sent/own.md", {"from": "product", "thread": "dept-product"}, "p" * 500, tt.NOW)
        self.msg("bridge/outbox/sent/tech.md", {"from": "tech", "thread": "dept-product"}, "t" * 500, tt.NOW)
        self.msg("bridge/outbox/sent/old.md", {"from": "tech", "thread": "dept-product"}, "o" * 5, tt.NOW - timedelta(days=1))
        out = self.cv.history("dept-product", since=(tt.NOW - timedelta(hours=1)).timestamp(), agent="product")
        self.assertIn("p" * 400 + " […]\n(cut at 400 characters: the rest in `bridge/outbox/sent/own.md`)", out)
        self.assertIn("t" * 500, out)
        self.assertNotIn("ooooo", out)

    def test_pending_is_the_governors_mail_in_full(self):
        self.msg("runtime/mailboxes/governor/20261103-answer.md", {"from": "security", "thread": "gov-security"}, "ok " * 10)
        self.assertEqual(self.cv.pending(), "### runtime/mailboxes/governor/20261103-answer.md\n[agent security, Tue 2026-11-03 13:00]\n" + "ok " * 10 + "\n\n")
        self.assertIn("[agent security, ", self.cv.pending())
        self.assertTrue(self.cv.pending().startswith("### runtime/mailboxes/governor/20261103-answer.md\n"))

    def test_current_is_the_latest_conversation_of_a_subject(self):
        self.msg("bridge/outbox/sent/x.md", {"from": "product", "thread": "dept-product-20261101-100000"}, "x", tt.NOW)
        self.assertEqual(self.cv.current("dept-product"), "dept-product-20261101-100000")
        self.assertEqual(self.cv.current("dept-tech"), "dept-tech")


class Turn(Case):
    def test_nothing_waiting_spawns_nothing(self):
        t = self.cv.turn("product", "dept-product")
        self.assertFalse(t.spawned)
        self.assertEqual(t.out, "nothing for product in dept-product\n")
        self.assertEqual(self.agent.launches, [])

    def test_an_agent_outside_the_roster_is_refused(self):
        with self.assertRaises(ConverseError) as e:
            self.cv.turn("nobody", "dept-nobody")
        self.assertEqual((e.exception.code, e.exception.reason), (2, "unknown agent: nobody"))

    def test_the_first_turn_gets_prompt_protocol_row_charter_signals_history_and_new_messages(self):
        self.put("departments/product/charter.md", "# Charte product\n")
        self.put("runtime/signals.json", {"product": {"open": 3}})
        self.msg("bridge/outbox/sent/b.md", {"from": "product", "thread": "dept-product"}, "avant", tt.NOW - timedelta(hours=1))
        self.waiting()
        t = self.cv.turn("product", "dept-product")
        p = Path(t.prompt).read_text()
        self.assertTrue(p.startswith("PROMPT department\n\nPROMPT conversation\n\n## Now\n2026-11-03 12:00 UTC · Tue 2026-11-03 13:00 Paris · release branch `release/1.0`"), p)
        self.assertIn("- Latest journal: `memory/journal/2026-11-02.md`", p)
        order = [p.index(h) for h in ("## Your department", "## Charter\n# Charte product", "## Signals", '"open": 3', "## This conversation",
                                      "## Conversation so far", "avant", "## New messages to handle", "### bridge/inbox/to-product/20261103T110000-director.md")]
        self.assertEqual(order, sorted(order))
        self.assertEqual(t.rc, 0)
        ((v, launch, resumes, text),) = self.told()
        self.assertIn(p.rstrip("\n"), text)
        self.assertEqual((v.entry.name, v.entry.role, v.entry.thread, v.entry.dept, v.entry.model_role, v.entry.budget_usd, v.entry.effort),
                         ("dept-product@dept-product", "dept-product", "dept-product", "product", "default", 3.0, ""))
        self.assertIsNone(resumes)
        self.assertEqual(t.out, f"started {v.entry.id} {v.run.id}\n")

    def test_the_governor_has_no_department_row_nor_signals_and_its_own_budget(self):
        self.waiting("governor", "dept-governor")
        t = self.cv.turn("governor", "dept-governor")
        p = Path(t.prompt).read_text()
        self.assertTrue(p.startswith("PROMPT governor\n"))
        self.assertNotIn("## Your department", p)
        self.assertNotIn("## Signals", p)
        ((v, _, _, _),) = self.told()
        self.assertEqual((v.entry.name, v.entry.role, v.entry.thread, v.entry.budget_usd), ("governor@dept-governor", "governor", "dept-governor", 5.0))

    def test_the_refusal_of_the_session_module_is_handed_back(self):
        self.waiting()
        self.put("operating/PAUSE", "x\n")
        t = self.cv.turn("product", "dept-product")
        self.assertEqual(t.rc, 3)
        self.assertIn("PAUSE", t.err)
        self.assertEqual(self.agent.launches, [])

    def test_a_light_recent_session_is_resumed_with_only_what_it_missed(self):
        self.previous()
        self.msg("bridge/outbox/sent/own.md", {"from": "product", "thread": "dept-product"}, "mine", tt.NOW - timedelta(minutes=10))
        self.msg("bridge/inbox/processed/d.md", {"from": "director", "thread": "dept-product"}, "autre voix", tt.NOW - timedelta(minutes=10))
        self.waiting()
        t = self.cv.turn("product", "dept-product")
        p = Path(t.prompt).read_text()
        self.assertTrue(p.startswith("# Next turn of this conversation\nSame thread (`dept-product`), resumed"), p)
        self.assertIn("## Posted in this conversation since your last turn", p)
        self.assertIn("autre voix", p)
        self.assertNotIn("PROMPT department", p)
        self.assertEqual(t.resumed, "prev1")
        ((v, launch, resumes, text),) = self.told()
        self.assertEqual((v.entry.id, v.run.n, resumes), ("prev1", 2, "prev1"))   # the same session, its second run
        self.assertIn(p.rstrip("\n"), text)
        self.assertTrue(t.out.startswith("resumed prev1 "), t.out)
        self.assertEqual(self.said, [])

    def fresh_after(self, why):
        """A turn on the session `previous()` left: a new session under the same name, the old one closed superseded."""
        t = self.cv.turn("product", "dept-product")
        self.assertEqual(self.said[-1:], [f"converse product dept-product: fresh session ({why})"] if why else self.said[-1:])
        self.assertEqual(t.resumed, "")
        new = self.sessions.get("dept-product@dept-product")
        self.assertNotEqual(new.entry.id, "prev1")
        self.assertEqual(self.sessions.get("prev1").entry.closed_reason, "superseded")
        self.assertTrue(t.out.startswith("started "), t.out)
        self.assertIsNone(self.agent.launches[-1][1])
        self.end("dept-product@dept-product")
        return new

    def test_heavy_old_and_missing_sessions_start_fresh_and_say_why(self):
        self.waiting()
        self.previous(tokens=648000)
        self.fresh_after("context 648k >= 150k")

    def test_an_old_session_starts_fresh_and_says_why(self):
        self.waiting()
        self.previous(tokens=40000, ago_min=7 * 60 + 12)
        self.fresh_after("idle 7.2 h > 5 h")

    def test_without_context_the_transcripts_size_decides(self):
        self.waiting()
        self.previous(tokens=0, ago_min=5)   # no context recorded: the transcript's size
        (self.home / "claude/projects/-slug/5e55102d-0000-4000-8000-000000000001.jsonl").write_bytes(b"x" * 600000)
        self.fresh_after("no context recorded, transcript 600 kB >= 600 kB")

    def test_no_transcript_on_disk_is_not_a_session_to_resume_and_says_nothing(self):
        self.waiting()
        self.previous()
        (self.home / "claude/projects/-slug/5e55102d-0000-4000-8000-000000000001.jsonl").unlink()
        self.fresh_after("")
        self.assertEqual(self.said, [])

    def test_a_session_deleted_since_is_not_resumed(self):
        self.previous()
        self.put("bridge/conversations/dept-product.json", {"deleted": (tt.NOW - timedelta(minutes=5)).astimezone(tt.PARIS).isoformat()})
        self.waiting()
        self.fresh_after("")

    def test_a_running_turn_queues_the_next_message_behind_it(self):
        self.waiting()
        self.cv.turn("product", "dept-product")
        self.waiting("product", "dept-product", "encore")
        t = self.cv.turn("product", "dept-product")
        v = self.sessions.get("dept-product@dept-product")
        self.assertTrue(t.out.startswith("queued "), t.out)
        self.assertEqual(len(self.agent.launches), 1)
        self.assertEqual(len(v.pending), 1)
        self.assertTrue(Path(t.prompt).read_text().startswith("# Next turn of this conversation"))

    def test_a_permanent_gov_thread_never_resumes(self):
        self.previous(thread="gov-product", tokens=10)
        self.waiting(thread="gov-product")
        t = self.cv.turn("product", "gov-product")
        self.assertEqual(t.resumed, "")
        self.assertTrue(Path(t.prompt).read_text().startswith("PROMPT department\n"))
        self.assertEqual(self.sessions.get("prev1").entry.closed_reason, "superseded")

    def test_model_and_effort_follow_the_conversation_then_the_department_default(self):
        self.put("bridge/conversations/defaults.json", {"ops": {"model": "scout", "effort": "low"}, "governor": {"model": "default", "effort": "medium"}})
        self.waiting("ops", "proposal-2026-10-22-d2-20261022-101500")
        self.cv.turn("ops", "proposal-2026-10-22-d2-20261022-101500")
        e = self.sessions.get("dept-ops@proposal-2026-10-22-d2-20261022-101500").entry
        self.assertEqual((e.model_role, e.effort), ("slow", "high"))   # AIOps framing
        self.waiting("governor", "proposal-2026-10-22-d2")
        self.cv.turn("governor", "proposal-2026-10-22-d2")
        e = self.sessions.get("governor@proposal-2026-10-22-d2").entry
        self.assertEqual((e.model_role, e.effort), ("default", "medium"))
        self.end("governor@proposal-2026-10-22-d2")
        self.put("bridge/conversations/proposal-2026-10-22-d2.json", {"model": "slow", "effort": "xhigh"})
        self.cv.turn("governor", "proposal-2026-10-22-d2")   # no transcript: a new session under the name, with the new options
        e = self.sessions.get("governor@proposal-2026-10-22-d2").entry
        self.assertEqual((e.model_role, e.effort), ("slow", "xhigh"))

    def test_a_summary_request_asks_for_the_whole_history_and_the_file(self):
        self.waiting(summarize="true")
        t = self.cv.turn("product", "dept-product")
        p = Path(t.prompt).read_text()
        self.assertIn("## Summary requested", p)
        self.assertIn("`memory/log/conversations/dept-product.md`", p)

    def test_a_pr_conversation_is_about_the_pr(self):
        self.waiting("tech", "pr-12")
        p = Path(self.cv.turn("tech", "pr-12").prompt).read_text()
        self.assertIn("about PR #12 (`gh pr view 12 -R o/inklyne`, its review and its code)", p)


class UnblockCard(Case):
    """A card's « Débloquer » thread unblock-card-<kind>-<ref> (proposal 2026-11-03-d2): the turn says what card it is about and
    injects its live excerpt, every turn, resumed or not; the release-group thread unblock-<x.y.z>-<key> is left as it was."""

    def setUp(self):
        super().setUp()
        from guildery.repository.github_fake import FakeGithub
        self.gh = FakeGithub("o/inklyne", rest={
            "repos/o/inklyne/issues/41": {"title": "Export PDF", "state": "open", "labels": [{"name": "status:blocked"}, {"name": "dept:tech"}]},
            "repos/o/inklyne/issues/41/comments": [
                {"body": "Attend : 1.3.13 dans main (#2305)", "created_at": "2026-11-01T09:00:00Z"},
                {"body": "Attend : #40 mergée\nla suite", "created_at": "2026-11-02T09:00:00Z"},
                {"body": "un autre commentaire", "created_at": "2026-11-02T10:00:00Z"}]},
            prs=[{"number": 77, "title": "fix: x", "state": "OPEN", "isDraft": True, "headRefName": "b77", "baseRefName": "release/1.0",
                  "labels": [], "reviewDecision": "", "comments": []}])
        self.cv._gh = self.gh
        self.put("memory/journal/2026-11-02.md", "# j\n- 10:00 drive: #41 laissée, attend #40\n- 10:05 #410 sans rapport\n")

    def prompt(self, thread):
        self.waiting("governor", thread, "ça coince")
        return Path(self.cv.turn("governor", thread).prompt).read_text()

    def test_an_issue_card_gets_its_state_labels_last_attend_sessions_and_journal_lines(self):
        self.session("b41", "build-41", "", tt.NOW - timedelta(hours=1), status="failed")
        p = self.prompt("unblock-card-issue-41")
        self.assertIn("about one card the Director wants moving again: issue o/inklyne#41 (`gh issue view 41 -R o/inklyne --comments`)", p)
        self.assertIn("governor.md § *Unblocking a card*", p)
        card = p.split("## The card (live excerpt, recomputed this turn)\n", 1)[1].split("\n## New messages", 1)[0]
        self.assertIn("- Issue #41 « Export PDF », open, labels: status:blocked, dept:tech", card)
        self.assertIn("- Last `Attend :` (2026-11-02): Attend : #40 mergée", card)
        self.assertIn("`b41` build-41 failed", card)
        self.assertIn("2026-11-02: - 10:00 drive: #41 laissée, attend #40", card)
        self.assertNotIn("#410", card)
        self.assertLess(p.index("## The card"), p.index("## New messages to handle"))

    def test_a_resumed_turn_gets_the_excerpt_again(self):
        self.previous(thread="unblock-card-pr-77", role="governor")
        p = self.prompt("unblock-card-pr-77")
        self.assertTrue(p.startswith("# Next turn of this conversation"), p[:80])
        self.assertIn("- PR #77 « fix: x », open (draft), `b77` → `release/1.0`, review: aucune, labels: aucun", p)
        self.assertIn("- No `Attend :` comment", p)

    def test_github_unreadable_is_said_not_fatal(self):
        self.gh.fail = "boom"
        self.gh.rest.clear()
        p = self.prompt("unblock-card-issue-41")
        self.assertIn("- GitHub unreadable for this card", p)
        self.assertEqual(len(self.agent.launches), 1)

    def test_a_proposal_an_ask_and_a_release_card(self):
        self.put("memory/log/proposals/2026-11-03-d2.json", {"proposals": [{"id": "2026-11-03-d2", "title": "Débloquer", "kind": "ux", "size": "M"}]})
        self.session("i1", "improve-2026-11-03-d2", "", tt.NOW - timedelta(hours=1), status="running")
        p = self.prompt("unblock-card-proposal-2026-11-03-d2")
        self.assertIn("- Framing `memory/log/proposals/2026-11-03-d2.json`: « Débloquer », kind ux, size M", p)
        self.assertIn("`i1` improve-2026-11-03-d2 running", p)
        self.assertIn("- Not among the open asks", self.prompt("unblock-card-ask-0123456789"))
        self.gh._issues.append({"number": 41, "title": "Export PDF", "milestone": {"title": "1.4.0"}, "labels": [{"name": "status:blocked"}]})
        self.assertIn("- Release 1.4.0: 1 issue(s) `status:blocked` open\n  - #41 Export PDF", self.prompt("unblock-card-release-1.4.0"))

    def test_a_production_context_card_reads_its_repo_and_says_propose_only(self):
        self.put("contexts/tempo.json", {"id": "tempo", "repo": {"github": "libon/Libon-Tempo"}})
        self.gh.rest["repos/libon/Libon-Tempo/issues/12"] = {"title": "Staging", "state": "open", "labels": []}
        self.gh.rest["repos/libon/Libon-Tempo/issues/12/comments"] = []
        p = self.prompt("unblock-card-issue-tempo-12")
        self.assertIn("issue #12 of the production context `tempo`", p)
        self.assertIn("allows no gesture its charter forbids (merge, staging, protected paths): propose it, the Director does it", p)
        self.assertIn("- Production context `tempo`, repo `libon/Libon-Tempo`", p)
        self.assertIn("- Issue #12 « Staging », open, labels: aucun", p)
        self.assertNotIn("repos/o/inklyne/issues/12", str(self.gh.calls))

    def test_the_release_group_thread_is_unchanged_and_gets_no_card(self):
        p = self.prompt("unblock-1.4.0-main-1.3.13")
        self.assertIn("the cards of release 1.4.0 blocked on one same thing", p)
        self.assertNotIn("## The card", p)
        from guildery.service._converse import card_of
        self.assertIsNone(card_of("unblock-card-issue-abc"))
        self.assertEqual(card_of("unblock-card-release-1.4.0"), ("release", "1.4.0"))


class Committee(Case):
    def test_the_chair_gets_the_convocation_and_the_rows_of_the_invited(self):
        self.put("runtime/signals.json", {"tech": {"x": 1}})
        conv = self.msg("bridge/inbox/to-committee/c1.md", {"thread": "committee-1", "departments": "tech, ops"}, "Sujet")
        r = self.cv.committee(conv)
        p = (self.home / "runtime/committee-c1.prompt.md").read_text()
        self.assertTrue(p.startswith("PROMPT committee\n\n## Now\n"), p)
        self.assertIn("## Convocation (`bridge/inbox/to-committee/c1.md`)\n---\nthread: committee-1", p)
        self.assertIn('### tech\n```json\n{\n  "id": "tech",\n  "name": "Tech"\n}\n```\nSignals:\n```json\n{\n  "x": 1\n}\n```', p)
        self.assertIn('### ops\n```json\n{\n  "id": "ops"', p)
        self.assertNotIn("### product", p)
        ((v, _, _, text),) = self.told()
        self.assertEqual((v.entry.name, v.entry.role, v.entry.budget_usd), ("committee-c1", "committee", 8.0))
        self.assertIn(p.rstrip("\n"), text)
        self.assertEqual(r.out, f"started {v.entry.id} {v.run.id}\n")

    def test_all_means_every_department_but_the_governor(self):
        conv = self.msg("bridge/inbox/to-committee/c2.md", {"thread": "committee-2", "departments": "all"}, "Sujet")
        self.cv.committee(conv)
        p = (self.home / "runtime/committee-c2.prompt.md").read_text()
        for d in ("product", "tech", "ops"):
            self.assertIn(f"### {d}\n", p)
        self.assertNotIn("### governor", p)


class Brief(Case):
    ASKS = "- [ ] 2026-11-03 Quel jalon ? — options: A) 1.2 / B) 1.3 — context: urgent\n"

    def key(self):
        return self.cv._tf.parse_asks()["open"][0]["key"]

    def test_a_scan_starts_a_reader_on_an_open_ask_without_a_card_once_per_try(self):
        self.put("bridge/asks.md", self.ASKS)
        k = self.key()
        (line,) = self.cv.brief()
        v = self.sessions.get(f"brief-{k}")
        self.assertEqual(line, f"brief {k} → started {v.entry.id} {v.run.id}")
        e = v.entry
        self.assertEqual((e.role, e.items, e.dept, e.model_role, e.effort, e.budget_usd), (f"brief-{k}", (f"ask-{k}",), "governor", "default", "high", 1.0))
        self.assertEqual((self.home / f"runtime/briefs/{k}.tries").read_text(), "1")
        self.assertFalse((self.home / f"runtime/briefs/{k}.prompt.md").exists())   # the prompt file is only for the tell
        self.end(f"brief-{k}")
        self.cv.brief()
        self.assertEqual(len(self.agent.launches), 2)
        self.end(f"brief-{k}")
        self.assertEqual(self.cv.brief(), [])   # MAX_TRIES reached
        self.assertEqual(len(self.agent.launches), 2)

    def test_a_card_or_a_running_reader_means_nothing_to_do_and_a_redo_means_a_new_read(self):
        self.put("bridge/asks.md", self.ASKS)
        k = self.key()
        self.put(f"bridge/briefs/{k}.json", {"key": k, "title": "t"})
        self.assertEqual(self.cv.brief(), [])
        self.put(f"bridge/briefs/{k}.redo", "pas assez clair\n")
        self.cv.brief()
        self.assertEqual(len(self.agent.launches), 1)
        self.assertFalse((self.home / f"bridge/briefs/{k}.redo").exists())
        self.assertEqual((self.home / f"runtime/briefs/{k}.tries").read_text(), "0")
        self.assertEqual(self.told()[0][0].entry.role, f"brief-{k}")

    def test_the_redo_note_and_the_previous_card_are_in_the_readers_prompt(self):
        self.put("bridge/asks.md", self.ASKS)
        k = self.key()
        self.put(f"bridge/briefs/{k}.json", {"key": k, "title": "t"})
        self.put(f"bridge/briefs/{k}.redo", "pas assez clair\n")
        self.cv.brief()
        seen = [text for _, _, _, text in self.told()]
        self.assertIn("> pas assez clair", seen[0])
        self.assertIn('"title": "t"', seen[0])
        self.assertIn("PROMPT director-reader", seen[0])

    def test_a_refused_start_is_said_and_stops_the_scan(self):
        self.put("bridge/asks.md", self.ASKS + "- [ ] 2026-11-03 Autre ?\n")
        self.put("operating/PAUSE", "x\n")
        self.assertEqual(self.cv.brief(), [])
        self.assertEqual(self.agent.launches, [])
        self.assertIn("PAUSE", self.said[0], self.said)

    def test_one_key_that_is_not_an_open_ask_is_an_error(self):
        with self.assertRaises(ConverseError) as e:
            self.cv.brief("nope")
        self.assertEqual((e.exception.code, e.exception.reason), (1, "no open ask nope"))


if __name__ == "__main__":
    unittest.main()

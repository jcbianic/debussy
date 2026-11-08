"""Sessions.tell, the one act (ADR 0013 D2–D5, D9): started, resumed, queued, held, refused; names, run ids and prefixes; the row
written before the launch; the sender derived from the caller; a cloud session; an improve-* sent to the cloud."""
import unittest
from datetime import timedelta
from unittest import mock

from tests.guildery.session_fixture import CLOUD_SESSION, CONF, NOW, Case, FakeAgent, FakeGit

from debussy.domain.session_ledger import Caller, engine
from guildery.repository.host import Load
from debussy.service.agent_ops import Start
from debussy.service.sessions import SessionError


class Started(Case):
    def test_a_new_session_is_written_then_launched(self):
        told = self.start("review-12", "Review PR 12\nplease", cwd="/work", items=("pr-12", "pr-12"), dept="qa")
        self.assertEqual((told.outcome, told.n), ("started", 1))
        v = self.svc.get("review-12")
        e = v.entry
        self.assertEqual((e.id, e.name, e.role, e.kind, e.backend, e.cwd, e.model, e.model_role, e.items, e.dept, e.budget_usd,
                          e.worker, e.status, e.title, e.requester),
                         (told.session, "review-12", "review-12", "worker", "claude", "/work", "claude-sonnet-5-5", "default",
                          ("pr-12",), "qa", 5, True, "running", "Review PR 12 please", Caller()))
        self.assertEqual((v.run.id, v.run.n, v.run.status, v.run.pid, v.running), (told.run, 1, "running", 4001, True))
        launch, resumes = self.agent.launches[0]
        self.assertEqual((launch.session, launch.run, resumes, launch.cwd, launch.model, launch.home, launch.budget_usd, launch.tools),
                         (told.session, told.run, None, "/work", "claude-sonnet-5-5", str(self.home), 5, None))
        self.assertEqual(launch.prompt_file.read_text(), "Review PR 12\nplease\n")
        self.assertEqual([m.state for m in v.pending], [])
        self.assertEqual(self.rows("SELECT state, run_id FROM messages"), [("delivered", told.run)])
        self.assertEqual([x[0] for x in self.events()], ["session.create", "run.open", "run.start"])

    def test_the_row_and_its_first_run_exist_before_the_launch(self):
        seen = []
        test = self

        class Watching(FakeAgent):
            def launch(self, l):
                seen.append(test.rows("SELECT s.name, s.status, r.status FROM sessions s JOIN runs r ON r.session_id = s.id WHERE s.id=?",
                                      l.session))
                return super().launch(l)
        self.agent = Watching()
        self.build()
        self.start("card-9")
        self.assertEqual(seen, [[("card-9", "starting", "starting")]])

    def test_model_effort_and_budget_come_from_the_policy_an_option_wins_and_builders_follow_the_console(self):
        def of(name, **kw):
            told = self.start(name, "x", **kw)
            e, launch = self.entry(told.session), self.agent.launches[-1][0]
            return e.model_role, launch.effort, launch.budget_usd, e.alert_usd
        self.assertEqual(of("grill-judge"), ("slow", "high", 5, None))
        self.assertEqual(of("grill-judge-2", role="grill-judge", model="scout", effort="low"), ("scout", "low", 5, None))
        self.assertEqual(of("compact-1"), ("default", "high", 5, None))
        self.assertEqual(of("build-9"), ("default", "high", 30, 10))
        self.assertEqual(of("build-10", budget=12), ("default", "high", 12, 10))
        self.assertEqual(of("other", tools="read,write")[:3], ("default", "", 5))
        self.assertEqual(self.agent.launches[-1][0].tools, "read,write")
        self.assertEqual(of("governor", alert_usd=2)[2:], (None, 2))   # an alert replaces the cap

    def test_the_thread_and_the_release_make_the_scope(self):
        told = self.start("governor@proposal-d1-20261103-120000", role="governor", thread="proposal-d1-20261103-120000",
                          release="release/v1.3")
        e = self.entry(told.session)
        self.assertEqual((e.thread, e.items, e.release, e.worker, e.kind), ("proposal-d1-20261103-120000", ("proposal-d1",), "v1.3",
                                                                           False, "other"))

    def test_invalid_requests_are_2(self):
        for name, opts in (("x", {"role": "x", "model": "nope"}), ("bad/name", {"role": "bad"}), ("y", {"role": "y", "context": "nowhere"})):
            with self.subTest(name=name), self.assertRaises(SessionError) as c:
                self.start(name, **opts)
            self.assertEqual(c.exception.code, 2)
        with self.assertRaises(SessionError) as c:
            self.start("z", "  ")
        self.assertEqual(c.exception.code, 2)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM sessions"), [(0,)])

    def test_a_launch_that_fails_settles_its_run_failed_and_is_1(self):
        self.agent.refuse = "no claude here"
        with self.assertRaises(SessionError) as c:
            self.start("card-3")
        self.assertEqual(c.exception.code, 1)
        v = self.svc.get("card-3")
        self.assertEqual((v.run.status, v.entry.status, v.result), ("failed", "failed", "launch failed: no claude here"))

    def test_a_one_shot_session_closes_when_its_run_ends_and_its_name_starts_a_new_one(self):
        first = self.start("review-12")
        v = self.end(first, result="ok")
        self.assertEqual((v.entry.closed_reason, v.result), ("one-shot", "ok"))
        with self.assertRaises(SessionError) as c:
            self.svc.tell("review-12", "again")
        self.assertEqual((c.exception.code, c.exception.cause), (3, "CLOSED"))
        second = self.start("review-12", "again")
        self.assertNotEqual(second.session, first.session)
        self.assertEqual(self.entry("review-12").id, second.session)


class Resumed(Case):
    def test_an_idle_session_resumes_inheriting_cwd_model_context_and_items(self):
        first = self.start("card-12", "go", cwd="/w", model="scout", items=("pr-4",), permissions={"deny": ["Bash(rm:*)"]})
        self.agent.progress(first.run, cost_est=0.1, transcript="/t/card.jsonl")
        self.end(first, result="first done", cost=0.4)
        told = self.svc.tell("card-12", "and now this")
        self.assertEqual((told.outcome, told.session, told.n), ("resumed", first.session, 2))
        launch, resumes = self.agent.launches[-1]
        self.assertEqual((resumes, launch.session, launch.cwd, launch.model, launch.permissions),
                         (first.session, first.session, "/w", "claude-haiku-4-5", {"deny": ["Bash(rm:*)"]}))
        text = self.prompt(told.run)
        self.assertTrue(text.startswith("The Director wrote to you from the console"), text)
        self.assertIn("and now this", text)
        v = self.svc.get("card-12")
        self.assertEqual((v.entry.items, v.entry.cost_usd, [r.resumed_from for r in v.runs]), (("pr-4",), 0.4, ["", first.run]))

    def test_without_a_transcript_a_fresh_claude_session_carries_the_last_result(self):
        first = self.start("card-12")
        self.end(first, result="what I did")
        told = self.svc.tell("card-12", "next")
        self.assertIsNone(self.agent.launches[-1][1])
        text = self.prompt(told.run)
        self.assertTrue(text.startswith(f"You continue Claude Code session {first.session} (role card-12)"), text)
        self.assertIn("what I did", text)
        self.assertIn("next", text)

    def test_a_run_id_or_a_unique_prefix_names_the_session(self):
        first = self.start("card-12")
        self.end(first)
        second = self.svc.tell(first.run, "by run")
        self.assertEqual((second.session, second.outcome), (first.session, "resumed"))
        self.end(second)
        self.assertEqual(self.svc.tell(first.session[:6], "by prefix").session, first.session)


class Queued(Case):
    def test_a_message_waits_while_a_run_goes_and_is_read_when_it_ends(self):
        first = self.start("card-12")
        told = self.svc.tell("card-12", "message 1")
        self.assertEqual((told.outcome, told.run, told.n), ("queued", first.run, 1))
        self.svc.tell("card-12", "message 2", awaited=False)
        self.assertEqual([m.body for m in self.svc.get("card-12").pending], ["message 1", "message 2"])
        self.assertEqual(len(self.agent.launches), 1)
        v = self.end(first, result="ok")
        self.assertEqual((v.run.n, v.running, v.pending), (2, True, ()))
        text = self.prompt(v.run.id)
        self.assertTrue("message 1" in text and "message 2" in text)
        self.assertEqual(self.rows("SELECT run_id FROM messages WHERE body LIKE 'message%'"), [(v.run.id,), (v.run.id,)])


class Held(Case):
    def held(self, name="card-1", **opts):
        told = self.start(name, **opts)
        self.assertEqual(told.outcome, "held", told)
        v = self.svc.get(name)
        self.assertEqual((v.entry.status, v.run, [m.body for m in v.pending]), ("held", None, ["go"]))
        return told

    def test_each_soft_gate_holds_the_start_and_keeps_its_message(self):
        cases = {
            "five-hour": dict(usage={"fetched_at": NOW.timestamp(),
                                     "five_hour": {"utilization": 95.0, "resets_at": (NOW + timedelta(hours=2)).isoformat()},
                                     "seven_day": {"utilization": 20.0, "resets_at": (NOW + timedelta(hours=100)).isoformat()}}),
            "ahead-of-pace": dict(usage={"fetched_at": NOW.timestamp(),
                                         "five_hour": {"utilization": 10.0, "resets_at": (NOW + timedelta(hours=2)).isoformat()},
                                         "seven_day": {"utilization": 90.0, "resets_at": (NOW + timedelta(hours=160)).isoformat()}}),
        }
        for cause, kw in cases.items():
            with self.subTest(cause=cause):
                self.setUp()
                self.build(**kw)
                self.assertEqual(self.held("review-1").cause, cause)

    def test_the_pool_the_gap_the_queue_and_the_machine_hold_a_chantier(self):
        self.build(CONF.replace('IMPROVE_MAX="3"', 'IMPROVE_MAX="1"'))
        self.start("improve-a")
        self.assertEqual(self.held("improve-b").cause, "POOL")
        self.setUp()
        self.build(CONF.replace('SPAWN_GAP_S="0"', 'SPAWN_GAP_S="600"'))
        self.start("build-1")
        told = self.held("build-2")
        self.assertEqual(told.cause, "QUEUED")
        self.assertIn("SPAWN_GAP_S 600", told.reason)
        self.now += timedelta(seconds=700)
        self.assertEqual(self.held("build-3").reason, "file de démarrage non vide (1 en attente avant lui)")
        self.setUp()
        self.host._load = Load(40.0, 4)
        self.assertIn("machine saturée", self.held("build-4").reason)

    def test_a_held_start_is_started_by_the_pass_once_the_gate_opens(self):
        self.build(CONF.replace('SPAWN_GAP_S="0"', 'SPAWN_GAP_S="600"'))
        self.start("build-1")
        held = self.start("build-2", "the work")
        self.assertEqual(self.core.start_held(held.session).outcome, "held")   # the gap still holds it
        self.now += timedelta(seconds=700)
        told = self.core.start_held(held.session)
        self.assertEqual((told.outcome, told.n), ("started", 1))
        self.assertEqual(self.prompt(told.run), "the work\n")
        self.assertEqual(self.agent.launches[-1][0].session, held.session)

    def test_a_held_resume_waits_and_force_lifts_the_pace_for_an_awaited_message(self):
        first = self.start("card-12")
        self.end(first)
        self.build(usage={"fetched_at": NOW.timestamp(),
                          "five_hour": {"utilization": 10.0, "resets_at": (NOW + timedelta(hours=2)).isoformat()},
                          "seven_day": {"utilization": 90.0, "resets_at": (NOW + timedelta(hours=160)).isoformat()}})
        told = self.svc.tell("card-12", "later", awaited=False)
        self.assertEqual((told.outcome, told.cause), ("held", "ahead-of-pace"))
        self.assertEqual(self.svc.tell("card-12", "now").outcome, "resumed")   # awaited: the pace is lifted
        self.assertIn("later", self.prompt(self.svc.get("card-12").run.id))


class Refused(Case):
    def refused(self, name, cause, **opts):
        with self.assertRaises(SessionError) as c:
            self.start(name, **opts)
        self.assertEqual((c.exception.code, c.exception.cause), (3, cause))
        self.assertEqual(self.rows("SELECT COUNT(*) FROM sessions WHERE name=?", name), [(0,)])
        self.assertEqual(self.events("tell.refused")[-1][1], cause)
        return c.exception

    def test_each_hard_gate_refuses_with_3_and_writes_nothing_but_an_event(self):
        self.put("operating/NO_BUILD", "gel\n")
        self.assertIn("NO_BUILD", self.refused("build-1", "NO_BUILD").reason)
        self.put("operating/NO_IMPROVE", "pause\n")
        self.refused("improve-x", "NO_IMPROVE")
        self.start("card-7", board="inklyne")   # NO_IMPROVE holds only the Guildery's board
        self.refused("card-8", "NO_IMPROVE")
        self.put("operating/PAUSE", "stop\n")
        self.refused("governor", "PAUSE", force=True)
        for flag in ("PAUSE", "NO_BUILD"):
            (self.home / "operating" / flag).unlink()
        self.put("operating/RELEASE_OFF/v1.3", "on hold\n")
        self.refused("review-3", "RELEASE_OFF", release="v1.3")

    def test_a_role_disabled_by_the_template_is_refused_role_off(self):
        self.build(policy={**{"grill": {"model": "slow", "enabled": False}}})
        self.refused("grill-judge", "ROLE_OFF")

    def test_an_unknown_quota_is_refused_unless_forced(self):
        self.build(usage={"fetched_at": NOW.timestamp() - 7200})
        self.refused("review-1", "quota-unknown")
        self.assertEqual(self.start("review-2", force_unknown=True).outcome, "started")

    def test_an_unknown_quota_also_stops_a_resume_unless_forced(self):
        first = self.start("review@t4", role="review")   # a name with a thread: not a one-shot, it stays open
        self.end(first, result="ok")
        self.build(usage={"fetched_at": NOW.timestamp() - 7200})   # the quota is unknown from now on
        with self.assertRaises(SessionError) as c:
            self.svc.tell("review@t4", "again")
        self.assertEqual((c.exception.code, c.exception.cause), (3, "quota-unknown"))
        self.assertEqual(self.svc.tell("review@t4", "again", force_unknown=True).outcome, "resumed")


class Names(Case):
    def test_an_unknown_name_is_1_and_a_typo_starts_nothing(self):
        with self.assertRaises(SessionError) as c:
            self.svc.tell("card-13", "hello")
        self.assertEqual(c.exception.code, 1)
        self.assertEqual(self.agent.launches, [])

    def test_start_options_for_an_existing_session_are_2(self):
        self.start("card-12")
        with self.assertRaises(SessionError) as c:
            self.start("card-12", "again")
        self.assertEqual(c.exception.code, 2)
        self.assertIn("options apply at start only", c.exception.reason)

    def test_fresh_closes_the_idle_session_as_superseded_and_opens_a_new_one_under_its_name(self):
        first = self.start("governor@t1", role="governor", thread="t1")
        with self.assertRaises(SessionError) as c:
            self.svc.tell("governor@t1", "new", fresh=True)
        self.assertEqual(c.exception.code, 4)   # a run goes
        self.end(first)
        told = self.svc.tell("governor@t1", "new", fresh=True, start=Start(role="governor", thread="t1", effort="low"))
        self.assertEqual(told.outcome, "started")
        self.assertNotEqual(told.session, first.session)
        old = self.rows("SELECT closed_reason FROM sessions WHERE id=?", first.session)
        self.assertEqual(old, [("superseded",)])
        self.assertEqual((self.entry("governor@t1").id, self.entry("governor@t1").effort), (told.session, "low"))

    def test_a_closed_session_is_3(self):
        first = self.start("card-12")
        self.svc.stop("card-12", reason="director")
        with self.assertRaises(SessionError) as c:
            self.svc.tell(first.session, "hello")
        self.assertEqual((c.exception.code, c.exception.cause), (3, "CLOSED"))
        self.assertEqual(self.events("tell.refused")[-1][1], "CLOSED")

    def test_the_name_is_checked_again_in_the_transaction(self):
        self.start("card-12")
        with mock.patch.object(self.core, "resolve", return_value=None):
            with self.assertRaises(SessionError) as c:
                self.start("card-12")
        self.assertEqual(c.exception.code, 4)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM sessions"), [(1,)])


class Senders(Case):
    def test_the_sender_is_derived_from_the_caller(self):
        tm = self.start("tm-alpha")
        self.build(environ={"GUILDERY_RUN_ID": tm.run})
        self.assertEqual(self.svc.caller, Caller("session", tm.session, "tm-alpha"))
        self.start("card-12")
        self.svc.tell("card-12", "a note")
        self.assertEqual(self.rows("SELECT sender FROM messages WHERE body='a note'"), [("taskmaster",)])
        self.build(caller=engine("tick"))
        self.svc.tell("card-12", "relay")
        self.assertEqual(self.rows("SELECT sender FROM messages WHERE body='relay'"), [("engine",)])

    def test_a_supervisor_never_speaks_as_the_director(self):
        tm = self.start("tm-alpha")
        self.start("card-12")
        self.build(caller=engine("console"), environ={"GUILDERY_SESSION_ID": tm.session})
        with self.assertRaises(SessionError) as c:
            self.svc.tell("card-12", "Go")
        self.assertEqual((c.exception.code, c.exception.cause), (3, "supervisor"))
        self.build(caller=engine("console"))
        self.assertEqual(self.svc.tell("card-12", "Go").outcome, "queued")
        self.assertEqual(self.rows("SELECT sender FROM messages WHERE body='Go'"), [("director",)])


class Cloud(Case):
    def setUp(self):
        super().setUp()
        self.branches["/wt"] = FakeGit("7-fix")

    def test_a_cloud_session_runs_on_the_cloud_adapter_with_no_cap(self):
        told = self.start("build-7", "Build #7", cwd="/wt", cloud=True, items=("issue-7",), budget=9, effort="high")
        e = self.entry("build-7")
        self.assertEqual((e.backend, e.model, e.budget_usd, e.alert_usd, e.effort, e.branch, e.cloud_url, e.worker),
                         ("claude-cloud", "cloud", None, None, "", "7-fix", f"https://claude.ai/code/{CLOUD_SESSION}", True))
        self.assertEqual((self.agent.launches, len(self.cloud.launches)), ([], 1))
        self.assertEqual(self.svc.get("build-7").run.pid, 7001)
        with self.assertRaises(SessionError) as c:   # its branch is held while the session lives
            self.start("build-8", cwd="/wt", cloud=True)
        self.assertEqual(c.exception.code, 4)
        again = self.svc.tell("build-7", "fix the lint")   # sent at once: the watch run gives way
        self.assertEqual((again.outcome, again.n), ("resumed", 2))
        self.assertEqual(self.cloud.launches[-1][1], CLOUD_SESSION)
        self.assertEqual(self.svc.get("build-7").runs[0].status, "stopped")
        self.assertEqual(told.n, 1)

    def test_an_improve_goes_to_the_cloud_when_workers_json_says_so(self):
        self.put("operating/workers.json", {"improve_where": "cloud"})
        log = []
        self.branches[str(self.home)] = FakeGit("main", log=log)
        wt = str(self.home / ".worktrees/improve-d1")
        self.branches[wt] = FakeGit("improve-d1", why="improve-d1: cannot fetch it from origin", log=log)
        told = self.start("improve-d1", "Apply the card.")
        e = self.entry("improve-d1")
        self.assertEqual((e.backend, e.cwd, e.branch), ("claude-cloud", wt, "improve-d1"))
        self.assertEqual([x[0] for x in log], ["worktree", "push"])
        text = self.prompt(told.run)
        self.assertTrue(text.startswith("Apply the card.\n\n## En cloud (improve-d1)"), text)


if __name__ == "__main__":
    unittest.main()

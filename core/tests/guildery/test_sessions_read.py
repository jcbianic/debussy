"""Sessions.get and Sessions.list (ADR 0013 D6, D7): pure reads, on a readonly instance too; the filters; the capacity; the
transcript's tail; `wait_s` settling a run whose process died."""
import os
import unittest
from datetime import timedelta

from tests.guildery.session_fixture import CONF, Case

from guildery.repository.agent_runner import Subagent
from guildery.repository.host import Load
from guildery.service.sessions import SessionError


class Get(Case):
    def test_get_is_the_entry_its_runs_its_messages_and_its_result(self):
        first = self.start("card-12", cwd="/w")
        self.svc.tell("card-12", "later")
        v = self.svc.get("card-12")
        self.assertEqual((v.entry.id, v.run.id, len(v.runs), v.running, v.result, [m.body for m in v.pending]),
                         (first.session, first.run, 1, True, "", ["later"]))
        self.agent.finish(first.run, result="done it", cost=0.3)
        self.assertTrue(self.svc.get("card-12").running)   # a pure read: the run ended, the ledger says running until settled
        v = self.svc.get("card-12", wait_s=0)
        self.assertEqual((v.runs[0].status, v.runs[0].result, v.runs[0].cost_usd, v.run.n), ("done", "done it", 0.3, 2))
        self.assertEqual(self.svc.get(first.run).entry.id, first.session)

    def test_steps_and_subagents_come_from_the_agent(self):
        first = self.start("card-12")
        self.agent.say(first.run, "reading")
        self.agent.say(first.run, "writing")
        self.agent.subagent(first.run, Subagent("a1", agent_type="Explore", description="look"))
        v = self.svc.get("card-12", steps=1)
        self.assertEqual([s.text for s in v.steps], ["writing"])
        self.assertEqual([a.agent_id for a in v.subagents], ["a1"])
        self.assertEqual(self.svc.get("card-12").steps, ())

    def test_wait_settles_a_dead_process_then_polls_until_the_end_or_the_time(self):
        first = self.start("card-12")
        v = self.svc.get("card-12", wait_s=5, poll_s=1)
        self.assertEqual((v.running, self.slept), (True, [1, 1, 1, 1, 1]))
        self.agent.vanish(first.run)
        self.put(f"runtime/logs/{first.run}.err", "boom\nkilled\n")
        v = self.svc.get("card-12", wait_s=5)
        self.assertEqual((v.run.status, v.running), ("lost", False))
        self.assertIn("runner pid 4001 gone without its end", v.run.lost_cause)
        self.assertIn("stderr: boom killed", v.run.lost_cause)

    def test_an_unknown_session_is_1(self):
        with self.assertRaises(SessionError) as c:
            self.svc.get("nope")
        self.assertEqual(c.exception.code, 1)


class List(Case):
    def test_newest_first_the_filters_and_the_latest_run(self):
        a = self.start("card-1", cwd="/a")
        self.now += timedelta(seconds=1)
        self.start("build-2", cwd="/b")
        self.now += timedelta(seconds=1)
        self.start("governor@t", role="governor", thread="t")
        self.end(a, result="ok")
        names = lambda **kw: [v.entry.name for v in self.svc.list(**kw).sessions]
        self.assertEqual(names(), ["governor@t", "build-2", "card-1"])
        self.assertEqual(names(kind="builder"), ["build-2"])
        self.assertEqual(names(cwd="/a"), ["card-1"])
        self.assertEqual(names(thread="t"), ["governor@t"])
        self.assertEqual(names(limit=1), ["governor@t"])
        card = self.svc.list(name="card-1").sessions[0]
        self.assertEqual((card.run.n, card.running, card.result), (1, False, "ok"))
        with self.assertRaises(SessionError) as c:
            self.svc.list(colour="red")
        self.assertEqual(c.exception.code, 2)

    def test_the_capacity_counts_the_ledger_and_reads_the_machine(self):
        self.build(CONF.replace('SPAWN_GAP_S="0"', 'SPAWN_GAP_S="600"'))
        self.start("build-1")
        self.start("improve-a")
        self.start("build-2")   # held behind the gap
        cap = self.svc.list().capacity
        self.assertEqual((cap.workers, cap.cap, cap.waiting, cap.saturation), (1, 12, 1, ""))
        self.host._load = Load(40.0, 4)
        self.assertIn("charge 10.0/cœur", self.svc.list().capacity.saturation)


class Pure(Case):
    def test_get_and_list_write_nothing_on_a_readonly_instance(self):
        first = self.start("card-12")
        self.agent.finish(first.run, result="ok")
        writer = self.svc
        reader = self.build(readonly=True)
        before = (os.stat(self.db_path).st_mtime_ns, self.rows("SELECT COUNT(*) FROM events"))
        v = reader.get("card-12", steps=5)
        listing = reader.list(status="running")
        self.assertEqual((v.running, [x.entry.name for x in listing.sessions]), (True, ["card-12"]))
        self.assertEqual(reader.get("card-12", wait_s=0).running, True)   # no check on a reader's instance
        self.assertEqual((os.stat(self.db_path).st_mtime_ns, self.rows("SELECT COUNT(*) FROM events")), before)
        with self.assertRaises(SessionError):
            reader.tell("card-12", "hello")
        self.assertEqual(writer.get("card-12", wait_s=0).run.status, "done")


if __name__ == "__main__":
    unittest.main()

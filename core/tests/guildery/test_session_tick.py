"""Tick.sweep, the engine's pass over the ledger (ADR 0013 D7): a dead run settled (done, failed, lost), what waits delivered in
one batch, the held starts begun when the gates allow, one-shot sessions closed, the live budget alert once, a stray run of a
closed session stopped, a drain finished; idempotent (a second pass changes nothing) and safe with two passes on one file."""
import unittest
from datetime import timedelta

from tests.guildery.session_fixture import CONF, NOW, Case

from debussy.domain.session_ledger import Run, SessionEntry, engine
from debussy.service.session_tick import Change, Tick
from debussy.service.sessions import SessionError

AHEAD = {"fetched_at": NOW.timestamp(),
         "five_hour": {"utilization": 10.0, "resets_at": (NOW + timedelta(hours=2)).isoformat()},
         "seven_day": {"utilization": 90.0, "resets_at": (NOW + timedelta(hours=160)).isoformat()}}


class TickCase(Case):
    def tick(self) -> Tick:
        return Tick(self.core, self.db, clock=lambda: self.now, warn=self.warned.append)

    def sweep(self) -> list:
        return self.tick().sweep()

    def what(self, changes) -> list:
        return [(c.what, c.name, c.outcome) for c in changes]

    def ledger(self):
        """The rows the pass may write (the events trail apart)."""
        return (self.rows("SELECT * FROM sessions ORDER BY id"), self.rows("SELECT * FROM runs ORDER BY id"),
                self.rows("SELECT * FROM messages ORDER BY id"))


class Settles(TickCase):
    def test_a_run_whose_process_ended_is_settled_with_its_exit(self):
        ok, bad = self.start("card-1"), self.start("card-2")
        self.agent.finish(ok.run, result="fine", cost=0.5)
        self.agent.finish(bad.run, rc=2, result="broke")
        changes = self.sweep()
        self.assertEqual(sorted(self.what(changes)), [("settled", "card-1", "done"), ("settled", "card-2", "failed")])
        self.assertEqual({c.run for c in changes}, {ok.run, bad.run})
        self.assertEqual((self.svc.get("card-1").result, self.svc.get("card-2").run.exit_code), ("fine", 2))

    def test_a_run_whose_process_vanished_is_lost_with_its_cause(self):
        told = self.start("card-1")
        self.agent.vanish(told.run)
        [c] = self.sweep()
        self.assertEqual((c.what, c.outcome, c.run), ("settled", "lost", told.run))
        self.assertIn("runner pid", c.detail)
        self.assertEqual(self.svc.get("card-1").run.lost_cause, c.detail)

    def test_a_running_run_is_left_alone(self):
        self.start("card-1")
        self.assertEqual(self.sweep(), [])
        self.assertTrue(self.svc.get("card-1").running)

    def test_a_starting_run_has_a_grace_then_is_lost(self):
        at = self.now.isoformat(timespec="seconds")
        with self.db.transaction():
            self.db.save_session(SessionEntry("s-1", "card-9", "orchestrator", "claude", "starting", at, name="card-9"))
            self.db.save_run(Run("r-1", "s-1", 1, "starting", at, engine("test")))
        self.assertEqual(self.sweep(), [])   # its launch may be under way in another process
        self.now += timedelta(seconds=400)
        self.assertEqual(self.what(self.sweep()), [("settled", "card-9", "lost")])
        self.assertIn("no runner pid", self.svc.get("card-9").run.lost_cause)

    def test_a_second_pass_changes_nothing(self):
        a, b = self.start("card-1"), self.start("card-2")
        self.svc.tell("card-1", "more")
        self.agent.finish(a.run)
        self.agent.vanish(b.run)
        self.assertTrue(self.sweep())
        before = self.ledger()
        self.assertEqual(self.sweep(), [])
        self.assertEqual(self.ledger(), before)


class Delivers(TickCase):
    def test_what_waited_for_a_run_is_read_by_the_next_in_order_one_batch(self):
        first = self.start("card-12")
        self.svc.tell("card-12", "message 1")
        self.svc.tell("card-12", "message 2", awaited=False)
        self.agent.finish(first.run, result="ok")
        changes = self.sweep()
        self.assertEqual(self.what(changes), [("settled", "card-12", "done"), ("delivered", "card-12", "resumed")])
        v = self.svc.get("card-12")
        self.assertEqual((v.run.n, v.running, v.pending), (2, True, ()))
        self.assertEqual(changes[1].run, v.run.id)
        text = self.prompt(v.run.id)
        self.assertLess(text.index("message 1"), text.index("message 2"))
        self.assertEqual(len(self.agent.launches), 2)
        self.assertEqual(self.sweep(), [])

    def test_a_held_resume_is_delivered_once_the_gate_opens(self):
        first = self.start("card-12")
        self.end(first)
        self.build(usage=AHEAD)
        self.assertEqual(self.svc.tell("card-12", "later", awaited=False).outcome, "held")
        self.assertEqual(self.sweep(), [])   # still ahead of pace: it waits
        self.assertEqual([m.body for m in self.svc.get("card-12").pending], ["later"])
        self.build()
        [c] = self.sweep()
        self.assertEqual((c.what, c.outcome), ("delivered", "resumed"))
        self.assertIn("later", self.prompt(c.run))

    def test_a_drained_session_reads_what_it_accepted_then_takes_nothing(self):
        first = self.start("card-4")
        self.svc.tell("card-4", "last words")
        self.svc.stop("card-4", reason="delivered", drain=True)
        self.agent.finish(first.run)
        changes = self.sweep()
        self.assertEqual(self.what(changes), [("settled", "card-4", "done"), ("delivered", "card-4", "resumed")])
        self.assertIn("last words", self.prompt(changes[1].run))
        self.agent.finish(changes[1].run)
        self.assertEqual(self.what(self.sweep()), [("settled", "card-4", "done")])
        self.assertTrue(self.entry("card-4").closed)


class Holds(TickCase):
    def test_a_held_start_begins_when_the_gates_allow_and_stays_held_until_then(self):
        self.build(CONF.replace('SPAWN_GAP_S="0"', 'SPAWN_GAP_S="600"'))
        self.start("build-1")
        held = self.start("build-2", "the work")
        self.assertEqual(held.outcome, "held")
        before = self.ledger()
        self.assertEqual(self.sweep(), [])   # the gap still holds it
        self.assertEqual(self.ledger(), before)
        self.now += timedelta(seconds=700)
        [c] = self.sweep()
        self.assertEqual((c.what, c.name, c.outcome, c.session), ("started", "build-2", "started", held.session))
        self.assertEqual(self.prompt(c.run), "the work\n")
        self.assertEqual(self.sweep(), [])

    def test_held_starts_begin_oldest_first_while_the_pool_has_room(self):
        self.build(CONF.replace('IMPROVE_MAX="3"', 'IMPROVE_MAX="1"'))
        a = self.start("improve-a")
        b = self.start("improve-b", "b")
        self.now += timedelta(seconds=1)
        self.start("improve-c", "c")
        self.agent.finish(a.run)
        changes = self.sweep()
        self.assertEqual([(c.what, c.name) for c in changes if c.what == "started"], [("started", "improve-b")])
        self.assertEqual(self.svc.get("improve-c").entry.status, "held")
        self.assertEqual(b.outcome, "held")


class Closes(TickCase):
    def test_a_one_shot_session_closes_once_its_run_ended(self):
        told = self.start("review-1")
        self.agent.finish(told.run)
        self.assertEqual(self.what(self.sweep()), [("settled", "review-1", "done"), ("closed", "review-1", "one-shot")])
        self.assertEqual(self.entry("review-1").closed_reason, "one-shot")

    def test_a_session_the_director_created_is_never_one_shot(self):
        from dataclasses import replace
        self.start("review-3")
        entry = self.entry("review-3")
        self.assertTrue(self.core.one_shot(entry))
        self.assertFalse(self.core.one_shot(replace(entry, requester=engine("console"))))   # asked for from the console: he may come back

    def test_a_one_shot_whose_launch_failed_is_closed_by_the_pass(self):
        self.agent.refuse = "no claude"
        with self.assertRaises(SessionError):
            self.start("review-2")
        self.assertFalse(self.entry("review-2").closed)
        self.assertEqual(self.what(self.sweep()), [("closed", "review-2", "one-shot")])
        self.assertEqual(self.sweep(), [])

    def test_a_lasting_session_stays_open(self):
        told = self.start("card-1")
        self.agent.finish(told.run)
        self.sweep()
        self.assertFalse(self.entry("card-1").closed)

    def test_a_run_going_for_a_session_closed_without_drain_is_stopped(self):
        told = self.start("card-3")
        self.core.close(told.session, "superseded")
        [c] = self.sweep()
        self.assertEqual((c.what, c.run, c.outcome), ("stopped", told.run, "stopped"))
        self.assertEqual([r.run for r in self.agent.stopped], [told.run])


class Alerts(TickCase):
    def test_the_live_budget_alert_fires_once(self):
        told = self.start("build-9")
        self.agent.progress(told.run, cost_est=4.0)
        self.assertEqual(self.sweep(), [])
        self.agent.progress(told.run, cost_est=12.0)
        [c] = self.sweep()
        self.assertEqual((c.what, c.name, c.run), ("alerted", "build-9", told.run))
        self.assertEqual(len(self.mails(pat="*budget*")), 1)
        self.agent.progress(told.run, cost_est=14.0)
        self.assertEqual(self.sweep(), [])
        self.assertEqual(len(self.mails(pat="*budget*")), 1)
        self.assertTrue(self.svc.get("build-9").running)


class TwoPasses(TickCase):
    def test_two_ticks_on_one_file_settle_once_and_deliver_once(self):
        first = self.start("card-1")
        self.svc.tell("card-1", "next")
        one = self.tick()
        self.build()   # a second process: its own connection to the same file
        two = self.tick()
        self.agent.finish(first.run)
        stale = two._going()   # the second pass read the ledger before the first settled
        a = one.sweep()
        two._going = lambda: stale
        b = two.sweep()
        self.assertEqual(self.what(a), [("settled", "card-1", "done"), ("delivered", "card-1", "resumed")])
        self.assertNotIn("delivered", [c.what for c in b])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM runs"), [(2,)])
        self.assertEqual(len(self.agent.launches), 2)
        self.assertEqual(len([e for e in self.events("run.settle")]), 1)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM messages WHERE state='pending'"), [(0,)])

    def test_the_change_is_a_plain_record(self):
        c = Change("settled", "s", "card-1", "r", "done")
        self.assertEqual((c.what, c.detail), ("settled", ""))


if __name__ == "__main__":
    unittest.main()

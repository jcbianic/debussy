"""Step 3''' supervise (SUP-2, design § 12): right after `cards`, the live orchestrated cards classified (Supervision.scan),
their episodes opened and closed, one incident.card v2 written per closed episode, never one per tick. The Beat fixture of
test_heartbeat (a throwaway home); the journals, the runs and their files are written by hand, the clock injected."""
import json
import os
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.custody import Custody as CustodyService  # noqa: E402
from guildery.service.supervision import Supervision  # noqa: E402
from tests.guildery import test_heartbeat as hb  # noqa: E402


class Supervise(hb.Beat):
    def setUp(self):
        super().setUp()
        self.n = 0

    def beat(self, **kw):
        h = super().beat(**kw)
        cards = CardJournal(self.home, self.store, self.svc._settings, self.git_, clock=lambda: self.now)
        h._ports.cards = cards
        h._ports.supervision = Supervision(self.home, self.store, self.svc._settings, cards, self.svc, clock=lambda: self.now)
        h._ports.custody = CustodyService(self.home, self.store, clock=lambda: self.now)
        return h

    def line(self, cid, kind, sender="orchestrator", **f):
        self.n += 1
        p = self.home / f"memory/log/cards/{cid}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as fh:
            fh.write(json.dumps({"at": self.now.isoformat(timespec="seconds"), "from": sender, "kind": kind, **f}) + "\n")

    def armed(self, cid="d1"):
        self.line(cid, "armed", "engine", mode="orchestrated", idea="Make the thing", context="")
        self.line(cid, "answer", "director", verdict="go")

    def go(self, **kw):
        h = self.beat(**kw)
        h.step("supervise")
        return h

    def lines(self):
        return [l for l in self.dry_lines() if l.startswith("3''' ")]


class Guards(Supervise):
    def test_it_runs_right_after_cards(self):
        from guildery.service.heartbeat import PASS
        self.assertEqual(PASS[PASS.index("cards") + 1], "supervise")
        self.assertIn("supervise", self.beat().steps())

    def test_followup_no_improve_and_pause_skip_it(self):
        self.armed()
        self.go(dry=True, followup=True)
        self.put("operating/NO_IMPROVE", "Debussy\n")
        self.go(dry=True)
        (self.home / "operating/NO_IMPROVE").unlink()
        self.put("operating/PAUSE", "x\n")
        self.go(dry=True)
        self.assertEqual(self.lines(), ["3''' supervise: skipped (--followup)", "3''' supervise: skipped (operating/NO_IMPROVE)",
                                        "3''' supervise: skipped (operating/PAUSE)"])

    def test_no_orchestrated_card_is_one_line_and_no_file(self):
        self.go(dry=True)
        self.assertEqual(self.lines(), ["3''' supervise: no orchestrated card"])
        self.go()
        self.assertFalse((self.home / "runtime/supervision").exists())


class Episodes(Supervise):
    """A run silent for 30 ticks, then moving: one incident, written when the episode closes."""

    def setUp(self):
        super().setUp()
        self.armed()
        self.t0 = self.now
        self.session("R1", "card-d1", "", self.t0 - timedelta(hours=1), status="running")
        self.stream = self.home / "runtime/logs/R1.jsonl"
        self.stream.write_text("{}\n")
        self.touch(self.t0)

    def touch(self, when):
        os.utime(self.stream, (when.timestamp(), when.timestamp()))

    def at(self, minutes):
        self.now = self.t0 + timedelta(minutes=minutes)

    def incidents(self):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "incident.card"]
        return out

    def state(self):
        return json.loads((self.home / "runtime/supervision/cards/d1.json").read_text())

    def test_thirty_silent_ticks_then_moving_write_one_incident_v2(self):
        for k in range(30):   # silent from 20 min on, one tick a minute
            self.at(20 + k)
            self.go()
            self.assertEqual(self.incidents(), [])
        self.assertEqual((self.state()["class"], list(self.state()["episodes"])), ("run-silent", ["run-silent"]))
        for k in (50, 51):    # its files move again: moving, twice
            self.at(k)
            self.touch(self.now)
            self.go()
        [i] = self.incidents()
        self.assertEqual((i["v"], i["cause"], i["card"], i["outcome"], i["duration_s"], i["episode"]),
                         (2, "run-silent", "d1", "cleared", 50 * 60, "d1:run-silent:20261103T120000"))
        self.assertEqual((self.state()["class"], self.state()["episodes"]), ("moving", {}))

    def test_a_tick_resume_in_the_episode_is_its_remedy(self):
        self.at(25)
        self.go()
        (self.home / "runtime/supervision").mkdir(parents=True, exist_ok=True)
        (self.home / "runtime/supervision/actions.jsonl").write_text(
            json.dumps({"at": (self.t0 + timedelta(minutes=1)).isoformat(), "by": "tick", "verb": "resume", "card": "d1", "run": "R1"})
            + "\n")   # after the episode's since: its start is exclusive (review 3 S3.1)
        self.at(30)
        self.touch(self.now)
        self.go()
        [i] = self.incidents()
        self.assertEqual((i["outcome"], [r["act"] for r in i["remedies"]]), ("moved", ["resume"]))

    def test_a_stop_and_nudge_then_a_new_silence_count_each_ledger_line_in_one_incident(self):
        # review 3 S3.1: the nudged run starts at the instant of episode 1's gestures; when it goes silent too, episode 2's
        # window opened at that instant and claimed episode 1's lines a second time
        def act(verb, run, episode=None, **f):
            line = {"at": self.now.isoformat(), "by": "tm-self-1" if episode else "tick", "verb": verb, "card": "d1", "run": run,
                    **({"episode": episode, "result": "ok"} if episode else {}), **f}
            with open(self.home / "runtime/supervision/actions.jsonl", "a") as fh:
                fh.write(json.dumps(line) + "\n")
        self.at(25)
        self.go()                                                    # R1 silent: episode 1
        self.at(26)
        act("stop", "R1", "d1:run-silent:R1")
        act("nudge", "R1", "d1:stopped:R1")
        act("resume", "R2")                                          # no episode id: by its time
        self.session("R1", "card-d1", "", self.t0 - timedelta(hours=1), status="stopped")
        self.session("R2", "card-d1", "", self.now, status="running")
        self.stream = self.home / "runtime/logs/R2.jsonl"
        self.stream.write_text("{}\n")
        self.touch(self.now)
        act("aside", "R2", "d1:moving:R2")                           # on the new run, while it moves: no incident's
        self.go()                                                    # R2 moving: episode 1 ends
        self.at(50)
        self.go()                                                    # R2 silent since 26: episode 2, since = the gestures
        self.at(51)
        act("stop", "R2", "d1:run-silent:R2")
        self.at(52)
        self.touch(self.now)
        self.go()
        i1, i2 = self.incidents()
        self.assertEqual([r["act"] for r in i1["remedies"]], ["stop", "nudge", "resume"])
        self.assertEqual([(r["act"], r["run"]) for r in i2["remedies"]], [("stop", "R2")])

    def test_a_crash_between_the_write_and_the_state_replays_into_no_second_line(self):
        self.at(25)
        self.go()
        before = (self.home / "runtime/supervision/cards/d1.json").read_text()
        self.at(30)
        self.touch(self.now)
        self.go()
        (self.home / "runtime/supervision/cards/d1.json").write_text(before)   # the state as the crash left it
        self.go()
        self.assertEqual(len(self.incidents()), 1)

    def test_a_closed_card_closes_its_episode_and_its_state_goes(self):
        self.at(25)
        self.go()
        self.line("d1", "answer", "director", verdict="close")
        self.at(26)
        self.go()
        [i] = self.incidents()
        self.assertEqual(i["outcome"], "closed")
        self.assertFalse((self.home / "runtime/supervision/cards/d1.json").exists())
        self.go()
        self.assertEqual(len(self.incidents()), 1)

    def test_the_state_file_is_written_only_when_it_changes(self):
        self.at(25)
        self.go()
        f = self.home / "runtime/supervision/cards/d1.json"
        os.utime(f, (1, 1))
        self.at(26)
        self.go()
        self.assertEqual(f.stat().st_mtime, 1)

    def test_a_dry_run_says_the_incident_and_writes_nothing(self):
        self.at(25)
        self.go()
        self.at(30)
        self.touch(self.now)
        before = (self.home / "runtime/supervision/cards/d1.json").read_text()
        self.out.truncate(0)
        self.out.seek(0)
        self.go(dry=True)
        self.assertIn("    act: log incident.card d1", self.dry_lines())
        self.assertEqual(self.incidents(), [])
        self.assertEqual((self.home / "runtime/supervision/cards/d1.json").read_text(), before)


class Custody(Supervise):
    """Custody settles inside the step (SUP-11 slice 1): an armed card with a Go is held by tm-self-1; nothing is woken while
    SUP_WAKE is off (the default)."""

    def test_an_armed_card_with_a_go_is_held_by_tm_self_1(self):
        self.armed()
        self.go()
        doc = json.loads((self.home / "runtime/supervision/tm/tm-self-1.json").read_text())
        self.assertEqual([s["card"] for s in doc["slots"]], ["d1"])
        self.assertEqual(self.agent.launches, [])

    def test_an_unreadable_instance_file_is_said_once_in_tick_log_and_a_new_card_still_gets_custody(self):
        # review 3 S3.2: the corrupt file froze custody with no line in tick.log
        self.armed()
        self.go()
        f = self.home / "runtime/supervision/tm/tm-self-1.json"
        f.write_text("{garbage")
        os.utime(f, (self.now.timestamp(),) * 2)
        self.now += timedelta(minutes=5)
        self.armed("d2")
        for _ in range(3):
            self.go()
            self.now += timedelta(minutes=1)
        said = [l for l in self.log() if "custody" in l]
        self.assertEqual(said, ["supervise: custody: tm-self-1.json: unreadable (set aside, not repaired; waiting: d1)"])
        doc = json.loads((self.home / "runtime/supervision/tm/tm-self-2.json").read_text())
        self.assertEqual([s["card"] for s in doc["slots"]], ["d2"])

    def test_a_dry_run_writes_no_registry(self):
        self.armed()
        self.go(dry=True)
        self.assertFalse((self.home / "runtime/supervision/tm").exists())

    def test_the_step_line_says_the_wake_is_off(self):
        self.armed()
        self.go(dry=True)
        [line] = self.lines()
        self.assertTrue(line.endswith(", wake off"), line)


WAKE_CONF = 'SUP_TM_DAY_USD="5" SUP_BM_DAY_USD="6" SUP_WAKE_USD="1" SUP_CONCURRENT="2" SUP_FAIL_BACKOFF_MIN="60" SUP_WAKE="{}"\n'


class WakeCase(Supervise):
    """d1 armed with a Go, its run going on the FakeAgent; `tick(m)` is one pass m minutes after t0 under SUP_WAKE=`mode`."""
    mode = "on"

    def setUp(self):
        super().setUp()
        self.armed()
        self.t0 = self.now
        self.r1 = self.going()

    def going(self) -> str:
        """A run of card-d1 started now on the FakeAgent (alive until the test ends it), its stream last written now: its id."""
        run = self.svc.open("card-d1", "build d1").id
        stream = self.home / f"runtime/logs/{run}.jsonl"
        stream.parent.mkdir(parents=True, exist_ok=True)
        stream.write_text("{}\n")
        os.utime(stream, (self.now.timestamp(), self.now.timestamp()))
        return run

    def tick(self, minutes, **kw):
        self.now = self.t0 + timedelta(minutes=minutes)
        self.out.truncate(0)
        self.out.seek(0)
        return self.go(conf=WAKE_CONF.format(self.mode), **kw)

    def launches(self):
        """The task-masters' wakes the FakeAgent started (the card's own runs left out)."""
        return [launch for launch, _ in self.agent.launches if self.record(launch.id)["role"].startswith("tm-")]

    def finish(self, **kw):
        """The last wake ends (FakeAgent), its record settled."""
        run = self.launches()[-1].id
        self.agent.finish(run, **kw)
        self.svc.wait(run)

    def tm(self):
        return json.loads((self.home / "runtime/supervision/tm/tm-self-1.json").read_text())


class Wakes(WakeCase):
    """SUP_WAKE=on (SUP-11 slice 4): the tick wakes tm-self-1 once per change that needs judgment, on a FakeAgent."""

    def test_a_silent_run_wakes_tm_self_1_once_then_a_new_silence_once_more(self):
        # within the hour of the fixture's quota reading (an older one holds every supervisor: quota unknown)
        self.tick(0)                     # moving: custody, nothing to judge
        self.assertEqual(self.launches(), [])
        self.tick(21)                    # silent for 21 min: run-silent
        [launch] = self.launches()
        self.assertEqual(self.record(launch.id)["role"], "tm-self-1")
        prompt = launch.prompt_file.read_text()
        self.assertIn("reason: changed: d1 run-silent", prompt)
        self.assertIn("## Cards in custody\n- d1 · moving → run-silent", prompt)
        for k in range(10):              # the same state while the wake runs: nothing more
            self.tick(22 + k)
        self.assertEqual(len(self.launches()), 1)
        self.finish(cost=0.05)
        self.now = self.t0 + timedelta(minutes=34)
        self.agent.finish(self.r1, rc=1, error=True)
        self.going()                     # the tick resumed the card: a new run, moving
        self.tick(34)
        self.assertEqual(len(self.launches()), 1)
        self.tick(56)                    # and it goes silent too
        self.assertEqual(len(self.launches()), 2)
        self.assertIn("- d1 · moving → run-silent", self.launches()[1].prompt_file.read_text())

    def second_silence(self):
        """Wake 1 at t+21 ends done with its transcript known; the card is resumed (a new run) and goes silent again at t+56."""
        self.tick(0)
        self.tick(21)
        first = self.launches()[0].id
        self.agent.progress(first, cost_est=0.05, transcript="/t/tm-self-1.jsonl")
        self.finish(cost=0.05)
        self.now = self.t0 + timedelta(minutes=34)
        self.agent.finish(self.r1, rc=1, error=True)
        self.going()
        self.tick(34)
        self.tick(56)
        return first

    def test_the_second_wake_resumes_the_session_of_the_first_and_shows_only_the_news(self):
        first = self.second_silence()
        second = self.launches()[1]
        self.assertEqual(self.record(second.id)["resumed_from"], first)
        self.assertEqual(self.agent.launches[-1][1], self.record(first)["session"])
        text = second.prompt_file.read_text()
        self.assertTrue(text.startswith("## Wake tm-self-1 · "), text[:60])
        self.assertIn("## Cards in custody\n- d1 · moving → run-silent", text)
        self.assertNotIn("## Your verbs and caps", text)

    def test_a_resumed_turn_is_timed_from_its_own_start_not_from_the_sessions(self):
        """SUP_WAKE_MAX_MIN limits a turn: the session is 51 min old at its 2nd wake and is not stopped for it."""
        self.second_silence()
        second = self.launches()[1]
        self.tick(66)                    # the turn is 10 min old, the session 66
        self.assertEqual((self.record(second.id)["status"], self.tm()["failures"]), ("running", 0))
        self.tick(72)                    # the turn is 16 min old: stopped as hung, counted once
        self.assertEqual(self.record(second.id)["status"], "stopped")
        self.assertEqual([l for l in self.log() if "SUP_WAKE_MAX_MIN" in l],
                         [f"supervise: wake {second.id} of tm-self-1 stopped after 16 min (SUP_WAKE_MAX_MIN 15)"])

    def test_the_step_line_counts_the_wakes_and_an_opened_wake_is_marked_running(self):
        self.tick(0)
        self.tick(25)
        self.tick(25, dry=True)
        self.assertTrue(self.lines()[0].endswith(", 0 woken, 0 held"), self.lines())
        wake = self.tm()["wake"]
        self.assertEqual((wake["run"], wake["status"], wake["counted"], wake["pending"]["seen"]),
                         (self.launches()[0].id, "running", False, {"d1": f"run-silent|{self.r1}"}))
        self.assertEqual(wake["seen"], {"d1": f"moving|{self.r1}"})   # committed only once the wake ends done

    def test_a_wake_held_by_the_cap_is_retried_later_and_logs_nothing_per_tick(self):
        self.put("runtime/sessions/old.json", {"id": "old", "role": "tm-self-1", "agent": "claude", "model": "m", "status": "done",
                                               "started_at": "2026-11-03T10:00:00+01:00", "ended_at": "2026-11-03T10:00:00+01:00",
                                               "session": "old", "cwd": "/x", "title": "t", "scope": {}, "worker": False, "pid": 1,
                                               "cost_usd": 5.0})
        self.tick(0)
        for k in range(3):
            self.tick(25 + k)
        self.assertEqual(self.launches(), [])
        self.assertNotIn("would wake", "\n".join(self.log()))
        self.assertEqual(len([l for l in self.log() if "tm-self-1" in l]), 0)
        self.assertEqual(self.tm()["wake"]["seen"], {"d1": f"moving|{self.r1}"})   # nothing saved: tried again next pass

    def test_a_wake_that_fails_to_launch_counts_one_failure(self):
        self.tick(0)

        def broken(launch):
            raise OSError("claude: not found")
        self.agent.start = broken
        self.tick(25)
        self.assertEqual(self.tm()["failures"], 1)
        self.assertIn("supervise: wake of tm-self-1 failed (spawn of tm-self-1 failed: claude: not found)", self.log())


class Resident(WakeCase):
    """SUP_RESIDENT on: the tick feeds the live resident instead of waking a new session, takes what it showed as seen at once
    (no pending), does not count a running resident as a wake in progress, and counts its end once."""

    resident_conf = 'SUP_RESIDENT="on"\n'

    def setUp(self):
        self.fed, self.feed_ok, self.steps = [], True, []
        self.feed_fn = lambda fifo, text, **kw: (self.fed.append((fifo, text)), self.feed_ok)[1]
        super().setUp()

    def beat(self, **kw):
        h = super().beat(**kw)
        h._ports.supervision = Supervision(self.home, self.store, self.svc._settings, h._ports.cards, self.svc,
                                           clock=lambda: self.now, feed=self.feed_fn)
        step = self.pass_.step   # a real pass prints no step line: kept here
        self.pass_.step = lambda text: (self.steps.append(text), step(text))[1]
        return h

    def tick(self, minutes, **kw):
        self.now = self.t0 + timedelta(minutes=minutes)
        self.out.truncate(0)
        self.out.seek(0)
        return self.go(conf=WAKE_CONF.format(self.mode) + self.resident_conf, **kw)

    def test_a_change_is_fed_once_and_the_resident_is_not_a_wake_in_progress(self):
        self.tick(0)
        self.tick(21)
        [launch] = self.launches()
        self.assertTrue(self.record(launch.id)["resident"].endswith("resident/tm-self-1.fifo"))
        wake = self.tm()["wake"]
        self.assertEqual((wake["run"], wake["status"], wake["counted"], "pending" in wake), (launch.id, "running", False, False))
        self.assertEqual(wake["seen"], {"d1": f"run-silent|{self.r1}"})   # taken as seen at once
        self.assertTrue(self.steps[-1].endswith(", 1 woken, 0 held"), self.steps[-1])
        for k in range(10):
            self.tick(22 + k)
        self.assertEqual((len(self.launches()), self.fed), (1, []))
        self.now = self.t0 + timedelta(minutes=34)
        self.agent.finish(self.r1, rc=1, error=True)
        self.going()
        self.tick(34)
        self.tick(56)                    # the new run goes silent: one feed, no new session
        self.assertEqual((len(self.launches()), len(self.fed)), (1, 1))
        self.assertIn("reason: changed: d1 run-silent", self.fed[0][1])
        self.assertTrue(self.steps[-1].endswith(", 0 woken, 0 held, 1 fed"), self.steps[-1])
        for k in range(10):
            self.tick(57 + k)
        self.assertEqual((len(self.launches()), len(self.fed)), (1, 1))
        self.assertTrue(self.steps[-1].endswith(", 0 woken, 0 held"), self.steps[-1])   # no ", 0 fed"

    def test_the_end_of_a_resident_is_counted_once_and_the_next_change_opens_a_fresh_one(self):
        self.tick(0)
        self.tick(21)
        self.finish(cost=0.4)
        for k in range(3):
            self.tick(22 + k)
        wake = self.tm()["wake"]
        self.assertEqual((wake["status"], wake["counted"], self.tm()["failures"]), ("done", True, 0))
        self.assertEqual(wake["day"]["cost_usd"], 0.4)
        self.assertEqual(len(self.launches()), 1)
        self.now = self.t0 + timedelta(minutes=34)
        self.agent.finish(self.r1, rc=1, error=True)
        self.going()
        self.tick(34)
        self.tick(56)
        self.assertEqual((len(self.launches()), self.fed), (2, []))
        self.assertTrue(self.record(self.launches()[1].id)["resident"])
        self.assertEqual(self.tm()["wake"]["run"], self.launches()[1].id)


    # ---- the tick stops a resident that must not go on

    def up(self):
        """tm-self-1's resident opened at minute 21; its record."""
        self.tick(0)
        self.tick(21)
        [launch] = self.launches()
        return launch.id

    def status(self, run):
        return self.record(run)["status"]

    def stopped_clean(self, run):
        self.assertEqual(self.status(run), "stopped")
        wf = json.loads((self.home / "runtime/supervision/wakes/tm-self-1.json").read_text())
        self.assertNotIn("timed_out", wf)

    def test_the_wake_time_limit_leaves_a_resident_alone(self):
        run = self.up()
        for k in range(10):
            self.tick(30 + k * 40)       # an hour and more past SUP_WAKE_MAX_MIN, under SUP_RESIDENT_MAX_H
        self.assertEqual(self.status(run), "running")

    def test_a_resident_older_than_sup_resident_max_h_is_stopped_without_a_timeout_mark(self):
        run = self.up()
        self.tick(21 + 7 * 60 + 59)
        self.assertEqual(self.status(run), "running")
        self.tick(21 + 8 * 60 + 1)
        self.stopped_clean(run)
        self.assertIn(f"supervise: resident {run} of tm-self-1 stopped (older than SUP_RESIDENT_MAX_H 8)", self.log())
        self.tick(21 + 8 * 60 + 2)
        self.assertEqual((self.tm()["wake"]["status"], self.tm()["failures"]), ("stopped", 0))   # a stop is no failure

    def test_a_resident_started_on_another_paris_day_is_stopped(self):
        self.resident_conf = 'SUP_RESIDENT="on" SUP_RESIDENT_MAX_H="48"\n'
        run = self.up()
        self.tick(21 + 10 * 60)          # 23:00 Paris: the same day
        self.assertEqual(self.status(run), "running")
        self.tick(21 + 12 * 60)          # 01:00 the day after
        self.stopped_clean(run)
        self.assertIn(f"supervise: resident {run} of tm-self-1 stopped (a new Paris day)", self.log())

    def test_a_resident_is_stopped_once_its_family_is_at_the_day_cap(self):
        run = self.up()
        self.agent.progress(run, cost_est=4.9)
        self.tick(25)
        self.assertEqual(self.status(run), "running")
        self.agent.progress(run, cost_est=5.0)
        self.tick(26)
        self.stopped_clean(run)
        self.assertIn(f"supervise: resident {run} of tm-self-1 stopped (the family is at its day cap)", self.log())

    def stops_when(self, why, undo):
        run = self.up()
        undo()
        self.tick(25)
        self.stopped_clean(run)
        self.assertIn(f"supervise: resident {run} of tm-self-1 stopped ({why})", self.log())

    def test_a_resident_is_stopped_when_sup_resident_goes_off(self):
        self.stops_when("SUP_RESIDENT is off", lambda: setattr(self, "resident_conf", 'SUP_RESIDENT="off"\n'))

    def test_a_resident_is_stopped_when_its_instance_retires(self):
        self.stops_when("the instance is retired", self.retire_tm)

    def test_a_resident_is_stopped_under_no_improve_though_the_step_is_skipped(self):
        self.stops_when("operating/NO_IMPROVE", lambda: self.put("operating/NO_IMPROVE", "x\n"))

    def test_a_resident_is_stopped_under_pause(self):
        self.stops_when("operating/PAUSE", lambda: self.put("operating/PAUSE", "x\n"))

    def retire_tm(self):
        path = self.home / "runtime/supervision/tm/tm-self-1.json"
        doc = json.loads(path.read_text())
        at = self.now.isoformat(timespec="seconds")
        doc["retired_at"] = at
        doc["slots"] = [{**sl, "ended_at": at, "outcome": "landed"} for sl in doc["slots"]]
        path.write_text(json.dumps(doc))

    def test_a_dry_run_says_the_stop_and_stops_nothing(self):
        run = self.up()
        self.tick(21 + 8 * 60 + 1, dry=True)
        self.assertEqual(self.status(run), "running")
        self.assertTrue(any(l.startswith("    act: stop ") and run in l and "tm-self-1" in l for l in self.dry_lines()), self.dry_lines())

    def test_a_sup_wake_that_is_not_on_stops_the_resident_too(self):
        run = self.up()
        self.mode = "off"
        self.tick(25)
        self.stopped_clean(run)


class WakeOff(WakeCase):
    mode = "off"

    def test_off_custody_is_kept_and_nobody_is_woken(self):
        self.tick(0)
        self.tick(25)
        self.assertEqual(self.launches(), [])
        self.assertNotIn("wake", self.tm())


class Liveness(WakeCase):
    """SUP-11 slice 5: the end of a wake (wakes/<id>.json's run) is counted once: done commits what it was shown and consumes
    its inbox; two failures in a row raise one incident.board supervisor-failed and a message to the Board Master, then the
    backoff."""

    def inbox(self, role, sub=""):
        d = self.home / "runtime/supervision/inbox" / role / sub
        return sorted(p.name for p in d.glob("*.md")) if d.is_dir() else []

    def post(self, text="Regarde d1."):
        return self.beat(conf=WAKE_CONF.format(self.mode))._ports.supervision.post("tm-self-1", text, sender="director")

    def boards(self):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "incident.board"]
        return out

    def test_a_done_wake_consumes_its_inbox_and_commits_what_it_saw(self):
        self.tick(0)
        self.post()
        self.tick(1)
        [launch] = self.launches()
        self.assertIn("reason: inbox (1)", launch.prompt_file.read_text())
        self.finish(cost=0.02)
        self.tick(2)
        self.assertEqual((self.inbox("tm-self-1"), len(self.inbox("tm-self-1", "done"))), ([], 1))
        wake = self.tm()["wake"]
        self.assertEqual((wake["status"], wake["counted"], wake["seen"], "pending" in wake, self.tm()["failures"]),
                         ("done", True, {"d1": f"moving|{self.r1}"}, False, 0))
        self.tick(3)
        self.assertEqual(len(self.launches()), 1)

    def test_two_failed_wakes_raise_one_incident_and_tell_the_board_master_then_back_off(self):
        self.tick(0)
        self.tick(21)
        self.finish(rc=1, error=True)
        self.tick(22)                    # one failure: the same change is tried again, once
        self.assertEqual((len(self.launches()), self.tm()["failures"]), (2, 1))
        self.finish(rc=1, error=True)
        self.tick(23)                    # two: incident.board, the Board Master told, held
        [e] = self.boards()
        self.assertEqual((e["cause"], e["instance"], e["failures"], e["run"]), ("supervisor-failed", "tm-self-1", 2, self.launches()[1].id))
        self.assertEqual(len(self.inbox("boardmaster")), 1)
        for k in range(10):
            self.tick(24 + k)
        self.assertEqual((len(self.launches()), len(self.boards()), len(self.inbox("boardmaster"))), (2, 1, 1))
        self.tick(34, dry=True)
        self.assertTrue(self.lines()[0].endswith(", 0 woken, 1 held"), self.lines())

    def test_an_inklyne_task_master_failing_twice_tells_the_inklyne_board_master_not_boardmaster(self):
        self.line("i1", "armed", "engine", mode="orchestrated", idea="Fix the product", context="inklyne")
        self.line("i1", "answer", "director", verdict="go")
        stream = self.home / f"runtime/logs/{self.svc.open('card-i1', 'build i1').id}.jsonl"
        stream.write_text("{}\n")
        os.utime(stream, (self.now.timestamp(), self.now.timestamp()))
        self.tick(0)
        ink = lambda: [l for l, _ in self.agent.launches if self.record(l.id)["role"] == "tm-inklyne-1"]   # noqa: E731
        for minute in (21, 22):
            self.tick(minute)
            self.agent.finish(ink()[-1].id, rc=1, error=True)
            self.svc.wait(ink()[-1].id)
        self.tick(23)
        [e] = [e for e in self.boards() if e["instance"] == "tm-inklyne-1"]
        self.assertEqual((e["failures"], e["board"]), (2, "inklyne"))
        self.assertEqual((len(self.inbox("boardmaster-inklyne")), self.inbox("boardmaster")), (1, []))

    def test_a_crash_right_after_a_failure_is_counted_does_not_count_it_twice(self):
        from unittest import mock
        self.tick(0)
        self.tick(21)
        self.finish(rc=1, error=True)
        class Killed(BaseException):
            pass
        with mock.patch.object(CustodyService, "mark", side_effect=Killed()), self.assertRaises(Killed):
            self.tick(22)                # the tick is killed after the failure count, before the wake is marked counted
        self.tick(23)
        self.assertEqual(self.tm()["failures"], 1)
        self.assertEqual(self.boards(), [])

    def test_the_second_failure_is_said_even_when_settling_the_inbox_raises(self):
        from unittest import mock
        self.tick(0)
        self.tick(21)
        self.finish(rc=1, error=True)
        self.tick(22)
        self.finish(rc=1, error=True)
        with mock.patch.object(Supervision, "settle", side_effect=OSError("disk full")):
            self.tick(23)
        self.tick(24)
        self.assertEqual((len(self.boards()), len(self.inbox("boardmaster"))), (1, 1))

    def test_a_wake_running_16_min_is_stopped_counted_once_as_a_failure_and_the_next_pass_wakes_again(self):
        # review 3 S3.3: a hung wake held its instance (and a SUP_CONCURRENT seat) for ever, with no incident
        self.tick(0)
        self.tick(21)
        [wake] = self.launches()
        self.tick(31)                    # 10 min: untouched
        self.assertEqual((self.record(wake.id)["status"], self.tm()["failures"]), ("running", 0))
        self.tick(37)                    # 16 min: stopped, one failure, said once; the same change tried once more
        self.assertEqual((self.record(wake.id)["status"], self.tm()["failures"], len(self.launches())), ("stopped", 1, 2))
        said = [l for l in self.log() if "SUP_WAKE_MAX_MIN" in l]
        self.assertEqual(said, [f"supervise: wake {wake.id} of tm-self-1 stopped after 16 min (SUP_WAKE_MAX_MIN 15)"])
        self.tick(38)
        failures = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            failures += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "custody.failure"]
        self.assertEqual([(e["run"], e["status"]) for e in failures], [(wake.id, "timed-out")])
        self.assertEqual((len(self.launches()), self.tm()["failures"]), (2, 1))
        self.assertEqual(len([l for l in self.log() if "SUP_WAKE_MAX_MIN" in l]), 1)

    def test_two_hung_supervisor_runs_no_longer_hold_the_concurrent_seats(self):
        for role in ("boardmaster", "dispatch-self"):   # started by hand at t0, never ending
            self.svc.open(role, "x")
        self.tick(0)
        self.tick(21)                    # run-silent; the two hung runs are 21 min old: stopped, the seats free
        self.assertEqual([self.record(l.id)["role"] for l in self.launches()], ["tm-self-1"])
        self.assertEqual(len([l for l in self.log() if "SUP_WAKE_MAX_MIN" in l]), 2)

    def test_a_wake_over_its_budget_is_a_failure(self):
        self.tick(0)
        self.tick(21)
        self.finish(cost=1.2, capped=True)
        self.tick(22)
        failures = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            failures += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "custody.failure"]
        self.assertEqual([(e["status"], e["failures"]) for e in failures], [("over-budget", 1)])
        self.assertEqual(len(self.launches()), 2)   # the same change, tried once more

    def test_a_wake_that_ends_after_the_last_card_left_is_counted(self):
        # the board empties while the wake runs (review X4): its end is still counted and its inbox settled
        self.tick(0)
        self.post()
        self.tick(1)
        [launch] = self.launches()
        (self.home / "memory/log/cards/d1.jsonl").unlink()
        self.tick(2)                     # d1 leaves the scan: its state file goes
        self.finish(cost=0.03)
        self.tick(3)                     # no orchestrated card left
        wake = self.tm()["wake"]
        self.assertEqual((wake["run"], wake["status"], wake["counted"], wake["day"]["cost_usd"]), (launch.id, "done", True, 0.03))
        self.assertEqual((self.inbox("tm-self-1"), len(self.inbox("tm-self-1", "done"))), ([], 1))

    def test_a_stopped_wake_consumes_its_inbox_and_is_not_relaunched(self):
        self.tick(0)
        self.post()
        self.tick(1)
        run = self.launches()[-1].id
        self.svc.stop(run)
        self.svc.wait(run)
        self.tick(2)
        self.tick(3)
        self.assertEqual((len(self.launches()), self.inbox("tm-self-1"), self.tm()["wake"]["status"]), (1, [], "stopped"))

    def test_the_day_s_cost_is_counted_once_and_the_next_brief_says_it(self):
        self.tick(0)
        self.tick(21)
        self.finish(cost=0.12)
        self.tick(22)
        self.tick(23)
        self.assertEqual(self.tm()["wake"]["day"], {"date": "2026-11-03", "wakes": 1, "cost_usd": 0.12})
        self.post()
        self.tick(24)
        self.assertEqual(len(self.launches()), 2)
        self.assertIn("Budget today: 0.12/5 $", self.launches()[1].prompt_file.read_text())
        ledger = [json.loads(l) for l in (self.home / "runtime/supervision/actions.jsonl").read_text().splitlines()]
        self.assertEqual([("cost_usd" in l, l["verb"]) for l in ledger], [(False, "wake"), (False, "wake")])


class WakeDry(WakeCase):
    """SUP_WAKE=dry and --dry-run (SUP-11 slice 6): what would be woken is said, never launched."""
    mode = "dry"

    def test_dry_says_it_would_wake_writes_the_brief_once_and_launches_nothing(self):
        self.tick(0)
        self.tick(21)
        self.assertIn("supervise: would wake tm-self-1 (changed: d1 run-silent)", self.log())
        brief = (self.home / "runtime/supervision/briefs/tm-self-1.md").read_text()
        self.assertIn("reason: changed: d1 run-silent", brief)
        self.assertIn("- d1 · moving → run-silent", brief)
        self.assertEqual(self.tm()["wake"]["seen"], {"d1": f"run-silent|{self.r1}"})
        self.tick(22)
        self.assertEqual(len([l for l in self.log() if "would wake" in l]), 1)
        self.assertEqual(self.launches(), [])

    def test_an_inbox_message_is_said_once_not_every_tick(self):
        self.tick(0)
        Liveness.post(self)
        for k in range(1, 6):
            self.tick(k)
        self.assertEqual(len([l for l in self.log() if "would wake" in l]), 1)
        self.assertEqual(self.launches(), [])

    def test_a_dry_run_under_on_prints_the_wake_and_writes_nothing(self):
        self.mode = "on"
        self.tick(0)
        before = (self.home / "runtime/supervision/tm/tm-self-1.json").read_text()
        self.tick(21, dry=True)
        self.assertIn("    act: wake tm-self-1 (changed: d1 run-silent)", self.dry_lines())
        self.assertEqual((self.home / "runtime/supervision/tm/tm-self-1.json").read_text(), before)
        self.assertFalse((self.home / "runtime/supervision/briefs").exists())
        self.assertEqual(self.launches(), [])

    def test_no_improve_launches_nothing_and_changes_no_registry(self):
        self.mode = "on"
        self.tick(0)
        before = (self.home / "runtime/supervision/tm/tm-self-1.json").read_text()
        self.put("operating/NO_IMPROVE", "pause\n")
        self.tick(21)
        self.assertEqual(((self.home / "runtime/supervision/tm/tm-self-1.json").read_text(), self.launches()), (before, []))


BM_CONF = 'SUP_BM="{}" SUP_BM_EVERY_MIN="60" SUP_HELD_MIN="60"\n'


class BoardMasterCase(WakeCase):
    """SUP-13: the Board Master woken by the tick under SUP_BM=`bm` (the task-masters off). d1's run is kept moving (its stream
    touched at each tick) and the quota reading kept fresh, so only what a test changes moves the board."""
    mode = "off"
    bm = "on"

    def build(self, *a, **kw):
        super().build(*a, **kw)
        self.put("runtime/usage.json", {"fetched_at": self.now.timestamp(),
                                        "five_hour": {"utilization": 10.0, "resets_at": (hb.NOW + timedelta(hours=2)).isoformat()},
                                        "seven_day": {"utilization": 20.0, "resets_at": (hb.NOW + timedelta(hours=100)).isoformat()}})

    def tick(self, minutes, **kw):
        self.now = self.t0 + timedelta(minutes=minutes)
        stream = self.home / f"runtime/logs/{self.r1}.jsonl"
        os.utime(stream, (self.now.timestamp(), self.now.timestamp()))
        self.out.truncate(0)
        self.out.seek(0)
        return self.go(conf=WAKE_CONF.format(self.mode) + BM_CONF.format(self.bm), **kw)

    def bms(self):
        """The Board Master's wakes the FakeAgent started."""
        return [launch for launch, _ in self.agent.launches if self.record(launch.id)["role"] == "boardmaster"]

    def finish_bm(self, **kw):
        run = self.bms()[-1].id
        self.agent.finish(run, **kw)
        self.svc.wait(run)

    def state(self):
        p = self.home / "runtime/supervision/boardmaster.json"
        return json.loads(p.read_text()) if p.exists() else None

    def inbox(self, sub=""):
        d = self.home / "runtime/supervision/inbox/boardmaster" / sub
        return sorted(p.name for p in d.glob("*.md")) if d.is_dir() else []

    def post(self, text="tm-self-1: d1 blocked, not in my verbs.", sender="tm-self-1"):
        return self.beat(conf=WAKE_CONF.format(self.mode))._ports.supervision.post("boardmaster", text, sender=sender)


class BoardMaster(BoardMasterCase):
    def test_the_first_tick_wakes_the_board_master_on_its_brief_once(self):
        self.tick(0)
        [launch] = self.bms()
        prompt = launch.prompt_file.read_text()
        self.assertIn("reason: changed: 1 live", prompt)
        self.assertIn("\n## Inbox\n(empty)\n## The board · acts off · proposals today 0/2\nFlow now: building 1 live\n", prompt)
        self.assertNotIn("## Cards in custody", prompt)
        for k in range(5):               # it runs: nothing more
            self.tick(1 + k)
        self.assertEqual(len(self.bms()), 1)
        self.assertEqual((self.state()["run"], self.state()["status"]), (launch.id, "running"))

    def test_off_wakes_no_one_and_writes_no_state(self):
        self.bm = "off"
        for k in range(3):
            self.tick(k * 61)
        self.post()
        self.tick(200)
        self.assertEqual((self.bms(), self.state()), ([], None))

    def test_unreadable_incidents_are_logged_once_per_distinct_error(self):
        # review 3 S1.5: they read as none, so the digest's last episode is "" (a board that did not change can wake it): said
        from unittest import mock
        for k, error in enumerate([OSError("disk"), OSError("disk"), OSError("disk"), ValueError("bad line")]):
            with mock.patch.object(Supervision, "incidents", side_effect=error):
                self.tick(k)
        said = [l for l in self.log() if "boardmaster incidents unreadable" in l]   # each Board Master says its own
        self.assertEqual(len(said), 2, said)
        self.assertIn("OSError: disk", said[0])
        self.assertIn("ValueError: bad line", said[1])
        self.tick(5)
        self.assertNotIn("incidents_error", self.state())

    def test_no_improve_with_an_inbox_launches_nothing_in_24_hourly_ticks(self):
        self.put("operating/NO_IMPROVE", "pause\n")
        self.post()
        for h in range(24):
            self.tick(h * 60)
        self.assertEqual((self.bms(), self.state()), ([], None))


class InklyneBoardMaster(BoardMasterCase):
    """SUP_BM on: i1 (context inklyne) wakes boardmaster-inklyne on its own state and files, apart from boardmaster's."""

    def setUp(self):
        super().setUp()
        self.line("i1", "armed", "engine", mode="orchestrated", idea="Fix the product", context="inklyne")
        self.line("i1", "answer", "director", verdict="go")

    def wakes_of(self, role):
        return [launch for launch, _ in self.agent.launches if self.record(launch.id)["role"] == role]

    def events(self, kind):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == kind]
        return out

    def test_it_wakes_on_its_own_cards_with_its_own_state_while_boardmaster_wakes_on_its_own(self):
        self.tick(0)
        [mine] = self.wakes_of("boardmaster-inklyne")
        [theirs] = self.bms()
        self.assertIn("i1", mine.prompt_file.read_text())
        self.assertNotIn("d1", mine.prompt_file.read_text())
        self.assertNotIn("i1", theirs.prompt_file.read_text())
        doc = json.loads((self.home / "runtime/supervision/boardmaster-inklyne.json").read_text())
        self.assertEqual((doc["run"], doc["status"]), (mine.id, "running"))
        self.assertEqual(self.state()["run"], theirs.id)

    def test_two_failures_raise_its_own_incident_and_down_flag_not_boardmaster_s(self):
        self.tick(0)
        for minute in (0, 1):
            self.agent.finish(self.wakes_of("boardmaster-inklyne")[-1].id, rc=1, error=True)
            self.svc.wait(self.wakes_of("boardmaster-inklyne")[-1].id)
            self.tick(minute + 1)
        [e] = [e for e in self.events("incident.board") if e.get("instance") == "boardmaster-inklyne"]
        self.assertEqual((e["cause"], e["failures"], e["board"]), ("supervisor-failed", 2, "inklyne"))
        self.assertTrue((self.home / "runtime/supervision/boardmaster-inklyne-down.json").exists())
        self.assertFalse((self.home / "runtime/supervision/boardmaster-down.json").exists())


class BoardMasterLiveness(BoardMasterCase):
    """SUP-13 slice 2: a done wake commits what it saw and consumes its inbox; two failures in a row raise one incident.board
    supervisor-failed and runtime/supervision/boardmaster-down.json, then the backoff; the next done wake clears it."""

    def boards(self):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "incident.board"]
        return out

    def down(self):
        p = self.home / "runtime/supervision/boardmaster-down.json"
        return json.loads(p.read_text()) if p.exists() else None

    def test_after_a_done_wake_three_quiet_hours_wake_no_one(self):
        self.tick(0)
        self.finish_bm(cost=0.2)
        for k in range(1, 181):
            self.tick(k)
        self.assertEqual(len(self.bms()), 1)
        st = self.state()
        self.assertEqual((st["status"], st["counted"], st["digest"] != "", "pending" in st, st["failures"]), ("done", True, True, False, 0))
        self.assertEqual(st["day"], {"date": "2026-11-03", "wakes": 1, "cost_usd": 0.2})

    def test_an_escalate_five_minutes_after_a_wake_wakes_it_at_the_next_tick(self):
        self.tick(0)
        self.finish_bm(cost=0.1)
        self.tick(1)
        self.now = self.t0 + timedelta(minutes=5)
        self.post()
        self.tick(6)
        self.assertEqual(len(self.bms()), 2)
        prompt = self.bms()[1].prompt_file.read_text()
        self.assertIn("reason: urgent: inbox (1)", prompt)
        self.assertIn("- from tm-self-1", prompt)
        self.finish_bm()
        self.tick(7)
        self.assertEqual((self.inbox(), len(self.inbox("done"))), ([], 1))
        self.tick(8)
        self.assertEqual(len(self.bms()), 2)

    def test_a_stopped_wake_hands_the_escalation_it_saw_to_the_governor_and_settles_the_rest(self):
        # review 2 P1: a stopped wake never consumes an escalation (nobody acted on it): forwarded at once, not done/
        from guildery.domain import escalation
        mail = "---\nfrom: cards\ncard: d1\n---\n[@cards] carte d1 bloquée\n"
        self.post(escalation.as_bm("card-blocked", "card-blocked-d1", "d1", mail), sender="cards")
        self.post()                      # a task-master's message: settled as before
        self.tick(0)
        [bm] = self.bms()
        self.svc.stop(bm.id)
        self.svc.wait(bm.id)
        self.tick(1)
        mails = sorted((self.home / "runtime/mailboxes/governor").glob("*.md"))
        self.assertEqual([m.name.split("-", 1)[1] for m in mails], ["card-blocked-d1.md"])
        self.assertTrue(mails[0].read_text().startswith("---\nfrom: cards\nforwarded: boardmaster\ncard: d1\n"), mails[0].read_text())
        self.assertEqual((self.inbox(), len(self.inbox("forwarded")), len(self.inbox("done"))), ([], 1, 1))
        self.tick(2)
        self.assertEqual(len(sorted((self.home / "runtime/mailboxes/governor").glob("*.md"))), 1)

    def test_a_board_master_wake_running_16_min_is_stopped_and_counted_as_a_failure(self):
        self.tick(0)
        [bm] = self.bms()
        self.tick(10)
        self.assertEqual(self.record(bm.id)["status"], "running")
        self.tick(16)                    # stopped, one failure; the same change tried once more
        self.assertEqual((self.record(bm.id)["status"], self.state()["failures"], len(self.bms())), ("stopped", 1, 2))
        self.assertEqual(self.down(), None)
        self.tick(32)                    # the second one hangs too: two in a row, the incident and the flag
        self.assertEqual((self.state()["failures"], [e["status"] for e in self.boards()]), (2, ["timed-out"]))
        self.assertEqual(self.down()["status"], "timed-out")

    def test_two_failed_wakes_raise_one_incident_and_the_down_flag_then_a_done_wake_clears_it(self):
        self.tick(0)
        self.finish_bm(rc=1, error=True)
        self.tick(1)                     # one failure: the same change, tried again at once
        self.assertEqual((len(self.bms()), self.state()["failures"], self.down()), (2, 1, None))
        self.finish_bm(rc=1, error=True)
        self.tick(2)                     # two: incident.board, the flag, held
        [e] = self.boards()
        self.assertEqual((e["cause"], e["instance"], e["failures"], e["run"]), ("supervisor-failed", "boardmaster", 2, self.bms()[1].id))
        down = self.down()
        self.assertEqual((down["failures"], down["run"], down["status"], down["since"]),
                         (2, self.bms()[1].id, "failed", "2026-11-03T13:02:00+01:00"))
        self.assertEqual(self.inbox(), [])   # nothing posted to its own inbox
        for k in range(3, 60):
            self.tick(k)
        self.assertEqual((len(self.bms()), len(self.boards())), (2, 1))
        self.tick(59, dry=True)
        self.assertTrue(self.lines()[0].endswith(", boardmaster held (failed)"), self.lines())
        self.tick(63)                    # the backoff is over: one try
        self.assertEqual(len(self.bms()), 3)
        self.finish_bm()
        self.tick(64)
        self.assertEqual((self.down(), self.state()["failures"], len(self.boards())), (None, 0, 1))


class BoardMasterNoCard(BoardMasterCase):
    def test_a_message_to_the_board_master_is_delivered_with_no_card_on_the_board(self):
        (self.home / "memory/log/cards/d1.jsonl").unlink()
        self.tick(0)
        self.assertEqual(self.bms(), [])
        self.post(text="Director: how is the board?", sender="director")
        for k in range(1, 4):
            self.tick(k)
        [launch] = self.bms()
        self.assertIn("reason: urgent: inbox (1)", launch.prompt_file.read_text())


class InklyneInboxNoCard(BoardMasterCase):
    def test_a_message_to_the_inklyne_board_master_wakes_it_with_no_orchestrated_card_at_all(self):
        (self.home / "memory/log/cards/d1.jsonl").unlink()
        self.tick(0)
        self.beat(conf=WAKE_CONF.format(self.mode))._ports.supervision.post("boardmaster-inklyne", "Director: how is Inklyne?", sender="director")
        for k in range(1, 4):
            self.tick(k)
        [launch] = [l for l, _ in self.agent.launches if self.record(l.id)["role"] == "boardmaster-inklyne"]
        self.assertIn("reason: urgent: inbox (1)", launch.prompt_file.read_text())


class BoardMasterDry(BoardMasterCase):
    bm = "dry"

    def test_dry_says_it_would_wake_writes_the_brief_and_waits_the_interval(self):
        self.tick(0)
        self.assertIn("supervise: would wake boardmaster (changed: 1 live)", self.log())
        brief = (self.home / "runtime/supervision/briefs/boardmaster.md").read_text()
        self.assertTrue(brief.startswith("## Wake boardmaster · 2026-11-03T13:00:00+01:00 · reason: changed: 1 live\n"
                                         "## The board · acts off · proposals today 0/2\n"), brief)
        for section in ("Flow now: ", "Stalls by step 24 h | 7 d: ", "By cause 24 h | 7 d: ", "Open episodes: ", "Held: ",
                        "Task-masters: tm-self-1 1/5 (d1)", "Costs today: tm-self 0/5 $ · boardmaster 0/6 $", "Your last report: ",
                        "Your proposals 7 d: "):
            self.assertIn("\n" + section, brief)
        self.now = self.t0 + timedelta(minutes=10)
        self.agent.finish(self.r1, rc=1, error=True)   # the board changes 10 min later (restarting): nothing before the hour
        self.svc.wait(self.r1)
        self.tick(10)
        self.tick(59)
        self.assertEqual(len([l for l in self.log() if "would wake" in l]), 1)
        self.tick(61)
        self.assertEqual(len([l for l in self.log() if "would wake" in l]), 2)
        self.assertEqual(self.bms(), [])

    def test_the_board_master_holds_the_self_board_only_an_inklyne_card_and_its_task_master_change_nothing_for_it(self):
        self.line("i1", "armed", "engine", mode="orchestrated", idea="Fix the product", context="inklyne")
        self.line("i1", "answer", "director", verdict="go")
        self.tick(0)
        self.assertTrue((self.home / "runtime/supervision/tm/tm-inklyne-1.json").exists())   # i1 is held by its own board's tm
        brief = (self.home / "runtime/supervision/briefs/boardmaster.md").read_text()
        self.assertIn("tm-self-1 1/5 (d1)", brief)
        self.assertNotIn("i1", brief)
        self.assertNotIn("tm-inklyne-1", brief)
        self.assertIn("changed: 1 live", brief)
        path = self.home / "runtime/supervision/tm/tm-inklyne-1.json"
        doc = json.loads(path.read_text())
        path.write_text(json.dumps({**doc, "failures": 1}))   # tm-inklyne-1 changes, and i1 closes
        self.line("i1", "answer", "director", verdict="close")
        self.tick(61)
        self.assertEqual(len([l for l in self.log() if "would wake boardmaster (" in l]), 1)

    def test_the_inklyne_board_master_has_its_own_brief_with_its_cards_and_task_master_only(self):
        self.line("i1", "armed", "engine", mode="orchestrated", idea="Fix the product", context="inklyne")
        self.line("i1", "answer", "director", verdict="go")
        self.tick(0)
        self.assertIn("supervise: would wake boardmaster-inklyne (changed: 1 live)", self.log())
        brief = (self.home / "runtime/supervision/briefs/boardmaster-inklyne.md").read_text()
        self.assertTrue(brief.startswith("## Wake boardmaster-inklyne · "), brief)
        self.assertIn("i1", brief)
        self.assertIn("tm-inklyne-1", brief)
        self.assertNotIn("d1", brief)
        self.assertNotIn("tm-self-1", brief)
        self.assertIn("boardmaster-inklyne 0/", brief)
        self.assertNotIn("i1", (self.home / "runtime/supervision/briefs/boardmaster.md").read_text())

    def test_each_board_master_s_open_episodes_are_its_own_board_s(self):
        self.line("i1", "armed", "engine", mode="orchestrated", idea="Fix the product", context="inklyne")
        self.line("i1", "answer", "director", verdict="go")
        stream = self.home / f"runtime/logs/{self.svc.open('card-i1', 'build i1').id}.jsonl"
        stream.write_text("{}\n")
        os.utime(stream, (self.now.timestamp(), self.now.timestamp()))
        self.tick(0)
        self.now = self.t0 + timedelta(minutes=61)   # both runs silent since t0 (no stream touched): one open run-silent episode each
        self.go(conf=WAKE_CONF.format(self.mode) + BM_CONF.format(self.bm))
        own = (self.home / "runtime/supervision/briefs/boardmaster.md").read_text()
        ink = (self.home / "runtime/supervision/briefs/boardmaster-inklyne.md").read_text()
        self.assertIn("d1 run-silent since", own)
        self.assertNotIn("i1 run-silent", own)
        self.assertIn("i1 run-silent since", ink)
        self.assertNotIn("d1 run-silent", ink)

    def test_an_inbox_message_is_said_once_not_every_tick(self):
        self.tick(0)
        self.post(sender="director")
        for k in range(1, 6):
            self.tick(k)
        self.assertEqual(len([l for l in self.log() if "would wake" in l]), 2)   # the first tick's board, then the inbox once
        self.assertEqual(self.bms(), [])

    def test_a_dry_run_under_on_prints_the_wake_and_writes_nothing(self):
        self.bm = "on"
        self.tick(0, dry=True)
        self.assertIn("    act: wake boardmaster (changed: 1 live)", self.dry_lines())
        self.assertTrue(self.lines()[0].endswith(", wake off, boardmaster woken"), self.lines())
        self.assertEqual((self.state(), self.bms()), (None, []))


PM_CONF = 'SUP_PM_TM="{}" SUP_PM_BM="{}" SUP_PM_EVERY_TM="{}" SUP_PM_TRIES="2" SUP_PM_WAIT_H="72"\n'
PMDIR = "memory/log/supervision/postmortems"


class PostmortemCase(Supervise):
    """SUP-17: a retired task-master instance (seeded in the registry, its five cards ended); `tick(m)` one pass m minutes on."""
    tm_mode, bm_mode, every, wake = "det", "off", 5, "off"

    def setUp(self):
        super().setUp()
        self.t0 = self.now
        self.retire(1)

    def retire(self, n: int) -> None:
        at = (self.t0 - timedelta(hours=1)).isoformat(timespec="seconds")
        self.put(f"runtime/supervision/tm/tm-self-{n}.json", {
            "id": f"tm-self-{n}", "board": "self", "created_at": at, "retired_at": at, "failures": 0,
            "slots": [{"card": f"x{n}{k}", "assigned_at": at, "ended_at": at, "outcome": "landed"} for k in range(5)]})

    def tick(self, minutes=0, **kw):
        self.now = self.t0 + timedelta(minutes=minutes)
        self.out.truncate(0)
        self.out.seek(0)
        return self.go(conf=WAKE_CONF.format(self.wake) + PM_CONF.format(self.tm_mode, self.bm_mode, self.every), **kw)

    def pm_doc(self, id: str) -> dict:
        return json.loads((self.home / PMDIR / f"{id}.json").read_text())

    def reports(self) -> list[str]:
        return sorted(p.stem for p in (self.home / PMDIR).glob("*.json")) if (self.home / PMDIR).exists() else []

    def stages(self) -> list[tuple[str, str]]:
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [(e["id"], e["stage"]) for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "postmortem"]
        return out

    def sealed(self, n: int, minutes: int) -> None:
        at = (self.t0 - timedelta(days=1) + timedelta(minutes=minutes)).isoformat(timespec="seconds")
        self.put(f"{PMDIR}/tm-self-{n}.json", {"v": 1, "kind": "tm", "id": f"tm-self-{n}", "instance": f"tm-self-{n}",
                                               "status": "facts-only", "facts_at": at, "sealed_at": at, "slots": [], "metrics": {},
                                               "findings": [], "judgment": None,
                                               "index": {"causes": [], "outcomes": ["landed"], "period": [at, at]}})


class Postmortems(PostmortemCase):
    def test_off_writes_nothing_and_the_step_stays_idle(self):
        self.tm_mode = "off"
        self.tick()
        self.assertEqual((self.reports(), self.lines()), ([], []))
        self.tick(dry=True)
        self.assertEqual(self.lines(), ["3''' supervise: no orchestrated card"])

    def test_det_writes_one_report_sealed_facts_only_even_across_a_replay(self):
        self.tick()
        self.tick(1)
        d = self.pm_doc("tm-self-1")
        self.assertEqual((d["status"], d["sealed_why"], d["metrics"]["cards"]), ("facts-only", "SUP_PM_TM=det", 5))
        self.assertEqual(self.stages(), [("tm-self-1", "facts"), ("tm-self-1", "sealed")])
        self.assertTrue((self.home / PMDIR / "tm-self-1.md").exists())
        self.tick(2)
        self.assertEqual((self.reports(), len(self.stages())), (["tm-self-1"], 2))

    def test_a_crash_after_the_facts_json_is_completed_by_the_next_pass_with_no_second_event(self):
        self.retire(2)
        self.tm_mode = "llm"   # the facts, left waiting at `facts`
        self.tick()
        (self.home / PMDIR / "tm-self-2.md").unlink()   # killed after the JSON, before its markdown
        self.tm_mode = "det"
        self.tick(1)
        self.assertTrue((self.home / PMDIR / "tm-self-2.md").exists())
        self.assertEqual(sorted(self.stages()), [("tm-self-1", "facts"), ("tm-self-1", "sealed"), ("tm-self-2", "facts"),
                                                 ("tm-self-2", "sealed")])

    def test_a_dry_run_says_it_and_writes_nothing(self):
        self.tick(dry=True)
        self.assertIn("    act: write postmortem tm-self-1", self.dry_lines())
        self.assertEqual(self.reports(), [])

    def test_five_sealed_reports_make_one_roll_up(self):
        self.tm_mode, self.bm_mode = "off", "det"
        for n in range(2, 7):
            self.sealed(n, n)
        self.tick()
        self.tick(1)
        self.assertEqual(self.reports(), ["bm-1", "tm-self-2", "tm-self-3", "tm-self-4", "tm-self-5", "tm-self-6"])
        self.assertEqual((self.pm_doc("bm-1")["covers"], self.pm_doc("bm-1")["status"]),
                         ([f"tm-self-{n}" for n in range(2, 7)], "facts-only"))

    def test_every_two_with_five_sealed_one_roll_up_a_pass_and_one_left(self):
        self.tm_mode, self.bm_mode, self.every = "off", "det", 2
        for n in range(2, 7):
            self.sealed(n, n)
        self.tick()
        self.assertEqual([r for r in self.reports() if r.startswith("bm")], ["bm-1"])
        self.tick(1)
        self.tick(2)
        self.assertEqual([(r, self.pm_doc(r)["covers"]) for r in self.reports() if r.startswith("bm")],
                         [("bm-1", ["tm-self-2", "tm-self-3"]), ("bm-2", ["tm-self-4", "tm-self-5"])])

    def test_no_improve_writes_nothing_then_the_backlog_is_processed_once(self):
        self.retire(2)
        self.put("operating/NO_IMPROVE", "pause\n")
        self.tick()
        self.assertEqual(self.reports(), [])
        (self.home / "operating/NO_IMPROVE").unlink()
        self.tick(1)
        self.assertEqual(self.reports(), ["tm-self-1", "tm-self-2"])
        self.tick(2)
        self.assertEqual(len(self.stages()), 4)

    def test_llm_without_a_wake_waits_at_facts_then_seals_after_the_wait(self):
        self.tm_mode = "llm"
        self.tick()
        self.assertEqual(self.pm_doc("tm-self-1")["status"], "facts")
        self.tick(71 * 60)
        self.assertEqual(self.pm_doc("tm-self-1")["status"], "facts")
        self.tick(72 * 60 + 1)
        self.assertEqual((self.pm_doc("tm-self-1")["status"], self.pm_doc("tm-self-1")["sealed_why"]),
                         ("facts-only", "no judgment within 72 h"))


class PostmortemWakes(PostmortemCase):
    tm_mode, wake = "llm", "on"

    def launches(self):
        return [launch for launch, _ in self.agent.launches if self.record(launch.id)["role"] == "tm-self-1"]

    def test_a_failing_agent_gets_its_tries_then_the_report_is_sealed_facts_only(self):
        self.tick()
        [w1] = self.launches()
        self.assertIn("## Retirement", w1.prompt_file.read_text())
        self.assertIn("reason: retire", w1.prompt_file.read_text())
        self.tick(1)
        self.assertEqual(len(self.launches()), 1)          # running: no second wake
        self.agent.finish(w1.id, rc=1, error=True)
        self.svc.wait(w1.id)
        self.tick(2)
        [_, w2] = self.launches()
        self.agent.finish(w2.id, rc=1, error=True)
        self.svc.wait(w2.id)
        self.tick(3)
        d = self.pm_doc("tm-self-1")
        self.assertEqual((len(self.launches()), d["status"], d["sealed_why"]), (2, "facts-only", "2 wakes without a judgment"))
        tm = json.loads((self.home / "runtime/supervision/tm/tm-self-1.json").read_text())
        self.assertEqual(tm["failures"], 2)
        boards = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            boards += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind") == "incident.board"]
        self.assertEqual([(b["cause"], b["instance"]) for b in boards], [("supervisor-failed", "tm-self-1")])



class PostmortemBoardMaster(BoardMasterCase):
    """SUP-17: SUP_PM_BM=llm: a roll-up waiting at `facts` gets its own Board Master wake (reason postmortem) ahead of the
    board's digest; its end is counted by the Board Master's liveness."""

    def tick(self, minutes, **kw):
        self.now = self.t0 + timedelta(minutes=minutes)
        stream = self.home / f"runtime/logs/{self.r1}.jsonl"
        os.utime(stream, (self.now.timestamp(), self.now.timestamp()))
        self.out.truncate(0)
        self.out.seek(0)
        return self.go(conf=WAKE_CONF.format(self.mode) + BM_CONF.format(self.bm) + PM_CONF.format("off", "llm", 5), **kw)

    def test_a_waiting_roll_up_wakes_the_board_master_once_on_its_post_mortem(self):
        at = self.now.isoformat(timespec="seconds")
        self.put(f"{PMDIR}/bm-1.json", {"v": 1, "kind": "bm", "id": "bm-1", "covers": ["tm-self-7"], "status": "facts", "facts_at": at,
                                        "sealed_at": None, "recurring": [], "suggestions": [], "proposals": [], "metrics": {},
                                        "judgment": None, "index": {"causes": [], "outcomes": [], "period": [at, at]}})
        self.tick(0)
        [launch] = self.bms()
        prompt = launch.prompt_file.read_text()
        self.assertIn("reason: postmortem", prompt)
        self.assertIn("## Post-mortem\nThe roll-up bm-1", prompt)
        self.assertNotIn("## The board", prompt)
        self.tick(1)
        self.assertEqual(len(self.bms()), 1)       # running: no other wake
        self.finish_bm(rc=1, error=True)
        self.tick(2)
        self.assertEqual(len(self.bms()), 2)       # its second try
        self.assertIn("reason: postmortem", self.bms()[1].prompt_file.read_text())
        self.finish_bm(rc=1, error=True)
        self.tick(3)
        d = json.loads((self.home / PMDIR / "bm-1.json").read_text())
        self.assertEqual((d["status"], d["sealed_why"]), ("facts-only", "2 wakes without a judgment"))
        self.assertEqual(self.state()["failures"], 2)


class BoardMasterBriefPostmortems(BoardMasterCase):
    """SUP-17: the Board Master's brief lists the sealed task-master reports no roll-up covers yet, one line each."""

    def test_the_brief_names_the_reports_waiting_for_a_roll_up(self):
        at = (self.now - timedelta(hours=1)).isoformat(timespec="seconds")
        for n, covered in ((7, False), (8, True)):
            self.put(f"{PMDIR}/tm-self-{n}.json", {"v": 1, "kind": "tm", "id": f"tm-self-{n}", "instance": f"tm-self-{n}",
                                                   "status": "facts-only", "facts_at": at, "sealed_at": at, "slots": [],
                                                   "metrics": {"cards": 5, "landed": 5, "episodes": 0}, "findings": [], "judgment": None,
                                                   "index": {"causes": [], "outcomes": ["landed"], "period": [at, at]}})
        self.put(f"{PMDIR}/bm-1.json", {"v": 1, "kind": "bm", "id": "bm-1", "covers": ["tm-self-8"], "status": "facts-only",
                                        "facts_at": at, "sealed_at": at, "index": {"causes": [], "outcomes": [], "period": [at, at]}})
        self.tick(0)
        [launch] = self.bms()
        prompt = launch.prompt_file.read_text()
        self.assertIn("Post-mortems not rolled up yet: 1 of the 5 a roll-up takes\n- tm-self-7 facts-only sealed ", prompt)
        self.assertNotIn("- tm-self-8 ", prompt)


if __name__ == "__main__":
    unittest.main()

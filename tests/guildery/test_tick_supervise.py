"""Step 3''' supervise (SUP-2, design § 12): right after `cards`, the live orchestrated cards classified (Supervision.scan),
their episodes opened and closed, one incident.card v2 written per closed episode, never one per tick. The Beat fixture of
test_heartbeat (a throwaway home); the journals, the runs and their files are written by hand, the clock injected."""
import json
import os
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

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
            json.dumps({"at": self.t0.isoformat(), "by": "tick", "verb": "resume", "card": "d1", "run": "R1"}) + "\n")
        self.at(30)
        self.touch(self.now)
        self.go()
        [i] = self.incidents()
        self.assertEqual((i["outcome"], [r["act"] for r in i["remedies"]]), ("moved", ["resume"]))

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

    def test_a_dry_run_writes_no_registry(self):
        self.armed()
        self.go(dry=True)
        self.assertFalse((self.home / "runtime/supervision/tm").exists())

    def test_the_step_line_says_the_wake_is_off(self):
        self.armed()
        self.go(dry=True)
        [line] = self.lines()
        self.assertTrue(line.endswith(", wake off"), line)


if __name__ == "__main__":
    unittest.main()

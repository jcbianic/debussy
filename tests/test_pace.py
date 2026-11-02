"""The header's selector Pause · Lecture · Avance rapide (proposal 2026-11-02-d1): bin/console's
POST /api/pause {pace} writes operating/PAUSE and operating/budget.json in one gesture
(set_pace), state()'s pace says where it stands, each switch is a « pace » event; « on » stays
the plain switch of État and Réglages › Marche."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from tests.support import load_script, tmp_home

CONSOLE = load_script("console")


class Pace(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        h = self.home
        for g, v in (("PAUSE", h / "operating/PAUSE"), ("HARDSTOP", h / "runtime/quota.hardstop"),
                     ("BUDGET", h / "operating/budget.json"), ("RUNTIME", h / "runtime"),
                     ("INBOX", h / "bridge/inbox"), ("LOG", h / "memory/log")):
            p = mock.patch.object(CONSOLE, g, v)
            p.start()
            self.addCleanup(p.stop)
        for g in ("wake",):
            p = mock.patch.object(CONSOLE, g, lambda: None)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(CONSOLE.STATE, "bump", lambda: None)
        p.start()
        self.addCleanup(p.stop)
        self.now = datetime.now(timezone.utc)
        self.week_reset = (self.now + timedelta(days=3)).replace(microsecond=0)
        self.five_reset = (self.now + timedelta(hours=2)).replace(microsecond=0)
        (h / "runtime/usage.json").write_text(json.dumps({
            "seven_day": {"utilization": 40, "resets_at": self.week_reset.isoformat()},
            "five_hour": {"utilization": 10, "resets_at": self.five_reset.isoformat()}}))

    def pace(self, p: str) -> dict:
        return CONSOLE.act("/api/pause", {"pace": p})

    def doc(self) -> dict:
        return json.loads(CONSOLE.BUDGET.read_text())

    def events(self) -> list:
        return [json.loads(line) for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for line in f.read_text().splitlines() if '"pace"' in line]

    def inbox(self) -> list:
        return sorted((self.home / "bridge/inbox").glob("*.md"))

    def test_play_by_default(self):
        self.assertEqual(CONSOLE.pace(), "play")

    def test_pause_writes_the_file_and_keeps_the_budget(self):
        self.assertEqual(self.pace("ff")["pace"], "ff")
        before = self.doc()
        self.assertEqual(self.pace("pause"), {"paused": True, "pace": "pause"})
        self.assertTrue(CONSOLE.PAUSE.read_text().startswith("paused by Director via console "))
        self.assertEqual(self.doc(), before, "pause leaves budget.json as it was")

    def test_fast_forward_burns_both_levels_until_their_reset(self):
        CONSOLE.PAUSE.write_text("paused\n")
        CONSOLE.HARDSTOP.write_text("hard stop\n")
        self.assertEqual(self.pace("ff"), {"paused": False, "pace": "ff"})
        self.assertFalse(CONSOLE.PAUSE.exists())
        self.assertFalse(CONSOLE.HARDSTOP.exists())
        d = self.doc()
        self.assertEqual((d["week"]["mode"], d["five_hour"]["mode"]), ("burn", "burn"))
        self.assertEqual(CONSOLE.parse_ts(d["week"]["until"]), self.week_reset)
        self.assertEqual(CONSOLE.parse_ts(d["five_hour"]["until"]), self.five_reset)
        self.assertEqual(len(self.inbox()), 1, "the governor gets the instruction")
        self.assertIn("burn", self.inbox()[0].read_text())

    def test_fast_forward_keeps_the_deadlines_in_force(self):
        week_until = (self.now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        CONSOLE.BUDGET.write_text(json.dumps({"week": {"mode": "frugal", "until": week_until, "cap_pct": 80},
                                              "max_workers": 6}))
        self.assertEqual(CONSOLE.pace(), "custom")
        self.pace("ff")
        d = self.doc()
        self.assertEqual(d["week"], {"mode": "burn", "until": week_until})
        self.assertEqual(CONSOLE.parse_ts(d["five_hour"]["until"]), self.five_reset)
        self.assertEqual(d["max_workers"], 6)

    def test_fast_forward_twice_writes_once(self):
        self.pace("ff")
        self.pace("ff")
        self.assertEqual(len(self.inbox()), 1)

    def test_play_lifts_the_pause_and_brings_the_budget_back_to_normal(self):
        self.pace("ff")
        self.pace("pause")
        self.assertEqual(self.pace("play"), {"paused": False, "pace": "play"})
        self.assertFalse(CONSOLE.PAUSE.exists())
        self.assertFalse(CONSOLE.BUDGET.exists())
        self.assertEqual(CONSOLE.budget_mode("week"), "normal")
        self.assertEqual(sum("retour au rythme normal" in m.read_text() for m in self.inbox()), 1)

    def test_play_from_normal_tells_nobody(self):
        CONSOLE.PAUSE.write_text("paused\n")
        self.pace("play")
        self.assertEqual(self.inbox(), [])

    def test_each_switch_is_an_event(self):
        for p in ("ff", "pause", "play"):
            self.pace(p)
        self.assertEqual([(e["from"], e["to"]) for e in self.events()],
                         [("play", "ff"), ("ff", "pause"), ("pause", "play")])

    def test_unknown_pace_refused(self):
        with self.assertRaises(ValueError):
            self.pace("rewind")
        self.assertFalse(CONSOLE.PAUSE.exists())
        self.assertEqual(self.events(), [])

    def test_the_plain_switch_still_works(self):
        self.assertEqual(CONSOLE.act("/api/pause", {"on": True}), {"paused": True})
        self.assertEqual(CONSOLE.pace(), "pause")
        self.assertEqual(CONSOLE.act("/api/pause", {"on": False}), {"paused": False})
        self.assertEqual(CONSOLE.pace(), "play")


if __name__ == "__main__":
    unittest.main()

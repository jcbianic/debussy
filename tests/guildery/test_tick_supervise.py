"""Step 3''' supervise (SUP-2, design § 12): right after `cards`, the live orchestrated cards classified (Supervision.scan),
their episodes opened and closed, one incident.card v2 written per closed episode, never one per tick. The Beat fixture of
test_heartbeat (a throwaway home); the journals, the runs and their files are written by hand, the clock injected."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.service.card_journal import CardJournal  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()

"""domain/supervision.py: the deterministic class of an orchestrated card (SUP-1, design § 3, § 5.1-5.2), through its interface.

classify(signals, thresholds, now) is the first matching row of the ladder; the thresholds come from guildery.conf's SUP_*_MIN."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import card_log, supervision  # noqa: E402
from guildery.domain.supervision import InFlight, Signals, Thresholds  # noqa: E402

NOW = datetime(2026, 11, 5, 15, 0, tzinfo=timezone.utc)
TH = Thresholds()


def ago(minutes: float) -> datetime:
    return NOW - timedelta(minutes=minutes)


def iso(minutes: float) -> str:
    return ago(minutes).isoformat(timespec="seconds")


def journal(*lines: dict) -> card_log.Journal:
    """A journal armed orchestrated 3 h ago with a Go 2 h ago, then `lines` (each {kind, ...}, `at` minutes ago in `ago`)."""
    entries = [{"at": iso(180), "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "x", "context": ""},
               {"at": iso(120), "from": "director", "kind": "answer", "verdict": "go"}]
    for line in lines:
        e = dict(line)
        e["at"] = iso(e.pop("ago", 60))
        e.setdefault("from", "director" if e["kind"] == "answer" else "orchestrator")
        entries.append(e)
    return card_log.fold(entries)


def running(activity_min: float, tool_min: float | None = None, **kw) -> Signals:
    return Signals(card="c1", journal=kw.pop("journal", journal()), run_id="R1", run_status="running", run_started_at=ago(90),
                   activity_at=ago(activity_min),
                   in_flight=InFlight("Bash", ago(tool_min), "toolu_1") if tool_min is not None else None, **kw)


def cls(sig: Signals) -> str:
    return supervision.classify(sig, TH, NOW).cls


class ClassifyRunTest(unittest.TestCase):
    def test_silent_for_25_min_with_nothing_in_flight_is_run_silent(self):
        c = supervision.classify(running(25), TH, NOW)
        self.assertEqual((c.card, c.cls, c.judgment), ("c1", "run-silent", True))

    def test_a_tool_in_flight_for_30_min_keeps_a_silent_run_moving(self):
        self.assertEqual(cls(running(25, tool_min=30)), "moving")

    def test_a_tool_in_flight_for_50_min_is_run_silent(self):
        self.assertEqual(cls(running(50, tool_min=50)), "run-silent")

    def test_activity_5_min_ago_is_moving(self):
        c = supervision.classify(running(5), TH, NOW)
        self.assertEqual((c.cls, c.judgment), ("moving", False))

    def test_the_key_of_a_silent_run_is_its_run(self):
        self.assertEqual(supervision.classify(running(25), TH, NOW).key, supervision.classify(running(40), TH, NOW).key)


if __name__ == "__main__":
    unittest.main()

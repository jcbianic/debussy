"""guildery.domain.delivered: the event that says a card was delivered, the new one and the old lander's."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import delivered  # noqa: E402


class IsDelivered(unittest.TestCase):
    def test_the_new_event_and_the_old_ones_count(self):
        for e in ({"kind": "card.delivered", "card": "d1"}, {"kind": "land.ok", "slug": "improve-d1"},
                  {"kind": "land.approved", "landed": True}):
            with self.subTest(e=e):
                self.assertTrue(delivered.is_delivered(e))

    def test_the_other_events_do_not(self):
        for e in ({"kind": "land.refused"}, {"kind": "land.held"}, {"kind": "land.approved", "landed": False},
                  {"kind": "card.ready"}, {"kind": "card.run"}, {}):
            with self.subTest(e=e):
                self.assertFalse(delivered.is_delivered(e))


if __name__ == "__main__":
    unittest.main()

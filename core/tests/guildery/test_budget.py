"""service/budget: the Director's budget instruction written to operating/budget.json, told to the governor, the tick woken; and read back.
A throwaway home, a FakeHost, a recording `post`, a fixed clock: no real tick, no real message."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import budget_order as bo  # noqa: E402
from guildery.repository.host_fake import FakeHost  # noqa: E402
from guildery.service.budget import Budget  # noqa: E402
from guildery.service.switches import Switches  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)


def soon(hours=3):
    return (NOW + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


class _Conf:
    def __init__(self, **kv):
        self._kv = kv

    def get(self, key, default=""):
        return self._kv.get(key, default)


class BudgetTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        self.host, self.said, self.order_of = FakeHost(), [], lambda **kw: bo.parse(*(kw.get(k) for k in ("week", "five_hour", "workers")), kw.get("note", ""), NOW)
        self.budget = Budget(self.home, settings=_Conf(POOL_SET="12", IMPROVE_SET="3"), clock=lambda: NOW,
                             post=lambda text, *, meta: self.said.append((text, meta)) or "console-1",
                             switches=Switches(self.home, host=self.host, clock=lambda: NOW))

    def file(self):
        return self.home / "operating/budget.json"

    def test_the_budget_is_the_v1_file_and_the_governor_gets_the_instruction_then_the_tick_wakes(self):
        self.budget.set(self.order_of(week={"mode": "burn", "until": soon(48)}, five_hour={"mode": "frugal", "until": soon(2), "capPct": 40},
                                      workers=6, note="  go  "))
        doc = json.loads(self.file().read_text())
        self.assertEqual((doc["week"]["mode"], doc["five_hour"], doc["max_workers"], doc["note"], doc["by"]),
                         ("burn", {"mode": "frugal", "until": soon(2), "cap_pct": 40}, 6, "go", "director via console"))
        [(text, meta)] = self.said
        self.assertIn("Consigne budget", text)
        self.assertIn("pool global de 6 sessions", text)
        self.assertEqual(meta, {"budget": "week=burn five_hour=frugal"})
        self.assertEqual(self.host.calls, [("start", "guildery-tick.service")])

    def test_the_pool_of_the_message_is_the_confs_without_max_workers(self):
        self.budget.set(self.order_of(week={"mode": "burn", "until": soon(48)}))
        self.assertIn("pool global de 12 sessions", self.said[0][0])
        self.assertIn("dont 3 réservées", self.said[0][0])

    def test_all_normal_clears_the_file_and_says_the_return_to_normal(self):
        self.budget.set(self.order_of(week={"mode": "burn", "until": soon(20)}))
        self.assertTrue(self.file().exists())
        self.budget.set(self.order_of())
        self.assertFalse(self.file().exists())
        self.assertIn("retour au rythme normal", self.said[-1][0])
        self.assertEqual(len(self.host.calls), 2)

    def test_all_normal_with_no_file_is_no_error(self):
        self.budget.set(self.order_of())
        self.assertFalse(self.file().exists())

    def test_what_is_set_is_read_back_at_the_clock_of_the_reader(self):
        self.assertIsNone(self.budget.read())
        self.budget.set(self.order_of(week={"mode": "burn", "until": soon(48)}, five_hour={"mode": "frugal", "until": soon(2), "capPct": 40}, workers=6, note="go"))
        got = self.budget.read()
        self.assertEqual((got.week.mode, got.week.active, got.five_hour.cap_pct, got.max_workers, got.note), ("burn", True, 40, 6, "go"))
        later = Budget(self.home, clock=lambda: NOW + timedelta(hours=3))   # a reader needs no settings, no post, no switches
        self.assertEqual((later.read().week.active, later.read().five_hour.active), (True, False))

    def test_a_pool_the_conf_does_not_say_is_zero_not_a_crash(self):
        budget = Budget(self.home, settings=_Conf(POOL_SET="n'importe quoi"), clock=lambda: NOW, post=lambda text, *, meta: self.said.append((text, meta)),
                        switches=Switches(self.home, host=self.host, clock=lambda: NOW))
        budget.set(self.order_of(week={"mode": "burn", "until": soon(48)}))
        self.assertIn("pool global de 0 sessions", self.said[0][0])


if __name__ == "__main__":
    unittest.main()

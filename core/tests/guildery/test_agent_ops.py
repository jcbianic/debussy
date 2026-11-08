"""service/agent_ops: the requests of the session module's verbs, validated once (ADR 0013 D1)."""
import sys
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

import pydantic  # noqa: E402

from guildery.service.agent_ops import ListQuery, Start, Stop, Tell  # noqa: E402


class Requests(unittest.TestCase):
    def test_start_takes_finite_non_negative_amounts_a_role_that_is_no_option_and_a_bare_release(self):
        s = Start(role="build-7", budget="3.5", release="release/v1.3", items=("pr-1",))
        self.assertEqual((s.budget, s.release, s.items, s.tools), (3.5, "v1.3", ("pr-1",), None))
        for bad in ({"role": "-x"}, {"role": ""}, {"role": "x", "effort": "huge"}, {"role": "x", "budget": -1},
                    {"role": "x", "alert_usd": "1e3"}, {"role": "x", "budget": float("inf")}, {"role": "x", "colour": "red"}):
            with self.subTest(bad=bad), self.assertRaises(pydantic.ValidationError):
                Start(**bad)

    def test_tell_stop_and_list(self):
        self.assertEqual(Tell(name="card-1", text="hi").awaited, True)
        with self.assertRaises(pydantic.ValidationError):
            Tell(name="card-1", text="  ")
        self.assertEqual(Stop(name="card-1", drain=True).reason, "")
        with self.assertRaises(pydantic.ValidationError):
            ListQuery(limit=-1)


if __name__ == "__main__":
    unittest.main()

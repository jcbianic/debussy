"""departments/ops/cycle-de-vie-carte.md says what the tick does with a stopped orchestrated run: resumed once by a retry that
names it (« Relancer », a supervisor's `retry` or `stop`), never on its own (review 2 Q5, after round 1's SUP-3)."""
import unittest

from tests.support import ROOT


class StoppedRun(unittest.TestCase):
    def setUp(self):
        self.text = " ".join((ROOT / "departments/ops/cycle-de-vie-carte.md").read_text().split())

    def test_a_stopped_run_is_resumed_once_by_a_retry_that_names_it(self):
        self.assertNotIn("un run `stopped` n'est jamais relancé", self.text)
        self.assertIn("un run `stopped` n'est jamais repris tout seul : il l'est une fois par un `.retry` qui le nomme "
                      "(« Relancer », le `retry` ou le `stop` d'un superviseur)", self.text)


if __name__ == "__main__":
    unittest.main()

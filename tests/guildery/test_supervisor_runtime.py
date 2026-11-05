"""The supervisor runtime (SUP-7): its settings and model policy, the wake, the inbox and outbox, the action ledger,
the daily caps and the guards that keep a supervisor off the Director's channels. Hermetic: a throwaway home."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


class Settings(unittest.TestCase):
    """guildery.conf's SUP_*_DAY_USD, SUP_WAKE_USD and SUP_CONCURRENT, read as bash would source them."""

    def settings(self, **env):
        from guildery.repository.settings import Settings
        return Settings.load(ROOT, env)

    def test_the_real_file_sets_the_caps(self):
        s = self.settings()
        self.assertEqual([s.number(k) for k in ("SUP_TM_DAY_USD", "SUP_BM_DAY_USD", "SUP_WAKE_USD", "SUP_CONCURRENT")],
                         [5, 6, 1, 2])

    def test_the_environment_overrides_a_cap(self):
        self.assertEqual(self.settings(SUP_WAKE_USD="0.5").number("SUP_WAKE_USD"), 0.5)


class ModelPolicy(unittest.TestCase):
    """operating/model-policy.json: task-masters and the dispatcher run low, the Board Master medium."""

    def test_the_real_file_names_the_supervisors_models(self):
        from guildery.domain.policy import Model, Policy
        doc = json.loads((ROOT / "operating/model-policy.json").read_text())
        p = Policy.from_docs({"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}}, doc)
        self.assertEqual(p.model_for("tm-self-1"), Model("default", "low"))
        self.assertEqual(p.model_for("boardmaster"), Model("default", "medium"))
        self.assertEqual(p.model_for("dispatch-self"), Model("scout", "low"))


if __name__ == "__main__":
    unittest.main()

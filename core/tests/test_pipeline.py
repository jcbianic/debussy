"""core/etc/pipeline.json (proposal 2026-10-05-d26): the release steps bin/tick
runs and the gates a merged release follows, as data. How the file is read (its
fallbacks) is guildery.domain.release_model (next_steps, gate_state), checked by
tests/guildery/test_release_model.py; here, the shipped file itself."""
import json
import os
import sys
import unittest

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.domain.release_model import GATES_ALL  # noqa: E402

PIPELINE = ROOT / "core/etc/pipeline.json"


class TrackedFile(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(PIPELINE.read_text())

    def test_v1_form(self):
        self.assertIsInstance(self.doc, dict)
        self.assertLessEqual(set(self.doc), {"_doc", "release_steps", "gates"})
        for key in ("release_steps", "gates"):
            with self.subTest(key=key):
                v = self.doc[key]
                self.assertIsInstance(v, list)
                self.assertTrue(all(isinstance(x, str) for x in v), v)
                self.assertEqual(len(set(v)), len(v), v)

    def test_each_step_has_its_script_or_is_sync(self):
        for step in self.doc["release_steps"]:
            with self.subTest(step=step):
                if step != "sync":
                    script = ROOT / "bin" / step
                    self.assertTrue(script.is_file() and os.access(script, os.X_OK), f"no executable bin/{step}")

    def test_gates_known_to_the_rules(self):
        self.assertLessEqual(set(self.doc["gates"]), set(GATES_ALL))
        self.assertEqual(self.doc["gates"][:1], ["merged"])


if __name__ == "__main__":
    unittest.main()

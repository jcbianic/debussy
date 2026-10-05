"""operating/pipeline.json (proposal 2026-10-05-d26): the release steps bin/tick
runs and the gates bin/console follows after a merge, as data."""
import json
import os
import unittest
from unittest import mock

from tests.support import ROOT, load_script, tmp_home

PIPELINE = ROOT / "operating/pipeline.json"
CONSOLE = load_script("console")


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

    def test_gates_known_to_the_console(self):
        self.assertLessEqual(set(self.doc["gates"]), set(CONSOLE.GATES_FR))
        self.assertEqual(self.doc["gates"][:1], ["merged"])


class ConsoleGates(unittest.TestCase):
    def setUp(self):
        self.file = tmp_home(self) / "operating/pipeline.json"
        p = mock.patch.object(CONSOLE, "PIPELINE", self.file)
        p.start()
        self.addCleanup(p.stop)

    def gates(self, content: str | None) -> tuple:
        if content is not None:
            self.file.write_text(content)
        return CONSOLE.pipeline_gates()

    def test_listed_gates_in_their_order(self):
        self.assertEqual(self.gates(json.dumps({"gates": ["merged", "published"]})), ("merged", "published"))
        self.assertEqual(self.gates(json.dumps({"release_steps": [], "gates": ["merged"]})), ("merged",))

    def test_absent_or_invalid_file_gives_todays_gates(self):
        today = ("merged", "packages", "published", "live")
        for content in (None, "", "{", "[]", "null", json.dumps({"release_steps": []}),
                        json.dumps({"gates": "merged"}), json.dumps({"gates": []}),
                        json.dumps({"gates": ["packages", "merged"]}), json.dumps({"gates": ["merged", "deployed"]}),
                        json.dumps({"gates": ["merged", "live", "live"]}), json.dumps({"gates": ["merged", ["live"]]})):
            with self.subTest(content=content):
                self.assertEqual(self.gates(content), today)


if __name__ == "__main__":
    unittest.main()

"""bin/debussy switch improve-where [--set local|cloud] (ADR 0013): the cases of `Setting` in tests/guildery/test_sessions_improve_cloud.py
(`guildery improve-where [local|cloud]`), on a throwaway home. One setting, easy to flip: operating/workers.json by hand says the same."""
import io
import json
import sys
import unittest

from tests.support import ROOT, tmp_home

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.api.cli import debussy  # noqa: E402


class Where(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "operating").mkdir(exist_ok=True)

    def put(self, doc):
        (self.home / "operating/workers.json").write_text(json.dumps(doc))

    def doc(self):
        return json.loads((self.home / "operating/workers.json").read_text())

    def cli(self, *args, environ=None):
        out, err = io.StringIO(), io.StringIO()
        code = debussy.main(["switch", "improve-where", *args], home=self.home, environ=environ or {}, out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def test_absent_means_local_and_it_is_flipped_both_ways_keeping_the_rest_of_the_file(self):
        self.assertEqual(self.cli(), (0, "local\n", ""))
        self.put({"pool": 6, "improve": 2, "build": {"where": "cloud"}, "by": "director via console"})
        self.assertEqual(self.cli("--set", "cloud"), (0, "cloud\n", ""))
        doc = self.doc()
        self.assertEqual((doc["improve_where"], doc["pool"], doc["build"], doc["by"]), ("cloud", 6, {"where": "cloud"}, "director via console"))
        self.assertEqual(self.cli(), (0, "cloud\n", ""))   # read back from the file
        self.assertEqual(self.cli("--set", "local"), (0, "local\n", ""))
        self.assertEqual(self.doc()["improve_where"], "local")

    def test_another_value_is_refused_and_the_file_untouched(self):
        self.put({"pool": 6, "improve": 2, "improve_where": "cloud"})
        before = (self.home / "operating/workers.json").read_text()
        code, out, err = self.cli("--set", "Cloud")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("local or cloud", err)
        self.assertEqual((self.home / "operating/workers.json").read_text(), before)

    def test_a_stray_value_in_the_file_reads_local(self):
        self.put({"improve_where": "elsewhere"})
        self.assertEqual(self.cli(), (0, "local\n", ""))

    def test_a_supervisor_s_session_is_refused_3_and_the_file_untouched(self):
        self.put({"improve_where": "local"})
        (self.home / "runtime/sessions").mkdir(parents=True, exist_ok=True)
        (self.home / "runtime/sessions/S-tm.json").write_text(json.dumps({"id": "S-tm", "role": "tm-self-1", "status": "running"}))
        code, out, err = self.cli("--set", "cloud", environ={"GUILDERY_SESSION_ID": "S-tm"})
        self.assertEqual((code, out), (3, ""))
        self.assertIn("debussy switch improve-where", err)
        self.assertEqual(self.doc()["improve_where"], "local")

    def test_the_help_lists_the_option(self):
        code, out, _ = self.cli("--help")
        self.assertEqual(code, 0)
        self.assertIn("--set", out)


if __name__ == "__main__":
    unittest.main()

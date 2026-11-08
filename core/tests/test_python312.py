"""bin/lib/python312: bin/test and bin/land take a Python >= 3.12 from it, never the Command Line Tools' 3.9."""
import subprocess
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[1])


class Python312(unittest.TestCase):
    def test_it_prints_an_interpreter_that_is_at_least_3_12(self):
        r = subprocess.run([str(ROOT / "bin/lib/python312")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        v = subprocess.run([r.stdout.strip(), "-c", "import sys; print(sys.version_info >= (3, 12))"], capture_output=True, text=True)
        self.assertEqual(v.stdout.strip(), "True")

    def test_it_prefers_the_python_version_file_and_warns_once_when_it_falls_back(self):
        want = (ROOT / "core/.python-version").read_text().strip()
        r = subprocess.run([str(ROOT / "bin/lib/python312")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        v = subprocess.run([r.stdout.strip(), "-c", "import sys; print('%d.%d' % sys.version_info[:2])"], capture_output=True, text=True)
        if v.stdout.strip() == want:
            self.assertEqual(r.stderr, "")
        else:  # no such interpreter on this host: a >= 3.12 one, one warning line
            self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)

    def test_bin_test_and_bin_land_use_it_not_the_bare_python3(self):
        self.assertIn("bin/lib/python312", (ROOT / "bin/test").read_text())
        land = (ROOT / "bin/land").read_text()
        # ported: the launcher goes through pyrun, which takes its interpreter from python312
        self.assertTrue("bin/lib/python312" in land or "lib/pyrun" in land)
        self.assertIn("bin/lib/python312", (ROOT / "bin/lib/pyrun").read_text())
        self.assertNotIn("$(python3 -m py_compile", land)


if __name__ == "__main__":
    unittest.main()

"""bin/lib/pyrun: the one launcher of a ported command (bin/<name> → guildery.api.cli.<name>.main(argv, home=…))."""
import subprocess
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[1])
PYRUN = str(ROOT / "bin/lib/pyrun")


class Pyrun(unittest.TestCase):
    def run_it(self, *args):
        return subprocess.run([PYRUN, *args], capture_output=True, text=True, timeout=60)

    def test_it_runs_a_cli_module_under_the_pinned_python_and_returns_its_exit_code(self):
        r = self.run_it("pr_size", "--help")
        self.assertIn(r.returncode, (0, 2), r.stderr)
        self.assertIn("pr-size", r.stdout + r.stderr)

    def test_an_unknown_command_is_an_import_error_not_a_silent_success(self):
        r = self.run_it("no_such_command")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no_such_command", r.stderr)

    def test_without_a_name_it_prints_its_usage(self):
        r = self.run_it()
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage: pyrun", r.stderr)


if __name__ == "__main__":
    unittest.main()

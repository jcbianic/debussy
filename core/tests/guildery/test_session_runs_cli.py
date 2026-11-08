"""api/cli/session_runs: the runner's reports (ADR 0013 D8) parsed and handed to a `runs` object (a stub here), and the
bin/lib/session-runs launcher, a plain entry that never imports typer."""
import ast
import io
import subprocess
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.api.cli import session_runs  # noqa: E402

ENTRY = ROOT / "core/src/guildery/api/cli/session_runs.py"
LAUNCHER = ROOT / "core/bin/lib/session-runs"


class Runs:
    def __init__(self, fail: str = ""):
        self.calls, self.fail = [], fail

    def started(self, run, pid):
        self._call("started", run, pid)

    def ended(self, run, rc, runner_pid):
        self._call("ended", run, rc, runner_pid)

    def cloud_watch(self, run):
        self._call("cloud_watch", run)

    def _call(self, *call):
        if self.fail:
            raise RuntimeError(self.fail)
        self.calls.append(call)


def run(*argv, runs=None):
    err = io.StringIO()
    with redirect_stderr(err):
        rc = session_runs.main(list(argv), home=Path("/nowhere"), environ={}, runs=runs)
    return rc, err.getvalue()


class Entry(unittest.TestCase):
    def test_the_three_reports_reach_the_runs_object(self):
        runs = Runs()
        self.assertEqual(run("started", "r-1", "4242", runs=runs), (0, ""))
        self.assertEqual(run("ended", "r-1", "3", "4242", runs=runs), (0, ""))
        self.assertEqual(run("ended", "r-2", "-15", "77", runs=runs)[0], 0)   # a signal's negative code is a code
        self.assertEqual(run("cloud-watch", "r-3", runs=runs), (0, ""))
        self.assertEqual(runs.calls, [("started", "r-1", 4242), ("ended", "r-1", 3, 4242), ("ended", "r-2", -15, 77),
                                      ("cloud_watch", "r-3")])

    def test_invalid_arguments_are_2_and_reach_nothing(self):
        runs = Runs()
        for argv in [(), ("nope", "r"), ("started", "r"), ("started", "r", "x"), ("started", "r", "0"), ("ended", "r", "1"),
                     ("ended", "r", "1", "-3"), ("cloud-watch",), ("cloud-watch", "r", "extra"), ("started", "", "12")]:
            rc, err = run(*argv, runs=runs)
            self.assertEqual(rc, 2, argv)
            self.assertIn("usage: session-runs", err)
        self.assertEqual(runs.calls, [])

    def test_a_failing_service_is_1_in_one_line(self):
        rc, err = run("ended", "r-1", "0", "12", runs=Runs(fail="no such run"))
        self.assertEqual(rc, 1)
        self.assertEqual(err.strip(), "session-runs ended r-1: no such run")

    def test_without_the_service_it_is_1_with_a_clear_line(self):
        from unittest import mock
        with mock.patch.dict(sys.modules, {"guildery.service.session_runs": None}):   # an import of it fails
            rc, err = run("started", "r-1", "12")
        self.assertEqual(rc, 1)
        self.assertIn("service/session_runs.py is not there", err)

    def test_no_typer_is_imported(self):
        names = {a.name for n in ast.walk(ast.parse(ENTRY.read_text())) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module or "" for n in ast.walk(ast.parse(ENTRY.read_text())) if isinstance(n, ast.ImportFrom)}
        self.assertFalse(any(x.split(".")[0] == "typer" for x in names), names)


class Launcher(unittest.TestCase):
    def test_the_launcher_runs_the_entry_and_returns_its_code(self):
        self.assertTrue(LAUNCHER.stat().st_mode & 0o111)
        p = subprocess.run([str(LAUNCHER), "nope"], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("usage: session-runs", p.stderr)


if __name__ == "__main__":
    unittest.main()

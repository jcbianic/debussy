"""data_move: an instance's data goes under instance/<id>/data/, a link left at the old path."""
import fcntl
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.api.cli import data_move as cli  # noqa: E402
from guildery.service.data_move import DataMove  # noqa: E402


class Move(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        (self.home / "instance/acme").mkdir(parents=True)
        (self.home / "instance/acme/instance.conf").write_text("")
        (self.home / "runtime/sessions").mkdir(parents=True)
        (self.home / "runtime/sessions/s.json").write_text("{}")
        (self.home / "memory/log/events").mkdir(parents=True)
        (self.home / "memory/log/events/d.jsonl").write_text("{}\n")
        (self.home / "docs/adr").mkdir(parents=True)   # tracked, not data: stays
        (self.home / "operating").mkdir()
        (self.home / "operating/PAUSE").write_text("")        # a flag file: stays
        self.mover = DataMove(self.home, self.home / "instance/acme")

    def test_the_plan_touches_nothing(self):
        actions = {s.rel: s.action for s in self.mover.plan()}
        self.assertEqual((actions["runtime"], actions["memory/log"], actions["state"]), ("move", "move", "absent"))
        self.assertFalse((self.home / "instance/acme/data").exists())
        self.assertFalse((self.home / "runtime").is_symlink())

    def test_apply_moves_the_folders_and_leaves_relative_links(self):
        r = self.mover.apply()
        self.assertEqual(r.code, 0)
        data = self.home / "instance/acme/data"
        self.assertEqual((data / "runtime/sessions/s.json").read_text(), "{}")
        self.assertEqual((self.home / "runtime/sessions/s.json").read_text(), "{}")   # through the link
        self.assertTrue((self.home / "runtime").is_symlink())
        self.assertEqual(os.readlink(self.home / "runtime"), "instance/acme/data/runtime")
        self.assertEqual(os.readlink(self.home / "memory/log"), "../instance/acme/data/memory/log")
        self.assertTrue((self.home / "docs/adr").is_dir() and not (self.home / "docs/adr").is_symlink())
        self.assertTrue((self.home / "operating/PAUSE").is_file() and not (self.home / "operating/PAUSE").is_symlink())

    def test_a_second_run_changes_nothing(self):
        self.mover.apply()
        r = self.mover.apply()
        self.assertEqual((r.code, {s.action for s in r.steps}), (0, {"done", "absent"}))

    def test_a_new_file_in_a_moved_folder_lands_in_the_data(self):
        self.mover.apply()
        (self.home / "runtime/new.json").write_text("1")
        self.assertEqual((self.home / "instance/acme/data/runtime/new.json").read_text(), "1")

    def test_a_non_empty_destination_is_refused_and_nothing_moves(self):
        (self.home / "instance/acme/data/runtime").mkdir(parents=True)
        (self.home / "instance/acme/data/runtime/other").write_text("x")
        r = self.mover.apply()
        self.assertEqual(r.code, 1)
        self.assertFalse((self.home / "memory/log").is_symlink())

    def test_a_running_tick_refuses(self):
        lock = self.home / "runtime/tick.lock"
        lock.write_text("")
        with open(lock, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            r = self.mover.apply()
        self.assertEqual(r.code, 1)
        self.assertFalse((self.home / "runtime").is_symlink())


class Cli(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        (self.home / "instance/acme").mkdir(parents=True)
        (self.home / "runtime").mkdir()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        return cli.main(argv, home=self.home, out=out, err=err), out.getvalue(), err.getvalue()

    def test_no_instance_is_a_usage_error(self):
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("no instance chosen", err)

    def test_dry_run_then_apply(self):
        code, out, _ = self.run_cli("--instance", "acme")
        self.assertEqual(code, 0)
        self.assertIn("dry run", out)
        self.assertFalse((self.home / "runtime").is_symlink())
        code, out, _ = self.run_cli("--instance", "acme", "--apply")
        self.assertEqual(code, 0)
        self.assertTrue((self.home / "runtime").is_symlink())


if __name__ == "__main__":
    unittest.main()

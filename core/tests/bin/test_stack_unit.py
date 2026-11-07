"""bin/stack up runs its deploy as a transient service of its own, whatever shell
starts it (Director 2026-10-18, ask 4ff04b606e: the Node of a deploy is the
environment's, not its starter's): the starter's PATH never reaches the deploy,
and the caller still gets the deploy's message and exit code. systemd-run is the
stand-in of tests/support.py (no real unit); nothing is built: the deploy stops at
its lock, held here."""
import fcntl
import json
import os
import subprocess
import unittest

from tests.support import ROOT, systemd_run_shim, tmp_home

REL = "0.0.0-test"


class StackUpUnit(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "runtime/logs").mkdir(parents=True, exist_ok=True)

    def test_a_refused_deploy_answers_its_caller_from_a_unit_without_the_callers_path(self):
        d = self.home / "runtime/stacks" / REL.replace(".", "-")
        d.mkdir(parents=True)
        lock = open(d / "lock", "w")
        self.addCleanup(lock.close)
        fcntl.flock(lock, fcntl.LOCK_EX)
        manager = {"HOME": os.environ["HOME"], "PATH": "/usr/bin:/bin",
                   "GUILDERY_CACHE": str(self.home / "absent/cache"), "SECRETS_FILE": str(self.home / "absent.env")}
        shim, calls = systemd_run_shim(self, manager)
        # The caller's PATH has its own flock: a deploy run with that PATH would take it.
        caller_bin = self.home / "caller-bin"
        caller_bin.mkdir()
        (caller_bin / "flock").write_text(f'#!/bin/sh\ntouch "{self.home}/caller-flock"\nexit 1\n')
        (caller_bin / "flock").chmod(0o755)
        env = {**os.environ, "GUILDERY_HOME": str(self.home), "PATH": f"{shim}:{caller_bin}:/usr/bin:/bin"}
        r = subprocess.run([str(ROOT / "bin/stack"), "up", REL], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn(f"stack: {REL}: a deploy is already running", r.stderr)
        self.assertFalse((self.home / "caller-flock").exists(), "the deploy ran with its caller's PATH")
        # One unit, waited for; the deploy inside it is not wrapped again.
        [call] = [json.loads(line) for line in calls.read_text().splitlines()]
        self.assertRegex(call["unit"], r"^guildery-stack-up-\d+$")
        self.assertTrue(call["wait"] and not call["scope"], call)


if __name__ == "__main__":
    unittest.main()

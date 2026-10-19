"""bin/stack up runs its deploy as a transient service of its own, whatever shell
starts it (Director 2026-10-18, ask 4ff04b606e: the Node of a deploy is the
environment's, not its starter's): the starter's PATH never reaches the deploy,
and the caller still gets the deploy's message and exit code. Nothing is built:
the deploy stops at its lock, held here."""
import fcntl
import os
import shutil
import subprocess
import unittest

from tests.support import ROOT, tmp_home

REL = "0.0.0-test"


class StackUpUnit(unittest.TestCase):
    def setUp(self):
        if not shutil.which("systemd-run") or subprocess.run(["systemd-run", "--user", "--wait", "--quiet", "--collect", "true"],
                                                             capture_output=True).returncode:
            self.skipTest("no systemd user manager to start a service")
        self.home = tmp_home(self)
        (self.home / "runtime/logs").mkdir(parents=True, exist_ok=True)

    def test_a_refused_deploy_answers_its_caller_from_a_unit_without_the_callers_path(self):
        d = self.home / "runtime/stacks" / REL.replace(".", "-")
        d.mkdir(parents=True)
        lock = open(d / "lock", "w")
        self.addCleanup(lock.close)
        fcntl.flock(lock, fcntl.LOCK_EX)
        # The caller's PATH has its own flock: a deploy run with that PATH would take it.
        shim = self.home / "caller-bin"
        shim.mkdir()
        (shim / "flock").write_text(f'#!/bin/sh\ntouch "{self.home}/caller-flock"\nexit 1\n')
        (shim / "flock").chmod(0o755)
        env = {**os.environ, "GUILDERY_HOME": str(self.home), "PATH": f"{shim}:/usr/bin:/bin"}
        r = subprocess.run([str(ROOT / "bin/stack"), "up", REL], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn(f"stack: {REL}: a deploy is already running", r.stderr)
        self.assertFalse((self.home / "caller-flock").exists(), "the deploy ran with its caller's PATH")


if __name__ == "__main__":
    unittest.main()

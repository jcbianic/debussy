"""bin/verify's kick_worker from a session: the worker it starts outlives that
session's reaper (bin/lib/reap.py), since it runs as a transient service of its
own; its make ci takes 30 min to 2 h, far past the turn that asked for it. And it
takes the Guildery's environment, not the session's (Director 2026-10-18, ask
4ff04b606e): the session's PATH (its Node) and variables stay out, guildery.conf's
exports (its caches off /) are there. systemd-run is the stand-in of
tests/support.py: no real unit, the user manager's environment is the test's."""
import json
import os
import signal
import subprocess
import sys
import time
import unittest
import uuid
from datetime import datetime

from tests.support import ROOT, systemd_run_shim, tmp_home

import reap

# The session's side: load bin/verify as a module (its main() doesn't run), kick, exit.
KICK = """import importlib.machinery, importlib.util, sys
loader = importlib.machinery.SourceFileLoader("verify", sys.argv[1])
m = importlib.util.module_from_spec(importlib.util.spec_from_loader("verify", loader))
loader.exec_module(m)
m.kick_worker()
"""


def proc(pid: int, name: str) -> bytes:
    try:
        with open(f"/proc/{pid}/{name}", "rb") as f:
            return f.read()
    except OSError:
        return b""


@unittest.skipUnless(os.path.exists("/proc/self/environ"), "reads the worker's /proc/<pid>/environ")
class KickedWorker(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.sid = str(uuid.uuid4())
        v = self.home / "runtime/verify"
        for d in ("waiting", "logs"):
            (v / d).mkdir(parents=True, exist_ok=True)
        (self.home / "runtime/logs").mkdir(parents=True, exist_ok=True)
        # A ci-fast the worker holds back (up to 300 s) while a targeted run « waits » for the
        # test Postgres: it stays alive without running anything; its worktree is absent, so
        # once released it answers `stale` and exits.
        holder = subprocess.Popen(["sleep", "600"])
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)
        (v / "waiting" / str(holder.pid)).touch()
        rid = f"{time.time_ns()}-pr1-00000000"
        (v / "queue" / f"{rid}.json").write_text(json.dumps({
            "id": rid, "pr": 1, "branch": "b", "worktree": str(self.home / "absent"), "sha": "0" * 40,
            "mode": "fast", "requester": self.sid, "requested_at": datetime.now().astimezone().isoformat()}))

    def worker(self) -> int:
        slot = self.home / "runtime/verify/slot.lock"
        for _ in range(100):
            text = slot.read_text().strip() if slot.exists() else ""
            if text.isdigit():
                pid = int(text)
                self.addCleanup(lambda: proc(pid, "stat") and os.kill(pid, signal.SIGKILL))
                return pid
            time.sleep(0.1)
        self.fail(f"no worker took the slot: {(self.home / 'runtime/logs/verify.log').read_text()}")

    def test_worker_kicked_from_a_session_survives_its_reaper_with_the_guildery_environment(self):
        # The user manager's environment: what a service starts with, beside its --setenv.
        manager = {"HOME": os.environ["HOME"], "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1",
                   "GUILDERY_CACHE": str(self.home / "cache"), "SECRETS_FILE": str(self.home / "absent.env")}
        shim, calls = systemd_run_shim(self, manager)
        session_path = f"{shim}:{self.home}/session-bin:/usr/bin:/bin"
        env = {**os.environ, "GUILDERY_HOME": str(self.home), "GUILDERY_SESSION_ID": self.sid, "PATH": session_path,
               "GUILDERY_CACHE": str(self.home / "absent/cache"), "SECRETS_FILE": str(self.home / "absent.env")}
        subprocess.run([sys.executable, "-c", KICK, str(ROOT / "bin/verify")], env=env, check=True)
        pid = self.worker()
        [call] = [json.loads(line) for line in calls.read_text().splitlines()]
        self.assertRegex(call["unit"], r"^guildery-verify-worker-\d+$")
        self.assertFalse(call["scope"] or call["wait"], call)   # a service of its own, the kicker not waiting
        environ = dict(e.split(b"=", 1) for e in proc(pid, "environ").split(b"\0") if b"=" in e)
        self.assertNotIn(b"GUILDERY_SESSION_ID", environ)
        self.assertEqual(environ.get(b"PATH"), b"/usr/bin:/bin")
        self.assertEqual(environ.get(b"GUILDERY_HOME"), str(self.home).encode())
        # guildery.conf's caches, from the manager's GUILDERY_CACHE (the session's has no parent:
        # nothing exported there): the unit sources guildery.conf before the worker.
        self.assertEqual(environ.get(b"TMPDIR"), str(self.home / "cache/tmp").encode())
        self.assertEqual(environ.get(b"YARN_CACHE_FOLDER"), str(self.home / "cache/yarn").encode())
        self.assertNotIn(pid, reap.candidates(self.sid, os.getpid()))
        self.assertEqual(reap.reap(self.sid, os.getpid(), grace=1), [])
        self.assertTrue(proc(pid, "stat"))


if __name__ == "__main__":
    unittest.main()

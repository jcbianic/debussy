"""bin/verify's kick_worker from a session: the worker it starts outlives that
session's reaper (bin/lib/reap.py), since it runs in a scope of its own; its
make ci takes 30 min to 2 h, far past the turn that asked for it."""
import json
import os
import signal
import shutil
import subprocess
import sys
import time
import unittest
import uuid
from datetime import datetime

from tests.support import ROOT, tmp_home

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


class KickedWorker(unittest.TestCase):
    def setUp(self):
        if not shutil.which("systemd-run") or subprocess.run(["systemd-run", "--user", "--scope", "--quiet", "--collect", "true"],
                                                             capture_output=True).returncode:
            self.skipTest("no systemd user manager to start a scope")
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

    def test_worker_kicked_from_a_session_survives_its_reaper(self):
        env = {**os.environ, "GUILDERY_HOME": str(self.home), "GUILDERY_SESSION_ID": self.sid,
               "GUILDERY_CACHE": str(self.home / "absent/cache"), "SECRETS_FILE": str(self.home / "absent.env")}
        subprocess.run([sys.executable, "-c", KICK, str(ROOT / "bin/verify")], env=env, check=True)
        pid = self.worker()
        self.assertIn(f"GUILDERY_SESSION_ID={self.sid}".encode(), proc(pid, "environ").split(b"\0"))
        self.assertIn(b"/guildery-verify-worker-", proc(pid, "cgroup"))
        self.assertNotIn(pid, reap.candidates(self.sid, os.getpid()))
        self.assertEqual(reap.reap(self.sid, os.getpid(), grace=1), [])
        self.assertTrue(proc(pid, "stat"))


if __name__ == "__main__":
    unittest.main()

"""bin/lib/reap.py: what a session left running dies at its end (Security,
Director 2026-10-06); what runs in a unit of its own, another session's
processes and the runner's own lineage live on."""
import json
import os
import signal
import subprocess
import time
import unittest
import uuid

from tests.support import tmp_home

import reap


def alive(pid: int) -> bool:
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def proc(pid: int, name: str) -> bytes:
    try:
        with open(f"/proc/{pid}/{name}", "rb") as f:
            return f.read()
    except OSError:
        return b""


@unittest.skipUnless(os.path.exists("/proc/self/cgroup") and hasattr(os, "pidfd_open"),
                     "reap reads /proc and cgroups and signals through pidfds: Linux only (macOS: it kills nothing)")
class Reap(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.sid = str(uuid.uuid4())

    def leave(self, sid: str, cmd: str = "sleep 600") -> int:
        """A fake session's shell that starts `cmd` detached (setsid) and exits:
        the pid it leaves behind, an orphan carrying GUILDERY_SESSION_ID=sid."""
        env = {**os.environ, "GUILDERY_SESSION_ID": sid}
        out = subprocess.run(["bash", "-c", f"setsid {cmd} </dev/null >/dev/null 2>&1 & echo $!"],
                             env=env, capture_output=True, text=True, check=True)
        pid = int(out.stdout)
        self.addCleanup(lambda: alive(pid) and os.kill(pid, signal.SIGKILL))
        for _ in range(50):   # until the final exec has happened
            if not alive(pid) or proc(pid, "cmdline").startswith(b"sleep\0"):
                break
            time.sleep(0.1)
        return pid

    def events(self) -> list[dict]:
        return [json.loads(line) for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for line in f.read_text().splitlines()]

    def test_detached_leftover_is_killed_with_one_event(self):
        pid = self.leave(self.sid)
        killed = reap.reap(self.sid, os.getpid(), "governor", grace=3)
        self.assertEqual([k["pid"] for k in killed], [pid])
        time.sleep(0.2)   # the subreaper collects the orphan
        self.assertFalse(alive(pid))
        [e] = self.events()
        self.assertEqual((e["kind"], e["session"], e["id"], e["role"], e["pid"], e["signal"], e["cmd"]),
                         ("session.reaped", self.sid, self.sid[:8], "governor", pid, "TERM", "sleep 600"))

    def test_term_ignored_gets_kill_after_the_grace(self):
        pid = self.leave(self.sid, "bash -c \"trap '' TERM; exec sleep 600\"")
        [k] = reap.reap(self.sid, os.getpid(), "dept-ops", grace=0.5)
        self.assertEqual((k["pid"], k["signal"]), (pid, "KILL"))
        time.sleep(0.2)
        self.assertFalse(alive(pid))

    def test_other_session_and_no_session_are_spared(self):
        other = self.leave(str(uuid.uuid4()))
        prefix = self.leave(self.sid + "0")   # an id the ended one is a prefix of
        mine = self.leave(self.sid)
        self.assertEqual([k["pid"] for k in reap.reap(self.sid, os.getpid(), grace=3)], [mine])
        self.assertTrue(alive(other) and alive(prefix))
        self.assertEqual([e["pid"] for e in self.events()], [mine])

    def test_runner_descendants_are_spared(self):
        # The watcher, _finish, the reaper itself: children of the runner.
        child = subprocess.Popen(["sleep", "600"], env={**os.environ, "GUILDERY_SESSION_ID": self.sid})
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        self.assertEqual(reap.reap(self.sid, os.getpid(), grace=1), [])
        self.assertIsNone(child.poll())
        self.assertEqual(self.events(), [])

    def test_own_systemd_unit_is_spared(self):
        unit = f"guildery-test-reap-{os.getpid()}"
        pid = self.leave(self.sid, f"systemd-run --user --scope --quiet --collect --unit={unit} sleep 600")
        if unit.encode() not in proc(pid, "cgroup"):   # systemd-run execs sleep once the scope holds it
            self.skipTest("no systemd user manager to start a scope")
        mine = self.leave(self.sid)
        self.assertEqual([k["pid"] for k in reap.reap(self.sid, os.getpid(), grace=3)], [mine])
        self.assertTrue(alive(pid))

    def test_unreadable_runner_cgroup_kills_nothing(self):
        pid = self.leave(self.sid)
        self.assertEqual(reap.reap(self.sid, 2 ** 22 + 7, grace=1), [])   # no such runner
        self.assertTrue(alive(pid))


if __name__ == "__main__":
    unittest.main()

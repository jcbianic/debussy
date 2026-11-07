"""bin/guildery send (proposal 2026-10-07-d12): without --thread only the
governor's mailbox, the only one read, takes a message; any other agent is
refused (exit 2) and nothing is written, so no message is lost in an orphan
mailbox. --thread reaches the governor through the inbox.
The signature (improve-2026-10-17-g2): a send from inside a session, its
GUILDERY_SESSION_ID only in an ancestor (omp's eval kernel) or its record
missing, is never `from: director`; from outside any session it is. Every send
runs as an orphan (outside_sessions), so the session running bin/test, if any,
is never its ancestor."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from tests.support import ROOT, tmp_home

GUILDERY = str(ROOT / "bin/guildery")


def outside_sessions(argv: list[str], env: dict) -> subprocess.CompletedProcess:
    """argv run as an orphan, adopted by init (or the nearest subreaper) once its
    first parent is gone, under an sh started with `env`: bin/guildery's walk up its
    ancestors meets no process of the caller's tree, whatever session runs bin/test."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        r, w = os.pipe()
        mid = os.fork()
        if mid == 0:   # the first parent: forks the orphan and leaves at once
            try:
                me = os.getpid()
                if os.fork() == 0:
                    while os.getppid() == me:   # adopted: no ancestor of this tree left
                        time.sleep(0.002)
                    os.dup2(os.open(os.devnull, os.O_RDONLY), 0)
                    os.dup2(out.fileno(), 1)
                    os.dup2(err.fileno(), 2)
                    os.dup2(w, 3) if w != 3 else os.set_inheritable(3, True)
                    os.execve("/bin/sh", ["sh", "-c", '"$@"; echo $? >&3', "sh", *argv], env)
            finally:
                os._exit(0)
        os.waitpid(mid, 0)
        os.close(w)
        with os.fdopen(r) as f:
            rc = f.read().strip()
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(argv, int(rc) if rc else -1, out.read().decode(), err.read().decode())


class Send(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "departments/roster.json").write_text(json.dumps({"departments": [{"id": "ops"}, {"id": "product"}]}))
        self.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(self.home), "GUILDERY_CACHE": str(self.home / "absent/cache"),
            "SECRETS_FILE": str(self.home / "absent.env")}

    def send(self, *args):
        return outside_sessions([GUILDERY, "send", *args], self.env)

    def test_other_agent_without_thread_refused(self):
        r = self.send("ops", "les idées A/B sont validées")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertIn("refused: nobody reads ops's mailbox", r.stderr)
        self.assertIn("--thread", r.stderr)
        self.assertIn("guildery tell", r.stderr)
        self.assertFalse((self.home / "runtime/mailboxes/ops").exists())
        self.assertEqual(list((self.home / "bridge/inbox").glob("*.md")), [])

    def test_governor_without_thread_dropped(self):
        r = self.send("governor", "budget relu")
        self.assertEqual(r.returncode, 0, r.stderr)
        [f] = (self.home / "runtime/mailboxes/governor").glob("*.md")
        self.assertEqual(r.stdout.strip(), str(f))
        self.assertTrue(f.read_text().endswith("---\nbudget relu\n"))


class Signature(unittest.TestCase):
    """Who a send says it is from, on both paths: the governor's mailbox and --thread."""
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "runtime/sessions/sec1.json").write_text(json.dumps({"id": "sec1", "role": "build-1"}))
        self.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(self.home), "GUILDERY_CACHE": str(self.home / "absent/cache"),
            "SECRETS_FILE": str(self.home / "absent.env")}

    def froms(self, run) -> tuple[str, str]:
        """`from:` of a send to the governor and of one to the governor --thread, both made by run(argv)."""
        got = []
        for args in (["governor", "relu"], ["governor", "--thread", "proposal-x", "à relire"]):
            r = run([GUILDERY, "send", *args])
            self.assertEqual(r.returncode, 0, r.stderr)
            [line] = [x for x in Path(r.stdout.strip()).read_text().splitlines() if x.startswith("from: ")]
            got.append(line.removeprefix("from: "))
        return tuple(got)

    def from_eval_kernel(self, sid: str):
        """A Python child without GUILDERY_SESSION_ID under a process carrying it: omp's eval
        kernel under its omp (Release Manager 1b32c9e8, 17/10, three mails signed « director »)."""
        child = ("import os, subprocess, sys; env = {k: v for k, v in os.environ.items() if k != 'GUILDERY_SESSION_ID'};"
                 "sys.exit(subprocess.run(sys.argv[1:], env=env).returncode)")
        return lambda argv: outside_sessions([sys.executable, "-c", child, *argv], self.env | {"GUILDERY_SESSION_ID": sid})

    def test_the_eval_kernel_signs_as_its_session(self):
        self.assertEqual(self.froms(self.from_eval_kernel("sec1")), ("sec1", "sec1"))

    def test_a_session_without_its_record_signs_its_id(self):
        bash_tool = lambda argv: outside_sessions(argv, self.env | {"GUILDERY_SESSION_ID": "ghost"})
        self.assertEqual(self.froms(bash_tool), ("ghost", "ghost"))
        self.assertEqual(self.froms(self.from_eval_kernel("ghost")), ("ghost", "ghost"))

    def test_outside_any_session_the_director_signs(self):
        self.assertEqual(self.froms(lambda argv: outside_sessions(argv, self.env)), ("director", "director"))
        self.assertEqual(self.froms(lambda argv: outside_sessions(argv, self.env | {"GUILDERY_SESSION_ID": ""})),
                         ("director", "director"))


if __name__ == "__main__":
    unittest.main()

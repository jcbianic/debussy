"""bin/debussy mail send (the cases of tests/bin/test_guildery_send.py, ADR 0013; proposal 2026-10-07-d12): without --thread only the
governor's mailbox, the only one read, takes a message; any other agent is
refused (exit 2) and nothing is written, so no message is lost in an orphan
mailbox. --thread still reaches a department through the inbox.
gov-<id> (chantier 3 of AIR, Director 2026-10-08): the governor's permanent
thread with a department, where only it writes, to that department, up to
GOV_THREAD_MAX messages a Paris day.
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

DEBUSSY = str(ROOT / "bin/debussy")


def outside_sessions(argv: list[str], env: dict) -> subprocess.CompletedProcess:
    """argv run as an orphan, adopted by init (or the nearest subreaper) once its
    first parent is gone, under an sh started with `env`: bin/debussy's walk up its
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

    def send(self, to, *rest):
        return outside_sessions([DEBUSSY, "mail", "send", "--to", to, *rest], self.env)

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

    def test_department_with_thread_reaches_inbox(self):
        r = self.send("ops", "--thread", "proposal-x", "à relire")
        self.assertEqual(r.returncode, 0, r.stderr)
        [f] = (self.home / "bridge/inbox").glob("*.md")
        text = f.read_text()
        self.assertIn("\nto: ops\n", text)
        self.assertIn("\nthread: proposal-x\n", text)
        self.assertTrue(text.endswith("---\nà relire\n"))
        self.assertFalse((self.home / "runtime/mailboxes/ops").exists())


class GovThread(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "departments/roster.json").write_text(json.dumps({"departments": [
            {"id": "governor"}, {"id": "security"}, {"id": "tech"}]}))
        for sid, rec in (("gov1", {"role": "governor"}), ("sec1", {"role": "dept-security", "scope": {"dept": "security"}})):
            (self.home / f"runtime/sessions/{sid}.json").write_text(json.dumps({"id": sid, **rec}))
        self.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(self.home), "GUILDERY_CACHE": str(self.home / "absent/cache"),
            "SECRETS_FILE": str(self.home / "absent.env")}
        self.inbox = self.home / "bridge/inbox"

    def send(self, sid, to, *rest):
        return outside_sessions([DEBUSSY, "mail", "send", "--to", to, *rest], self.env | {"GUILDERY_SESSION_ID": sid})

    def test_department_to_department_without_thread_refused(self):
        r = self.send("sec1", "tech", "ton avis sur #12 ?")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("refused: nobody reads tech's mailbox", r.stderr)
        self.assertFalse((self.home / "runtime/mailboxes/tech").exists())
        self.assertEqual(list(self.inbox.glob("*.md")), [])

    def test_governor_asks_in_its_thread(self):
        r = self.send("gov1", "security", "--thread", "gov-security", "relis improve-x")
        self.assertEqual(r.returncode, 0, r.stderr)
        [f] = self.inbox.glob("*.md")
        text = f.read_text()
        for line in ("from: governor", "to: security", "thread: gov-security", "channel: console"):
            self.assertIn(f"\n{line}\n", text)

    def test_only_the_governor_writes_there_to_that_department(self):
        for sid, to, thread in (("sec1", "tech", "gov-tech"), ("gov1", "tech", "gov-security"), ("", "security", "gov-security")):
            with self.subTest(sid=sid, to=to, thread=thread):
                r = self.send(sid, to, "--thread", thread, "à relire")
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("is the governor's thread with", r.stderr)
        self.assertEqual(list(self.inbox.glob("*.md")), [])

    def test_cap_counts_the_paris_day_only(self):
        cap = int(subprocess.run(["bash", "-c", f'. "{ROOT}/guildery.conf"; echo "$GOV_THREAD_MAX"'], env=self.env,
                                 capture_output=True, text=True, check=True).stdout)
        old = os.path.getmtime(self.home) - 3 * 86400
        for i in range(cap):   # three days ago: out of today's count
            p = self.inbox / f"processed/old-{i}.md"
            p.write_text("---\nfrom: governor\nthread: gov-security\n---\nhier\n")
            os.utime(p, (old, old))
        for i in range(cap - 1):
            (self.inbox / f"processed/today-{i}.md").write_text("---\nfrom: governor\nthread: gov-security\n---\naujourd'hui\n")
        r = self.send("gov1", "security", "--thread", "gov-security", "la dernière du jour")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.send("gov1", "security", "--thread", "gov-security", "une de trop")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn(f"refused: {cap} agent messages in gov-security today (Paris) since the Director's last one (GOV_THREAD_MAX)", r.stderr)
        self.assertEqual(len(list(self.inbox.glob("*.md"))), 1)


class Signature(unittest.TestCase):
    """Who a send says it is from, on both paths: the governor's mailbox and --thread."""
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "departments/roster.json").write_text(json.dumps({"departments": [{"id": "ops"}, {"id": "security"}]}))
        (self.home / "runtime/sessions/sec1.json").write_text(json.dumps({"id": "sec1", "role": "dept-security",
                                                                          "scope": {"dept": "security"}}))
        self.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(self.home), "GUILDERY_CACHE": str(self.home / "absent/cache"),
            "SECRETS_FILE": str(self.home / "absent.env")}

    def froms(self, run) -> tuple[str, str]:
        """`from:` of a send to the governor and of one to ops --thread, both made by run(argv)."""
        got = []
        for to, *rest in (["governor", "relu"], ["ops", "--thread", "proposal-x", "à relire"]):
            r = run([DEBUSSY, "mail", "send", "--to", to, *rest])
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
        self.assertEqual(self.froms(self.from_eval_kernel("sec1")), ("sec1", "security"))

    def test_a_session_without_its_record_signs_its_id(self):
        bash_tool = lambda argv: outside_sessions(argv, self.env | {"GUILDERY_SESSION_ID": "ghost"})
        self.assertEqual(self.froms(bash_tool), ("ghost", "ghost"))
        self.assertEqual(self.froms(self.from_eval_kernel("ghost")), ("ghost", "ghost"))

    def test_outside_any_session_the_director_signs(self):
        self.assertEqual(self.froms(lambda argv: outside_sessions(argv, self.env)), ("director", "director"))
        self.assertEqual(self.froms(lambda argv: outside_sessions(argv, self.env | {"GUILDERY_SESSION_ID": ""})),
                         ("director", "director"))


class Shapes(unittest.TestCase):
    """What `Send` and the command refuse before anything is read or written (exit 2)."""
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "departments/roster.json").write_text(json.dumps({"departments": [{"id": "ops"}]}))
        self.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(self.home), "GUILDERY_CACHE": str(self.home / "absent/cache"),
            "SECRETS_FILE": str(self.home / "absent.env")}

    def send(self, *args):
        return outside_sessions([DEBUSSY, "mail", "send", *args], self.env)

    def test_no_agent_is_a_usage_error(self):
        r = self.send("relu")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(r.stdout, "")

    def test_a_malformed_thread_or_an_empty_message_is_2_and_writes_nothing(self):
        for args in (("--to", "ops", "--thread", "no thread", "x"), ("--to", "ops", "--thread", "proposal-x")):
            with self.subTest(args=args):
                r = self.send(*args)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertTrue(r.stderr.strip())
        self.assertEqual(list((self.home / "bridge/inbox").glob("*.md")), [])

    def test_an_unknown_department_is_2(self):
        r = self.send("--to", "nobody", "--thread", "proposal-x", "x")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("unknown agent: nobody", r.stderr)


if __name__ == "__main__":
    unittest.main()

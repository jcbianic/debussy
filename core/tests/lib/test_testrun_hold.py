import fcntl
import json
import os
import shutil
import signal
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path

from tests.support import ROOT
import verify_queue as VQ

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.repository.git import Git  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.pull_requests import Config, PullRequests, Tuning  # noqa: E402


def alive(pid: int) -> bool:
    """Still running: in the process table (/proc, or ps where there is none) and not a zombie."""
    p = VQ._procs().get(pid)
    return p is not None and p[1][:1] != "Z"


class Hold(unittest.TestCase):
    """PullRequests.run_tests (bin/testrun): the command of a testrun holding the Postgres lock is cut past
    the hold cap (proposal 2026-10-27-d5). The lock points into a tmp: never the live lock."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="testrun-hold-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.lock = str(self.tmp / "pg.lock")
        cfg = Config(home=self.tmp, state=self.tmp, product=self.tmp, repo="", release_branch="", runtime=self.tmp / "runtime",
                     logs=self.tmp / "logs", inbox=self.tmp, outbox=self.tmp, auto_paths=(), max_app_loc=0, max_total_loc=0,
                     max_files=0, catalogue=self.tmp, routine_runs=self.tmp,
                     tuning=Tuning(pg_lock=self.lock, kill_grace_s=1, hold_max_s=2))
        self.svc = PullRequests(cfg, github=FakeGithub(), git=Git, store=StateStore(self.tmp), environ=dict(os.environ))
        # run_tests sets SIGTERM/SIGHUP/SIGINT to SIG_IGN on its way out: give them back.
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))

    def run_it(self, script: str, take: bool):
        """(exit code, the recorded run, seconds): `take`: the script goes through pytest's name, so the lock is taken."""
        t0 = time.monotonic()
        code = self.svc.run_tests(["bash", "-c", ("# pytest\n" if take else "") + script], cwd=self.tmp)
        took = time.monotonic() - t0
        [f] = (self.tmp / "runtime/verify/results").glob("*-targeted-*.json")
        run = json.loads(f.read_text())
        f.unlink()
        return code, run, took

    def test_a_locked_command_past_the_cap_is_cut_with_its_tree(self):
        pids = self.tmp / "pids"
        # a child, a grandchild through a subshell, and one that ignores SIGTERM (only SIGKILL ends it)
        code, run, took = self.run_it(
            f"sleep 60 & echo $! >> {pids}; (sleep 60 & echo $! >> {pids}; wait) & "
            f"(trap '' TERM; echo $BASHPID >> {pids}; exec sleep 60) & echo $$ >> {pids}; wait", take=True)
        self.assertEqual(code, 124)
        self.assertEqual((run["status"], run["exit_code"]), ("red", None))
        self.assertIn("plus de 2 s", run["reason"])
        self.assertLess(took, 2 + 1 + 5)   # the cap, the grace, a margin: never the 60 s
        seen = [int(p) for p in pids.read_text().split()]
        self.assertEqual(len(seen), 4)
        end = time.monotonic() + 2   # init reaps the orphans: a zombie or less, soon
        while any(alive(p) for p in seen) and time.monotonic() < end:
            time.sleep(0.05)
        self.assertEqual([p for p in seen if alive(p)], [])
        with open(self.lock, "a") as fd:   # the lock is free again
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_a_locked_run_under_the_cap_keeps_its_exit_code(self):
        code, run, _ = self.run_it("exit 3", take=True)
        self.assertEqual((code, run["status"], run["exit_code"], run["reason"]), (3, "red", 3, None))

    def test_a_command_without_the_lock_is_not_cut(self):
        code, run, took = self.run_it("sleep 3", take=False)
        self.assertEqual((code, run["status"], run["reason"]), (0, "green", None))
        self.assertGreaterEqual(took, 3)

    def test_the_run_is_recorded_for_the_labo_with_its_branch_pr_and_tail(self):
        class Gh(FakeGithub):
            def pr(self, ref, fields):
                return {"number": 4242} if ref == "feat-x" else super().pr(ref, fields)

        class Repo(Git):
            def read(self, *args, strip=True):
                return {"--abbrev-ref": "feat-x", "HEAD": "abcdef0123"}[args[1]] if args[0] == "rev-parse" else ""
        cfg = replace(self.svc._cfg, repo="o/r")
        svc = PullRequests(cfg, github=Gh(), git=Repo, store=StateStore(self.tmp), environ={"GUILDERY_SESSION_ID": "sess-1"})
        self.assertEqual(svc.run_tests(["bash", "-c", "echo boom; exit 2"], cwd=self.tmp), 2)
        [f] = (self.tmp / "runtime/verify/results").glob("*-targeted-abcdef01.json")
        run = json.loads(f.read_text())
        self.assertEqual((run["pr"], run["branch"], run["requester"], run["status"], run["exit_code"]),
                         (4242, "feat-x", "sess-1", "red", 2))
        self.assertEqual((run["mode"], run["locked"], run["failures_tail"]), ("targeted", False, "boom"))
        self.assertEqual(run["command"], "bash -c 'echo boom; exit 2'")

    def test_a_missing_command_is_127_and_not_recorded(self):
        said = []
        svc = PullRequests(self.svc._cfg, github=FakeGithub(), git=Git, store=StateStore(self.tmp), say=lambda *a: said.append(a))
        self.assertEqual(svc.run_tests(["no-such-command-here"], cwd=self.tmp), 127)
        self.assertEqual(said, [("testrun", "no-such-command-here: command not found")])
        self.assertEqual(list((self.tmp / "runtime/verify/results").glob("*")), [])


if __name__ == "__main__":
    unittest.main()

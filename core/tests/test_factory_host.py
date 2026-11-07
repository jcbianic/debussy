"""The Usine's host sessions (bin/lib/factory.py host_sessions): without /proc
(macOS) one ps lists the omp processes and one lsof gives each the session file
it holds open and its cwd; the Usine keeps the instance's sessions only, a
governed one wherever it runs, another one if it works under the home, a
sibling worktree of it (<home>-*) or the product's checkout. A Claude Code
process (its registry ~/.claude/sessions/<pid>.json) is the running
`agent: claude` record's of its session (proposal 2026-10-31-d14)."""
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from tests.support import tmp_home
import factory


def stub(d: Path, name: str, body: str) -> None:
    p = d / name
    p.write_text(f"#!/bin/sh\n{body}\n")
    p.chmod(0o755)


class NoProcHost(unittest.TestCase):
    def setUp(self):
        self.tmp = tmp_home(self)
        self.home, self.product = self.tmp / "guildery", self.tmp / "product"
        for d in (self.home, self.product, self.tmp / "guildery-improve-x", self.tmp / "elsewhere"):
            d.mkdir()
        for p in (mock.patch.object(factory, "PROC", self.tmp / "no-proc"),
                  mock.patch.dict(os.environ, {"PATH": f"{self.tmp / 'stubs'}{os.pathsep}{os.environ['PATH']}"})):
            p.start()
            self.addCleanup(p.stop)
        (self.tmp / "stubs").mkdir()
        self.ps, self.lsof = [], []

    def omp(self, pid: int, sid: str, cwd: Path) -> Path:
        """A live omp agent as ps and lsof show it on macOS, its session file under ~/.omp/agent/sessions/."""
        tr = factory.OMP / "sessions" / "-slug-" / f"2026-10-06T10-00-00-000Z_{sid}.jsonl"
        tr.parent.mkdir(parents=True, exist_ok=True)
        tr.write_text(json.dumps({"type": "session", "id": sid, "cwd": str(cwd)}) + "\n"   # header, read whole lines only
                      + json.dumps({"type": "model_change", "model": "anthropic/claude-sonnet-5-5"}) + "\n" * 2)
        self.ps.append(f"{pid:>6} /opt/homebrew/bin/omp --model claude-sonnet-5-5")
        self.lsof += [f"p{pid}", "fcwd", "tDIR", f"n{cwd}", "ftxt", "tREG", "n/opt/homebrew/bin/omp",
                      "f23", "tREG", f"n{tr}"]
        return tr

    def stubs(self):
        ps = "\n".join(self.ps)
        stub(self.tmp / "stubs", "ps", f'[ "$1" = -A ] || exit 1\ncat <<\'EOF\'\n{ps}\nEOF')
        lsof = "\n".join(self.lsof)
        stub(self.tmp / "stubs", "lsof", f"cat <<'EOF'\n{lsof}\nEOF")

    def test_lsof_gives_session_and_cwd(self):
        tr = self.omp(4242, "sid-a", self.home)
        self.lsof[3] = f"n{self.home / 'sub'}"   # the process's cwd, the session header's cwd aside
        self.stubs()
        self.assertEqual([(pid, t, cwd) for pid, _, t, cwd in factory._omp_processes()],
                         [(4242, tr, str(self.home / "sub"))])

    def test_instance_sessions_only(self):
        self.omp(101, "sid-home", self.home / "bin")
        self.omp(102, "sid-sibling", self.tmp / "guildery-improve-x")
        self.omp(103, "sid-product", self.product)
        self.omp(104, "sid-foreign", self.tmp / "elsewhere")
        self.omp(105, "sid-governed", self.tmp / "elsewhere")
        self.stubs()
        records = [{"id": "g1", "agent": "omp", "session": "sid-governed", "status": "running", "role": "dept-ops"}]
        rows = factory.host_sessions(records, self.home, [self.home, self.product])
        by = {r["session_id"]: r for r in rows}
        self.assertEqual(set(by), {"sid-home", "sid-sibling", "sid-product", "sid-governed"})
        self.assertEqual((by["sid-governed"]["governed"], by["sid-governed"]["role"], by["sid-governed"]["gid"]),
                         (True, "dept-ops", "g1"))
        self.assertEqual(by["sid-home"]["cwd"], str(self.home / "bin"))
        self.assertFalse(by["sid-home"]["governed"])

    def test_claude_process_is_its_records_by_session(self):
        self.stubs()
        sid, again = "5e55102d-0000-4000-8000-000000000001", "5e55102d-0000-4000-8000-000000000002"
        reg = factory.CLAUDE / "sessions" / f"{os.getpid()}.json"   # a live pid: this test's
        reg.parent.mkdir(parents=True, exist_ok=True)
        reg.write_text(json.dumps({"pid": os.getpid(), "sessionId": sid, "cwd": str(self.tmp / "elsewhere"),
                                   "kind": "interactive", "entrypoint": "sdk-cli", "startedAt": 1793493451844}))
        tr = factory.CLAUDE / "projects/-slug-" / f"{sid}.jsonl"
        tr.parent.mkdir(parents=True, exist_ok=True)
        tr.write_text(json.dumps({"type": "assistant", "timestamp": "2026-11-01T00:37:36Z",
                                  "message": {"content": [{"type": "text", "text": "pong"}]}}) + "\n")
        records = [{"id": sid, "agent": "claude", "session": sid, "status": "done", "role": "dept-ops"},
                   {"id": again, "agent": "claude", "session": sid, "status": "running", "role": "dept-ops",
                    "worker": False, "title": "second turn", "resumed_from": sid}]
        [row] = factory.host_sessions(records, self.home, [self.home, self.product])
        self.assertEqual((row["agent"], row["session_id"], row["governed"], row["gid"], row["title"]),
                         ("claude", sid, True, again, "second turn"))
        self.assertEqual(row["last"]["text"], "pong")
        # The resumed run's record id finds its session's transcript.
        factory.RECORDS.mkdir(parents=True, exist_ok=True)
        (factory.RECORDS / f"{again}.json").write_text(json.dumps(records[1]))
        self.assertEqual(factory.transcript(again), tr)


if __name__ == "__main__":
    unittest.main()

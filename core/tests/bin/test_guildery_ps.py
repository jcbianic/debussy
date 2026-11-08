"""bin/guildery ps (proposal 2026-10-23-d2): every record of runtime/sessions read
by a single jq, not one per record. Running records by default, all with -a,
running workers with --workers, sorted by start time; columns cut as before
(id 8, cost 6, title 50, '-' for no scope). A truncated record (a spawn
mid-write) costs only its own line: ps still lists the others and exits 0."""
import json
import os
import subprocess
import unittest

from tests.support import ROOT, tmp_home

GUILDERY = str(ROOT / "bin/guildery")
COLS = (8, 10, 9, 7, 8, 19, 16)


def row(*cols: str) -> str:
    """One line as ps prints it (printf %-Ns per column, the title last)."""
    return " ".join(c.ljust(w) for c, w in zip(cols, COLS)) + " " + cols[-1]


HEADER = row("ID", "ROLE", "STATUS", "MODEL", "COST", "STARTED", "SCOPE", "TITLE")
LONG = "Relire les fiches de runtime/sessions en un seul passage de jq"
RECORDS = {
    "build-a1b2c3d4e5": {"id": "build-a1b2c3d4e5", "role": "build", "status": "running", "model": "opus",
                         "cost_usd": 1.234567, "started_at": "2026-10-20T10:00:00Z",
                         "scope": {"items": ["pr-12", "issue-3"]}, "title": LONG},
    "ops-0001": {"id": "ops-0001", "role": "ops", "status": "done", "model": "sonnet", "cost_usd": 0.5,
                 "started_at": "2026-10-19T08:30:00Z", "scope": {"items": ["pr-7"]}, "title": "fini"},
    "build-w9": {"id": "build-w9", "role": "build-1", "status": "running", "model": "opus", "worker": True,
                 "cost_usd": 3, "started_at": "2026-10-18T07:00:00Z", "scope": {"items": ["issue-40"]},
                 "title": "ouvrier"},
    "gov-77": {"id": "gov-77", "role": "governor", "status": "running", "model": "sonnet",
               "started_at": "2026-10-21T06:00:00Z"},
}
RUNNING_A = row("build-a1", "build", "running", "opus", "1.2345", "2026-10-20T10:00:00", "pr-12,issue-3", LONG[:50])
DONE = row("ops-0001", "ops", "done", "sonnet", "0.5", "2026-10-19T08:30:00", "pr-7", "fini")
WORKER = row("build-w9", "build-1", "running", "opus", "3", "2026-10-18T07:00:00", "issue-40", "ouvrier")
NO_SCOPE = row("gov-77", "governor", "running", "sonnet", "0", "2026-10-21T06:00:00", "-", "")


class Ps(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.sessions = self.home / "runtime/sessions"
        for k, rec in RECORDS.items():
            (self.sessions / f"{k}.json").write_text(json.dumps(rec, indent=2) + "\n")
        self.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_SESSION_ID"} | {
            "GUILDERY_HOME": str(self.home), "GUILDERY_CACHE": str(self.home / "absent/cache"),
            "SECRETS_FILE": str(self.home / "absent.env")}

    def ps(self, *args) -> list[str]:
        r = subprocess.run([GUILDERY, "ps", *args], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.splitlines()

    def test_running_by_start_time(self):
        self.assertEqual(self.ps(), [HEADER, WORKER, RUNNING_A, NO_SCOPE])

    def test_all(self):
        self.assertEqual(self.ps("-a"), [HEADER, WORKER, DONE, RUNNING_A, NO_SCOPE])

    def test_workers(self):
        self.assertEqual(self.ps("--workers"), [HEADER, WORKER])

    def test_truncated_record_skipped(self):
        # Named to sort first and last, so the cut falls both before and after the good records.
        for name in ("aaa-cut", "zzz-cut"):
            (self.sessions / f"{name}.json").write_text('{"id": "%s", "role": "build", "status": "runn' % name)
        self.assertEqual(self.ps("-a"), [HEADER, WORKER, DONE, RUNNING_A, NO_SCOPE])

    def test_no_records(self):
        for f in self.sessions.glob("*.json"):
            f.unlink()
        self.assertEqual(self.ps("-a"), [HEADER])


if __name__ == "__main__":
    unittest.main()

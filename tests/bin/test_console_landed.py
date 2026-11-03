"""bin/console improvements(): a card is « livrée » only once bin/land landed its
improve-<id> branch (a land.ok at or after its run's start), never because other
commits on main touched its files while the branch waited or was abandoned."""
import json
import os
import subprocess
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")
START = "2026-10-08T10:00:00+02:00"


@ice
class CardLanded(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        for g, v in (("HOME", self.home), ("LOG", self.home / "memory/log"),
                     ("THEMES", self.home / "operating/improvement-themes.json")):
            p = mock.patch.object(CONSOLE, g, v)
            p.start()
            self.addCleanup(p.stop)
        (self.home / "memory/log/proposals").mkdir(parents=True, exist_ok=True)
        (self.home / "memory/log/events").mkdir(parents=True, exist_ok=True)
        (self.home / "memory/log/proposals/t.json").write_text(json.dumps(
            {"framed_at": "2026-10-08", "source": "director",
             "proposals": [{"id": "x", "title": "x", "files": ["bin/foo"]}]}))
        # main touches the card's file after the run started: another card's commit.
        env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="t",
                   GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                   GIT_AUTHOR_DATE="2026-10-08T12:00:00+02:00", GIT_COMMITTER_DATE="2026-10-08T12:00:00+02:00")
        (self.home / "bin").mkdir(exist_ok=True)
        (self.home / "bin/foo").write_text("other card\n")
        for args in (["init", "-q", "-b", "main"], ["add", "bin/foo"], ["commit", "-qm", "other card"]):
            subprocess.run(["git", "-C", str(self.home), *args], check=True, env=env, capture_output=True)

    def stage(self, rid: str, land_ok_ts: str | None = None) -> str:
        if land_ok_ts:
            (self.home / f"memory/log/events/{rid}.jsonl").write_text(
                json.dumps({"ts": land_ok_ts, "kind": "land.ok", "slug": "improve-x"}) + "\n")
        run = {"id": rid, "role": "improve-x", "status": "done", "started_at": START,
               "ended_at": "2026-10-08T10:30:00+02:00"}
        [card] = [c for c in CONSOLE.improvements([], [run]) if c["id"] == "x"]
        return card["stage"]

    def test_a_branch_not_landed_is_not_delivered_whatever_touches_its_files(self):
        self.assertEqual(self.stage("r-waiting"), "building")

    def test_its_land_ok_after_the_run_started_delivers_it(self):
        self.assertEqual(self.stage("r-landed", "2026-10-08T11:00:00+02:00"), "landed")

    def test_a_land_ok_of_an_earlier_run_does_not_count(self):
        self.assertEqual(self.stage("r-rerun", "2026-10-08T09:00:00+02:00"), "building")


if __name__ == "__main__":
    unittest.main()

"""bin/instance-request (proposal 2026-10-06-d34): an instance asks the engine
for a change as one labelled issue on ENGINE_REPO, and nothing else goes
upstream. A throwaway instance home (the script, guildery.conf,
operating/modules.json, an `upstream` remote that is an empty bare repository,
instance/instance.conf naming « Mauricio ») runs it behind a gh shim that logs
every call: no label or issue ever reaches GitHub."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import ROOT, ice

GH = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["GH_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1:3] == ["issue", "create"]:
    print("Creating issue in somewhere\\n\\nhttps://github.com/owner/engine/issues/42")
"""


@ice
class InstanceRequest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        stubs = self.tmp / "stubs"
        stubs.mkdir()
        (stubs / "gh").write_text(GH)
        (stubs / "gh").chmod(0o755)
        self.log = self.tmp / "gh.log"
        drop = ("GUILDERY_HOME", "GUILDERY_INSTANCE_CONF", "INSTANCE_NAME", "ENGINE_REPO")
        self.env = {k: v for k, v in os.environ.items() if k not in drop}
        self.env.update(PATH=f"{stubs}:{os.environ['PATH']}", GH_LOG=str(self.log),
                        PYTHONPATH=str(ROOT / "src"), GUILDERY_CACHE=str(self.tmp / "absent/cache"), SECRETS_FILE=str(self.tmp / "absent.env"),
                        GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.invalid",
                        GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.invalid")

        self.home = self.tmp / "mauricio"
        for rel in (*("bin/instance-request", "guildery.conf", "operating/modules.json"), "bin/lib/pyrun", "bin/lib/python312"): # the launcher and what it runs through
            (self.home / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, self.home / rel)
        self.upstream = self.tmp / "engine.git"
        self.git(self.tmp, "init", "-q", "--bare", str(self.upstream))
        self.git(self.home, "init", "-q", "-b", "main")
        self.git(self.home, "add", ".")
        self.git(self.home, "commit", "-q", "-m", "engine")
        self.engine_commit = self.git(self.home, "rev-parse", "HEAD")
        self.git(self.home, "remote", "add", "upstream", str(self.upstream))
        self.git(self.home, "update-ref", "refs/remotes/upstream/main", "HEAD")
        (self.home / "instance").mkdir()
        self.set_name("Mauricio")
        self.engine_repo = subprocess.run(["bash", "-c", f'. "{self.home}/guildery.conf"; printf %s "$ENGINE_REPO"'],
                                          capture_output=True, text=True, env=self.env, check=True).stdout
        self.assertRegex(self.engine_repo, r"^[\w.-]+/[\w.-]+$")

    def git(self, cwd: Path, *args) -> str:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                              env=self.env, check=True).stdout.strip()

    def set_name(self, name: str):
        (self.home / "instance/instance.conf").write_text(f'INSTANCE_NAME="{name}"\n')

    def run_script(self, *args) -> subprocess.CompletedProcess:
        return subprocess.run([str(self.home / "bin/instance-request"), *args], capture_output=True, text=True,
                              env=self.env, cwd=self.home, timeout=60)

    def gh_calls(self) -> list:
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def events(self) -> list:
        return [json.loads(line) for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for line in f.read_text().splitlines()]

    def assert_refused(self, *args):
        r = self.run_script("--title", "Badgeuse", *args)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(self.gh_calls(), [])
        self.assertFalse((self.home / "memory/log/events").exists())

    def test_one_labelled_issue_on_the_engine_repo_and_nothing_else(self):
        text = self.tmp / "body.md"
        text.write_text("Pointer les heures depuis le Mac.\n")
        r = self.run_script("--title", "Badgeuse", "--body-file", str(text),
                            "--scope", "module:gestion-horaires", "--card", "2026-10-06-c12")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "https://github.com/owner/engine/issues/42")

        calls = self.gh_calls()
        self.assertEqual([c[:2] for c in calls], [["label", "create"], ["label", "create"], ["issue", "create"]])
        for c in calls:
            self.assertEqual(c[c.index("-R") + 1], self.engine_repo, c)
        self.assertEqual([calls[0][2], calls[1][2]], ["demande-instance", "instance:mauricio"])
        issue = calls[2]
        self.assertEqual(issue[issue.index("--title") + 1], "[Mauricio] Badgeuse")
        labels = [issue[i + 1] for i, a in enumerate(issue) if a == "--label"]
        self.assertEqual(sorted(x for v in labels for x in v.split(",")), ["demande-instance", "instance:mauricio"])
        body = issue[issue.index("--body") + 1]
        for part in ("Pointer les heures depuis le Mac.", "module:gestion-horaires", "2026-10-06-c12", self.engine_commit):
            self.assertIn(part, body)

        self.assertEqual([{k: e[k] for k in ("kind", "instance", "repo", "number", "scope")} for e in self.events()],
                         [{"kind": "instance.request", "instance": "Mauricio", "repo": self.engine_repo,
                           "number": 42, "scope": "module:gestion-horaires"}])
        self.assertEqual(self.git(self.upstream, "for-each-ref"), "")   # nothing pushed upstream

    def test_refused_in_the_mother_without_upstream(self):
        self.git(self.home, "remote", "remove", "upstream")
        self.assert_refused()

    def test_refused_without_an_instance_name(self):
        self.set_name("")
        self.assert_refused()

    def test_refused_with_an_unknown_scope(self):
        self.assert_refused("--scope", "module:absent")
        self.assert_refused("--scope", "engine")


if __name__ == "__main__":
    unittest.main()

"""bin/publish (improve-2026-10-08-d22): a release merged into main is published
by script (ship.sh --skip-vps) only when every rule holds; anything else is
refused with every reason. Real git repositories in a temp dir stand for
origin and INKLYNE_DIR; gh is stubbed and ship.sh is a stub committed in the
fake product that records how it was called: nothing reaches GitHub, the
registry or a VPS, and no secret is read."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from tests.support import load_script, tmp_home
sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[1]) / "core/src"))
from guildery.repository.github_fake import FakeGithub  # noqa: E402

P = load_script("publish")

V, PR = "1.3.14", 2400
LEDGER = "docs/architecture/metrics-history.md"
SHIP = """#!/bin/sh
{ echo "argv=$*"; echo "skip_ci_gate=${SKIP_CI_GATE:-}"; echo "head=$(git rev-parse HEAD)"
  echo "secrets=$(readlink .secrets)"; echo "stdin=$(cat)"; } >> "$PUBLISH_TEST_RECORD"
echo "[OK]    images pushed"
exit "${PUBLISH_TEST_RC:-0}"
"""


def git(cwd, *args) -> str:
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


class Publish(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        self.tmp = t = Path(tempfile.mkdtemp(prefix="guildery-publish-"))
        self.addCleanup(shutil.rmtree, t, True)
        # origin, and the product's checkout INKLYNE_DIR with main and a release branch.
        self.origin, self.ink = t / "origin.git", t / "inklyne"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.ink)], check=True)
        ink = self.ink
        for rel, text in ((".gitignore", ".secrets\nlogs/\n"), ("infra/scripts/ship.sh", SHIP),
                          (LEDGER, "| version | date |\n"), ("backend/app.py", "a = 1\n"), ("frontend/app.ts", "a\n")):
            (ink / rel).parent.mkdir(parents=True, exist_ok=True)
            (ink / rel).write_text(text)
        (ink / "infra/scripts/ship.sh").chmod(0o755)
        git(ink, "add", "-A")
        git(ink, "commit", "-qm", "base")
        self.base = git(ink, "rev-parse", "HEAD")
        git(ink, "checkout", "-qb", "release/1.3.14")
        (ink / "backend/app.py").write_text("a = 2\n")
        git(ink, "commit", "-qam", "fix (#2390)")
        self.ran_ci = git(ink, "rev-parse", "HEAD")   # the commit make ci ran on
        with open(ink / LEDGER, "a") as f:
            f.write("| _in preparation_ | 2026-10-08 |\n")
        git(ink, "commit", "-qam", "chore(metrics): ledger")
        self.head = git(ink, "rev-parse", "HEAD")   # the release PR's head: the ledger alone
        git(ink, "checkout", "-q", "main")
        self.merge = self.squash(self.head)
        git(ink, "remote", "add", "origin", str(self.origin))
        git(ink, "push", "-q", "origin", "main", "release/1.3.14")
        # The full make ci's record, in another worktree of the checkout.
        self.wt = t / "inklyne-release"
        git(ink, "worktree", "add", "-q", "--detach", str(self.wt), self.ran_ci)
        self.ci_record()
        self.archive(self.merge)
        self.secrets = t / "publish.secrets"
        self.secrets.write_text("FAKE=1\n")
        self.secrets.chmod(0o600)
        self.record = t / "ship.calls"
        self.github = FakeGithub("o/inklyne", prs=[{"number": PR, "headRefOid": self.head}],
                                 rest={"repos/o/inklyne/releases?per_page=100": []})
        for g, val in (("INKLYNE", str(ink)), ("REPO", "o/inklyne"), ("STATE", h / "runtime/publish"),
                       ("LOGS", h / "runtime/logs"), ("BUILD_LOCK", h / "runtime/stacks/build.lock"),
                       ("EVENTS", h / "memory/log/events"), ("MODULES_OFF", []), ("SECRETS", self.secrets),
                       ("PUBLISH_CMD", "infra/scripts/ship.sh v{v} --skip-vps --skip-notes"),
                       ("DEPS", [("backend", ["true"]), ("frontend", ["true"])]), ("GH", self.github)):
            p = mock.patch.object(P, g, val)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ, {"PUBLISH_TEST_RECORD": str(self.record), "PUBLISH_TEST_RC": "0"})
        p.start()
        self.addCleanup(p.stop)

    # ------------------------------------------------------------ fixtures

    def squash(self, of: str) -> str:
        """A squash merge of `of` on main (its tree, the base as parent), main moved to it."""
        sha = git(self.ink, "commit-tree", f"{of}^{{tree}}", "-p", self.base, "-m", f"Release 1.3.14 (#{PR})")
        git(self.ink, "update-ref", "refs/heads/main", sha)
        git(self.ink, "reset", "-q", "--hard", sha)
        return sha

    def ci_record(self, result="green", dirty="false"):
        d = self.wt / "logs/ci/runs"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{self.ran_ci}.full").write_text(
            f"commit={self.ran_ci}\nbranch=release/1.3.14\nmode=full\nresult={result}\ndirty={dirty}\n"
            f"date=2026-10-08T14:52:40Z\nfailed={0 if result == 'green' else 2}\n")

    def archive(self, commit: str, v: str = V, gates=None):
        (self.home / f"bridge/archives/{v}.release.json").write_text(json.dumps({
            "version": v, "branch": f"release/{v}",
            "merged_main": {"number": PR, "merged": "2026-10-08T15:55:14Z", "commit": commit},
            "gates": gates or {"merged": "2026-10-08T15:55:14Z"}}))

    def run_(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = P.main(list(argv))
        return code, out.getvalue()

    def calls(self) -> list[dict]:
        if not self.record.exists():
            return []
        runs, cur = [], {}
        for line in self.record.read_text().splitlines():
            k, _, v = line.partition("=")
            if k == "argv" and cur:
                runs.append(cur)
                cur = {}
            cur[k] = v
        return runs + ([cur] if cur else [])

    def events(self) -> list[dict]:
        return [json.loads(l) for f in (self.home / "memory/log/events").glob("*.jsonl") for l in f.read_text().splitlines()]

    def state(self) -> dict:
        return json.loads((self.home / f"runtime/publish/{V}.json").read_text())

    def refused(self, *reasons):
        code, out = self.run_(V)
        self.assertEqual(code, 1, out)
        self.assertEqual(self.calls(), [], "ship.sh ran on a refusal")
        for r in reasons:
            self.assertIn(r, out)
        [e] = self.events()
        self.assertEqual((e["kind"], e["version"], e["sha"]), ("publish.refused", V, self.merge))
        self.assertEqual(self.state()["status"], "refused")
        return e

    # ------------------------------------------------------------ tests

    def test_every_rule_holds_ships_the_merge_commit_without_vps(self):
        code, out = self.run_(V)
        self.assertEqual(code, 0, out)
        [c] = self.calls()
        self.assertEqual(c["argv"], f"v{V} --skip-vps --skip-notes")
        self.assertEqual((c["skip_ci_gate"], c["stdin"], c["head"]), ("1", "y", self.merge))
        self.assertEqual(c["secrets"], str(self.secrets))
        [e] = self.events()
        self.assertEqual((e["kind"], e["sha"], e["head"], e["ci"]["sha"]), ("publish.ok", self.merge, self.head, self.ran_ci))
        self.assertIn("[OK]    images pushed", e["tail"])
        self.assertEqual(self.state()["status"], "ok")

    def test_check_lists_every_rule_and_publishes_nothing(self):
        code, out = self.run_("--check", V)
        self.assertEqual(code, 0, out)
        for rule in ("a module", "b release", "c main", "d tree", "e secrets", "cmd"):
            self.assertIn(f"ok   {rule}", out)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.events(), [])
        self.assertFalse((self.home / "runtime/publish").exists())
        self.assertFalse((self.home / "runtime/logs/publish.log").exists())

    def test_an_existing_tag_or_release_is_refused(self):
        git(self.ink, "tag", f"v{V}", self.base)
        git(self.ink, "push", "-q", "origin", f"v{V}")
        self.github.rest["repos/o/inklyne/releases?per_page=100"] = [{"tag_name": f"v{V}", "draft": True}]
        e = self.refused(f"tag v{V} exists on origin", f"GitHub release v{V} exists (draft)")
        self.assertEqual(len(e["reasons"]), 1)   # one rule, b, both reasons in it

    def test_main_moved_past_the_merge_is_refused(self):
        (self.ink / "frontend/app.ts").write_text("b\n")
        git(self.ink, "commit", "-qam", "later (#2401)")
        git(self.ink, "push", "-q", "origin", "main")
        self.refused(f"not the merge commit {self.merge[:8]}")

    def test_a_merge_whose_tree_differs_from_the_head_is_refused(self):
        git(self.ink, "checkout", "-q", "--detach", self.head)
        (self.ink / "frontend/app.ts").write_text("untested\n")
        git(self.ink, "commit", "-qam", "untested")
        other = git(self.ink, "rev-parse", "HEAD")
        git(self.ink, "checkout", "-q", "main")
        self.merge = self.squash(other)
        git(self.ink, "push", "-q", "-f", "origin", "main")
        self.archive(self.merge)
        self.refused(f"the tree of {self.merge[:8]} is not the tree of PR #{PR}'s head {self.head[:8]}")

    def test_a_red_dirty_or_missing_make_ci_is_refused(self):
        for case, expect in ((("red", "false"), f"make ci red on {self.ran_ci[:8]}"),
                             (("green", "true"), "on a modified tree"),
                             (None, f"no full make ci on {self.ran_ci[:8]}")):
            with self.subTest(case=case):
                if case:
                    self.ci_record(*case)
                else:
                    (self.wt / f"logs/ci/runs/{self.ran_ci}.full").unlink()
                code, out = self.run_("--check", V)
                self.assertEqual(code, 1, out)
                self.assertIn("FAIL d tree", out)
                self.assertIn(expect, out)
        self.assertEqual(self.calls(), [])

    def test_secrets_absent_or_readable_by_others_are_refused(self):
        self.secrets.chmod(0o644)
        self.refused("is mode 0644, 0600 expected")
        self.secrets.unlink()
        code, out = self.run_("--check", V)
        self.assertEqual(code, 1)
        self.assertIn("FAIL e secrets", out)
        self.assertIn("absent", out)

    def test_module_off_refuses_and_scan_does_nothing(self):
        with mock.patch.object(P, "MODULES_OFF", ["publish"]):
            self.assertEqual(self.run_("scan")[0], 0)
            self.assertFalse((self.home / "runtime/publish").exists())
            self.refused("a module: publish off")

    def test_the_command_always_skips_the_vps_and_never_deploys(self):
        with mock.patch.object(P, "PUBLISH_CMD", "infra/scripts/ship.sh v{v} --skip-notes"):
            self.assertEqual(self.run_(V)[0], 0)
        self.assertEqual(self.calls()[0]["argv"], f"v{V} --skip-notes --skip-vps")
        for cmd in ("make deploy-vps VERSION=v{v}", "infra/scripts/ship.sh --deploy-only v{v}",
                    "ssh vps ./inklyne.sh deploy", "sh -c '. infra/.vps.env'"):
            with self.subTest(cmd=cmd), mock.patch.object(P, "PUBLISH_CMD", cmd):
                code, out = self.run_("--check", V)
                self.assertEqual(code, 1)
                self.assertIn("FAIL cmd", out)
        self.assertEqual(len(self.calls()), 1)

    def test_scan_tries_a_merge_commit_once(self):
        os.environ["PUBLISH_TEST_RC"] = "1"
        self.assertEqual(self.run_("scan")[0], 2)
        st = self.state()
        self.assertEqual((st["status"], st["sha"]), ("failed", self.merge))
        self.assertIn("[OK]    images pushed", st["tail"])
        self.assertEqual(self.run_("scan")[0], 0)
        self.assertEqual(len(self.calls()), 1, "a second scan tried the same merge commit again")
        os.environ["PUBLISH_TEST_RC"] = "0"
        self.assertEqual(self.run_(V)[0], 0)   # the unblocking session's rerun
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual([e["kind"] for e in self.events()], ["publish.failed", "publish.ok"])

    def test_scan_skips_released_packages_and_lots(self):
        self.archive(self.merge, gates={"merged": "2026-10-08T15:55:14Z", "packages": "2026-10-08T16:20:00Z"})
        self.archive(self.merge, v="auto-2026-10-05", gates={"merged": "2026-10-05T10:00:00Z"})
        self.assertEqual(self.run_("scan")[0], 0)
        self.assertEqual(self.calls(), [])
        self.assertEqual(list((self.home / "runtime/publish").glob("*.json")), [])

    def test_a_run_that_died_is_recorded_as_failed_by_the_next_scan(self):
        P.save(V, sha=self.merge, status="running")
        self.assertEqual(self.run_("scan")[0], 0)
        self.assertEqual(self.calls(), [])
        st = self.state()
        self.assertEqual(st["status"], "failed")
        self.assertIn("interrupted", st["reasons"][0])


if __name__ == "__main__":
    unittest.main()

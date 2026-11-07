"""bin/release-review auto, the pre-review's trigger (improve-2026-10-22-p1-1):
a round once per content, not per set of heads. The merge of a PR already
previewed and a sync onto main move the heads, not the content: no round. A
commit pushed on a PR or an edited PR body (open or merged) is one. A lot's
audit likewise (proposal 2026-10-30-d1): a rebase that leaves its diff from
main as the last delivered audit read it is no round. Real git repositories
(origin, the product's checkout); gh and the spawn are stubbed."""
import contextlib
import copy
import io
import json
import os
import subprocess
import tempfile
import shutil
import unittest
from pathlib import Path
from unittest import mock

from tests.gitfix_b import Template
from tests.support import load_script, tmp_home

RR = load_script("release-review")
RS = RR.RS
from guildery.repository.github_fake import FakeGithub   # noqa: E402  (src/ is on sys.path since release_steps)


class Window(FakeGithub):
    """The test's PRs and issues; a listing with no base only reaches the latest PRs (`test.old` are out of its window)."""

    def __init__(self, test):
        super().__init__("o/r", prs=test.prs, rest={"repos/o/r/milestones?state=open&per_page=100": [{"title": V}]})
        self.test = test

    def prs(self, *, base=None, **kw):
        rows = super().prs(base=base, **kw)
        return rows if base else [r for r in rows if r["number"] not in self.test.old]

    def issues(self, **kw):
        return [{"number": n} for n in self.test.issues]

V, BR = "1.4.5", "release/1.4.5"
ROLE = f"release-review-{V}"
ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
       "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def git(cwd, *args) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(cwd, path: str, text: str) -> str:
    (Path(cwd) / path).write_text(text)
    git(cwd, "add", path)
    git(cwd, "commit", "-qm", path)
    return git(cwd, "rev-parse", "HEAD")


def build_auto(root: Path) -> list:
    """origin, seed, the product's checkout; main, the release branch, PRs 11 and 12 on it. Returns the PRs."""
    origin, seed = root / "origin.git", root / "seed"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(seed)], check=True, capture_output=True)
    git(seed, "checkout", "-q", "-b", "main")
    commit(seed, "a.txt", "a\n")
    git(seed, "push", "-q", "origin", "main")
    git(seed, "checkout", "-q", "-b", BR)
    commit(seed, "r.txt", "release\n")
    git(seed, "push", "-q", "origin", BR)
    prs = []
    for n in (11, 12):
        git(seed, "checkout", "-q", "-b", f"{n}-fix", BR)
        commit(seed, f"p{n}.txt", f"pr {n}\n")
        prs.append({"number": n, "state": "OPEN", "baseRefName": BR, "headRefName": f"{n}-fix",
                    "headRefOid": "", "body": f"Closes #{n + 90}\n", "closingIssuesReferences": []})
        git(seed, "push", "-q", "-f", "origin", f"{n}-fix:{n}-fix", f"{n}-fix:refs/pull/{n}/head")
        prs[-1]["headRefOid"] = git(seed, "rev-parse", f"{n}-fix")
    subprocess.run(["git", "clone", "-q", str(origin), str(root / "inklyne")], check=True, capture_output=True)
    return prs


def build_lot(root: Path) -> None:
    origin, seed = root / "origin.git", root / "seed"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(seed)], check=True, capture_output=True)
    git(seed, "checkout", "-q", "-b", "main")
    commit(seed, "f.txt", LINES)
    git(seed, "push", "-q", "origin", "main")
    git(seed, "checkout", "-q", "-b", LOT_BR)
    commit(seed, "f.txt", LINES.replace("l2\n", "L2\n"))
    git(seed, "push", "-q", "origin", LOT_BR)
    subprocess.run(["git", "clone", "-q", str(origin), str(root / "inklyne")], check=True, capture_output=True)


class AutoPreReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The repositories are built once (gitfix_b), copied per test.
        cls.tpl = Template(build_auto)
        cls.addClassCleanup(cls.tpl.cleanup)

    def setUp(self):
        self.home = tmp_home(self)
        env = mock.patch.dict(os.environ, ENV)
        env.start()
        self.addCleanup(env.stop)
        tmp = Path(tempfile.mkdtemp(prefix="release-review-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        self.tpl.copy(tmp)
        self.origin, self.seed, checkout = tmp / "origin.git", tmp / "seed", tmp / "inklyne"
        self.prs, self.issues, self.old = copy.deepcopy(self.tpl.meta), [101, 102], set()   # old: out of the window of the latest 200

        (self.home / "guildery.conf").write_text("DRIVE_MAX_WORKERS=4\n")
        (self.home / "core/prompts").mkdir(parents=True, exist_ok=True)
        (self.home / "core/prompts/release-reviewer.md").write_text("reviewer\n")
        for g, p in {"HOME": self.home, "AUTO_STAMP": self.home / "runtime/release-review-auto.last",
                     "ROUTINES": self.home / "memory/log/routines.jsonl"}.items():
            self.patch(RR, g, p)
        c = mock.patch.dict(RR.C, {"PRODUCT_REPO": "o/r", "PRODUCT_DIR": str(checkout)})
        c.start()
        self.addCleanup(c.stop)
        self.spawns = []
        self.patch(RR, "GH", Window(self))
        self.patch(RS, "spawn", lambda d, v, role, prompt, opts: self.spawns.append(v) or f"sid{len(self.spawns)}")
        self.patch(RS, "milestone", lambda repo, v: v)

    def patch(self, obj, name, value):
        p = mock.patch.object(obj, name, value)
        p.start()
        self.addCleanup(p.stop)

    def pr(self, n: int) -> dict:
        return next(p for p in self.prs if p["number"] == n)

    def push_pr(self, n: int) -> None:
        br = f"{n}-fix"
        git(self.seed, "push", "-q", "-f", "origin", f"{br}:{br}", f"{br}:refs/pull/{n}/head")
        self.pr(n)["headRefOid"] = git(self.seed, "rev-parse", br)

    def run_pass(self) -> str:
        RR.AUTO_STAMP.unlink(missing_ok=True)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            RR.auto()
        return out.getvalue()

    def saved(self) -> dict:
        return json.loads((RS.REVIEWS / f"{V}.auto").read_text())

    def first_round(self) -> None:
        self.assertIn(f"{ROLE} auto (pre-review #11 #12) → sid1", self.run_pass())
        self.assertEqual(self.spawns, [V])

    def merge_11(self) -> None:
        git(self.seed, "checkout", "-q", BR)
        git(self.seed, "merge", "-q", "--no-ff", "--no-edit", "11-fix")
        git(self.seed, "push", "-q", "origin", BR)
        self.pr(11)["state"] = "MERGED"

    def test_merging_a_previewed_pr_launches_nothing_until_its_body_changes(self):
        self.first_round()
        self.merge_11()
        self.assertIn(f"{ROLE} auto: same content, no round", self.run_pass())
        self.assertEqual(self.spawns, [V])
        self.assertEqual(self.saved()["head"], git(self.seed, "rev-parse", BR))
        self.assertEqual(self.saved()["pr_heads"], {"12": self.pr(12)["headRefOid"]})
        self.assertEqual(self.run_pass(), "")   # the new heads kept: not even a preview
        self.pr(11)["body"] += "## Cliquets\n- none\n"   # a merged PR's body
        self.assertIn(f"{ROLE} auto (pre-review #12) → sid2", self.run_pass())

    def test_a_sync_onto_main_launches_nothing(self):
        self.first_round()
        git(self.seed, "checkout", "-q", "main")
        commit(self.seed, "m.txt", "main moved\n")
        git(self.seed, "push", "-q", "origin", "main")
        old = git(self.seed, "rev-parse", BR)
        git(self.seed, "checkout", "-q", BR)
        git(self.seed, "rebase", "-q", "main")
        git(self.seed, "push", "-q", "-f", "origin", BR)
        for n in (11, 12):   # bin/lib/release_sync: each open PR rebased --onto the new branch
            git(self.seed, "rebase", "-q", "--onto", BR, old, f"{n}-fix")
            self.push_pr(n)
        self.assertIn(f"{ROLE} auto: same content, no round", self.run_pass())
        self.assertEqual(self.spawns, [V])

    def test_a_pushed_commit_launches_a_round(self):
        self.first_round()
        git(self.seed, "checkout", "-q", "12-fix")
        commit(self.seed, "p12.txt", "pr 12, fixed\n")
        self.push_pr(12)
        self.assertIn(f"{ROLE} auto (pre-review #11 #12) → sid2", self.run_pass())

    def test_an_edited_open_pr_body_launches_a_round(self):
        self.first_round()
        self.pr(12)["body"] += "## Cliquets\n- none\n"
        self.assertIn(f"{ROLE} auto (pre-review #11 #12) → sid2", self.run_pass())
        self.assertEqual(self.run_pass(), "")

    def test_a_signature_from_before_the_content_at_the_same_heads_launches_nothing(self):
        heads = {"head": git(self.seed, "rev-parse", BR),
                 "pr_heads": {str(n): self.pr(n)["headRefOid"] for n in (11, 12)}}
        (RS.REVIEWS / f"{V}.auto").write_text(json.dumps(heads | {"at": "2026-10-21T15:22:00+0200"}) + "\n")
        self.assertIn(f"{ROLE} auto: same content, no round", self.run_pass())
        self.assertEqual(self.spawns, [])
        self.assertIn("content", self.saved())

    def test_an_issue_covered_only_by_an_old_merged_pr_starts_the_pre_review(self):
        # #5, created long before the others, merged: out of the latest 200, it still covers #103 (improve-2026-10-25-d1).
        self.issues.append(103)
        self.prs.append({"number": 5, "state": "MERGED", "baseRefName": BR, "headRefName": "103-fix",
                         "headRefOid": "", "body": "", "closingIssuesReferences": []})
        self.old.add(5)
        self.first_round()


DAY = "2026-10-26"
LOT_V, LOT_BR = f"auto-{DAY}", f"auto/{DAY}"
LOT_ROLE = f"release-review-{LOT_V}"
LINES = "".join(f"l{i}\n" for i in range(1, 21))


class LotAudit(unittest.TestCase):
    """The lot changes f.txt's line 2; main moves far from it (line 19) or in
    its diff's context (line 4)."""
    @classmethod
    def setUpClass(cls):
        cls.tpl = Template(build_lot)
        cls.addClassCleanup(cls.tpl.cleanup)

    def setUp(self):
        self.home = tmp_home(self)
        env = mock.patch.dict(os.environ, ENV)
        env.start()
        self.addCleanup(env.stop)
        tmp = Path(tempfile.mkdtemp(prefix="release-review-lot-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        self.tpl.copy(tmp)
        self.seed, checkout = tmp / "seed", tmp / "inklyne"
        (self.home / "guildery.conf").write_text("DRIVE_MAX_WORKERS=4\n")
        (self.home / "core/prompts").mkdir(parents=True, exist_ok=True)
        (self.home / "core/prompts/release-reviewer.md").write_text("reviewer\n")
        for g, p in {"HOME": self.home, "AUTO_STAMP": self.home / "runtime/release-review-auto.last",
                     "ROUTINES": self.home / "memory/log/routines.jsonl"}.items():
            self.patch(RR, g, p)
        c = mock.patch.dict(RR.C, {"PRODUCT_REPO": "o/r", "PRODUCT_DIR": str(checkout)})
        c.start()
        self.addCleanup(c.stop)
        self.spawns = []
        pr = {"number": 2983, "state": "OPEN", "baseRefName": "main", "headRefName": LOT_BR, "headRefOid": "",
              "body": "", "closingIssuesReferences": []}
        self.patch(RR, "GH", FakeGithub("o/r", prs=[pr]))
        self.patch(RS, "spawn", lambda d, v, role, prompt, opts: self.spawns.append(v) or f"sid{len(self.spawns)}")

    patch = AutoPreReview.patch
    run_pass = AutoPreReview.run_pass

    def head(self) -> str:
        return git(self.seed, "rev-parse", LOT_BR)

    def saved(self) -> dict:
        return json.loads((RS.REVIEWS / f"{LOT_V}.auto").read_text())

    def first_round(self, deliver=True) -> str:
        """The first audit, at the lot's head; `deliver`: its reviewer writes his file."""
        h = self.head()
        self.assertIn(f"{LOT_ROLE} auto (audit of the lot, head {h[:8]}) → sid1", self.run_pass())
        if deliver:
            (RS.REVIEWS / f"{LOT_V}.json").write_text(json.dumps(
                {"round": 1, "verdict": "ready", "findings": [], "reviewed": {"mode": "auto", "head": h}}))
        return h

    def rebase_on_main(self, old: str, new: str) -> None:
        """main changes one line of f.txt; the lot is rebased on it and pushed (the tick's sync)."""
        git(self.seed, "checkout", "-q", "main")
        commit(self.seed, "f.txt", LINES.replace(old, new))
        git(self.seed, "push", "-q", "origin", "main")
        git(self.seed, "checkout", "-q", LOT_BR)
        git(self.seed, "rebase", "-q", "main")
        git(self.seed, "push", "-q", "-f", "origin", LOT_BR)

    def test_a_rebase_far_from_the_lots_diff_launches_nothing(self):
        seen = self.first_round()
        self.rebase_on_main("l19\n", "main 19\n")
        self.assertIn(f"{LOT_ROLE} auto: same content, no round", self.run_pass())
        self.assertEqual(self.spawns, [LOT_V])
        self.assertEqual({k: self.saved()[k] for k in ("head", "same_as")}, {"head": self.head(), "same_as": seen})
        self.assertEqual(self.run_pass(), "")

    def test_a_commit_pushed_on_the_lot_launches_a_round(self):
        self.first_round()
        commit(self.seed, "f.txt", LINES.replace("l2\n", "L2\n").replace("l10\n", "L10\n"))
        git(self.seed, "push", "-q", "origin", LOT_BR)
        self.assertIn(f"{LOT_ROLE} auto (audit of the lot, head {self.head()[:8]}) → sid2", self.run_pass())
        self.assertNotIn("same_as", self.saved())

    def test_a_rebase_that_moves_the_diffs_context_launches_a_round(self):
        self.first_round()
        self.rebase_on_main("l4\n", "main 4\n")
        self.assertIn(f"{LOT_ROLE} auto (audit of the lot, head {self.head()[:8]}) → sid2", self.run_pass())

    def test_without_a_delivered_audit_the_next_head_launches_a_round(self):
        self.first_round(deliver=False)
        self.rebase_on_main("l19\n", "main 19\n")
        self.assertIn(f"{LOT_ROLE} auto (audit of the lot, head {self.head()[:8]}) → sid2", self.run_pass())

    def test_a_failing_patch_id_says_so_and_launches_a_round(self):
        self.first_round()
        self.rebase_on_main("l19\n", "main 19\n")
        with mock.patch.object(RR, "patch_id", side_effect=RuntimeError("patch-id: boom")):
            out = self.run_pass()
        self.assertIn(f"{LOT_ROLE} auto: patch-id: boom", out)
        self.assertIn(f"{LOT_ROLE} auto (audit of the lot, head {self.head()[:8]}) → sid2", out)
        self.assertNotIn("same_as", self.saved())


if __name__ == "__main__":
    unittest.main()

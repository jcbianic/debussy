import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import gitfix
from tests.support import tmp_home
import release_steps as RS
import release_sync

V, BR, PR, HEAD = "1.4.0", "release/1.4.0", 2001, "2001-feature"
A = "".join(f"line {i}\n" for i in range(1, 8))
VERS = "backend/app/migrations/versions/"


def mig(rev: str, down) -> str:
    """An Alembic migration's header, as inklyne writes them."""
    return (f'"""{rev}.\n\nRevision ID: {rev}\nRevises: {down}\n"""\n'
            f'revision: str = "{rev}"\ndown_revision: Union[str, Sequence[str], None] = {down!r}\n\n'
            f'def upgrade() -> None:\n    op.execute("SELECT 1")\n')


def swap(cwd, name: str, *pairs: tuple[str, str]) -> None:
    """Edit a file of the worktree in place: each (old, new) replaced."""
    p = Path(cwd) / name
    text = p.read_text()
    for a, b in pairs:
        text = text.replace(a, b)
    p.write_text(text)


def git(cwd, *args) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(cwd, name: str, text: str, rev: bool = True) -> str:
    (Path(cwd) / name).parent.mkdir(parents=True, exist_ok=True)
    (Path(cwd) / name).write_text(text)
    git(cwd, "add", name)
    git(cwd, "commit", "-q", "-m", f"{name}: {text.splitlines()[0]}")
    return git(cwd, "rev-parse", "HEAD") if rev else ""


class Origin(unittest.TestCase):
    """A local bare origin, a seed clone that writes it and a checkout of it."""

    def setUp(self):
        self.home = tmp_home(self)
        tmp = Path(tempfile.mkdtemp(prefix="guildery-sync-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        env = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@localhost",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@localhost"}
        p = mock.patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        self.origin, self.seed, self.checkout = tmp / "origin.git", tmp / "seed", tmp / "checkout"
        gitfix.clone_tree(gitfix.template("sync-base", self._build_base), tmp)
        self.verified = []
        p = mock.patch.object(release_sync, "verify", lambda n: self.verified.append(n) or f"vid-{n}")
        p.start()
        self.addCleanup(p.stop)

    @staticmethod
    def _build_base(d: Path):
        origin, seed = d / "origin.git", d / "seed"
        subprocess.run(["git", *gitfix.NO_HOOKS, "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
        subprocess.run(["git", *gitfix.NO_HOOKS, "clone", "-q", str(origin), str(seed)], check=True, capture_output=True)
        git(seed, "checkout", "-q", "-b", "main")
        commit(seed, "a.txt", A, rev=False)

    def branches(self, release: dict, pr: dict, main: dict):
        """main (and whatever the test already committed to the seed), then release/1.4.0 on it, the PR on the release, then main moves."""
        def build(d: Path):
            gitfix.clone_tree(self.origin.parent, d)   # the seed as the test left it
            seed, origin = d / "seed", d / "origin.git"
            git(seed, "checkout", "-q", "-b", BR, "main")
            for name, text in release.items():
                commit(seed, name, text, rev=False)
            git(seed, "checkout", "-q", "-b", HEAD, BR)
            for name, text in pr.items():
                commit(seed, name, text, rev=False)
            git(seed, "checkout", "-q", "main")
            for name, text in main.items():
                commit(seed, name, text, rev=False)
            git(seed, "push", "-q", "origin", "main", BR, HEAD)
            subprocess.run(["git", *gitfix.NO_HOOKS, "clone", "-q", str(origin), str(d / "checkout")], check=True, capture_output=True)
        tpl = gitfix.template(("sync-branches", json.dumps([git(self.seed, "rev-parse", "HEAD^{tree}"), release, pr, main], sort_keys=True)), build)
        shutil.rmtree(self.origin)
        shutil.rmtree(self.seed)
        gitfix.clone_tree(tpl, self.origin.parent)

    def remote(self, ref: str) -> str:
        return git(self.origin, "rev-parse", ref)

    def run_sync(self, body: str = ""):
        prs = [{"number": PR, "headRefName": HEAD, "body": body, "closingIssuesReferences": [], "reviewDecision": ""}]
        wt, old = RS.worktree(str(self.checkout), V, f"straighten-{V}")
        with mock.patch.object(release_sync, "open_prs", return_value=prs):
            res = release_sync.sync(V, old, wt=wt, checkout=str(self.checkout), repo="o/r")
        return res, old, wt

    def report(self) -> dict:
        return json.loads((RS.STRAIGHTEN / f"{V}.sync.json").read_text())


class Sync(Origin):
    """release_sync.sync on a local bare origin: main moved, release/1.4.0 and
    one PR onto it (2001-feature) follow it, or stop where judgement is needed."""

    def test_clean_rebase_pushed_and_pr_rebased_onto(self):
        self.branches({"r.txt": "r\n"}, {"p.txt": "p\n"}, {"m.txt": "m\n"})
        pr_before = self.remote(HEAD)
        (self.home / "runtime/verify/results").mkdir(parents=True, exist_ok=True)
        (self.home / f"runtime/verify/results/1-pr{PR}-{pr_before[:8]}.json").write_text(
            json.dumps({"pr": PR, "mode": "fast", "status": "red", "sha": pr_before}))
        res, old, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        new, main = self.remote(BR), self.remote("main")
        self.assertNotEqual(new, old)
        self.assertEqual(git(self.origin, "rev-parse", f"{new}^"), main)   # its one commit, on main
        pr = self.remote(HEAD)
        self.assertNotEqual(pr, pr_before)
        self.assertEqual(git(self.origin, "rev-parse", f"{pr}^"), new)    # --onto the new branch
        doc = self.report()
        self.assertEqual((doc["by"], doc["head"], doc["left"]), ("script", new, []))
        self.assertTrue(any("revue tient" in d["what"] for d in doc["done"]))
        self.assertEqual(self.verified, [PR])                               # its latest ci-fast was red
        ev = [json.loads(line) for f in (self.home / "memory/log/events").glob("*.jsonl") for line in f.read_text().splitlines()]
        self.assertEqual([(e["kind"], e["old"], e["new"], e["prs"], e["left"]) for e in ev],
                         [("release.sync", old, new, [PR], [])])

    def test_branch_conflict_pushes_nothing(self):
        self.branches({"a.txt": "release\n"}, {"p.txt": "p\n"}, {"a.txt": "main\n"})
        pr_before = self.remote(HEAD)
        res, old, wt = self.run_sync()
        self.assertEqual((res["status"], res["files"]), ("conflict", ["a.txt"]))
        self.assertEqual((self.remote(BR), self.remote(HEAD)), (old, pr_before))
        self.assertEqual(git(wt, "rev-parse", "HEAD"), old)                 # aborted: no rebase left in progress
        self.assertEqual(git(wt, "status", "--porcelain"), "")
        self.assertFalse((RS.STRAIGHTEN / f"{V}.sync.json").exists())        # the agent writes it
        self.assertFalse((self.checkout / ".claude/worktrees" / HEAD).exists())

    def test_alembic_fork_pushes_nothing(self):
        # the release chained r1 on m1; main gained m2 on m1 since: no git conflict, two heads
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        self.branches({VERS + "r1.py": mig("r1", "m1")}, {"p.txt": "p\n"}, {VERS + "m2.py": mig("m2", "m1")})
        pr_before = self.remote(HEAD)
        res, old, wt = self.run_sync()
        self.assertEqual((res["status"], res["head"], res["files"]), ("conflict", old, [VERS + "r1.py"]))
        self.assertIn("2 têtes Alembic après le rebase (m2, r1)", res["why"])
        self.assertIn(f"migrations de la release : {VERS}r1.py", res["why"])   # bin/straighten passes only why
        self.assertIn("re-parentable (main 1 tête m2, la release 1 racine r1 ← m1)", res["why"])
        self.assertEqual((self.remote(BR), self.remote(HEAD)), (old, pr_before))
        self.assertEqual((git(wt, "rev-parse", "HEAD"), git(wt, "status", "--porcelain")), (old, ""))
        self.assertFalse((RS.STRAIGHTEN / f"{V}.sync.json").exists())        # the agent re-parents
        ev = [json.loads(line) for f in (self.home / "memory/log/events").glob("*.jsonl") for line in f.read_text().splitlines()]
        self.assertEqual([(e["kind"], e["new"], e["left"]) for e in ev], [("release.sync", old, [res["why"]])])

    def test_alembic_release_on_mains_head_is_pushed(self):
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        commit(self.seed, VERS + "m2.py", mig("m2", "m1"))
        self.branches({VERS + "r1.py": mig("r1", "m2")}, {"p.txt": "p\n"}, {"m.txt": "m\n"})
        res, old, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        self.assertNotEqual(self.remote(BR), old)
        self.assertEqual(git(self.origin, "rev-parse", f"{BR}^"), self.remote("main"))

    def test_alembic_main_already_forked_is_not_the_releases(self):
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        self.branches({"r.txt": "r\n"}, {"p.txt": "p\n"},
                      {VERS + "m2.py": mig("m2", "m1"), VERS + "m3.py": mig("m3", "m1")})
        res, old, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        self.assertNotEqual(self.remote(BR), old)

    def test_alembic_unreadable_migration_is_skipped_and_said(self):
        # a real fork, but r1's revision is no literal: ast can't read it, it doesn't count
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        self.branches({VERS + "r1.py": 'revision = make_id()\ndown_revision = "m1"\n'}, {"p.txt": "p\n"},
                      {VERS + "m2.py": mig("m2", "m1")})
        res, old, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        self.assertNotEqual(self.remote(BR), old)
        self.assertIn(f"illisible(s) par ast : {VERS}r1.py", self.report()["done"][0]["what"])

    TEST_R1 = "backend/tests/test_migration_r1.py"

    def forked(self, release: dict | None = None, main: dict | None = None):
        """m1; the release chains r1 ← m1, r2 ← r1 (r1's test names its parent);
        main gains m2 ← m1: the script stops; the session rebases again in its
        worktree. (old, worktree)."""
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        self.branches(release or {VERS + "r1.py": mig("r1", "m1"), VERS + "r2.py": mig("r2", "r1"),
                                  self.TEST_R1: 'MIGRATION_UNDER_TEST = "r1"\nPARENT_REVISION = "m1"\n'},
                      {"p.txt": "p\n"}, main or {VERS + "m2.py": mig("m2", "m1")})
        res, old, wt = self.run_sync()
        self.assertEqual(res["status"], "conflict")
        git(wt, "rebase", "-q", "origin/main")
        return old, wt

    def reparent(self, wt, old, *edits, push: bool = True):
        """The session's edits, one commit; then reparent() unless push is False."""
        for name, *pairs in edits:
            swap(wt, name, *pairs)
        git(wt, "commit", "-qam", "re-parent")
        return release_sync.reparent(V, old, wt=wt) if push else None

    ROOT_EDIT = (VERS + "r1.py", ("Revises: m1", "Revises: m2"), ("= 'm1'", "= 'm2'"))
    TEST_EDIT = (TEST_R1, ('PARENT_REVISION = "m1"', 'PARENT_REVISION = "m2"'))

    def refused(self, res, old, wt, why: str):
        self.assertEqual((res["status"], res["head"]), ("refused", old))
        self.assertIn(why, res["why"])
        self.assertEqual(self.remote(BR), old)                              # nothing pushed
        self.assertEqual((git(wt, "rev-parse", "HEAD"), git(wt, "status", "--porcelain")), (old, ""))
        self.assertEqual(list((self.home / "runtime/mailboxes/governor").glob("*.md")), [])

    def test_reparent_on_mains_head_is_checked_pushed_and_mailed(self):
        old, wt = self.forked()
        res = self.reparent(wt, old, self.ROOT_EDIT, self.TEST_EDIT)
        self.assertEqual(res["status"], "done", res.get("why"))
        new = git(wt, "rev-parse", "HEAD")
        self.assertEqual((res["head"], self.remote(BR)), (new, new))
        self.assertEqual(release_sync.fork(wt)["forks"], {})                # one head: r2
        self.assertIn("migration re-parentée (r1 ← m2)", res["what"])
        security, stack = res["left"]
        self.assertIn("Security relit avant main", security["why"])
        self.assertIn("saute les migrations de main m2", stack["why"])
        [mail] = (self.home / "runtime/mailboxes/governor").glob("*-reparent-1.4.0.md")
        self.assertTrue(mail.read_text().startswith("from: straighten\n\n"))
        self.assertIn("Security relit avant main", mail.read_text())
        self.assertIn(f"+++ b/{VERS}r1.py", mail.read_text())               # the diff Security reads
        ev = [json.loads(line) for f in (self.home / "memory/log/events").glob("*.jsonl") for line in f.read_text().splitlines()]
        self.assertEqual([(e["kind"], e["new"]) for e in ev if e["kind"] == "release.reparent"], [("release.reparent", new)])

    def test_reparent_in_two_commits_is_checked_against_the_scripts_rebase(self):
        # the root, then its test: the last commit alone would hide the root's move and what a stack skips
        old, wt = self.forked()
        self.reparent(wt, old, self.ROOT_EDIT, push=False)
        res = self.reparent(wt, old, self.TEST_EDIT)
        self.assertEqual(res["status"], "done", res.get("why"))
        self.assertIn("saute les migrations de main m2", res["left"][1]["why"])
        [mail] = (self.home / "runtime/mailboxes/governor").glob("*-reparent-1.4.0.md")
        self.assertIn(f"+++ b/{VERS}r1.py", mail.read_text())
        self.assertIn(f"+++ b/{self.TEST_R1}", mail.read_text())

    def test_reparent_refuses_an_earlier_commit_on_a_migration_of_main(self):
        old, wt = self.forked()
        self.reparent(wt, old, (VERS + "m2.py", ('"SELECT 1"', '"DROP TABLE x"')), push=False)
        res = self.reparent(wt, old, self.ROOT_EDIT, self.TEST_EDIT)
        self.refused(res, old, wt, f"{VERS}m2.py n'est plus celle de origin/main")
        self.assertEqual(res["why"].count(f"{VERS}m2.py"), 1)                # said once, not again as put back

    def test_reparent_refused_when_the_scripts_rebase_of_old_conflicts(self):
        # a.txt conflicts: the session resolved it by hand, then re-parented; the script can't redo it
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        self.branches({"a.txt": "release\n", VERS + "r1.py": mig("r1", "m1")}, {"p.txt": "p\n"},
                      {"a.txt": "main\n", VERS + "m2.py": mig("m2", "m1")})
        res, old, wt = self.run_sync()
        self.assertEqual((res["status"], res["files"]), ("conflict", ["a.txt"]))
        subprocess.run(["git", "-C", str(wt), "rebase", "origin/main"], capture_output=True)
        (Path(wt) / "a.txt").write_text("both\n")
        git(wt, "add", "a.txt")
        git(wt, "-c", "core.editor=true", "rebase", "--continue")
        res = self.reparent(wt, old, (VERS + "r1.py", ("= 'm1'", "= 'm2'")))
        self.refused(res, old, wt, "refait par le script, est en conflit (a.txt)")

    def test_reparent_refuses_mains_chain_put_under_the_release(self):
        # one head too (m2 ← r2), ci-fast green, but a database at m2 would skip the release: refused
        old, wt = self.forked()
        res = self.reparent(wt, old, (VERS + "m2.py", ("Revises: m1", "Revises: r2"), ("= 'm1'", "= 'r2'")))
        self.refused(res, old, wt, f"{VERS}m2.py n'est plus celle de origin/main, une migration de main")

    def test_reparent_refuses_any_other_line_of_the_migration(self):
        old, wt = self.forked()
        res = self.reparent(wt, old, (VERS + "r1.py", ("= 'm1'", "= 'm2'"), ('"SELECT 1"', '"DROP TABLE x"')))
        self.refused(res, old, wt, f"{VERS}r1.py : ligne refusée")

    def test_reparent_reads_a_content_line_starting_with_plus_plus(self):
        # its diff line is `+++__import__…`: never taken for a header
        old, wt = self.forked()
        res = self.reparent(wt, old, (VERS + "r1.py", ("= 'm1'", "= 'm2'"),
                                      ('def upgrade', '++__import__("os")\ndef upgrade')))
        self.refused(res, old, wt, f'{VERS}r1.py : ligne refusée (+++__import__("os")')

    def test_reparent_matches_the_whole_down_revision_line(self):
        old, wt = self.forked()
        res = self.reparent(wt, old, (VERS + "r1.py", ("Revises: m1", "Revises: m2"), ("= 'm1'", "= 'm2'; import os")))
        self.refused(res, old, wt, f"{VERS}r1.py : ligne refusée")

    def test_reparent_moves_the_root_only(self):
        # r2 ← m2, r1 ← r2: one head on main's head, but the release's chain reordered
        old, wt = self.forked()
        res = self.reparent(wt, old, (VERS + "r2.py", ("Revises: r1", "Revises: m2"), ("= 'r1'", "= 'm2'")),
                            (VERS + "r1.py", ("Revises: m1", "Revises: r2"), ("= 'm1'", "= 'r2'")))
        self.refused(res, old, wt, f"touche {VERS}r2.py, ni la racine des migrations de la release ni son test")

    def test_reparent_refuses_a_file_neither_migration_nor_its_test(self):
        old, wt = self.forked()
        commit(wt, "backend/app/x.py", 'PARENT_REVISION = "r1"\n')
        git(wt, "reset", "-q", "--soft", "HEAD^")
        res = self.reparent(wt, old, (VERS + "r1.py", ("= 'm1'", "= 'm2'")))
        self.refused(res, old, wt, "touche backend/app/x.py, ni la racine des migrations de la release ni son test")

    def test_reparent_refused_when_main_has_two_heads(self):
        commit(self.seed, VERS + "m1.py", mig("m1", None))
        self.branches({VERS + "r1.py": mig("r1", "m1")}, {"p.txt": "p\n"},
                      {VERS + "m2.py": mig("m2", "m1"), VERS + "m3.py": mig("m3", "m1")})
        res, old, wt = self.run_sync()
        self.assertEqual(res["status"], "conflict")
        self.assertIn("pas re-parentable par la session : main a 2 têtes Alembic", res["why"])
        git(wt, "rebase", "-q", "origin/main")
        res = self.reparent(wt, old, (VERS + "r1.py", ("= 'm1'", "= 'm2'")))
        self.refused(res, old, wt, "main a 2 têtes Alembic")

    def test_reparent_refused_when_the_release_has_two_roots(self):
        old, wt = self.forked(release={VERS + "r1.py": mig("r1", "m1"), VERS + "r9.py": mig("r9", "m1")})
        res = self.reparent(wt, old, (VERS + "r1.py", ("= 'm1'", "= 'm2'")))
        self.refused(res, old, wt, "la release a 2 racines")

    def origin_count(self, rev: str) -> int:
        return int(git(self.origin, "rev-list", "--count", f"main..{rev}"))

    def test_reparent_pushes_the_scripts_rebase_and_one_commit_not_the_sessions(self):
        # the session holds the branch (checkout -B), commits a secret, then removes it in its re-parent commit
        old, wt = self.forked()
        git(wt, "checkout", "-q", "-B", BR)
        commit(wt, ".env.local", "TOKEN=abc\n")
        (Path(wt) / ".env.local").unlink()
        res = self.reparent(wt, old, self.ROOT_EDIT, self.TEST_EDIT)
        self.assertEqual(res["status"], "done", res.get("why"))
        new = self.remote(BR)
        self.assertEqual(res["head"], new)
        self.assertEqual(self.origin_count(BR), self.origin_count(old) + 1)   # the release's 3, rebased, + 1
        self.assertEqual(git(self.origin, "log", "--all", "--format=%H", "--", ".env.local"), "")
        ev = [json.loads(line) for f in (self.home / "memory/log/events").glob("*.jsonl") for line in f.read_text().splitlines()]
        [e] = [e for e in ev if e["kind"] == "release.reparent"]
        self.assertEqual((e["new"], git(self.origin, "rev-parse", f"{new}^")), (new, e["rebased"]))
        [mail] = (self.home / "runtime/mailboxes/governor").glob("*-reparent-1.4.0.md")
        self.assertIn(git(self.origin, "diff", f"{new}^", new), mail.read_text())   # the pushed commit is the mailed diff
        # detached on the pushed commit, and the session's local branch moved onto it (improve-2026-10-26-d3):
        # pushed by its name (a PR rebased onto it, a reflex push), it brings back none of its commits
        self.assertEqual(git(wt, "branch", "--show-current"), "")
        self.assertEqual((git(wt, "rev-parse", "HEAD"), git(wt, "rev-parse", f"origin/{BR}"), git(wt, "rev-parse", BR)),
                         (new, new, new))
        self.assertNotIn("+", git(wt, "cherry", f"origin/{BR}", BR))
        self.assertEqual(git(wt, "log", "--format=%H", BR, "--", ".env.local"), "")

    def test_reparent_leaves_a_local_branch_another_worktree_holds_and_says_so(self):
        old, wt = self.forked()
        held = self.checkout.parent / "release-1.4.0"   # bin/verify's worktree on the branch
        git(self.checkout, "worktree", "add", "-q", "-b", BR, str(held), old)
        res = self.reparent(wt, old, self.ROOT_EDIT, self.TEST_EDIT)
        self.assertEqual(res["status"], "done", res.get("why"))
        self.assertEqual(self.remote(BR), res["head"])                      # pushed all the same
        self.assertEqual(git(self.checkout, "rev-parse", BR), old)          # git refused to move it
        [moved] = [x for x in res["left"] if "branche locale" in x["why"]]
        self.assertEqual(moved["who"], "governor")
        self.assertIn(f"la branche locale {BR} n'a pas été déplacée sur {res['head'][:9]}", moved["why"])
        self.assertIn(str(held.resolve()), moved["why"])                    # git's message names the worktree (real path: /private/var on macOS)
        [mail] = (self.home / "runtime/mailboxes/governor").glob("*-reparent-1.4.0.md")
        self.assertIn(moved["why"], mail.read_text())

    def test_reparent_says_a_held_local_branch_carries_the_sessions_unpushed_commits(self):
        # bin/verify's worktree holds the branch; a session took its name anyway (checkout -B resets it,
        # git 2.43 lets it): the name carries the session's commits, git refuses to move it (improve-2026-10-31-d6)
        old, wt = self.forked()
        held = self.checkout.parent / "release-1.4.0"
        git(self.checkout, "worktree", "add", "-q", "-b", BR, str(held), old)
        commit(wt, ".env.local", "TOKEN=abc\n")
        (Path(wt) / ".env.local").unlink()
        self.reparent(wt, old, self.ROOT_EDIT, self.TEST_EDIT, push=False)
        session = git(wt, "rev-parse", "HEAD")
        git(wt, "update-ref", f"refs/heads/{BR}", "HEAD")                   # what checkout -B does to the name
        res = release_sync.reparent(V, old, wt=wt)
        self.assertEqual(res["status"], "done", res.get("why"))
        self.assertEqual(self.remote(BR), res["head"])                      # pushed all the same
        self.assertEqual(git(self.checkout, "rev-parse", BR), session)      # git refused to move it
        [moved] = [x for x in res["left"] if "branche locale" in x["why"]]
        self.assertEqual(moved["who"], "governor")
        self.assertIn(f"la branche locale {BR} porte 2 commits non poussés (git cherry {res['head'][:9]} {BR})", moved["why"])
        self.assertIn("ne jamais la pousser par son nom", moved["why"])
        self.assertIn(str(held.resolve()), moved["why"])                    # git's message names the worktree (real path: /private/var on macOS)
        [mail] = (self.home / "runtime/mailboxes/governor").glob("*-reparent-1.4.0.md")
        self.assertIn(moved["why"], mail.read_text())

    def test_reparent_creates_no_local_branch(self):
        old, wt = self.forked()
        res = self.reparent(wt, old, self.ROOT_EDIT, self.TEST_EDIT)
        self.assertEqual(res["status"], "done", res.get("why"))
        self.assertNotEqual(subprocess.run(["git", "-C", str(self.checkout), "show-ref", "--verify", "--quiet",
                                            f"refs/heads/{BR}"]).returncode, 0)
        self.assertFalse(any("branche locale" in x["why"] for x in res["left"]))

    def test_reparent_pushes_the_checked_tree_not_a_commit_made_after_the_check(self):
        old, wt = self.forked()
        real = release_sync.reparent_check

        def late(*a, **k):
            out = real(*a, **k)
            commit(wt, ".env.local", "TOKEN=abc\n")                         # a second process, after the check
            return out
        with mock.patch.object(release_sync, "reparent_check", late):
            res = self.reparent(wt, old, self.ROOT_EDIT, self.TEST_EDIT)
        self.assertEqual(res["status"], "done", res.get("why"))
        self.assertNotIn(".env.local", git(self.origin, "ls-tree", "-r", "--name-only", BR).splitlines())
        self.assertIn(f"{VERS}r1.py", git(self.origin, "diff", "--name-only", f"{BR}^", BR).splitlines())
        [mail] = (self.home / "runtime/mailboxes/governor").glob("*-reparent-1.4.0.md")
        self.assertNotIn(".env.local", mail.read_text())

    def test_reparent_keeps_the_releases_history_when_the_session_squashed_it(self):
        old, wt = self.forked()
        git(wt, "reset", "-q", "--soft", "origin/main")
        git(wt, "commit", "-qm", "squash")
        res = self.reparent(wt, old, self.ROOT_EDIT, self.TEST_EDIT)
        self.assertEqual(res["status"], "done", res.get("why"))
        self.assertEqual(self.origin_count(BR), self.origin_count(old) + 1)
        self.assertEqual(git(self.origin, "log", "--format=%s", f"main..{BR}").splitlines()[1:],
                         git(self.origin, "log", "--format=%s", f"main..{old}").splitlines())

    def test_reparent_with_the_rebases_tree_pushes_the_rebase_alone(self):
        self.branches({"r.txt": "r\n"}, {"p.txt": "p\n"}, {"m.txt": "m\n"})
        wt, old = RS.worktree(str(self.checkout), V, f"straighten-{V}")
        git(wt, "rebase", "-q", "origin/main")
        res = release_sync.reparent(V, old, wt=wt)
        self.assertEqual(res["status"], "done", res.get("why"))
        self.assertEqual(res["head"], self.remote(BR))
        self.assertEqual(git(self.origin, "rev-parse", f"{BR}^"), self.remote("main"))   # no empty commit on top
        self.assertEqual(git(self.origin, "log", "-1", "--format=%s", BR), "r.txt: r")

    def test_reparent_refuses_mains_migration_put_back_under_the_releases_edit(self):
        # the release edits m1, a migration of main; put back at main's byte, its edit would drop unseen
        old, wt = self.forked(release={VERS + "m1.py": mig("m1", None) + "# release\n",
                                       VERS + "r1.py": mig("r1", "m1"), VERS + "r2.py": mig("r2", "r1"),
                                       self.TEST_R1: 'MIGRATION_UNDER_TEST = "r1"\nPARENT_REVISION = "m1"\n'})
        git(wt, "checkout", "origin/main", "--", VERS + "m1.py")
        res = self.reparent(wt, old, self.ROOT_EDIT, self.TEST_EDIT)
        self.refused(res, old, wt, f"{VERS}m1.py : la release édite cette migration de main")
        self.assertNotIn("n'est plus celle", res["why"])

    def test_reparent_mail_cut_mid_write_leaves_no_md_in_the_box(self):
        old, wt = self.forked()
        self.reparent(wt, old, self.ROOT_EDIT, self.TEST_EDIT, push=False)

        def cut(path, text, *a, **k):
            with open(path, "w") as f:
                f.write(text[:len(text) // 2])
            raise OSError("cut mid-write")
        with mock.patch.object(Path, "write_text", cut), self.assertRaises(OSError):
            release_sync.reparent(V, old, wt=wt)
        box = self.home / "runtime/mailboxes/governor"
        self.assertEqual(list(box.glob("*.md")), [])
        self.assertEqual(len(list(box.glob(".*-reparent-1.4.0.md.part"))), 1)

    def test_pr_held_by_a_running_session_is_skipped(self):
        self.branches({"r.txt": "r\n"}, {"p.txt": "p\n"}, {"m.txt": "m\n"})
        (RS.SESSIONS / "s.json").write_text(json.dumps({"status": "running", "role": "build-1990",
                                                        "scope": {"items": ["issue-1990"]}}))
        pr_before = self.remote(HEAD)
        res, old, _ = self.run_sync(body="Closes #1990")
        self.assertEqual(res["status"], "done")
        self.assertNotEqual(self.remote(BR), old)
        self.assertEqual(self.remote(HEAD), pr_before)
        [left] = self.report()["left"]
        self.assertEqual((left["refs"], left["who"]), ([PR], "governor"))
        self.assertIn("session build-1990", left["why"])

    def test_pr_conflict_is_left_with_its_files(self):
        self.branches({"r.txt": "r\n"}, {"p.txt": "pr\n"}, {"p.txt": "main\n"})
        pr_before = self.remote(HEAD)
        res, old, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        self.assertNotEqual(self.remote(BR), old)                           # the branch still went
        self.assertEqual(self.remote(HEAD), pr_before)
        [left] = self.report()["left"]
        self.assertEqual(left["refs"], [PR])
        self.assertIn("p.txt", left["why"])
        wt = self.checkout / ".claude/worktrees" / HEAD
        self.assertEqual((git(wt, "rev-parse", "HEAD"), git(wt, "status", "--porcelain")), (pr_before, ""))

    def test_range_diff_change_asks_a_new_review(self):
        # main edits line 1, the PR line 3: it rebases cleanly, but its patch's context changed
        self.branches({"r.txt": "r\n"}, {"a.txt": A.replace("line 3", "pr 3")}, {"a.txt": A.replace("line 1", "main 1")})
        res, _, _ = self.run_sync()
        self.assertEqual(res["status"], "done")
        self.assertEqual(git(self.origin, "show", f"{HEAD}:a.txt"), A.replace("line 1", "main 1").replace("line 3", "pr 3").strip())
        [left] = self.report()["left"]
        self.assertEqual((left["refs"], left["who"]), ([PR], "governor"))
        self.assertIn("re-revue", left["why"])
        self.assertEqual(self.verified, [])                                 # neither red nor approved


def load_straighten():
    """bin/straighten as a module (its main() not run), on the release_steps and
    release_sync already imported, so tmp_home's paths hold."""
    import importlib.machinery
    import importlib.util
    path = str(Path(release_sync.__file__).resolve().parent.parent / "straighten")
    loader = importlib.machinery.SourceFileLoader("straighten_under_test", path)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class Wall(Origin):
    """improve-2026-11-01-d6: a sync-<v> session started on a conflict keeps its
    wall (runtime/sync/<v>.wall); the next request that meets the same wall (same
    head, same files, main touching none of them) starts no session."""

    def setUp(self):
        super().setUp()
        self.st = load_straighten()
        self.spawned = []
        for target, attr, val in ((self.st, "C", {"INKLYNE_DIR": str(self.checkout), "INKLYNE_REPO": "o/r"}),
                                  (self.st, "TRIED", {}),
                                  (RS, "spawn", lambda d, v, role, prompt, opts: (self.spawned.append(role),
                                                                                (d / f"{v}.request").unlink(missing_ok=True),
                                                                                f"started {role}")[-1]),
                                  (RS, "conf", lambda *keys: {k: "4" for k in keys}),   # a chantier slot free
                                  (release_sync, "open_prs", lambda repo, br: [])):
            p = mock.patch.object(target, attr, val)
            p.start()
            self.addCleanup(p.stop)

    def request(self):
        (RS.STRAIGHTEN / f"{V}.request").write_text("sync\n")

    def main_moves(self, name: str, text: str):
        git(self.seed, "checkout", "-q", "main")
        commit(self.seed, name, text)
        git(self.seed, "push", "-q", "origin", "main")

    def scan(self) -> str:
        with mock.patch("sys.stdout", new_callable=__import__("io").StringIO) as out:
            self.st.scan_scripted()
            RS.scan(RS.STRAIGHTEN, "straighten-", self.st.start)
        return out.getvalue()

    def wall(self) -> dict:
        return json.loads(release_sync.wall_path(V).read_text())

    def first_session(self) -> str:
        self.branches({"a.txt": "release\n"}, {}, {"a.txt": "main\n"})
        self.request()
        out = self.scan()
        self.assertEqual(self.spawned, [f"sync-{V}"], out)
        old = self.remote(BR)
        self.assertEqual({k: self.wall()[k] for k in ("version", "head", "files", "main")},
                         {"version": V, "head": old, "files": ["a.txt"], "main": self.remote("main")})
        return old

    def test_same_wall_main_moved_elsewhere_starts_no_session(self):
        self.first_session()
        self.main_moves("m.txt", "m\n")
        self.request()
        out = self.scan()
        self.assertEqual(self.spawned, [f"sync-{V}"])                        # no second session
        self.assertFalse((RS.STRAIGHTEN / f"{V}.request").exists())          # the request removed
        self.assertIn("mur inchangé", out)
        self.assertIn("a.txt", out)

    def test_main_touching_a_wall_file_starts_a_session(self):
        self.first_session()
        self.main_moves("a.txt", "main again\n")
        self.request()
        self.assertNotIn("mur inchangé", self.scan())
        self.assertEqual(self.spawned, [f"sync-{V}"] * 2)
        self.assertEqual(self.wall()["main"], self.remote("main"))           # the new session's wall

    def test_new_release_head_starts_a_session(self):
        self.first_session()
        git(self.seed, "checkout", "-q", BR)
        git(self.seed, "pull", "-q", "origin", BR)
        commit(self.seed, "r.txt", "r\n")
        git(self.seed, "push", "-q", "origin", BR)
        self.request()
        self.scan()
        self.assertEqual(self.spawned, [f"sync-{V}"] * 2)
        self.assertEqual(self.wall()["head"], self.remote(BR))

    def test_absent_or_unreadable_wall_starts_a_session(self):
        self.first_session()
        for text in (None, "{not json", json.dumps({"head": self.remote(BR), "files": []}),
                     json.dumps({"head": self.remote(BR), "files": ["a.txt"], "main": "0" * 40})):
            with self.subTest(wall=text):
                if text is None:
                    release_sync.wall_path(V).unlink()
                else:
                    release_sync.wall_path(V).write_text(text)
                n = len(self.spawned)
                self.request()
                self.assertNotIn("mur inchangé", self.scan())
                self.assertEqual(len(self.spawned), n + 1)

    def test_a_migration_wall_watches_its_versions_folder(self):
        self.assertEqual(release_sync.watched([f"{VERS}r1.py", "a.txt"]), sorted(["a.txt", f"{VERS}r1.py", VERS.rstrip("/")]))

    def test_a_done_sync_removes_the_wall_and_a_failed_push_keeps_none(self):
        self.first_session()
        self.assertEqual(release_sync.keep_wall(V, {"status": "failed", "head": "x", "files": [], "main": "y"}), None)
        self.assertFalse(release_sync.wall_path(V).exists())
        release_sync.keep_wall(V, {"status": "conflict", "head": self.remote(BR), "files": ["a.txt"], "main": self.remote("main")})
        self.main_moves("a.txt", A)                                          # main takes its change back: the wall falls
        self.request()
        self.assertIn("rebasée sur main", self.scan())
        self.assertEqual(self.spawned, [f"sync-{V}"])
        self.assertFalse(release_sync.wall_path(V).exists())

class OpenPrs(unittest.TestCase):
    """A gh that hangs or answers garbage is a RuntimeError: bin/straighten's scan
    skips that sync and still starts the other straighten requests."""

    def test_gh_timeout_or_garbage_is_a_runtime_error(self):
        for effect in (subprocess.TimeoutExpired(["gh"], 60),
                       subprocess.CompletedProcess(["gh"], 0, stdout="<html>", stderr="")):
            with self.subTest(effect=type(effect).__name__), \
                    mock.patch.object(release_sync.subprocess, "run",
                                      side_effect=effect if isinstance(effect, Exception) else None,
                                      return_value=effect), \
                    self.assertRaises(RuntimeError):
                release_sync.open_prs("o/r", BR)



if __name__ == "__main__":
    unittest.main()

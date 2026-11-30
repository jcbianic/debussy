"""`debussy.git.clone_tree`: the shape of a clone read from its refs, on a real repository (a bare origin, a clone of it, worktrees)."""

import subprocess
from pathlib import Path

import pytest

from debussy.git import clone_tree


def run(where, *args):
    r = subprocess.run(
        ["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True, text=True
    )
    return r.stdout.strip()


def commits(where, n, tag):
    for i in range(n):
        (Path(where) / f"{tag}{i}.txt").write_text(f"{tag}{i}\n")
        run(where, "add", "-A")
        run(where, "commit", "-qm", f"{tag} {i}")


@pytest.fixture
def clone(tmp_path):
    """`main` of 6 commits, pushed; `a` forked 2 behind with 3 commits of its own, 1 not pushed, a worktree on it; `b` with no upstream;
    `c` whose upstream was deleted."""
    origin, root = tmp_path / "origin.git", tmp_path / "root"
    run(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    run(tmp_path, "clone", "-q", str(origin), str(root))
    run(root, "checkout", "-q", "-b", "main")
    commits(root, 4, "m")
    run(root, "checkout", "-q", "-b", "a")
    commits(root, 2, "a")
    run(root, "push", "-q", "-u", "origin", "a")
    commits(root, 1, "u")  # not pushed
    run(root, "checkout", "-q", "main")
    commits(root, 2, "n")
    run(root, "push", "-q", "-u", "origin", "main")
    run(root, "remote", "set-head", "origin", "main")
    run(root, "branch", "b", "main")
    run(root, "branch", "c", "main")
    run(root, "push", "-q", "-u", "origin", "c")
    run(root, "push", "-q", "origin", "--delete", "c")
    run(root, "fetch", "-q", "--prune")
    run(root, "worktree", "add", "-q", str(tmp_path / "wt-a"), "a")
    return root


def counts(root, branch):
    ahead_behind = run(root, "rev-list", "--left-right", "--count", f"main...{branch}").split()
    return int(ahead_behind[1]), int(ahead_behind[0])  # ahead: its own commits; behind: the trunk's it lacks


def test_the_trunk_is_the_default_branch_of_the_remote_and_has_its_head(clone):
    t = clone_tree(clone)
    assert (t.answered, t.trunk, t.trunk_from) == (True, "main", "origin")
    assert t.head == run(clone, "rev-parse", "--short", "origin/main") and t.current == "main"


def test_each_branch_says_its_commits_ahead_of_and_behind_the_trunk(clone):
    t = clone_tree(clone)
    assert {b.name for b in t.branches} == {"a", "b", "c"}  # the trunk is not one of its branches
    for b in t.branches:
        assert (b.ahead, b.behind) == counts(clone, b.name)
    a = next(b for b in t.branches if b.name == "a")
    assert (a.ahead, a.behind) == (3, 2)
    assert a.behind == int(run(clone, "rev-list", "--count", f"{run(clone, 'merge-base', 'main', 'a')}..main"))


def test_a_branch_says_what_it_follows_and_what_it_has_not_pushed(clone):
    by = {b.name: b for b in clone_tree(clone).branches}
    assert (by["a"].upstream, by["a"].unpushed, by["a"].gone) == ("origin/a", 1, False)
    assert (by["b"].upstream, by["b"].unpushed, by["b"].gone) == ("", 0, False)
    assert (by["c"].upstream, by["c"].gone) == ("origin/c", True)


def test_a_branch_says_where_it_is_checked_out_and_its_last_commit(clone, tmp_path):
    by = {b.name: b for b in clone_tree(clone).branches}
    assert Path(by["a"].worktree).resolve() == (tmp_path / "wt-a").resolve() and by["b"].worktree == ""
    assert (by["a"].subject, by["a"].commit) == ("u 0", run(clone, "rev-parse", "--short", "a"))
    assert by["a"].committed_at.endswith("Z")


def test_the_branches_come_newest_first(clone, monkeypatch):
    run(clone, "checkout", "-q", "b")
    (clone / "late.txt").write_text("late\n")
    run(clone, "add", "-A")
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2099-01-01T00:00:00Z")
    run(clone, "commit", "-qm", "late")
    assert clone_tree(clone).branches[0].name == "b"


def test_without_a_default_branch_on_the_remote_the_trunk_is_the_branch_of_the_root(clone):
    run(clone, "remote", "set-head", "origin", "--delete")
    t = clone_tree(clone)
    assert (t.answered, t.trunk, t.trunk_from, t.current) == (True, "main", "head", "main")
    assert t.head == run(clone, "rev-parse", "--short", "main") and {b.name for b in t.branches} == {"a", "b", "c"}


def test_a_clone_never_fetched_has_no_date_and_one_fetched_has_one(clone, tmp_path):
    assert clone_tree(clone).fetched_at.endswith("Z")
    lone = tmp_path / "lone"
    lone.mkdir()
    run(lone, "init", "-q", "-b", "main")
    commits(lone, 1, "x")
    t = clone_tree(lone)
    assert (t.answered, t.trunk, t.fetched_at) == (True, "main", "")


def test_a_folder_that_is_no_repository_does_not_answer(tmp_path):
    assert clone_tree(tmp_path).answered is False
    assert clone_tree(tmp_path / "gone").answered is False

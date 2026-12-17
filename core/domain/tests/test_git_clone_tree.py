"""`debussy.git.clone_tree`: the shape of a clone read from its refs, on a real repository (a bare origin, a clone of it, worktrees)."""

import os
import shutil
import stat
import subprocess
import time
from pathlib import Path

import pytest

from debussy.git import clone_tree, retire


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


# ---- the worktrees (card 254, T1b): the root's and the drawn branches' state, at a bounded cost, with no lock and no fetch ----


def shim(tmp_path, monkeypatch, slow=""):
    """A `git` ahead of the real one on the PATH: it logs each argv, and sleeps 6 s on the `status` of a folder whose name holds `slow`."""
    real, log, bin_ = shutil.which("git"), tmp_path / "argv.log", tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    script = bin_ / "git"
    hang = f'case "$*" in *{slow}*status*) exec sleep 6;; esac\n' if slow else ""
    script.write_text(f'#!/bin/sh\nprintf \'%s\\n\' "$*" >> "{log}"\n{hang}exec {real} "$@"\n')
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bin_}{os.pathsep}{os.environ['PATH']}")
    return log


def state(t, name):
    s = next(b for b in t.branches if b.name == name).state
    assert s is not None
    return s


def rooted(t):
    assert t.root is not None
    return t.root


def read(log):
    return log.read_text().splitlines() if log.exists() else []


def names(*wanted):
    return lambda t: [b.name for b in t.branches if b.name in wanted]


def test_the_root_and_a_drawn_worktree_say_their_state(clone, tmp_path):
    (tmp_path / "wt-a" / "new.txt").write_text("x\n")
    (tmp_path / "wt-a" / "a0.txt").write_text("changed\n")
    t = clone_tree(clone, names("a"))
    by = {b.name: b for b in t.branches}
    s = state(t, "a")
    assert (s.answered, s.missing, s.modified, s.conflict, s.operation) == (True, False, 2, False, "")
    assert (rooted(t).path, rooted(t).modified, rooted(t).answered) == (str(clone), 0, True)
    assert by["b"].state is None and by["c"].state is None  # not drawn, so not read; and none has a worktree


def test_a_branch_not_drawn_has_its_worktree_left_unread(clone, tmp_path):
    (tmp_path / "wt-a" / "new.txt").write_text("x\n")
    t = clone_tree(clone)
    assert next(b for b in t.branches if b.name == "a").state is None and rooted(t)


def test_reading_takes_no_lock_and_touches_no_index(clone, tmp_path):
    """A tracked file whose stat is stale makes an ordinary `git status` rewrite the index; reading the clone does not."""
    wt = tmp_path / "wt-a"
    index = Path(run(wt, "rev-parse", "--path-format=absolute", "--git-path", "index"))
    stale = Path(wt / "a0.txt")

    def touch():
        os.utime(stale, (1_000_000, 1_000_000))
        os.utime(index, (2_000_000, 2_000_000))

    touch()
    clone_tree(clone, names("a"))
    assert index.stat().st_mtime == 2_000_000 and not index.with_name("index.lock").exists()
    touch()  # the control: the same scenario with an ordinary status changes the index, so this test can fail
    run(wt, "status", "--porcelain")
    assert index.stat().st_mtime != 2_000_000


def test_the_cost_is_three_reads_and_one_per_worktree_read_with_no_lock_and_no_fetch(clone, tmp_path, monkeypatch):
    for i in range(30):
        run(clone, "branch", f"b{i:02d}", "main")
    for i in range(20):  # a worktree on the first twenty
        run(clone, "worktree", "add", "-q", str(tmp_path / f"w{i:02d}"), f"b{i:02d}")
    log = shim(tmp_path, monkeypatch)
    drawn = [f"b{i:02d}" for i in range(10, 25)]  # fifteen drawn, ten of them with a worktree (b10..b19)
    t = clone_tree(clone, lambda _: drawn)
    argv = read(log)
    assert sum(b.state is not None for b in t.branches) == 10
    assert len(argv) == 3 + 10 + 1  # for-each-ref, worktree list, the last fetch; each worktree drawn, and the root
    assert all("--no-optional-locks" in a.split() for a in argv) and not any(" fetch" in a for a in argv)
    assert sum(" status " in f" {a} " for a in argv) == 11


def test_a_worktree_whose_folder_is_gone_is_missing_and_its_status_is_not_asked(clone, tmp_path, monkeypatch):
    run(clone, "worktree", "add", "-q", str(tmp_path / "wt-b"), "b")
    shutil.rmtree(tmp_path / "wt-b")
    log = shim(tmp_path, monkeypatch)
    t = clone_tree(clone, names("a", "b"))
    assert (state(t, "b").missing, state(t, "a").missing, state(t, "a").answered) == (True, False, True)
    assert not any("wt-b" in a for a in read(log) if " status " in f" {a} ")


@pytest.mark.slow
def test_a_worktree_that_does_not_answer_in_time_says_so_and_the_others_are_read(clone, tmp_path, monkeypatch):
    run(clone, "worktree", "add", "-q", str(tmp_path / "wt-slow"), "b")
    shim(tmp_path, monkeypatch, slow="wt-slow")
    started = time.monotonic()
    t = clone_tree(clone, names("a", "b"))
    assert time.monotonic() - started < 5.0 + 2.5  # one read stopped at its 5 s, not 6
    assert (state(t, "b").answered, state(t, "b").missing) == (False, False)
    assert (state(t, "a").answered, rooted(t).answered) == (True, True)


def test_a_conflict_is_told_with_the_merge_under_way(clone, tmp_path):
    wt = tmp_path / "wt-a"
    (clone / "same.txt").write_text("main\n")
    run(clone, "add", "-A")
    run(clone, "commit", "-qm", "main side")
    (wt / "same.txt").write_text("a\n")
    run(wt, "add", "-A")
    run(wt, "commit", "-qm", "a side")
    subprocess.run(["git", "-C", str(wt), "merge", "main"], capture_output=True)  # conflicts: add/add on same.txt
    s = state(clone_tree(clone, names("a")), "a")
    assert (s.conflict, s.operation) == (True, "merge")


def test_a_rebase_under_way_is_read_from_the_administrative_folder_of_a_linked_worktree(clone, tmp_path):
    wt = tmp_path / "wt-a"
    (Path(run(wt, "rev-parse", "--path-format=absolute", "--git-dir")) / "rebase-merge").mkdir()
    s = state(clone_tree(clone, names("a")), "a")
    assert (s.operation, s.conflict) == ("rebase", False)


def test_the_root_in_a_merge_says_so_with_its_own_git_folder(clone):
    (clone / ".git" / "MERGE_HEAD").write_text(run(clone, "rev-parse", "HEAD") + "\n")
    assert rooted(clone_tree(clone)).operation == "merge"


def test_a_detached_head_is_listed_and_never_drawn(clone, tmp_path):
    run(clone, "worktree", "add", "-q", "--detach", str(tmp_path / "wt-d"), "main")
    t = clone_tree(clone, lambda t: [b.name for b in t.branches])
    [d] = t.detached
    assert Path(d.path).resolve() == (tmp_path / "wt-d").resolve() and d.commit == run(clone, "rev-parse", "--short=7", "main")
    assert "wt-d" not in " ".join(b.worktree for b in t.branches)


def test_a_branch_owns_its_upstream_when_it_is_the_branch_of_its_name_on_origin(clone):
    run(clone, "branch", "--track", "d", "origin/main")  # follows another branch's name: not its own
    by = {b.name: b for b in clone_tree(clone).branches}
    assert (by["a"].own, by["b"].own, by["c"].own, by["d"].own) == (True, False, True, False)  # c's upstream is gone, but it was its own


# ---- card 554: retire, the one write into the Product ----


def listed(root):
    return [
        line.removeprefix("worktree ") for line in run(root, "worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")
    ]


def test_retire_removes_a_clean_worktree_and_keeps_its_branch(clone, tmp_path):
    wt = tmp_path / "wt-a"
    seen = []

    def keep(s):
        seen.append(s)
        return ""

    assert retire(clone, wt, keep) == ("", "")
    assert str(wt.resolve()) not in [str(Path(p).resolve()) for p in listed(clone)] and not wt.exists()
    assert run(clone, "branch", "--list", "a") != ""  # the branch and its commits stay
    assert seen and seen[0].modified == 0


def test_retire_asks_keep_with_the_worktree_read_now_and_keeps_it_when_keep_says_why(clone, tmp_path):
    wt = tmp_path / "wt-a"
    (wt / "late.txt").write_text("written after any earlier read\n")
    assert retire(clone, wt, lambda s: "modified" if s.modified else "") == ("modified", "")
    assert wt.exists() and str(wt.resolve()) in [str(Path(p).resolve()) for p in listed(clone)]


def test_retire_never_forces_git_has_the_last_word(clone, tmp_path):
    wt = tmp_path / "wt-a"
    (wt / "late.txt").write_text("untracked\n")
    why, said = retire(clone, wt, lambda s: "")  # keep was wrong: git refuses all the same
    assert why == "refused" and said and wt.exists()  # git's own words


def test_retire_is_refused_for_a_locked_worktree(clone, tmp_path):
    wt = tmp_path / "wt-a"
    run(clone, "worktree", "lock", str(wt))
    why, said = retire(clone, wt, lambda s: "")
    assert why == "refused" and said and wt.exists()


def test_retire_is_refused_for_the_main_tree(clone):
    why, said = retire(clone, clone, lambda s: "")
    assert why == "refused" and said and clone.exists()


def test_retire_tells_keep_a_folder_that_is_gone_is_missing(clone, tmp_path):
    wt = tmp_path / "wt-a"
    shutil.rmtree(wt)
    seen = []

    def keep(s):
        seen.append(s)
        return "missing"

    assert retire(clone, wt, keep) == ("missing", "")
    assert seen[0].missing


def test_retire_tells_keep_a_rebase_under_way(clone, tmp_path):
    wt = tmp_path / "wt-a"
    admin = Path(run(wt, "rev-parse", "--absolute-git-dir"))
    (admin / "rebase-merge").mkdir()
    seen = []

    def keep(s):
        seen.append(s)
        return s.operation

    assert retire(clone, wt, keep) == ("rebase", "")
    assert seen[0].operation == "rebase" and wt.exists()

"""`debussy.git.clone_tree`'s worktrees (card 254, T1b): the state of the root's and of the drawn branches' worktrees, read at a bounded cost
with no lock and no fetch, on a real repository."""

import os
import shutil
import stat
import subprocess
import time
from pathlib import Path

import pytest

from debussy.git import clone_tree

from .test_git_clone_tree import clone, commits, run  # noqa: F401  (the fixture: a clone, a bare origin, a worktree on `a`)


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


def read(log):
    return log.read_text().splitlines() if log.exists() else []


def names(*wanted):
    return lambda t: [b.name for b in t.branches if b.name in wanted]


def test_the_root_and_a_drawn_worktree_say_their_state(clone, tmp_path):
    (tmp_path / "wt-a" / "new.txt").write_text("x\n")
    (tmp_path / "wt-a" / "a0.txt").write_text("changed\n")
    t = clone_tree(clone, names("a"))
    by = {b.name: b for b in t.branches}
    s = by["a"].state
    assert (s.answered, s.missing, s.modified, s.conflict, s.operation) == (True, False, 2, False, "")
    assert (t.root.path, t.root.modified, t.root.answered) == (str(clone), 0, True)
    assert by["b"].state is None and by["c"].state is None  # not drawn, so not read; and none has a worktree


def test_a_branch_not_drawn_has_its_worktree_left_unread(clone, tmp_path):
    (tmp_path / "wt-a" / "new.txt").write_text("x\n")
    t = clone_tree(clone)
    assert next(b for b in t.branches if b.name == "a").state is None and t.root is not None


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
    by = {b.name: b for b in clone_tree(clone, names("a", "b")).branches}
    assert (by["b"].state.missing, by["a"].state.missing, by["a"].state.answered) == (True, False, True)
    assert not any("wt-b" in a for a in read(log) if " status " in f" {a} ")


@pytest.mark.slow
def test_a_worktree_that_does_not_answer_in_time_says_so_and_the_others_are_read(clone, tmp_path, monkeypatch):
    run(clone, "worktree", "add", "-q", str(tmp_path / "wt-slow"), "b")
    shim(tmp_path, monkeypatch, slow="wt-slow")
    started = time.monotonic()
    by = {b.name: b for b in clone_tree(clone, names("a", "b")).branches}
    assert time.monotonic() - started < 5.0 + 2.5  # one read stopped at its 5 s, not 6
    assert (by["b"].state.answered, by["b"].state.missing) == (False, False)
    assert (by["a"].state.answered, clone_tree(clone).root.answered) == (True, True)


def test_a_conflict_is_told_with_the_merge_under_way(clone, tmp_path):
    wt = tmp_path / "wt-a"
    (clone / "same.txt").write_text("main\n")
    run(clone, "add", "-A")
    run(clone, "commit", "-qm", "main side")
    (wt / "same.txt").write_text("a\n")
    run(wt, "add", "-A")
    run(wt, "commit", "-qm", "a side")
    subprocess.run(["git", "-C", str(wt), "merge", "main"], capture_output=True)  # conflicts: add/add on same.txt
    s = next(b for b in clone_tree(clone, names("a")).branches if b.name == "a").state
    assert (s.conflict, s.operation) == (True, "merge")


def test_a_rebase_under_way_is_read_from_the_administrative_folder_of_a_linked_worktree(clone, tmp_path):
    wt = tmp_path / "wt-a"
    (Path(run(wt, "rev-parse", "--path-format=absolute", "--git-dir")) / "rebase-merge").mkdir()
    s = next(b for b in clone_tree(clone, names("a")).branches if b.name == "a").state
    assert (s.operation, s.conflict) == ("rebase", False)


def test_the_root_in_a_merge_says_so_with_its_own_git_folder(clone):
    (clone / ".git" / "MERGE_HEAD").write_text(run(clone, "rev-parse", "HEAD") + "\n")
    assert clone_tree(clone).root.operation == "merge"


def test_a_detached_head_is_listed_and_never_drawn(clone, tmp_path):
    run(clone, "worktree", "add", "-q", "--detach", str(tmp_path / "wt-d"), "main")
    t = clone_tree(clone, lambda t: [b.name for b in t.branches])
    [d] = t.detached
    assert Path(d.path).resolve() == (tmp_path / "wt-d").resolve() and d.commit == run(clone, "rev-parse", "--short=7", "main")
    assert "wt-d" not in " ".join(b.worktree for b in t.branches)

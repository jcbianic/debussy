"""`debussy.git.position`: where a folder stands against the branch it follows, read on real repositories (a bare origin, two clones)."""

import fcntl
import os
import subprocess
import threading
import time
from pathlib import Path

import pytest

from debussy.git import position, refresh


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
def pair(tmp_path):
    """A bare origin on `main` with one commit, `here` and `other` cloned from it."""
    origin = tmp_path / "origin.git"
    run(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    run(tmp_path, "clone", "-q", str(origin), str(tmp_path / "here"))
    here = tmp_path / "here"
    run(here, "checkout", "-q", "-b", "main")
    commits(here, 1, "a")
    run(here, "push", "-q", "-u", "origin", "main")
    run(tmp_path, "clone", "-q", str(origin), str(tmp_path / "other"))
    return here, tmp_path / "other", origin


def state(where):
    return run(where, "rev-parse", "HEAD"), run(where, "rev-parse", "refs/heads/main"), run(where, "status", "--porcelain")


@pytest.mark.proves("343:C1")
def test_a_folder_behind_its_upstream_counts_the_commits_and_lists_the_first_five(pair):
    here, other, _ = pair
    commits(other, 6, "n")
    run(other, "push", "-q")
    assert refresh(here, prune=False, remote=None)
    p = position(here)
    assert p.answered and p.branch == "main" and p.upstream == "origin/main" and not p.gone
    assert p.behind == 6 and p.ahead == 0
    assert [i.subject for i in p.incoming] == ["n 5", "n 4", "n 3", "n 2", "n 1"]
    assert all(len(i.commit) >= 7 and i.when.endswith("Z") for i in p.incoming)
    assert p.pull == f"git -C {here} pull --ff-only"
    assert p.fetched


@pytest.mark.proves("343:C3")
def test_a_commit_made_here_is_ahead_and_when_both_sides_moved_the_pull_rebases(pair):
    here, other, _ = pair
    commits(here, 1, "h")
    p = position(here)
    assert (p.ahead, p.behind, p.pull) == (1, 0, "")
    commits(other, 1, "o")
    run(other, "push", "-q")
    refresh(here, prune=False, remote=None)
    p = position(here)
    assert (p.ahead, p.behind) == (1, 1) and p.pull == f"git -C {here} pull --rebase"


@pytest.mark.proves("343:C4")
def test_a_tracked_file_modified_is_counted_and_an_untracked_one_is_not(pair):
    here, _, _ = pair
    (here / "new.txt").write_text("x")
    assert position(here).modified == 0
    (here / "a0.txt").write_text("changed")
    assert position(here).modified == 1


@pytest.mark.proves("343:C6")
def test_reading_and_fetching_the_position_move_neither_head_nor_branch_nor_tree(pair):
    here, other, _ = pair
    commits(other, 2, "n")
    run(other, "push", "-q")
    (here / "a0.txt").write_text("changed")
    before = state(here)
    position(here)
    refresh(here, prune=False, remote=None)
    assert state(here) == before


@pytest.mark.proves("343:C9")
def test_a_detached_head_no_upstream_and_a_gone_upstream_say_their_state(pair, tmp_path):
    here, _, _ = pair
    run(here, "checkout", "-q", "-b", "solo")
    p = position(here)
    assert (p.branch, p.upstream, p.gone, p.behind, p.pull) == ("solo", "", False, 0, "")
    run(here, "push", "-q", "-u", "origin", "solo")
    run(here, "push", "-q", "origin", "--delete", "solo")
    run(here, "fetch", "-q", "--prune")
    p = position(here)
    assert p.upstream == "origin/solo" and p.gone
    run(here, "checkout", "-q", "--detach")
    p = position(here)
    assert p.branch == "" and p.commit and not p.gone


def test_a_folder_in_no_repository_is_not_answered_and_starts_no_process(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("a process was started"))
    assert position(tmp_path / "nowhere").answered is False
    assert position(tmp_path).answered is False


def test_the_remote_fetched_is_the_one_the_branch_follows(pair, tmp_path):
    here, other, origin = pair
    run(tmp_path, "clone", "-q", "--bare", str(origin), str(tmp_path / "up.git"))
    run(here, "remote", "add", "upstream", str(tmp_path / "up.git"))
    run(here, "fetch", "-q", "upstream")
    run(here, "branch", "-q", "-u", "upstream/main", "main")
    commits(other, 1, "n")
    run(other, "push", "-q", str(tmp_path / "up.git"), "main")
    assert refresh(here, prune=False, remote=None)
    assert position(here).behind == 1 and position(here).upstream == "upstream/main"
    assert run(here, "rev-parse", "origin/main") != run(here, "rev-parse", "upstream/main")


def test_a_fetch_waits_while_a_push_holds_the_repository(pair):
    here, _, _ = pair
    done = []
    fd = os.open(here / ".git" / "debussy.lock", os.O_RDWR | os.O_CREAT)  # the push's lock: the repository's, by its file
    fcntl.flock(fd, fcntl.LOCK_EX)
    try:
        t = threading.Thread(target=lambda: done.append(refresh(here, prune=False, remote=None)))
        t.start()
        time.sleep(0.5)
        assert not done
    finally:
        os.close(fd)
    t.join(10)
    assert done == [True]

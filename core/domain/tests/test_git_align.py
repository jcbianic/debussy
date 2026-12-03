"""What the module Git says of the instance's root before it is aligned, and the one write it does there: a fast-forward (card 331, T2)."""

import subprocess

import pytest

from conftest import git as run
from debussy.git import forward, standing
from debussy.kernel.errors import DomainError, Kind


@pytest.fixture
def pair(tmp_path):
    """A bare remote and a clone of it, the root: `master` with one commit, `boards/x.toml`."""
    remote, root = tmp_path / "remote.git", tmp_path / "root"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "master", str(remote)], check=True)
    seed = tmp_path / "seed"
    subprocess.run(["git", "clone", "-q", str(remote), str(seed)], check=True, capture_output=True)
    (seed / "boards").mkdir()
    (seed / "boards" / "x.toml").write_text("one\n")
    run(seed, "add", "-A")
    run(seed, "commit", "-qm", "one")
    run(seed, "push", "-q", "origin", "HEAD:master")
    subprocess.run(["git", "clone", "-q", str(remote), str(root)], check=True, capture_output=True)
    return root, seed


def test_a_clean_root_on_the_default_branch_is_standing_even_with_the_remote_ahead(pair):
    root, seed = pair
    s = standing(root)
    assert (s.branch, s.default, s.ahead, s.behind, s.modified, s.untracked) == ("master", "master", 0, 0, (), ())
    (seed / "boards" / "x.toml").write_text("two\n")
    run(seed, "commit", "-qam", "two")
    run(seed, "push", "-q", "origin", "HEAD:master")
    run(root, "fetch", "-q")
    assert (standing(root).ahead, standing(root).behind) == (0, 1)


def test_standing_says_the_modified_and_the_untracked_files_and_the_commits_the_remote_lacks(pair):
    root, _ = pair
    (root / "boards" / "x.toml").write_text("local\n")
    (root / "boards" / "y.toml").write_text("new\n")
    run(root, "checkout", "-q", "-b", "other")
    s = standing(root)
    assert (s.branch, s.modified, s.untracked) == ("other", ("boards/x.toml",), ("boards/y.toml",))
    run(root, "commit", "-qam", "local")
    assert standing(root).ahead == 1


def test_forward_moves_to_the_remote_and_says_what_changed(pair):
    root, seed = pair
    before = run(root, "rev-parse", "HEAD").strip()
    (seed / "boards" / "x.toml").write_text("two\n")
    run(seed, "commit", "-qam", "two")
    run(seed, "push", "-q", "origin", "HEAD:master")
    run(root, "fetch", "-q")
    moved = forward(root)
    assert (moved.start, moved.end) == (before, run(root, "rev-parse", "HEAD").strip()) and moved.start != moved.end
    assert moved.paths == ("boards/x.toml",) and (root / "boards" / "x.toml").read_text() == "two\n"


def test_forward_never_merges(pair):
    root, seed = pair
    (seed / "boards" / "x.toml").write_text("two\n")
    run(seed, "commit", "-qam", "two")
    run(seed, "push", "-q", "origin", "HEAD:master")
    (root / "boards" / "x.toml").write_text("local\n")
    run(root, "commit", "-qam", "local")
    run(root, "fetch", "-q")
    head = run(root, "rev-parse", "HEAD")
    with pytest.raises(DomainError) as e:
        forward(root)
    assert e.value.kind is Kind.REFUSED and run(root, "rev-parse", "HEAD") == head

"""`debussy.git.published`: the short id of the last commit of a file nothing waits of, '' while something does, None when git cannot say."""

import subprocess

import pytest

from debussy.git import published


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    """A clone level with its remote, of two files."""
    origin, clone = tmp_path / "origin", tmp_path / "clone"
    origin.mkdir()
    git(origin, "init", "-q", "-b", "main")
    (origin / "agents").mkdir()
    (origin / "agents/a.toml").write_text("one\n")
    git(origin, "add", ".")
    git(origin, "commit", "-q", "-m", "first")
    (origin / "other.txt").write_text("x\n")
    git(origin, "add", ".")
    git(origin, "commit", "-q", "-m", "other")  # a later commit of another file is not this file's
    git(tmp_path, "clone", "-q", str(origin), str(clone))
    return clone


def test_a_file_as_the_remote_has_it_says_the_last_commit_that_touched_it(repo):
    assert published(repo, "agents/a.toml") == git(repo, "log", "-1", "--format=%h", "--", "agents/a.toml")


def test_a_file_waits_while_it_is_modified_staged_or_committed_ahead_and_another_does_not(repo):
    (repo / "agents/a.toml").write_text("two\n")
    assert published(repo, "agents/a.toml") == ""
    git(repo, "add", "agents/a.toml")
    assert published(repo, "agents/a.toml") == ""
    git(repo, "commit", "-q", "-m", "ahead")
    assert published(repo, "agents/a.toml") == ""
    assert published(repo, "other.txt")


def test_an_untracked_file_waits_and_one_git_never_knew_says_none(repo):
    (repo / "agents/new.toml").write_text("n\n")
    assert published(repo, "agents/new.toml") == ""
    assert published(repo, "agents/nowhere.toml") is None


def test_a_folder_that_is_no_repository_or_has_no_remote_says_none(tmp_path):
    (tmp_path / "f").write_text("x")
    assert published(tmp_path, "f") is None
    git(tmp_path, "init", "-q")
    assert published(tmp_path, "f") is None
    assert published(tmp_path / "gone", "f") is None

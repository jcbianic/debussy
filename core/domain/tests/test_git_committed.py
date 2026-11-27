"""`debussy.git.committed`: the short id of the last commit of a file, when the file holds nothing that was not committed."""

import subprocess

from debussy.git import committed


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def repo_with(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / "agents").mkdir()
    (tmp_path / "agents/a.toml").write_text("one\n")
    (tmp_path / "other.txt").write_text("x\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "first")
    return tmp_path


def test_a_clean_file_says_the_last_commit_that_touched_it(tmp_path):
    repo = repo_with(tmp_path)
    (repo / "other.txt").write_text("y\n")
    git(repo, "commit", "-q", "-am", "other")  # a later commit of another file is not this file's
    assert committed(repo, "agents/a.toml") == git(repo, "log", "-1", "--format=%h", "--", "agents/a.toml")


def test_a_modified_file_says_none_even_when_another_file_is_what_was_committed_last(tmp_path):
    repo = repo_with(tmp_path)
    (repo / "agents/a.toml").write_text("two\n")
    assert committed(repo, "agents/a.toml") is None


def test_a_staged_file_not_yet_committed_says_none(tmp_path):
    repo = repo_with(tmp_path)
    (repo / "agents/a.toml").write_text("two\n")
    git(repo, "add", "agents/a.toml")
    assert committed(repo, "agents/a.toml") is None


def test_an_untracked_file_says_none(tmp_path):
    repo = repo_with(tmp_path)
    (repo / "agents/new.toml").write_text("n\n")
    assert committed(repo, "agents/new.toml") is None


def test_a_file_never_committed_or_absent_says_none(tmp_path):
    repo = repo_with(tmp_path)
    assert committed(repo, "agents/nowhere.toml") is None


def test_a_folder_that_is_no_repository_says_none(tmp_path):
    (tmp_path / "f").write_text("x")
    assert committed(tmp_path, "f") is None

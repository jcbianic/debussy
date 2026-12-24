"""The repositories the suite's `conftest.py` makes once a worker and writes again for each test (`built`, `committed`, `cloned`): each is
what git makes, in the test's own folder, and holds nothing of what another test did to its own."""

import os
import subprocess

import pytest

from conftest import built, cloned, committed, git, landed
from debussy.kernel.errors import DomainError

RUNS: list[str] = []


def worked(at, name):
    """A repository `name` of one commit, a clone of it and a worktree of that clone."""
    RUNS.append(name)
    git(at, "init", "-q", "-b", "main", str(at / name))
    (at / name / "a.txt").write_text("one\n")
    (at / name / "run.sh").write_text("#!/bin/sh\n")
    (at / name / "run.sh").chmod(0o755)
    git(at / name, "add", "-A"), git(at / name, "commit", "-q", "-m", "one")
    git(at, "clone", "-q", str(at / name), str(at / "clone"))
    git(at / "clone", "worktree", "add", "-q", "-b", "work", str(at / "tree"))


def files_of(folder):
    """Each file under `folder`: its content, its mode."""
    return {str(p.relative_to(folder)): (p.read_bytes(), p.stat().st_mode) for p in folder.rglob("*") if p.is_file()}


def test_a_repository_is_made_once_and_each_test_has_one_that_no_other_touches(tmp_path):
    mine, next_one = built(tmp_path / "mine", worked, "once"), tmp_path / "next"
    as_given = files_of(mine)
    git(mine / "tree", "commit", "-q", "--allow-empty", "-m", "mine")
    git(mine / "clone", "config", "user.name", "someone")
    for file in mine.rglob("*"):  # and over every byte of it, in place
        if file.is_file():
            file.chmod(0o644)
            file.write_bytes(b"spoiled")
    built(next_one, worked, "once")
    assert RUNS.count("once") == 1
    given = {path: (data.replace(os.fsencode(next_one), os.fsencode(mine)), mode) for path, (data, mode) in files_of(next_one).items()}
    assert given == as_given and len(given) > 30
    git(next_one / "clone", "fsck", "--strict")
    assert not git(next_one / "clone", "status", "--porcelain") and git(next_one / "tree", "log", "--format=%s").split() == ["one"]


def test_a_copy_names_its_own_folder_and_its_clone_fetches_from_the_repository_beside_it(tmp_path):
    at = built(tmp_path / "x", worked, "lib")
    assert git(at / "clone", "remote", "get-url", "origin").strip() == str(at / "lib")
    assert [line.split()[0] for line in git(at / "clone", "worktree", "list").splitlines()] == [str(at / "clone"), str(at / "tree")]
    git(at / "lib", "commit", "-q", "--allow-empty", "-m", "two")
    git(at / "tree", "fetch", "-q")
    assert git(at / "tree", "log", "-1", "--format=%s", "origin/main").strip() == "two"
    assert os.access(at / "tree" / "run.sh", os.X_OK) and not os.access(at / "tree" / "a.txt", os.X_OK)


def test_a_folder_that_holds_some_of_it_already_takes_no_copy(tmp_path):
    (tmp_path / "clone").mkdir()
    with pytest.raises(AssertionError, match="has some of what `worked` makes"):
        built(tmp_path, worked, "lib")
    assert os.listdir(tmp_path) == ["clone"]


def test_what_git_reads_of_the_environment_makes_another_repository(tmp_path, monkeypatch):
    dated = lambda at: git(built(at, worked, "lib") / "lib", "log", "-1", "--format=%cI").strip()  # noqa: E731
    now = dated(tmp_path / "now")
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2030-01-02T03:04:05Z")
    assert dated(tmp_path / "then").startswith("2030-01-02T03:04:05") and not now.startswith("2030")


def test_a_git_that_writes_nothing_is_not_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "", ""))
    with pytest.raises(AssertionError, match="nothing was made for committed"):
        committed(tmp_path / "never seen")
    monkeypatch.undo()
    (tmp_path / "never seen").mkdir()
    (tmp_path / "never seen" / "a").touch()
    assert len(committed(tmp_path / "never seen")) == 40


def test_all_of_a_folder_is_committed_as_git_does_it_from_memory_too(tmp_path):
    """Two folders written the same have the same commits, on the same one before: `git add -A` and `git commit`, and their trees."""
    made = []
    for one in ("a", "b"):
        root = tmp_path / one
        (root / "skills").mkdir(parents=True)
        (root / "skills" / "SKILL.md").write_text("Test first.\n")
        (root / "link").symlink_to("skills/SKILL.md")
        first = committed(root)
        (root / "link").unlink(), (root / "skills" / "SKILL.md").write_text("Test first, always.\n")
        made.append((first, committed(root, "later")))
        assert not git(root, "status", "--porcelain") and git(root, "fsck", "--strict") == ""
        assert git(root, "log", "--format=%H %s").splitlines() == [f"{made[-1][1]} later", f"{first} all"]
        assert git(root, "show", "--format=", "--name-status", "HEAD").split() == ["D", "link", "M", "skills/SKILL.md"]
    assert made[0] == made[1]
    (alone := tmp_path / "c" / "skills").mkdir(parents=True)
    (alone / "SKILL.md").write_text("Test first, always.\n")
    committed(alone.parent, "later")
    assert git(alone.parent, "log", "--format=%s").split() == ["later"]  # the same files said the same, on no commit before


def test_a_file_that_names_its_folder_is_committed_as_it_is(tmp_path):
    """Git's objects hold it whole: the commit made for one folder says nothing of another."""
    for one in ("a", "b"):
        (root := tmp_path / one).mkdir()
        (root / "where.toml").write_text(f'path = "{root}"\n')
        committed(root)
        assert git(root, "show", "HEAD:where.toml") == f'path = "{root}"\n' and not git(root, "status", "--porcelain")


def test_a_commit_holds_what_was_staged_by_hand(tmp_path):
    """The index is asked too: here it alone tells a folder from the next, by a file that git passes over unless it is told."""
    for one, by_hand in (("a", []), ("b", ["ignored"])):
        (root := tmp_path / one).mkdir()
        (root / ".gitignore").write_text("ignored\n"), (root / "ignored").touch()
        git(root, "init", "-q", "-b", "main"), git(root, "add", "-f", ".gitignore", *by_hand)
        committed(root)
        assert git(root, "ls-tree", "--name-only", "HEAD").split() == [".gitignore", *by_hand]


def merging(at):
    git(at, "init", "-q", "-b", "main"), git(at, "commit", "-q", "--allow-empty", "-m", "one")
    git(at, "switch", "-q", "-c", "side"), git(at, "commit", "-q", "--allow-empty", "-m", "side")
    git(at, "switch", "-q", "main"), git(at, "merge", "-q", "--no-commit", "--no-ff", "side")


def test_a_commit_that_ends_a_merge_leaves_none_going(tmp_path):
    for one in ("a", "b"):  # the same repository to the byte: the second merge is ended from memory
        committed(root := built(tmp_path / one, merging), "merged")
        assert git(root, "log", "-1", "--format=%s", "HEAD^2").strip() == "side" and not (root / ".git" / "MERGE_HEAD").exists()


def named(at):
    git(at, "init", "-q", "-b", "main")
    (at / "where.toml").write_text(f'path = "{at}"\n')
    git(at, "add", "-A"), git(at, "commit", "-q", "-m", "one")


def test_a_repository_whose_files_name_their_folder_is_not_kept(tmp_path):
    with pytest.raises(AssertionError, match=r"`named` names its folder in \['where.toml'\]"):
        built(tmp_path / "x", named)


def test_a_library_is_copied_as_debussy_copies_it_and_again_once_it_has_moved(tmp_path):
    (lib := tmp_path / "lib").mkdir()
    (lib / "a.txt").write_text("one\n")
    first = committed(lib)
    for copy in (tmp_path / "x", tmp_path / "y"):
        cloned(lib, copy)
        assert git(copy, "rev-parse", "HEAD", "--is-shallow-repository").split() == [first, "true"]
        assert git(copy, "remote", "get-url", "origin").strip() == f"file://{lib}" and not git(copy, "status", "--porcelain")
    (lib / "a.txt").write_text("two\n")
    second = committed(lib, "two")
    cloned(lib, tmp_path / "z")
    assert git(tmp_path / "z", "rev-parse", "HEAD", "--is-shallow-repository").split() == [second, "true"]
    assert (tmp_path / "z" / "a.txt").read_text() == "two\n" and git(tmp_path / "x", "rev-parse", "HEAD").strip() == first


def test_a_folder_in_use_is_refused_as_git_refuses_it_from_memory_too(tmp_path):
    (lib := tmp_path / "lib").mkdir()
    (lib / "a.txt").write_text("one\n")
    committed(lib)
    for free in ("x", "y"):  # the copy is git's, then what was kept of it
        cloned(lib, tmp_path / free)
        with pytest.raises(DomainError, match=r"UPSTREAM.*already exists"):
            cloned(lib, tmp_path / free)


def test_a_commit_lands_on_a_bare_repository_after_the_one_before(tmp_path):
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(tmp_path / "r.git"))
    landed(tmp_path / "r.git", {"boards/a.toml": "une\n", "b": ""}, "un pas")
    landed(tmp_path / "r.git", {"b": "é\n"}, "deux", branch="main")
    assert git(tmp_path / "r.git", "log", "--format=:%s", "--name-only", "main").split() == [
        ":deux",
        "b",
        ":un",
        "pas",
        "b",
        "boards/a.toml",
    ]
    assert git(tmp_path / "r.git", "show", "main:boards/a.toml", "main:b") == "une\né\n"

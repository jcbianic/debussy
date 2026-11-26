"""The module Chantier (ADR 0083): where an owner works, apart from every other. Its folders on the disk, what a branch changed across the
clones it is told, what git says of a tree, a pull request's state, and the folder gone with its owner."""

from pathlib import Path

from conftest import git
from debussy.git import Pull, Ref
from debussy.kernel.errors import refused
from debussy.worksite import Worksites


def a_clone(path: Path, branch: str = "", changed: str = "a.py") -> Path:
    """A repository at `path` whose `origin/HEAD` is its first commit, and on `branch` (none: no branch) a commit that rewrites `changed`."""
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", "main")
    (path / changed).write_text("one\ntwo\n")
    git(path, "add", "."), git(path, "commit", "-qm", "base")
    git(path, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(path, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    if branch:
        git(path, "checkout", "-q", "-b", branch)
        (path / changed).write_text("one\ndeux\n")
        git(path, "commit", "-qam", "work")
    return path


def test_an_owner_has_its_folder_and_an_empty_work_folder_per_repository(tmp_path):
    sites = Worksites(tmp_path / "sites")
    place = sites.open("12", ["", "api"])
    assert place is not None and place.home == str(tmp_path / "sites" / "12")
    assert place.works == (str(tmp_path / "sites" / "12" / "work"), str(tmp_path / "sites" / "12" / "api"))
    assert all(Path(w).is_dir() and not any(Path(w).iterdir()) for w in place.works)
    assert sites.open("13", ["api"]) is not None and sorted(p.name for p in (tmp_path / "sites").iterdir()) == ["12", "13"]


def test_a_worksite_opened_again_keeps_what_was_made_in_it(tmp_path):
    sites = Worksites(tmp_path / "sites")
    first = sites.open("12", ["api"])
    assert first is not None
    (Path(first.works[0]) / "kept.txt").write_text("x")
    assert sites.open("12", ["api"]) == first and (Path(first.works[0]) / "kept.txt").read_text() == "x"


def test_no_folder_is_made_with_no_root_no_repository_or_a_root_that_cannot_hold_one(tmp_path):
    assert Worksites(None).open("12", ["api"]) is None
    assert Worksites(tmp_path / "sites").open("12", []) is None and not (tmp_path / "sites").exists()
    (tmp_path / "file").write_text("not a folder")
    assert Worksites(tmp_path / "file").open("12", ["api"]) is None


def asked(branch, *clones):
    return [(prefix, path, Ref(branch, prefix=True), Ref()) for prefix, path in clones]


def test_a_branch_is_read_in_every_clone_the_connected_ones_prefixed_by_their_id(tmp_path):
    main, api = a_clone(tmp_path / "main", "work-7-a"), a_clone(tmp_path / "api", "work-7-b", changed="x.py")
    found = Worksites(None).changes(asked("work-7", ("", main), ("api", api)))
    assert found.branch == "work-7-a" and len(found.commit) >= 7
    assert [(f.path, f.added, f.removed) for f in found.files] == [("a.py", 1, 1), ("api/x.py", 1, 1)]


def test_a_clone_without_the_branch_adds_nothing_and_no_branch_anywhere_is_no_change(tmp_path):
    main, api = a_clone(tmp_path / "main"), a_clone(tmp_path / "api", "work-7")
    found = Worksites(None).changes(asked("work-7", ("", main), ("api", api), ("gone", tmp_path / "nowhere")))
    assert found.branch == "work-7" and [f.path for f in found.files] == ["api/a.py"]
    none = Worksites(None).changes(asked("work-8", ("", main), ("api", api)))
    assert (none.branch, none.files) == ("", ()) and [r.head.name for r in none.reads] == ["", ""]
    assert [r.answered for r in found.reads] == [True, True, False]  # one read per clone asked, in order


def test_a_tree_is_what_git_says_of_it_and_nothing_where_it_says_nothing(tmp_path):
    repo = a_clone(tmp_path / "repo", "work-7")
    found = Worksites(None).tree(repo)
    assert found is not None and found.base and not found.dirty
    assert Worksites(None).tree(tmp_path / "nowhere") is None


def test_a_pull_request_s_state_is_read_now_and_none_when_it_cannot_be_said(tmp_path):
    def pulls(url: str, fresh: bool) -> Pull | None:
        if "down" in url:
            raise refused("GH", "gh ne répond pas")
        return Pull(state="merged", title="x") if url.endswith("/1") else None

    sites = Worksites(None, pulls)
    assert sites.pull("https://github.com/o/r/pull/1") == Pull(state="merged", title="x")
    assert sites.pull("https://github.com/o/r/pull/2") is None and sites.pull("https://down/pull/1") is None
    assert Worksites(None).pull("https://github.com/o/r/pull/1") is None


def test_a_pull_request_asks_anew_only_when_told_to(tmp_path):
    seen: list[bool] = []

    def pulls(url: str, fresh: bool) -> Pull | None:
        seen.append(fresh)
        return None

    sites = Worksites(None, pulls)
    sites.pull("https://github.com/o/r/pull/1")
    sites.pull("https://github.com/o/r/pull/1", True)
    assert seen == [False, True]


def test_an_owner_s_folder_goes_with_all_it_holds_and_another_s_stays(tmp_path):
    sites = Worksites(tmp_path / "sites")
    mine, other = sites.open("12", ["api"]), sites.open("13", ["api"])
    assert mine is not None and other is not None
    (Path(mine.works[0]) / "deep").mkdir()
    sites.clear("12")
    assert not Path(mine.home).exists() and Path(other.home).is_dir()
    sites.clear("12")  # nothing left: nothing raised
    Worksites(None).clear("12")

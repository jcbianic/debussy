"""The module Chantier (ADR 0083): where an owner works, apart from every other. Its folders on the disk, what a branch changed across the
clones it is told, what git says of a tree, a pull request's state, and the folder gone with its owner."""

import fcntl
import json
import os
import time
from pathlib import Path

import pytest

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
    return [(prefix, "", path, Ref(branch, prefix=True), Ref()) for prefix, path in clones]


def test_a_branch_is_read_in_every_clone_the_connected_ones_prefixed_by_their_id(tmp_path):
    main, api = a_clone(tmp_path / "main", "work-7-a"), a_clone(tmp_path / "api", "work-7-b", changed="x.py")
    found = Worksites(None).changes("12", asked("work-7", ("", main), ("api", api)))
    assert found.branch == "work-7-a" and len(found.commit) >= 7
    assert [(f.path, f.added, f.removed) for f in found.files] == [("a.py", 1, 1), ("api/x.py", 1, 1)]


def test_a_clone_without_the_branch_adds_nothing_and_no_branch_anywhere_is_no_change(tmp_path):
    main, api = a_clone(tmp_path / "main"), a_clone(tmp_path / "api", "work-7")
    found = Worksites(None).changes("12", asked("work-7", ("", main), ("api", api), ("gone", tmp_path / "nowhere")))
    assert found.branch == "work-7" and [f.path for f in found.files] == ["api/a.py"]
    none = Worksites(None).changes("12", asked("work-8", ("", main), ("api", api)))
    assert (none.branch, none.files) == ("", ()) and [r.head.name for r in none.reads] == ["", ""]
    assert [r.answered for r in found.reads] == [True, True, False]


def test_a_tree_is_what_git_says_of_it_and_nothing_where_it_says_nothing(tmp_path):
    repo = a_clone(tmp_path / "repo", "work-7")
    found = Worksites(None).tree(repo)
    assert found is not None and found.base and not found.dirty
    assert Worksites(None).tree(tmp_path / "nowhere") is None


def test_a_clone_is_what_git_says_of_its_branches_and_does_not_answer_where_there_is_none(tmp_path):
    repo = a_clone(tmp_path / "repo", "work-7")
    shape = Worksites(None).clone(repo)
    assert (shape.answered, shape.trunk, shape.current) == (True, "main", "work-7")
    assert [(b.name, b.ahead, b.behind) for b in shape.branches] == [("work-7", 1, 0)]
    assert Worksites(None).clone(tmp_path / "nowhere").answered is False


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
    sites.clear("12")
    Worksites(None).clear("12")


# The copy of the seat (ADR 0105 D6): a key at an atelier is read on a whole copy the seat keeps of its repository, never on a clone.


def a_remote(tmp_path: Path, name: str = "origin", branch: str = "") -> Path:
    """A repository (`main` with `a.py`), and on `branch` (if any) a commit that rewrites `a.py`: what a copy is made of."""
    origin = a_clone(tmp_path / name)
    if branch:
        git(origin, "checkout", "-q", "-b", branch)
        (origin / "a.py").write_text("one\ndeux\n")
        git(origin, "commit", "-qam", "work")
        git(origin, "checkout", "-q", "main")
    return origin


def at_an_atelier(tmp_path: Path, remotes: dict[str, Path]) -> Worksites:
    """Worksites that read every key `at-*` at an atelier, a repository's address given by `remotes`."""
    return Worksites(
        tmp_path / "sites",
        copies=tmp_path / "copies",
        where=lambda key: "A" if key.startswith("at-") else "",
        copy_url=lambda name: f"file://{remotes.get(name, tmp_path / 'absent')}",
    )


def read(sites: Worksites, key: str, name: str, clone: Path, wait: float = 60.0):
    """`changes` of the default head `work-7` for one repository, asked again until the copy exists (it is cloned in the background)."""
    end = time.monotonic() + wait
    while True:
        found = sites.changes(key, [("", name, clone, Ref("work-7", prefix=True), Ref())])
        if found.reads[0].answered or time.monotonic() > end:
            return found
        time.sleep(0.05)


def remote_with_work(tmp_path: Path, name: str = "origin") -> Path:
    origin = a_remote(tmp_path, name, "work-7")
    return origin


def test_a_key_at_an_atelier_is_read_on_the_copy_of_its_repository_never_on_the_clone(tmp_path):
    origin = remote_with_work(tmp_path)
    clone = a_clone(tmp_path / "clone", "work-7-local", changed="elsewhere.py")  # the seat's clone says another story: it is not read
    found = read(at_an_atelier(tmp_path, {"acme/app": origin}), "at-12", "acme/app", clone)
    said = f"the copy was not read: {found.reads[0]!r}, marks {sorted(p.name for p in (tmp_path / 'copies').glob('.*'))}"
    assert found.branch == "origin/work-7" and [f.path for f in found.files] == ["a.py"], said
    assert found.copied == ("acme/app",) and (tmp_path / "copies" / "acme" / "app" / ".git").is_dir()
    assert not (tmp_path / "copies" / "acme" / "app" / "a.py").exists()


def test_a_key_at_the_seat_reads_its_local_clone_as_before(tmp_path):
    origin = remote_with_work(tmp_path)
    clone = a_clone(tmp_path / "clone", "work-7-local", changed="elsewhere.py")
    found = read(at_an_atelier(tmp_path, {"acme/app": origin}), "seat-12", "acme/app", clone)
    assert (
        found.branch == "work-7-local" and found.copied == ("",) and not (tmp_path / "copies" / "acme").exists()
    )  # no copy: the clone's fetch marks are under `.clones/`


def test_a_key_at_an_atelier_with_no_repository_name_is_missing_the_clone_and_no_copy_is_made(tmp_path):
    sites = at_an_atelier(tmp_path, {})
    found = sites.changes("at-12", [("", "", tmp_path / "clone", Ref("work-7", prefix=True), Ref())])
    assert found.reads[0].answered is False and found.branch == "" and not (tmp_path / "copies").exists()


def test_a_copy_is_fetched_at_most_once_a_minute_and_says_when(tmp_path):
    origin = remote_with_work(tmp_path)
    sites = at_an_atelier(tmp_path, {"acme/app": origin})
    first = read(sites, "at-12", "acme/app", tmp_path / "none")
    assert first.reads[0].fetched_at
    git(origin, "branch", "work-7-more", "work-7")
    again = sites.changes("at-12", [("", "acme/app", tmp_path / "none", Ref("work-7-more", prefix=True), Ref())])
    assert again.branch == ""  # under a minute: the copy is not fetched again, the new branch is not there
    fetch_head = tmp_path / "copies" / ".acme.app.fetched"
    old = time.time() - 120
    os.utime(fetch_head, (old, old))
    due = sites.changes("at-12", [("", "acme/app", tmp_path / "none", Ref("work-7-more", prefix=True), Ref())])
    assert due.branch == "origin/work-7-more" and fetch_head.stat().st_mtime > old + 100


def test_a_copy_not_made_yet_is_cloned_in_the_background_and_is_missing_meanwhile(tmp_path, monkeypatch):
    origin = remote_with_work(tmp_path)
    started = time.monotonic()
    sites = at_an_atelier(tmp_path, {"acme/app": origin})
    first = sites.changes("at-12", [("", "acme/app", tmp_path / "none", Ref("work-7", prefix=True), Ref())])
    assert first.reads[0].answered is False and first.files == () and time.monotonic() - started < 5
    assert read(sites, "at-12", "acme/app", tmp_path / "none").branch == "origin/work-7"


def test_a_repository_the_seat_cannot_read_is_missing_and_tried_again_after_a_minute(tmp_path):
    remotes: dict[str, Path] = {}
    sites = at_an_atelier(tmp_path, remotes)
    asked_ = [("", "acme/private", tmp_path / "none", Ref("work-7", prefix=True), Ref())]
    assert read(sites, "at-12", "acme/private", tmp_path / "none", wait=1.0).reads[0].answered is False
    failed = tmp_path / "copies" / ".acme.private.failed"
    deadline = time.monotonic() + 5
    while not failed.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert failed.exists() and not (tmp_path / "copies" / "acme" / "private").exists()
    remotes["acme/private"] = remote_with_work(tmp_path)
    assert sites.changes("at-12", asked_).reads[0].answered is False
    old = time.time() - 120
    os.utime(failed, (old, old))
    assert read(sites, "at-12", "acme/private", tmp_path / "none").branch == "origin/work-7"


def test_two_boards_with_the_same_repository_share_one_copy(tmp_path):
    origin = remote_with_work(tmp_path)
    sites = at_an_atelier(tmp_path, {"acme/app": origin})
    assert read(sites, "at-1", "acme/app", tmp_path / "x").branch == "origin/work-7"
    assert read(sites, "at-2", "acme/app", tmp_path / "y").branch == "origin/work-7"
    assert [p.name for p in (tmp_path / "copies").iterdir() if not p.name.startswith(".")] == ["acme"]
    assert [p.name for p in (tmp_path / "copies" / "acme").iterdir()] == ["app"]


def test_a_name_in_capitals_is_read_in_the_folder_of_its_lower_case(tmp_path):
    origin = remote_with_work(tmp_path)
    sites = at_an_atelier(tmp_path, {"acme/app": origin})
    assert read(sites, "at-3", "Acme/App", tmp_path / "z").branch == "origin/work-7"
    assert [p.name for p in (tmp_path / "copies").iterdir() if not p.name.startswith(".")] == ["acme"]


def test_a_copy_being_cloned_is_not_read_before_its_clone_ends(tmp_path):
    sites = at_an_atelier(tmp_path, {})
    (tmp_path / "copies" / "acme" / "app").mkdir(parents=True)
    git(tmp_path / "copies" / "acme" / "app", "init", "-q")
    with (tmp_path / "copies" / ".acme.app.lock").open("a") as held:  # the clone holds the lock until it has marked itself fetched
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        found = sites.changes("at-3", [("", "acme/app", tmp_path / "z", Ref("work-7", prefix=True), Ref())])
    assert found.reads[0].answered is False


@pytest.mark.parametrize("name", ["app", "../x/y", "acme/.", "./app", "acme/app/extra", "Acme/App x", "acme/", "/app", "a b/c"])
def test_a_name_that_is_no_owner_slash_name_makes_no_folder(tmp_path, name):
    sites = at_an_atelier(tmp_path, {})
    found = sites.changes("at-12", [("", name, tmp_path / "none", Ref("work-7", prefix=True), Ref())])
    assert found.reads[0].answered is False and not (tmp_path / "copies").exists() and not (tmp_path / "x").exists()


def test_a_repository_with_no_name_at_an_atelier_shows_no_clone_of_the_seat(tmp_path):
    sites = at_an_atelier(tmp_path, {})
    found = sites.changes("at-12", [("", "", tmp_path / "seat-clone", Ref("work-7", prefix=True), Ref())])
    assert found.copied == ("(owner/name)",) and found.reads[0].answered is False


def test_no_fetch_ever_runs_in_an_agent_s_clone(tmp_path):
    origin = remote_with_work(tmp_path)
    clone = a_clone(tmp_path / "clone", "work-7-local")
    before = (clone / ".git" / "FETCH_HEAD").exists()
    read(at_an_atelier(tmp_path, {"acme/app": origin}), "at-12", "acme/app", clone)
    assert (clone / ".git" / "FETCH_HEAD").exists() == before == False  # noqa: E712


def test_a_copy_being_fetched_by_another_process_is_read_without_fetching(tmp_path):
    import fcntl

    origin = remote_with_work(tmp_path)
    sites = at_an_atelier(tmp_path, {"acme/app": origin})
    read(sites, "at-12", "acme/app", tmp_path / "none")
    fetch_head = tmp_path / "copies" / ".acme.app.fetched"
    old = time.time() - 120
    os.utime(fetch_head, (old, old))
    git(origin, "branch", "work-7-more", "work-7")
    with (tmp_path / "copies" / ".acme.app.lock").open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        busy = sites.changes("at-12", [("", "acme/app", tmp_path / "none", Ref("work-7-more", prefix=True), Ref())])
    assert busy.branch == "" and fetch_head.stat().st_mtime < old + 5  # it read what was there, and fetched nothing


def test_a_leftover_temporary_of_a_clone_that_died_is_removed_before_the_next_one(tmp_path):
    origin = remote_with_work(tmp_path)
    leftover = tmp_path / "copies" / "acme" / ".app.tmp"
    leftover.mkdir(parents=True)
    (leftover / "junk").write_text("x")
    assert read(at_an_atelier(tmp_path, {"acme/app": origin}), "at-12", "acme/app", tmp_path / "none").branch == "origin/work-7"
    assert not leftover.exists()


def a_pushed_work(sites: Worksites, tmp_path: Path, key: str, repo: str = "api") -> Path:
    """The work folder `repo` of owner `key`: a clone of a bare remote, on `work-1` pushed, so that its upstream is its own head."""
    bare = tmp_path / f"remote-{key}-{repo}.git"
    bare.mkdir()
    git(bare, "init", "-q", "--bare", "-b", "main")
    seed = tmp_path / f"seed-{key}-{repo}"
    seed.mkdir()
    git(seed, "init", "-q", "-b", "main")
    (seed / "a.py").write_text("one\n")
    git(seed, "add", "."), git(seed, "commit", "-qm", "base"), git(seed, "push", "-q", str(bare), "main")
    place = sites.open(key, [repo])
    assert place is not None
    work = Path(place.works[0])
    work.rmdir()
    git(tmp_path, "clone", "-q", str(bare), str(work))
    git(work, "checkout", "-q", "-b", "work-1")
    git(work, "push", "-q", "-u", "origin", "work-1")
    return work


def test_a_folder_whose_work_is_all_pushed_goes(tmp_path):
    sites = Worksites(tmp_path / "sites")
    a_pushed_work(sites, tmp_path, "12")
    assert sites.clear("12") == [] and not (tmp_path / "sites" / "12").exists()


def test_a_folder_with_commits_not_pushed_is_kept_and_named(tmp_path):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    for n in "12":
        (work / f"f{n}.py").write_text(n)
        git(work, "add", "."), git(work, "commit", "-qm", f"work {n}")
    assert sites.clear("12") == [str(work)] and (work / "f2.py").read_text() == "2"


def test_a_folder_with_a_modified_file_is_kept(tmp_path):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    (work / "a.py").write_text("changed\n")
    assert sites.clear("12") == [str(work)] and (work / "a.py").read_text() == "changed\n"


def test_a_folder_on_a_branch_never_pushed_is_kept(tmp_path):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    git(work, "checkout", "-q", "-b", "other")
    assert sites.clear("12") == [str(work)] and work.is_dir()


def test_a_commit_of_another_local_branch_never_pushed_keeps_the_folder(tmp_path):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    git(work, "checkout", "-q", "-b", "feature")
    (work / "f.py").write_text("f")
    git(work, "add", "."), git(work, "commit", "-qm", "feature work")
    git(work, "checkout", "-q", "work-1")  # back on the pushed branch: HEAD is clean and pushed
    assert sites.clear("12") == [str(work)] and work.is_dir()


def test_a_linked_worktree_with_a_commit_not_pushed_keeps_the_folder(tmp_path):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    nested = work / ".worktrees" / "nested"
    git(work, "worktree", "add", "-q", str(nested), "-b", "nested")
    (nested / "n.py").write_text("n")
    git(nested, "add", "."), git(nested, "commit", "-qm", "nested work")
    assert sites.clear("12") == [str(work)] and (nested / "n.py").is_file()


def test_a_linked_worktree_detached_on_a_commit_no_remote_has_keeps_the_folder(tmp_path):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    nested = work / ".worktrees" / "nested"
    git(work, "worktree", "add", "-q", "--detach", str(nested), "work-1")
    (nested / "n.py").write_text("n")
    git(nested, "add", "."), git(nested, "commit", "-qm", "detached work")  # on no branch: only the worktree's HEAD holds it
    assert sites.clear("12") == [str(work)] and (nested / "n.py").is_file()


def test_a_linked_worktree_with_a_modified_file_keeps_the_folder(tmp_path):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    nested = work / ".worktrees" / "nested"
    git(work, "worktree", "add", "-q", str(nested), "work-1", "--detach")
    (nested / "a.py").write_text("changed\n")
    assert sites.clear("12") == [str(work)] and (nested / "a.py").read_text() == "changed\n"


def test_a_stash_keeps_the_folder(tmp_path):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    (work / "a.py").write_text("changed\n")
    git(work, "stash", "-q")
    assert sites.clear("12") == [str(work)] and work.is_dir()


def test_a_linked_worktree_all_pushed_lets_the_folder_go(tmp_path):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    (work / ".git" / "info").mkdir(exist_ok=True)
    (work / ".git" / "info" / "exclude").write_text(".worktrees/\n")  # the clone ignores them, whatever the machine's own ignore
    git(work, "worktree", "add", "-q", str(work / ".worktrees" / "nested"), "work-1", "--detach")
    assert sites.clear("12") == [] and not (tmp_path / "sites" / "12").exists()


def test_a_nested_worktree_the_clone_does_not_ignore_keeps_the_folder(tmp_path):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    git(work, "config", "core.excludesFile", "/dev/null")
    git(work, "worktree", "add", "-q", str(work / ".worktrees" / "nested"), "work-1", "--detach")
    assert sites.clear("12") == [str(work)] and work.is_dir()  # `?? .worktrees/` is a file modified: safe, the folder stays


def test_git_that_does_not_answer_keeps_the_folder(tmp_path, monkeypatch):
    sites = Worksites(tmp_path / "sites")
    work = a_pushed_work(sites, tmp_path, "12")
    (tmp_path / "empty").mkdir()
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert sites.clear("12") == [str(work)] and (work / ".git").is_dir()


def test_a_repository_with_no_commit_keeps_the_folder(tmp_path):
    sites = Worksites(tmp_path / "sites")
    place = sites.open("12", ["api"])
    assert place is not None
    work = Path(place.works[0])
    git(work, "init", "-q", "-b", "main")
    (work / "a.py").write_text("never committed\n")
    assert sites.clear("12") == [str(work)] and (work / "a.py").exists()


def test_a_folder_that_holds_no_git_goes(tmp_path):
    sites = Worksites(tmp_path / "sites")
    place = sites.open("12", ["api"])
    assert place is not None
    (Path(place.works[0]) / "x.txt").write_text("x")
    assert sites.clear("12") == [] and not Path(place.home).exists()


def test_what_is_kept_is_all_that_stays_of_the_owner_s_folder(tmp_path):
    sites = Worksites(tmp_path / "sites")
    kept = a_pushed_work(sites, tmp_path, "12", "api")
    (kept / "a.py").write_text("changed\n")
    clean = a_pushed_work(sites, tmp_path, "12", "web")
    assert sites.clear("12") == [str(kept)] and kept.is_dir() and not clean.exists()
    assert Worksites(None).clear("12") == []


def test_a_clone_is_read_with_the_worktrees_of_the_branches_asked(tmp_path):
    root = a_clone(tmp_path / "root", "work-7")
    t = Worksites(None).clone(root, lambda shape: [b.name for b in shape.branches])
    assert t.answered and t.root is not None and t.root.path == str(root)
    assert Worksites(None).clone(root).root is not None and not Worksites(None).clone(tmp_path / "nowhere").answered


def test_an_owner_has_its_bench_apart_from_its_work_folders(tmp_path):
    sites = Worksites(tmp_path / "sites", benches=tmp_path / ".benches")
    path = sites.bench("12")
    assert path == str(tmp_path / ".benches" / "12") and Path(path).is_dir() and not any(Path(path).iterdir())
    (Path(path) / "kept.md").write_text("x")
    assert sites.bench("12") == path and (Path(path) / "kept.md").read_text() == "x"
    assert [p.name for p in (tmp_path / ".benches").iterdir()] == ["12"]  # no .gitignore: the benches stand in no repository


def test_a_bench_needs_no_repository_and_no_root(tmp_path):
    sites = Worksites(None, benches=tmp_path / ".benches")
    assert sites.open("12", []) is None and Path(sites.bench("12")).is_dir()


def test_a_bench_keeps_the_ignore_file_a_human_wrote(tmp_path):
    (tmp_path / ".benches").mkdir()
    (tmp_path / ".benches" / ".gitignore").write_text("mine\n")
    Worksites(None, benches=tmp_path / ".benches").bench("12")
    assert (tmp_path / ".benches" / ".gitignore").read_text() == "mine\n"


def test_no_bench_is_made_with_no_benches_or_a_folder_that_cannot_hold_one(tmp_path):
    assert Worksites(tmp_path).bench("12") == ""
    (tmp_path / "file").write_text("x")
    assert Worksites(None, benches=tmp_path / "file").bench("12") == ""


def test_an_owner_s_bench_goes_with_it_even_when_a_work_folder_is_kept(tmp_path):
    sites = Worksites(tmp_path / "sites", benches=tmp_path / ".benches")
    work = a_pushed_work(sites, tmp_path, "12")
    (work / "a.py").write_text("changed\n")  # work not pushed: the work folder is kept
    (Path(sites.bench("12")) / "draft.md").write_text("x")
    (Path(sites.bench("13")) / "other.md").write_text("y")
    assert sites.clear("12") == [str(work)]
    assert not (tmp_path / ".benches" / "12").exists()
    assert (tmp_path / ".benches" / "13" / "other.md").read_text() == "y"


def test_a_bench_goes_with_its_owner_with_no_root_too(tmp_path):
    sites = Worksites(None, benches=tmp_path / ".benches")
    sites.bench("12")
    assert sites.clear("12") == [] and not (tmp_path / ".benches" / "12").exists()


def a_runner(tmp_path):
    """A Hub's register with one runner joined for a Director, and its id."""
    from debussy.runners import Runners
    from debussy.schema import open_ledger

    runners = Runners(open_ledger(":memory:"), tmp_path / "runners")
    return runners, runners.join("jc", "laptop").id


def test_a_key_at_a_runner_is_opened_by_an_order_and_its_place_said_in_keys(tmp_path):
    runners, runner = a_runner(tmp_path)
    sites = Worksites(tmp_path / "sites", where=lambda key: runner, runners=runners)
    place = sites.open("12", ["", "api"])
    assert place is not None
    assert place.home == "runtime:sites/12" and place.works == ("runtime:sites/12/work", "runtime:sites/12/api")
    assert not (tmp_path / "sites").exists()
    (order,) = runners.orders_of("12")
    assert (order.kind, order.runner) == ("site.open", runner)
    assert json.loads(order.body) == {"key": "12", "repositories": ["", "api"]}


def serving(tmp_path, runners, runner):
    """The atelier's half over the Hub's register, its folder `tmp_path/there`, and that folder."""
    from debussy.runners import HubInMemory, serve
    from debussy.worksite import SitePerformer

    there = tmp_path / "there"
    return serve(HubInMemory(runners, runner, {}), {"site": SitePerformer(there)}, tmp_path / "state"), there


def test_a_runner_opens_and_clears_with_the_hub_s_rules(tmp_path):
    runners, runner = a_runner(tmp_path)
    sites = Worksites(tmp_path / "sites", where=lambda key: runner, runners=runners)
    turn, there = serving(tmp_path, runners, runner)
    sites.open("12", ["", "api"])
    turn.turn()
    assert all((there / "sites/12" / w).is_dir() for w in ("work", "api"))
    sites.clear("12")
    turn.turn()
    assert not (there / "sites/12").exists()
    assert [(o.kind, o.report.code) for o in runners.orders_of("12")] == [("site.open", 0), ("site.clear", 0)]


def test_a_runner_opens_the_folder_of_a_key_with_no_repository(tmp_path):
    runners, runner = a_runner(tmp_path)
    sites = Worksites(tmp_path / "sites", where=lambda key: runner, runners=runners)
    turn, there = serving(tmp_path, runners, runner)
    place = sites.open("12", [])
    assert place is not None and place.runner == runner and place.works == ()  # at a runner, never the Hub's workdir
    turn.turn()
    assert (there / "sites/12").is_dir() and [o.report.code for o in runners.orders_of("12")] == [0]


def test_a_runner_keeps_a_work_folder_whose_work_is_not_pushed(tmp_path):
    runners, runner = a_runner(tmp_path)
    sites = Worksites(tmp_path / "sites", where=lambda key: runner, runners=runners)
    turn, there = serving(tmp_path, runners, runner)
    sites.open("12", ["api"])
    turn.turn()
    (there / "sites/12/api").rmdir()
    a_clone(there / "sites/12/api", branch="work")
    (there / "sites/12/api/a.py").write_text("modified")
    sites.clear("12")
    turn.turn()
    assert (there / "sites/12/api/a.py").read_text() == "modified"
    assert "gardés : api" in runners.orders_of("12")[-1].report.why


def test_the_default_clone_at_a_runner_is_said_there_or_not(tmp_path):
    runners, runner = a_runner(tmp_path)
    turn, there = serving(tmp_path, runners, runner)
    runners.order(runner, "site.clone", json.dumps({"name": "api"}), "r")
    turn.turn()
    a_clone(there / "clones/api")
    runners.order(runner, "site.clone", json.dumps({"name": "api"}), "r")
    turn.turn()
    first, second = runners.orders_of("r")
    assert first.report.code == 1 and "api" in first.report.why and second.report.code == 0
    assert sorted(p.name for p in (there / "clones").iterdir()) == ["api"]


def test_the_keys_are_the_folders_and_benches_here(tmp_path):
    root, benches = tmp_path / "homes", tmp_path / ".benches"
    (root / "7").mkdir(parents=True), (root / "scratch").mkdir(), (root / "note.txt").write_text("x")
    (benches / "9").mkdir(parents=True), (benches / ".gitignore").write_text("*\n")
    assert Worksites(root, benches=benches).keys() == {"7", "scratch", "9"}  # keys are opaque; a file is not one
    assert Worksites(None).keys() == set()


def test_the_keys_are_read_from_the_listing_with_no_stat_a_folder(tmp_path, monkeypatch):
    """Every command reads the keys: one listing a folder, whatever the number of keys ever given, a link followed."""
    benches = tmp_path / "benches"
    for n in range(40):
        (benches / str(n)).mkdir(parents=True)
    (tmp_path / "elsewhere").mkdir()
    (benches / "linked").symlink_to(tmp_path / "elsewhere")
    stats: list[object] = []
    real = os.stat

    def counted(*a, **k):
        stats.append(a)
        return real(*a, **k)

    monkeypatch.setattr(os, "stat", counted)
    assert Worksites(None, benches=benches).keys() == {*map(str, range(40)), "linked"}
    assert stats == []


def test_an_owner_s_home_is_its_folder_resolved_and_not_made_and_empty_with_no_root_or_at_an_atelier(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "link").symlink_to(real)  # git says a worktree's path resolved: the home is said the same way
    sites = Worksites(tmp_path / "link")
    assert sites.home("12") == str(real / "12") and not (real / "12").exists()
    assert Worksites(None).home("12") == ""
    assert Worksites(tmp_path, where=lambda key: "far").home("12") == ""


def test_a_copy_made_between_the_look_for_it_and_the_lock_is_kept(tmp_path, monkeypatch):
    sites = at_an_atelier(tmp_path, {"acme/app": remote_with_work(tmp_path)})
    real = fcntl.flock

    def another_makes_it_first(f, flags):
        monkeypatch.setattr(fcntl, "flock", real)
        read(sites, "at-1", "acme/app", tmp_path / "none")
        real(f, fcntl.LOCK_EX)

    monkeypatch.setattr(fcntl, "flock", another_makes_it_first)
    sites.changes("at-2", [("", "acme/app", tmp_path / "none", Ref("work-7", prefix=True), Ref())])
    copies = tmp_path / "copies"
    with (copies / ".acme.app.lock").open("a") as held:  # the second clone, if any, has ended once the lock is ours
        real(held, fcntl.LOCK_EX)
    assert (copies / "acme" / "app" / ".git").exists()
    assert not (copies / ".acme.app.failed").exists() and not (copies / "acme" / ".app.tmp").exists()

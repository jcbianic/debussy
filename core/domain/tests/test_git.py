"""The module Git (ADR 0063): what Debussy still asks of `gh` and `git` itself, through its interface: the issues and the pull requests
of GitHub, a branch's diff, Debussy's own repository and checkout, the root of a tree."""

import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from conftest import built, git, stamped
from debussy.git import (
    BranchChanges,
    Gh,
    Issue,
    IssueProject,
    Pull,
    Ref,
    armed,
    blob,
    branch_changes,
    busy,
    changes,
    clone,
    drafted,
    drift,
    export,
    fetch,
    file_at_tag,
    head,
    is_pull,
    is_repository,
    pending,
    pulled,
    record,
    refresh,
    review_payload,
    revision,
    root,
    stamp,
    tags,
    tree,
    update,
)
from debussy.kernel.errors import DomainError, Kind


def fake_gh(tmp_path, said="[]", code=0, err=""):
    """A `gh` that writes the arguments it was given, one a line, says `said` (and `err` on its errors) and exits `code`."""
    (tmp_path / "said").write_text(said)
    (tmp_path / "err").write_text(err)
    gh = tmp_path / "gh"
    gh.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{tmp_path}/args"\ncat "{tmp_path}/said"\ncat "{tmp_path}/err" >&2\nexit {code}\n')
    gh.chmod(0o755)
    return str(gh)


def test_gh_is_asked_for_a_repositorys_issues_by_their_filters_and_what_it_says_is_read(tmp_path):
    said = (
        '[{"number": 12, "title": " Le tableau ", "body": "Une page.", "url": "https://github.com/acme/app/issues/12", "state": "OPEN",'
        ' "assignees": [{"login": "octocat"}, {"name": "sans login"}], "milestone": {"title": "v5"}, "labels": [{"name": "ui"}],'
        ' "updatedAt": "2026-11-01T10:00:00Z",'
        ' "projectItems": [{"status": {"name": "In progress"}, "title": "Roadmap"}, {"status": null, "title": "Autre"}, "odd"]},'
        ' {"number": 3, "milestone": null, "labels": "odd"}, {"title": "sans numéro"}]'
    )
    gh = Gh(fake_gh(tmp_path, said))
    first, second = gh.issues("acme/app", "all", "@me", "v5")
    assert first == Issue(
        12,
        "Le tableau",
        "https://github.com/acme/app/issues/12",
        "Une page.",
        "open",
        ("octocat",),
        "v5",
        ("ui",),
        "2026-11-01T10:00:00Z",
        (IssueProject("Roadmap", "In progress"), IssueProject("Autre")),
    )
    assert second == Issue(3, "")
    args = (tmp_path / "args").read_text().splitlines()
    assert args[:8] == ["issue", "list", "--repo", "acme/app", "--state", "all", "--limit", "100"]
    assert (
        args[-4:] == ["--assignee", "@me", "--milestone", "v5"]
        and "number,title,body,url,state,assignees,milestone,labels,updatedAt,projectItems" in args
    )
    gh.issues("acme/app", "open")
    assert "--assignee" not in (tmp_path / "args").read_text() and Gh(fake_gh(tmp_path, "")).issues("a/b", "open") == ()


def test_gh_is_asked_for_the_issues_that_carry_all_the_labels_and_keeps_them_apart_by_label(tmp_path):
    gh = Gh(fake_gh(tmp_path, "[]"))
    gh.issues("acme/app", "open", labels=("framed", "api"))
    args = (tmp_path / "args").read_text().splitlines()
    assert args[-4:] == ["--label", "framed", "--label", "api"]
    gh.issues("acme/app", "open", labels=("framed",))  # not what was kept for both labels
    assert "api" not in (tmp_path / "args").read_text().splitlines()
    gh.issues("acme/app", "open")
    assert "--label" not in (tmp_path / "args").read_text()


def test_a_gh_that_fails_is_refused_with_what_it_said_and_one_that_cannot_run_is_not_found(tmp_path):
    with pytest.raises(DomainError) as e:
        Gh(fake_gh(tmp_path, code=1, err="To get started with GitHub CLI, please run:  gh auth login\n")).issues("acme/app", "open")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "GITHUB")
    assert e.value.why == "gh issue list --repo acme/app : To get started with GitHub CLI, please run:  gh auth login"
    with pytest.raises(DomainError) as e:
        Gh(fake_gh(tmp_path, said="", code=4)).issues("acme/app", "open")
    assert e.value.why.endswith(": code 4")
    with pytest.raises(DomainError) as e:
        Gh(fake_gh(tmp_path, said="pas du json")).issues("acme/app", "open")
    assert (e.value.kind, e.value.why) == (Kind.REFUSED, "gh issue list --repo acme/app : une réponse illisible")
    with pytest.raises(DomainError) as e:
        Gh(str(tmp_path / "nowhere")).issues("acme/app", "open")
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "GITHUB")


def test_gh_is_asked_for_the_state_of_a_pull_request_and_what_it_says_is_read(tmp_path):
    url = "https://github.com/acme/app/pull/12"
    gh = Gh(fake_gh(tmp_path, '{"state": "MERGED", "title": " Le tableau "}'))
    assert gh.pull(url) == Pull("merged", "Le tableau")
    assert (tmp_path / "args").read_text().splitlines() == [
        "pr",
        "view",
        url,
        "--json",
        "state,title,headRefName,baseRefName,number,url,body,author,isDraft,isCrossRepository,headRefOid",
    ]
    assert Gh(fake_gh(tmp_path, '{"state": "CLOSED"}')).pull(url + "/files") == Pull("closed", "")
    assert Gh(fake_gh(tmp_path, '{"state": "OPEN", "title": "t"}')).pull(url) == Pull("open", "t")
    assert Gh(fake_gh(tmp_path, '{"state": "DRAFT"}')).pull(url) is None and Gh(fake_gh(tmp_path, "[]")).pull(url) is None


def test_gh_says_the_body_the_draft_and_the_fork_of_a_pull_request(tmp_path):
    url = "https://github.com/acme/app/pull/12"
    said = (
        '{"state": "OPEN", "title": "t", "headRefName": "h", "baseRefName": "b", "number": 12, "url": "' + url + '",'
        ' "body": "Le contexte.", "author": {"login": "octocat"}, "isDraft": true, "isCrossRepository": true}'
    )
    assert Gh(fake_gh(tmp_path, said)).pull(url) == Pull("open", "t", "h", "b", 12, url, "Le contexte.", "octocat", True, True)
    plain = Gh(fake_gh(tmp_path, '{"state": "OPEN"}')).pull(url)
    assert plain is not None and (plain.draft, plain.cross, plain.body, plain.author) == (False, False, "", "")


def test_gh_is_not_asked_about_an_address_that_is_not_a_pull_request_of_github(tmp_path):
    gh = Gh(fake_gh(tmp_path, '{"state": "OPEN"}'))
    for url in ["https://example.org/a/b/pull/1", "https://github.com/acme/app/issues/1", "http://github.com/a/b/pull/1", "-h"]:
        assert gh.pull(url) is None
    assert not (tmp_path / "args").exists()


def test_a_gh_that_fails_on_a_pull_request_is_refused_and_one_that_cannot_run_is_not_found(tmp_path):
    url = "https://github.com/acme/app/pull/12"
    with pytest.raises(DomainError) as e:
        Gh(fake_gh(tmp_path, said="pas du json")).pull(url)
    assert (e.value.kind, e.value.why) == (Kind.REFUSED, f"gh pr view {url} : une réponse illisible")
    with pytest.raises(DomainError) as e:
        Gh(str(tmp_path / "nowhere")).pull(url)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "GITHUB")


def test_gh_is_asked_once_for_the_merge_commit_of_every_merged_pull_request_of_a_repository(tmp_path):
    said = '[{"number": 12, "mergeCommit": {"oid": "aaa"}}, {"number": 13, "mergeCommit": null}, {"number": 14, "mergeCommit": {"oid": "bbb"}}, {"mergeCommit": {"oid": "c"}}, "odd"]'
    gh = Gh(fake_gh(tmp_path, said))
    assert gh.merges("acme/app") == {12: "aaa", 14: "bbb"}  # a pull request without a merge commit, or without a number, is not there
    assert (tmp_path / "args").read_text().splitlines() == [
        "pr",
        "list",
        "--repo",
        "acme/app",
        "--state",
        "merged",
        "--limit",
        "100000",
        "--json",
        "number,mergeCommit",
    ]
    (tmp_path / "args").unlink()
    assert gh.merges("acme/app") == {12: "aaa", 14: "bbb"} and not (tmp_path / "args").exists()  # kept: a second look asks nothing


def test_a_gh_that_cannot_say_the_merges_is_refused_or_not_found(tmp_path):
    with pytest.raises(DomainError) as e:
        Gh(fake_gh(tmp_path, said="pas du json")).merges("acme/app")
    assert (e.value.kind, e.value.why) == (Kind.REFUSED, "gh pr list --repo acme/app : une réponse illisible")
    with pytest.raises(DomainError) as e:
        Gh(str(tmp_path / "nowhere")).merges("acme/app")
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "GITHUB")


def test_the_tags_a_remote_publishes_are_asked_of_git_alone(monkeypatch):
    seen = []

    def run(argv, **kw):
        seen.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout="aaa\trefs/tags/v0.1.0\nbbb\trefs/tags/nightly\n\nodd\n", stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    assert tags("u") == ["v0.1.0", "nightly"]
    assert seen == [["git", "ls-remote", "--tags", "--refs", "u"]]


@pytest.mark.parametrize(
    "outcome",
    [
        subprocess.CompletedProcess([], 128, stdout="", stderr="fatal: could not read from remote\n"),
        subprocess.TimeoutExpired("git", 20),
        FileNotFoundError("git"),
    ],
)
def test_a_remote_or_a_checkout_that_does_not_answer_is_not_found_and_says_why(monkeypatch, tmp_path, outcome):
    def failing(argv, **kw):
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    monkeypatch.setattr(subprocess, "run", failing)
    for ask, where in ((lambda: tags("u"), "u"), (lambda: update(tmp_path), str(tmp_path))):
        with pytest.raises(DomainError) as e:
            ask()
        assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "UPSTREAM") and e.value.why.startswith(f"{where}: ")


def test_the_root_of_a_tree_is_the_nearest_folder_that_holds_git_s_folder_or_file(tmp_path):
    (tmp_path / "repo" / "a" / "b").mkdir(parents=True)
    (tmp_path / "repo" / ".git").mkdir()
    (tmp_path / "wt").mkdir()
    (tmp_path / "wt" / ".git").write_text("gitdir: elsewhere\n")
    assert root(tmp_path / "repo" / "a" / "b") == tmp_path / "repo" and root(tmp_path / "wt") == tmp_path / "wt"
    assert root(tmp_path / "nowhere") is None or root(tmp_path / "nowhere") != tmp_path / "repo"
    assert is_repository(tmp_path / "repo") and is_repository(tmp_path / "wt")  # a repository of its own: a folder or a file
    assert not is_repository(tmp_path / "repo" / "a") and not is_repository(tmp_path / "nowhere")  # not one that a parent holds


def inside(repo):
    """The function that runs git in `repo`, and gives what it says."""
    return lambda *args: git(repo, *args).strip()


def cloned(at):
    """A repository with one commit on `main`, and a clone of it."""
    git(at, "init", "-q", "-b", "main", str(at / "origin"))
    git(at / "origin", "commit", "-q", "--allow-empty", "-m", "base")
    git(at, "clone", "-q", str(at / "origin"), str(at / "clone"))


def a_clone(tmp_path):
    """That clone and its git: `(clone, git)`."""
    clone = built(tmp_path, cloned) / "clone"
    return clone, inside(clone)


def test_a_worktree_s_stamp_moves_with_its_branch_and_never_with_a_read(tmp_path):
    """What the gateway's mark holds of the draft (ADR 0087, amended): read without a process, it moves when a commit, a reset or a
    checkout moves the worktree, and stays through a read and a reset to where it already is (which writes no ref)."""
    clone, g = a_clone(tmp_path)
    g("worktree", "add", "-q", "-b", "debussy/draft", str(tmp_path / "w"), "main")
    w = lambda *args: subprocess.run(["git", "-C", str(tmp_path / "w"), *args], check=True, capture_output=True)  # noqa: E731
    seen = {stamp(clone), stamp(tmp_path / "w")}
    assert len(seen) == 2 and "" not in seen  # a repository's own folder (`.git` a folder) and a linked worktree's (`.git` a file)
    before = stamp(tmp_path / "w")
    w("log", "--oneline"), w("status", "--porcelain"), w("reset", "-q", "--hard", "main")
    assert stamp(tmp_path / "w") == before
    w("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "--allow-empty", "-m", "geste")
    assert stamp(tmp_path / "w") != before
    moved = stamp(tmp_path / "w")
    w("checkout", "-q", "--detach", "main")  # a rebase's steps run on a detached HEAD: HEAD itself holds the commit
    assert stamp(tmp_path / "w") not in {moved, ""}
    assert stamp(tmp_path / "nowhere") == "" and stamp(tmp_path) == ""


CARD = Ref("card-7", prefix=True)


def test_a_branch_is_found_by_its_name_and_what_it_changed_read_against_origin_head(tmp_path):
    clone, g = a_clone(tmp_path)
    assert branch_changes(clone, CARD).head.name == ""
    g("checkout", "-q", "-b", "card-7-work")
    (clone / "a.py").write_text("print(1)\n")
    g("add", "-A")
    g("commit", "-q", "-m", "work")
    found = branch_changes(clone, CARD)
    assert isinstance(found, BranchChanges) and found.branch == "card-7-work" and found.base.name == "origin/HEAD"
    assert [f.path for f in found.files] == ["a.py"] and found.commit == g("rev-parse", "--short", "card-7-work")
    assert branch_changes(clone, Ref("card-70", prefix=True)).head.name == ""  # `card-7` is not `card-70`'s
    assert branch_changes(tmp_path / "nowhere", CARD).answered is False


def test_the_most_recent_branch_of_a_name_is_the_one_found(tmp_path, monkeypatch):
    clone, g = a_clone(tmp_path)
    for day, branch in enumerate(("card-7", "card-7-later"), 1):
        monkeypatch.setenv("GIT_COMMITTER_DATE", f"2026-11-0{day}T10:00:00Z")
        g("checkout", "-q", "-b", branch, "main")
        g("commit", "-q", "--allow-empty", "-m", branch)
    assert branch_changes(clone, CARD).branch == "card-7-later"


@pytest.mark.parametrize("space", ["\u00a0", "\u3000", "\u2028"], ids=["no-break", "ideographic", "line"])
def test_a_branch_with_a_space_of_unicode_in_its_name_is_found_and_hides_no_other(tmp_path, space):
    clone, g = a_clone(tmp_path)
    for branch in (named := f"corrige{space}le-menu", "card-7"):
        g("checkout", "-q", "-b", branch, "main")
        g("commit", "-q", "--allow-empty", "-m", branch)
    assert [branch_changes(clone, ref).branch for ref in (CARD, Ref(named))] == ["card-7", named]


def test_a_missing_base_is_said_with_where_it_was_looked_for_and_no_file(tmp_path):
    clone, g = a_clone(tmp_path)  # no `origin/HEAD` here: the diff cannot run, the branch is still the branch
    g("remote", "remove", "origin")
    g("checkout", "-q", "-b", "card-9")
    (clone / "a.py").write_text("x\n")
    g("add", "-A")
    g("commit", "-q", "-m", "work")
    found = branch_changes(clone, Ref("card-9", prefix=True))
    assert found.base.name == "" and found.base.looked == ("refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    assert found.files == () and found.head.name == "card-9" and found.commit and found.answered


def test_a_clone_with_no_origin_head_reads_the_default_branch_under_its_name_and_says_which(tmp_path):
    clone, g = a_clone(tmp_path)  # a repository pushed from where it was created has no `origin/HEAD`: `origin/main` is its default branch
    g("remote", "set-head", "origin", "--delete")
    g("checkout", "-q", "-b", "card-7")
    (clone / "a.py").write_text("x\n")
    g("add", "-A")
    g("commit", "-q", "-m", "work")
    found = branch_changes(clone, CARD)
    assert found.base.name == "origin/main" and [f.path for f in found.files] == ["a.py"]


def test_a_default_head_looked_for_says_the_four_places_in_order(tmp_path):
    clone, _ = a_clone(tmp_path)
    found = branch_changes(clone, CARD)
    assert found.head.name == "" and found.head.looked == (
        "refs/heads/card-7",
        "refs/heads/card-7-*",
        "refs/remotes/origin/card-7",
        "refs/remotes/origin/card-7-*",
    )
    assert found.base.name == "origin/HEAD" and found.files == () and found.commit == ""


def test_a_declared_name_is_exact_local_then_origin_and_never_a_prefix(tmp_path):
    clone, g = a_clone(tmp_path)
    g("checkout", "-q", "-b", "fix/1-x")
    g("commit", "-q", "--allow-empty", "-m", "x")
    g("push", "-q", "origin", "fix/1-x")
    assert branch_changes(clone, Ref("fix/1")).head.name == ""  # `fix/1` is not `fix/1-x`
    assert branch_changes(clone, Ref("fix/1")).head.looked == ("refs/heads/fix/1", "refs/remotes/origin/fix/1")
    assert branch_changes(clone, Ref("fix/1-x")).head.name == "fix/1-x"
    g("checkout", "-q", "main")
    g("branch", "-q", "-D", "fix/1-x")
    assert branch_changes(clone, Ref("fix/1-x")).head.name == "origin/fix/1-x"


def test_a_declared_base_is_exact_origin_then_local_and_never_a_prefix(tmp_path):
    clone, g = a_clone(tmp_path)
    g("checkout", "-q", "-b", "fix/1-x")
    g("commit", "-q", "--allow-empty", "-m", "x")
    g("push", "-q", "origin", "fix/1-x")
    found = branch_changes(clone, CARD, Ref("fix/1")).base
    assert found.name == "" and found.looked == ("refs/remotes/origin/fix/1", "refs/heads/fix/1")
    found = branch_changes(clone, CARD, Ref("fix/1-x")).base
    assert found.name == "origin/fix/1-x" and found.remote  # the same name local and on origin: origin wins
    g("branch", "-q", "local-only")
    assert branch_changes(clone, CARD, Ref("local-only")).base.name == "local-only"


def test_a_folder_git_does_not_answer_in_is_not_reached_and_raises_nothing(tmp_path):
    found = branch_changes(tmp_path / "nowhere", CARD)
    assert found.answered is False and found.files == () and found.head.name == "" and found.base.name == ""


def test_a_commit_is_its_short_id_and_none_when_git_cannot_say(tmp_path):
    clone, g = a_clone(tmp_path)
    assert head(clone) == g("rev-parse", "--short", "HEAD") and head(clone, "main") == head(clone)
    assert head(clone, "no-such-ref") is None and head(tmp_path / "nowhere") is None  # None, never an empty string


def test_git_that_cannot_run_is_no_commit_and_no_branch_and_raises_nothing(tmp_path, monkeypatch):
    clone, _ = a_clone(tmp_path)
    monkeypatch.setenv("PATH", "")
    assert head(clone) is None and branch_changes(clone, CARD).answered is False


def test_git_is_never_left_to_ask_for_a_password(monkeypatch):
    seen = {}

    def run(argv, **kw):
        seen.update(kw)
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    tags("u")
    assert seen["env"]["GIT_TERMINAL_PROMPT"] == "0" and seen["timeout"] == 30.0


def test_an_address_is_a_pull_request_s_by_the_one_rule():
    assert is_pull("https://github.com/acme/app/pull/12") and not is_pull("https://github.com/acme/app/issues/12")


def test_a_folder_at_the_commit_deposited_has_no_drift_and_one_ahead_or_modified_says_by_how_much(tmp_path):
    clone, g = a_clone(tmp_path)
    deposited = g("rev-parse", "HEAD")
    d = drift(clone, deposited)
    assert d is not None and (d.head, d.ahead, d.modified) == (g("rev-parse", "--short", "HEAD"), 0, 0)
    g("commit", "-q", "--allow-empty", "-m", "one")
    g("commit", "-q", "--allow-empty", "-m", "two")
    (clone / "a.py").write_text("x\n")
    (clone / "README").write_text("y\n")
    d = drift(clone, deposited)
    assert d is not None and (d.head, d.ahead, d.modified) == (g("rev-parse", "--short", "HEAD"), 2, 2)


def test_a_commit_that_is_no_longer_in_the_history_of_the_folder_is_ahead_of_nothing(tmp_path):
    clone, g = a_clone(tmp_path)
    g("commit", "-q", "--allow-empty", "-m", "deposited")
    deposited = g("rev-parse", "HEAD")
    g("reset", "-q", "--hard", "HEAD~1")
    g("commit", "-q", "--allow-empty", "-m", "other")
    d = drift(clone, deposited)
    assert d is not None and d.ahead is None and d.modified == 0
    for unknown in ("0123456789abcdef0123456789abcdef01234567", ""):
        d = drift(clone, unknown)
        assert d is not None and d.ahead is None


def test_a_folder_that_is_no_worktree_has_no_drift_even_inside_another_repository(tmp_path, monkeypatch):
    clone, _ = a_clone(tmp_path)
    inner = clone / "work"
    inner.mkdir()
    assert drift(inner, "abc") is None  # git would answer for the repository around it: it is not this folder's worktree
    assert drift(tmp_path / "nowhere", "abc") is None
    git(tmp_path, "init", "-q", str(tmp_path / "unborn"))
    assert drift(tmp_path / "unborn", "abc") is None  # a worktree's root, with no commit yet
    monkeypatch.setenv("PATH", "")
    assert drift(clone, "abc") is None


def cloned_with_files(at):
    """A clone whose `origin/HEAD` is `main`, with a base commit holding `a.py` (3 lines), `b.py` (2) and a binary file."""
    cloned(at)
    clone, g = at / "clone", inside(at / "clone")
    (clone / "a.py").write_text("1\n2\n3\n")
    (clone / "b.py").write_text("x\ny")  # no newline at its end: still 2 lines
    (clone / "logo.png").write_bytes(b"\x89PNG\0\0")
    g("add", "-A")
    g("commit", "-q", "-m", "base")
    g("update-ref", "refs/remotes/origin/main", "HEAD")  # origin is a checked-out repository: it takes no push
    g("remote", "set-head", "origin", "main")
    g("checkout", "-q", "-b", "card-7")


def a_tree(tmp_path):
    clone = built(tmp_path, cloned_with_files) / "clone"
    return clone, inside(clone)


def test_a_tree_gives_its_commit_its_base_and_the_lines_of_each_tracked_file_binary_left_out(tmp_path):
    clone, g = a_tree(tmp_path)
    t = tree(clone)
    assert t is not None and t.commit == g("rev-parse", "--short", "HEAD") and t.base == t.commit
    assert t.lines == {"a.py": 3, "b.py": 2} and t.changes == () and not t.dirty


def test_what_a_tree_changed_against_its_base_counts_the_commits_and_the_working_tree(tmp_path):
    clone, g = a_tree(tmp_path)
    (clone / "a.py").write_text("1\n2\n3\n4\n5\n")
    g("commit", "-q", "-am", "grow")
    (clone / "b.py").write_text("x\n")
    (clone / "logo.png").write_bytes(b"\x89PNG\0\0\0")
    t = tree(clone)
    assert t is not None and t.dirty and (t.commit, t.base) == (g("rev-parse", "--short", "HEAD"), g("rev-parse", "--short", "origin/main"))
    assert t.base != t.commit
    assert [(c.path, c.added, c.removed) for c in t.changes] == [("a.py", 2, 0), ("b.py", 0, 1)]
    assert t.lines == {"a.py": 5, "b.py": 1}


def test_a_file_not_tracked_makes_the_tree_dirty_and_is_counted_nowhere(tmp_path):
    clone, _ = a_tree(tmp_path)
    (clone / "new.py").write_text("1\n2\n")
    t = tree(clone)
    assert t is not None and t.dirty and "new.py" not in t.lines and t.changes == ()


def test_a_rename_is_followed_to_its_new_path_and_a_deleted_file_is_gone_from_the_lines(tmp_path):
    clone, g = a_tree(tmp_path)
    g("mv", "a.py", "c.py")
    (clone / "c.py").write_text("1\n2\n3\n4\n")
    g("rm", "-q", "-f", "b.py")
    t = tree(clone)
    assert t is not None
    assert [(c.path, c.added, c.removed) for c in t.changes] == [("b.py", 0, 2), ("c.py", 1, 0)]
    assert t.lines == {"c.py": 4}


def test_a_tree_with_no_origin_head_is_compared_with_the_default_branch_under_its_name(tmp_path):
    clone, g = a_tree(tmp_path)
    g("remote", "set-head", "origin", "--delete")
    (clone / "a.py").write_text("1\n2\n3\n4\n")
    t = tree(clone)
    assert t is not None and t.base == g("rev-parse", "--short", "origin/main")
    assert [(c.path, c.added, c.removed) for c in t.changes] == [("a.py", 1, 0)]


def test_a_tree_with_no_remote_has_no_base_and_so_no_changes(tmp_path):
    clone, g = a_clone(tmp_path)
    g("remote", "remove", "origin")
    (clone / "a.py").write_text("1\n")
    t = tree(clone)
    assert t is not None and t.base == "" and t.changes == () and t.dirty


def test_outside_a_repository_or_with_no_commit_or_with_no_git_a_tree_is_none_and_raises_nothing(tmp_path, monkeypatch):
    clone, _ = a_tree(tmp_path)
    (tmp_path / "empty").mkdir()
    subprocess.run(["git", "init", "-q", str(tmp_path / "empty")], check=True)
    assert tree(tmp_path / "nowhere") is None and tree(tmp_path / "empty") is None
    monkeypatch.setenv("PATH", "")
    assert tree(clone) is None


def library(at):
    """A repository `lib` holding a skill in `skills/tdd`, at two commits, and `copy`, a shallow copy of it."""
    origin, g = at / "lib", inside(at / "lib")
    git(at, "init", "-q", "-b", "main", str(origin))
    (origin / "skills" / "tdd").mkdir(parents=True)
    (origin / "skills" / "tdd" / "SKILL.md").write_text("---\nname: tdd\n---\nTest first.\n")
    (origin / "README.md").write_text("A library.\n")
    g("add", "-A")
    g("commit", "-q", "-m", "one")
    (origin / "skills" / "tdd" / "SKILL.md").write_text("---\nname: tdd\n---\nTest first, always.\n")
    (origin / "skills" / "tdd" / "notes.md").write_text("More.\n")
    g("add", "-A")
    g("commit", "-q", "-m", "two")
    clone(f"file://{origin}", at / "copy")


def a_library(tmp_path):
    """That library: `(copy, first, second, git)`, its two commits and the git of the repository copied."""
    g = inside(built(tmp_path, library) / "lib")
    return tmp_path / "copy", *g("rev-parse", "HEAD~1", "HEAD").split(), g


def test_a_folder_has_a_version_a_shallow_copy_fetches_an_older_commit_and_says_what_changed(tmp_path):
    copy, first, second, g = a_library(tmp_path)
    assert revision(copy) == second and len(second) == 40
    assert revision(copy, f"{first}^{{commit}}") is None  # a shallow copy: the first commit was not fetched
    assert fetch(copy, first) and revision(copy, f"{first}^{{commit}}") == first
    assert revision(copy, f"{first}:skills/tdd") != revision(copy, f"{second}:skills/tdd")
    g("commit", "-q", "--allow-empty", "-m", "three")
    assert not fetch(copy, "0" * 40) and revision(tmp_path / "nowhere") is None
    lines = changes(copy, first, second, "skills/tdd")
    assert "-Test first." in lines and "+Test first, always." in lines and any(line.endswith("b/notes.md") for line in lines)
    assert changes(copy, first, first, "skills/tdd") == [] and changes(copy, "nope", second, "skills/tdd") == []
    assert changes(copy, first, second, "")[0].startswith("diff --git a/skills/tdd/SKILL.md")


def copied(at, branch):
    """A repository on `branch`, one commit, and a shallow copy of it."""
    origin, g = at / "origin", inside(at / "origin")
    git(at, "init", "-q", "-b", branch, str(origin))
    (origin / "a.txt").write_text("one\n")
    g("add", "-A")
    g("commit", "-q", "-m", "one")
    clone(f"file://{origin}", at / "copy")


def an_origin(tmp_path, branch="main"):
    """That repository and its copy: `(origin, copy, g)`; `g` runs git in the origin."""
    built(tmp_path, copied, branch)
    return tmp_path / "origin", tmp_path / "copy", inside(tmp_path / "origin")


def refs(copy):
    return set(git(copy, "for-each-ref", "--format=%(refname)").split())


def test_an_update_follows_a_force_push_of_the_default_branch(tmp_path):
    _, copy, g = an_origin(tmp_path)
    old = revision(copy)
    g("commit", "-q", "--amend", "-m", "one, amended")
    g("commit", "-q", "--allow-empty", "-m", "two")
    update(copy)
    assert revision(copy) == g("rev-parse", "HEAD") != old  # `revision` sees it with no memory cleared


def test_an_update_follows_the_default_branch_once_renamed(tmp_path):
    _, copy, g = an_origin(tmp_path, branch="trunk")
    g("branch", "-m", "trunk", "main")
    g("commit", "-q", "--allow-empty", "-m", "two")
    update(copy)
    assert revision(copy) == g("rev-parse", "HEAD")


def test_a_draft_waits_beyond_the_default_branch_whatever_its_name(tmp_path):
    _, copy, _ = an_origin(tmp_path, branch="trunk")
    drafted(copy, draft := tmp_path / "draft", "debussy/draft")
    assert armed(copy) and pending(draft, "debussy/draft") == []
    (draft / "a.txt").write_text("two\n")
    record(draft, ["a.txt"], "un geste")
    assert pending(draft, "debussy/draft") == ["un geste"]


def test_a_draft_is_made_of_the_remotes_branch_when_a_local_one_has_its_name(tmp_path):
    _, copy, _ = an_origin(tmp_path)
    git(copy, "checkout", "-q", "-b", "origin/main"), git(copy, "commit", "-q", "--allow-empty", "-m", "a slip")
    for _ in ("made", "put back"):
        drafted(copy, draft := tmp_path / "draft", "debussy/draft")
        assert git(draft, "rev-parse", "HEAD") == git(copy, "rev-parse", "refs/remotes/origin/main")
        assert pending(draft, "debussy/draft") == []


def test_an_update_brings_no_other_branch(tmp_path):
    _, copy, g = an_origin(tmp_path)
    g("branch", "side")
    g("checkout", "-q", "side")
    g("commit", "-q", "--allow-empty", "-m", "on side")
    g("checkout", "-q", "main")
    g("commit", "-q", "--allow-empty", "-m", "on main")
    before = refs(copy)
    update(copy)
    assert refs(copy) == before and not any(r.endswith("/side") for r in refs(copy))


def test_a_fetch_that_works_but_a_checkout_that_fails_is_not_found_and_says_why(monkeypatch, tmp_path):
    _, copy, _ = an_origin(tmp_path)
    real = subprocess.run

    def failing_checkout(argv, *a, **kw):
        if "checkout" in argv:
            return subprocess.CompletedProcess(argv, 1, stdout="", stderr="error: cannot checkout\n")
        return real(argv, *a, **kw)

    monkeypatch.setattr(subprocess, "run", failing_checkout)
    with pytest.raises(DomainError) as e:
        update(copy)
    assert (
        (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "UPSTREAM") and e.value.why.startswith(f"{copy}: ") and "checkout" in e.value.why
    )


def test_fetching_an_older_commit_leaves_fetch_head_as_it_was(tmp_path):
    copy, first, _, _ = a_library(tmp_path)
    fetch_head = copy / ".git" / "FETCH_HEAD"
    before = fetch_head.read_bytes() if fetch_head.exists() else None
    assert fetch(copy, first)
    assert (fetch_head.read_bytes() if fetch_head.exists() else None) == before


@pytest.fixture
def git_runs(monkeypatch):
    """The processes started from now on, counted: `subprocess.run` wrapped."""
    runs: list[object] = []
    real = subprocess.run

    def counted(argv, *args, **kw):
        runs.append(argv)
        return real(argv, *args, **kw)

    monkeypatch.setattr(subprocess, "run", counted)
    return runs


def test_a_revision_read_twice_starts_no_git_the_second_time(tmp_path, git_runs):
    copy, _, second, _ = a_library(tmp_path)
    git_runs.clear()  # the copy's own clone is no read
    reads = [None, f"{second}:skills/tdd", f"{second}^{{commit}}"]
    answers = [revision(copy, *([r] if r else [])) for r in reads]
    started = len(git_runs)
    assert started == 3 and all(a and len(a) == 40 for a in answers)
    assert [revision(copy, *([r] if r else [])) for r in reads] == answers
    assert len(git_runs) == started


def test_a_commit_made_by_hand_in_the_copy_is_seen_without_anything_clearing_the_memory(tmp_path, git_runs):
    copy, _, second, _ = a_library(tmp_path)
    stamped(copy / ".git" / "refs" / "heads")  # else the commit may be made in the same tick as the copy
    assert revision(copy) == second
    subprocess.run(
        ["git", "-C", str(copy), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"], check=True
    )
    now = subprocess.run(["git", "-C", str(copy), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    assert now != second and revision(copy) == now


def test_a_copy_that_is_gone_has_no_revision_even_when_it_was_kept(tmp_path, git_runs):
    copy, _, second, _ = a_library(tmp_path)
    assert revision(copy) == second and revision(copy, f"{second}:skills/tdd")
    shutil.rmtree(copy)
    assert revision(copy) is None and revision(copy, f"{second}:skills/tdd") is None


def test_an_empty_answer_is_not_kept_so_a_fetch_that_brings_the_object_is_seen(tmp_path, git_runs):
    copy, first, _, _ = a_library(tmp_path)
    assert revision(copy, f"{first}^{{commit}}") is None
    assert fetch(copy, first)
    assert revision(copy, f"{first}^{{commit}}") == first


def test_a_folder_is_exported_as_it_is_at_a_commit(tmp_path):
    copy, first, second, _ = a_library(tmp_path)
    fetch(copy, first)
    export(copy, first, "skills/tdd", tmp_path / "out" / "tdd")
    assert sorted(p.name for p in (tmp_path / "out" / "tdd").iterdir()) == ["SKILL.md"]
    assert (tmp_path / "out" / "tdd" / "SKILL.md").read_text().endswith("Test first.\n")
    export(copy, second, "", tmp_path / "whole")
    assert (tmp_path / "whole" / "skills" / "tdd" / "notes.md").is_file() and not list((tmp_path).glob(".*.tar"))
    with pytest.raises(DomainError) as e:
        export(copy, second, "nowhere", tmp_path / "none")
    assert e.value.kind == Kind.NOT_FOUND and not list((tmp_path).glob(".*.tar"))


def test_a_file_is_read_as_it_is_at_a_commit_its_size_known_before_its_content(tmp_path):
    copy, first, second, _ = a_library(tmp_path)
    fetch(copy, first)
    assert blob(copy, first, "skills/tdd/SKILL.md", 1000) == b"---\nname: tdd\n---\nTest first.\n"
    assert blob(copy, second, "skills/tdd/notes.md", 1000) == b"More.\n"
    assert blob(copy, first, "skills/tdd/notes.md", 1000) is None
    assert blob(copy, second, "skills/tdd", 1000) is None and blob(copy, first, "skills/tdd/", 1000) is None
    assert blob(copy, second, "skills/tdd", 5) is None  # a folder over the limit is no file either
    assert blob(copy, first, "./skills/tdd/SKILL.md", 1000) == blob(copy, first, "skills/tdd/SKILL.md", 1000)
    with pytest.raises(DomainError) as e:
        blob(copy, second, "README.md", 5)
    assert e.value.kind == Kind.INVALID and e.value.code == "TOO_BIG"


def test_a_small_file_at_a_commit_read_twice_starts_no_git_the_second_time(tmp_path, git_runs):
    copy, _, second, _ = a_library(tmp_path)
    read = blob(copy, second, "README.md", 1000)
    started = len(git_runs)
    assert read and blob(copy, second, "README.md", 1000) == read and len(git_runs) == started
    with pytest.raises(DomainError):
        blob(copy, second, "README.md", 5)  # what it is held to is asked again
    assert blob(copy, "HEAD", "README.md", 1000) == blob(copy, "HEAD", "README.md", 1000) == read
    assert len(git_runs) == started + 6  # a branch moves: read each time
    shutil.rmtree(copy)
    assert blob(copy, second, "README.md", 1000) is None


def test_the_small_files_kept_are_let_go_once_there_are_too_many(tmp_path, git_runs, monkeypatch):
    monkeypatch.setattr("debussy.git.repository._BLOBS", {})
    monkeypatch.setattr("debussy.git.repository._BLOBS_MAX", 2)
    copy, _, second, _ = a_library(tmp_path)
    git_runs.clear()
    readme, skill, notes = "README.md", "skills/tdd/SKILL.md", "skills/tdd/notes.md"
    started = []
    for path in (readme, skill, readme, notes, readme):  # two are kept; the third read lets them go
        assert blob(copy, second, path, 1000)
        started.append(len(git_runs))
    assert started == [2, 4, 4, 6, 8]


def test_a_file_too_big_to_be_kept_is_read_each_time(tmp_path, git_runs):
    copied(tmp_path, "main")
    origin, g = tmp_path / "origin", inside(tmp_path / "origin")
    (origin / "face.png").write_bytes(b"x" * 70_000)
    g("add", "-A"), g("commit", "-q", "-m", "a face")
    at = g("rev-parse", "HEAD")
    git_runs.clear()
    assert [len(blob(origin, at, "face.png", 100_000) or b"") for _ in range(2)] == [70_000, 70_000] and len(git_runs) == 4


PR_URL = "https://github.com/acme/app/pull/12"


def test_a_pull_is_kept_sixty_seconds_then_read_anew(tmp_path):
    t = [0.0]
    gh = Gh(fake_gh(tmp_path, '{"state": "OPEN", "title": "A"}'), clock=lambda: t[0])
    assert gh.pull(PR_URL) == Pull("open", "A")
    fake_gh(tmp_path, '{"state": "OPEN", "title": "B"}')
    t[0] = 59.0
    assert gh.pull(PR_URL) == Pull("open", "A")
    t[0] = 60.0
    assert gh.pull(PR_URL) == Pull("open", "B")


def test_issues_are_kept_by_their_question_for_sixty_seconds(tmp_path):
    t = [0.0]
    one = '[{"number": 1, "title": "A"}]'
    gh = Gh(fake_gh(tmp_path, one), clock=lambda: t[0])
    assert [i.title for i in gh.issues("a/b", "open")] == ["A"]
    fake_gh(tmp_path, '[{"number": 1, "title": "B"}]')
    t[0] = 59.0
    assert [i.title for i in gh.issues("a/b", "open")] == ["A"]
    assert [i.title for i in gh.issues("a/b", "open", milestone="v1")] == ["B"]
    t[0] = 60.0
    assert [i.title for i in gh.issues("a/b", "open")] == ["B"]


def test_fresh_reads_anew_and_replaces_what_was_kept(tmp_path):
    t = [0.0]
    gh = Gh(fake_gh(tmp_path, '{"state": "OPEN", "title": "A"}'), clock=lambda: t[0])
    gh.pull(PR_URL)
    fake_gh(tmp_path, '{"state": "OPEN", "title": "B"}')
    t[0] = 1.0
    assert gh.pull(PR_URL, True) == Pull("open", "B")
    t[0] = 2.0
    assert gh.pull(PR_URL) == Pull("open", "B")


def test_a_none_is_kept(tmp_path):
    t = [0.0]
    gh = Gh(fake_gh(tmp_path, '{"state": "DRAFT"}'), clock=lambda: t[0])
    assert gh.pull(PR_URL) is None
    fake_gh(tmp_path, '{"state": "OPEN", "title": "B"}')
    t[0] = 1.0
    assert gh.pull(PR_URL) is None


def test_an_error_is_never_kept_and_never_hides_behind_a_stale_value(tmp_path):
    t = [0.0]
    gh = Gh(fake_gh(tmp_path, code=1, err="boom"), clock=lambda: t[0])
    with pytest.raises(DomainError):
        gh.pull(PR_URL)
    fake_gh(tmp_path, '{"state": "OPEN", "title": "A"}')
    assert gh.pull(PR_URL) == Pull("open", "A")
    fake_gh(tmp_path, code=1, err="boom")
    t[0] = 61.0
    with pytest.raises(DomainError):
        gh.pull(PR_URL)
    with pytest.raises(DomainError):
        gh.pull(PR_URL, True)


def test_a_gh_that_cannot_run_is_not_kept_either(tmp_path):
    t = [0.0]
    gh = Gh(str(tmp_path / "nowhere"), clock=lambda: t[0])
    with pytest.raises(DomainError) as e:
        gh.issues("a/b", "open")
    assert e.value.kind == Kind.NOT_FOUND
    gh._gh = fake_gh(tmp_path, "[]")
    assert gh.issues("a/b", "open") == ()


def test_a_pull_request_says_its_head_and_base_in_the_same_call_and_cache(tmp_path):
    said = '{"state": "OPEN", "title": "T", "headRefName": "fix/4575-y", "baseRefName": "feature/4569-x"}'
    gh = Gh(fake_gh(tmp_path, said))
    assert gh.pull(PR_URL) == Pull("open", "T", "fix/4575-y", "feature/4569-x")
    assert (tmp_path / "args").read_text().splitlines()[
        -1
    ] == "state,title,headRefName,baseRefName,number,url,body,author,isDraft,isCrossRepository,headRefOid"
    (tmp_path / "args").unlink()
    assert (p := gh.pull(PR_URL)) is not None and p.head == "fix/4575-y" and not (tmp_path / "args").exists()
    assert Gh(fake_gh(tmp_path, '{"state": "OPEN"}')).pull(PR_URL) == Pull("open", "", "", "")


def test_a_pull_address_gives_its_repository_and_number():
    assert pulled("https://github.com/Acme/App/pull/412/files") == ("acme/app", 412)
    assert pulled(PR_URL) == ("acme/app", 12)
    assert pulled("https://github.com/acme/app/issues/12") is None
    assert pulled("pas une adresse") is None


def test_a_base_found_only_on_the_remote_is_said_remote_with_the_last_fetch(tmp_path):
    clone, g = a_clone(tmp_path)
    g("update-ref", "refs/remotes/origin/epic", "HEAD")
    found = branch_changes(clone, Ref("epic"), Ref("epic"))
    assert found.head.remote and found.base.remote and found.fetched_at == ""
    (clone / ".git" / "FETCH_HEAD").write_text("")
    os.utime(clone / ".git" / "FETCH_HEAD", (86400, 86400))
    found = branch_changes(clone, Ref("epic"), Ref())
    assert found.fetched_at == "1970-01-02T00:00:00Z" and found.base.remote
    g("branch", "epic")
    assert branch_changes(clone, Ref("epic")).head.remote is False


def test_a_clone_a_folder_in_it_and_a_linked_worktree_are_read_where_git_says_it_keeps_them(tmp_path):
    """Their last fetch, a merge under way and the lock of a fetch (`kept`, `kept_for`): against what `git rev-parse` answers."""
    clone, g = a_clone(tmp_path)
    linked, inner = tmp_path / "linked", clone / "docs"
    g("worktree", "add", "-q", "-b", "card-7", str(linked))
    inner.mkdir()
    (linked / "docs").mkdir()
    where = lambda at, *args: Path(inside(at)("rev-parse", "--path-format=absolute", *args))  # noqa: E731
    for day, at in ((1, clone), (2, linked)):
        where(at, "--git-path", "FETCH_HEAD").touch()
        os.utime(where(at, "--git-path", "FETCH_HEAD"), (86400 * day, 86400 * day))
    said = [branch_changes(at, CARD).fetched_at for at in (clone, inner, linked, linked / "docs")]
    assert said == ["1970-01-02T00:00:00Z", "1970-01-02T00:00:00Z", "1970-01-03T00:00:00Z", "1970-01-03T00:00:00Z"]
    assert refresh(linked) and (clone / ".git" / "debussy.lock").is_file() and where(linked, "--git-common-dir") == clone / ".git"
    where(linked, "--git-path", "MERGE_HEAD").touch()
    assert (busy(clone), busy(linked)) == (False, True)


def test_a_bare_clone_and_a_link_into_a_clone_say_their_last_fetch_and_hold_their_repositorys_lock(tmp_path):
    clone, _ = a_clone(tmp_path)
    (clone / "docs").mkdir()
    (link := tmp_path / "docs").symlink_to(clone / "docs")
    git(tmp_path, "clone", "-q", "--bare", str(tmp_path / "origin"), str(bare := clone / "bare.git"))  # in another repository's folder
    for day, (at, repository) in enumerate(((link, clone / ".git"), (bare, bare)), 1):
        (repository / "FETCH_HEAD").touch()
        os.utime(repository / "FETCH_HEAD", (86400 * day, 86400 * day))
        assert branch_changes(at, CARD).fetched_at == f"1970-01-0{day + 1}T00:00:00Z"
        assert refresh(at) and (repository / "debussy.lock").is_file()


def test_a_default_head_pushed_only_is_found_on_origin_by_prefix(tmp_path):
    clone, g = a_clone(tmp_path)
    g("checkout", "-q", "-b", "card-7-work")
    (clone / "a.py").write_text("print(1)\n")
    g("add", "-A")
    g("commit", "-q", "-m", "work")
    g("push", "-q", "origin", "card-7-work")
    g("checkout", "-q", "main")
    g("branch", "-q", "-D", "card-7-work")
    found = branch_changes(clone, CARD)
    assert found.head.name == "origin/card-7-work" and found.head.remote and [f.path for f in found.files] == ["a.py"]
    assert found.commit == g("rev-parse", "--short", "origin/card-7-work")


def test_a_local_default_head_wins_over_the_one_on_origin(tmp_path, monkeypatch):
    clone, g = a_clone(tmp_path)
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2026-11-01T10:00:00Z")
    g("checkout", "-q", "-b", "card-7")
    g("commit", "-q", "--allow-empty", "-m", "local")
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2026-11-02T10:00:00Z")  # the remote one is newer, the local one still wins
    g("checkout", "-q", "-b", "card-7-later", "main")
    g("commit", "-q", "--allow-empty", "-m", "remote")
    g("push", "-q", "origin", "card-7-later")
    g("checkout", "-q", "main")
    g("branch", "-q", "-D", "card-7-later")
    found = branch_changes(clone, CARD)
    assert found.head.name == "card-7" and found.head.remote is False


def with_a_side(origin):
    """A repository with a `main` and a `side` branch."""
    g = inside(origin)
    g("init", "-q", "-b", "main")
    (origin / "a.txt").write_text("a\n")
    g("add", "."), g("commit", "-qm", "one")
    g("checkout", "-q", "-b", "side")
    g("commit", "-q", "--allow-empty", "-m", "side")
    g("checkout", "-q", "main")


def a_remote(tmp_path):
    """That repository, and the function that runs git in it."""
    origin = built(tmp_path / "origin", with_a_side)
    return origin, inside(origin)


def test_a_whole_copy_holds_every_branch_and_no_working_tree(tmp_path):
    origin, _ = a_remote(tmp_path)
    copy = tmp_path / "copies" / "acme" / "app"
    clone(f"file://{origin}", copy, whole=True)
    heads = git(copy, "branch", "-r")
    assert "origin/main" in heads and "origin/side" in heads
    assert not (copy / "a.txt").exists() and not list(copy.parent.glob(".*.tmp"))  # no checkout, and the temporary renamed away
    shallow = tmp_path / "shallow"
    clone(f"file://{origin}", shallow)
    assert (shallow / "a.txt").exists()


def test_a_copy_keeps_no_local_branch_so_a_moved_base_is_read_as_it_is_on_origin(tmp_path):
    origin, g = a_remote(tmp_path)
    copy = tmp_path / "copy"
    clone(f"file://{origin}", copy, whole=True)
    g("checkout", "-q", "-b", "work", "main")
    (origin / "w.txt").write_text("w\n")
    g("add", "."), g("commit", "-qm", "work")
    g("checkout", "-q", "main")
    (origin / "m.txt").write_text("m\n")
    g("add", "."), g("commit", "-qm", "main moves")
    assert refresh(copy) is True
    assert git(copy, "for-each-ref", "refs/heads").strip() == ""
    found = branch_changes(copy, Ref("work"), Ref("main"))
    assert found.base.name == "origin/main" and [f.path for f in found.files] == ["w.txt"]


def test_a_whole_copy_that_fails_leaves_no_folder_and_no_temporary(tmp_path):
    copy = tmp_path / "copies" / "acme" / "app"
    with pytest.raises(DomainError) as e:
        clone(f"file://{tmp_path / 'nowhere'}", copy, whole=True)
    assert e.value.kind is Kind.NOT_FOUND and not copy.exists() and not list(copy.parent.glob(".*"))


def test_a_copy_is_there_whole_or_not_at_all(tmp_path, monkeypatch):
    """A clone writes its commit before its files: one that stops half way (a full disk, a filter that does not answer) would be read at that version with
    part of them, and what it offers kept so (`Upstream._holds`)."""
    origin, g = a_remote(tmp_path)
    (origin / ".gitattributes").write_text("*.bin filter=large\n")
    (origin / "z.bin").write_text("large")
    g("add", "-A"), g("commit", "-qm", "a large file")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "2")
    for n, (key, value) in enumerate([("filter.large.required", "true"), ("filter.large.smudge", "false")]):
        monkeypatch.setenv(f"GIT_CONFIG_KEY_{n}", key), monkeypatch.setenv(f"GIT_CONFIG_VALUE_{n}", value)
    copy = tmp_path / "copy"
    with pytest.raises(DomainError) as e:
        clone(f"file://{origin}", copy)
    assert e.value.code == "UPSTREAM" and not copy.exists() and not list(tmp_path.glob(".*"))
    monkeypatch.setenv("GIT_CONFIG_VALUE_1", "cat")
    with ThreadPoolExecutor(3) as pool:  # three reads of a page that finds no copy yet: each has one whole, and none stops another
        assert [*pool.map(lambda _: clone(f"file://{origin}", copy), range(3))] == [None] * 3
    assert {"a.txt", "z.bin"} <= {f.name for f in copy.iterdir()} and not list(tmp_path.glob(".*"))
    with pytest.raises(DomainError, match="UPSTREAM"):  # in use before it is asked for: git refuses it
        clone(f"file://{origin}", copy)


def test_a_refresh_brings_a_new_branch_and_prunes_a_deleted_one(tmp_path):
    origin, g = a_remote(tmp_path)
    copy = tmp_path / "copy"
    clone(f"file://{origin}", copy, whole=True)
    g("branch", "-D", "side")
    g("branch", "later")
    assert refresh(copy) is True
    heads = git(copy, "branch", "-r")
    assert "origin/later" in heads and "origin/side" not in heads
    assert (copy / ".git" / "FETCH_HEAD").exists()


def test_a_refresh_that_fails_says_so_and_raises_nothing(tmp_path):
    assert refresh(tmp_path / "nowhere") is False
    origin, _ = a_remote(tmp_path)
    copy = tmp_path / "copy"
    clone(f"file://{origin}", copy, whole=True)
    os.utime(copy / ".git" / "FETCH_HEAD", (86400, 86400))
    origin.rename(tmp_path / "moved")
    assert refresh(copy) is False
    assert branch_changes(copy, Ref("side")).fetched_at == "1970-01-02T00:00:00Z"  # git emptied the file: a failed try is no fetch


def test_gh_lists_open_pull_requests_by_all_their_labels_and_their_assignee(tmp_path):
    said = (
        '[{"state": "OPEN", "title": " Reprise ", "headRefName": "equipe/x", "baseRefName": "main", "number": 7,'
        ' "url": "https://github.com/acme/app/pull/7", "body": "Le corps.", "author": {"login": "octocat"}, "isDraft": true,'
        ' "isCrossRepository": false}, {"title": "sans numéro"}, "odd"]'
    )
    gh = Gh(fake_gh(tmp_path, said))
    (one,) = gh.pulls("acme/app", ("remise:backend", "equipe"), "octocat")
    assert one == Pull("open", "Reprise", "equipe/x", "main", 7, "https://github.com/acme/app/pull/7", "Le corps.", "octocat", True, False)
    assert (tmp_path / "args").read_text().splitlines() == [
        *("pr", "list", "--repo", "acme/app", "--state", "open", "--label", "remise:backend", "--label", "equipe"),
        *("--assignee", "octocat", "--limit", "100"),
        *("--json", "state,title,headRefName,baseRefName,number,url,body,author,isDraft,isCrossRepository,headRefOid"),
    ]
    gh.pulls("acme/app", ("remise:backend",), "octocat")
    assert "equipe" not in (tmp_path / "args").read_text()


def test_the_pull_requests_of_a_group_are_kept_like_its_issues_and_read_anew_when_fresh(tmp_path):
    t = [0.0]
    gh = Gh(fake_gh(tmp_path, '[{"state": "OPEN", "number": 1}]'), clock=lambda: t[0])
    gh.pulls("acme/app", ("a",))
    (tmp_path / "args").unlink()
    gh.pulls("acme/app", ("a",))
    assert not (tmp_path / "args").exists()
    gh.pulls("acme/app", ("a",), fresh=True)
    assert (tmp_path / "args").exists()


def tagged(src):
    """A repository whose tag `v1` holds `notes.toml` and whose later commit (the default branch) holds another one."""
    run = inside(src)
    run("init", "-q", "-b", "main")
    (src / "notes.toml").write_text("at-tag\n")
    run("add", ".")
    run("commit", "-q", "-m", "one")
    run("tag", "v1")
    (src / "notes.toml").write_text("later\n")
    run("commit", "-q", "-am", "two")


def a_tagged_remote(tmp_path):
    return str(built(tmp_path / "src", tagged))


def test_a_file_is_read_at_a_tag_of_a_remote_through_a_cached_partial_copy(tmp_path):
    url, cache = a_tagged_remote(tmp_path), tmp_path / "cache"
    assert file_at_tag(url, "v1", "notes.toml", cache, 1000) == b"at-tag\n"
    assert file_at_tag(url, "v1", "nowhere.toml", cache, 1000) is None
    assert file_at_tag(url, "v1", "notes.toml", cache, 1000) == b"at-tag\n"


def test_a_file_at_a_tag_is_not_found_for_an_unknown_tag_or_a_dead_url_and_too_big_over_its_limit(tmp_path):
    url, cache = a_tagged_remote(tmp_path), tmp_path / "cache"
    with pytest.raises(DomainError) as e:
        file_at_tag(url, "v9", "notes.toml", cache, 1000)
    assert e.value.kind == Kind.NOT_FOUND and e.value.code == "UPSTREAM"
    with pytest.raises(DomainError) as e:
        file_at_tag(url, "v1", "notes.toml", cache, 3)
    assert e.value.kind == Kind.INVALID and e.value.code == "TOO_BIG"
    with pytest.raises(DomainError) as e:
        file_at_tag(str(tmp_path / "dead"), "v1", "notes.toml", tmp_path / "other", 1000)
    assert e.value.kind == Kind.NOT_FOUND and e.value.code == "UPSTREAM"


def test_claimed_is_every_local_branch_a_ref_finds_a_prefix_finding_all_of_them_and_no_longer_name():
    from debussy.git import Ref, claimed

    names = ["card-7-t2", "card-7", "card-70", "card-7-t1", "fix/x", "other"]
    assert claimed([Ref("card-7", prefix=True)], names) == {"card-7", "card-7-t1", "card-7-t2"}  # not card-70, not only the newest
    assert claimed([Ref("fix/x")], names) == {"fix/x"}
    assert claimed([Ref("card-7", prefix=True), Ref("other")], names) == {"card-7", "card-7-t1", "card-7-t2", "other"}
    assert claimed([Ref("nope"), Ref()], names) == frozenset()  # a name nobody has, and the remote's default branch, tie no local one
    assert claimed([], names) == frozenset() and claimed([Ref("card-7", prefix=True)], []) == frozenset()


def test_pulls_without_labels_asks_no_label_and_at_most_100(tmp_path):
    gh = Gh(fake_gh(tmp_path, "[]"))
    assert not gh.pulls("acme/app", (), "")
    args = (tmp_path / "args").read_text().splitlines()
    assert "--label" not in args and args[args.index("--limit") + 1] == "100"


def test_a_pull_request_says_the_commit_its_head_is_at(tmp_path):
    url = "https://github.com/acme/app/pull/12"
    p = Gh(fake_gh(tmp_path, '{"state": "OPEN", "headRefOid": "abc1234def"}')).pull(url)
    assert p is not None and p.sha == "abc1234def"
    plain = Gh(fake_gh(tmp_path, '{"state": "OPEN"}')).pull(url)
    assert plain is not None and plain.sha == ""


@pytest.mark.proves("545:C4")
def test_a_review_payload_puts_each_comment_on_its_side_and_range_and_drops_the_prefix():
    placed = [
        ("src/a.py", 10, 14, "new", "une plage"),
        ("src/a.py", 3, 3, "old", "une ligne supprimée"),
        ("api/src/b.py", 7, 7, "new", "un autre dépôt"),
    ]
    got = review_payload("abc123", "le corps", placed, prefix="api")
    assert (got["commit_id"], got["event"], got["body"]) == ("abc123", "COMMENT", "le corps")
    assert got["comments"] == [
        {"path": "src/a.py", "body": "une plage", "line": 14, "side": "RIGHT", "start_line": 10, "start_side": "RIGHT"},
        {"path": "src/a.py", "body": "une ligne supprimée", "line": 3, "side": "LEFT"},
        {"path": "src/b.py", "body": "un autre dépôt", "line": 7, "side": "RIGHT"},
    ]

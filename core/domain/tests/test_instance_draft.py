"""The draft and `publish` (card 331, T3; ADR 0063 D3 amended): what Debussy writes of the instance's definition waits in a worktree of its
own, one commit a gesture, and is published as a pull request; the root has one writer. Checked on a real repository: a bare remote that
refuses a direct push to `main`, a clone that is the instance's folder, and a `gh` that plays GitHub (fixtures/fake-gh.py)."""

import subprocess

import pytest

from conftest import BOARD, git
from debussy.board import Describe, NewRecruit
from debussy.kernel.caller import DIRECTOR, Caller


def edit(repo, name):
    return repo.world.boards.edit("x", BOARD.format(name=name), DIRECTOR)


@pytest.mark.proves("331:C13")
def test_a_board_edit_leaves_the_root_alone_and_is_one_commit_of_the_draft(drafted_repo):
    r = drafted_repo
    edit(r, "Deux")
    assert git(r.root, "status", "--porcelain") == ""
    assert r.drafted() == ["board edit x"]
    assert (r.draft / "boards" / "x.toml").read_text() == BOARD.format(name="Deux")


def follows(version):
    raise AssertionError(f"the pin moved to {version}")


def publish(repo):
    return repo.world.keeper(repo.settings).publish(DIRECTOR, follows)


def merged(repo):
    import json

    return [p for p in json.loads((repo.remote.parent / "gh-state" / "prs.json").read_text()) if p["state"] == "merged"]


def declare_agent(repo):
    """An agent the instance declares, committed on the root, for a board to recruit."""
    (repo.root / "agents").mkdir(exist_ok=True)
    (repo.root / "agents" / "ravel.toml").write_text('title = "Ravel"\n')
    git(repo.root, "add", "agents")
    git(repo.root, "commit", "-qm", "an agent")


@pytest.mark.proves("331:C13")
@pytest.mark.parametrize(
    ("verb", "act"),
    [
        ("edit", lambda b: b.edit("x", BOARD.format(name="Deux"), DIRECTOR)),
        ("describe", lambda b: b.describe("x", Describe(name="Trois"), DIRECTOR)),
        ("recruit", lambda b: b.recruits.recruit("x", NewRecruit(agent="ravel"), DIRECTOR)),
        ("delete", lambda b: b.delete("x", DIRECTOR)),
    ],
)
def test_each_verb_that_writes_a_board_leaves_the_root_alone_and_commits_its_gesture(drafted_repo, verb, act):
    r = drafted_repo
    declare_agent(r)
    head = r.head()
    act(r.world.boards)
    assert git(r.root, "status", "--porcelain") == "" and r.head() == head
    assert r.drafted() == [f"board {verb} x"]


def test_a_board_dismissed_after_it_was_recruited_is_a_second_gesture(drafted_repo):
    r = drafted_repo
    declare_agent(r)
    r.world.boards.recruits.recruit("x", NewRecruit(agent="ravel"), DIRECTOR)
    r.world.boards.recruits.dismiss("x", "ravel", DIRECTOR)
    assert git(r.root, "status", "--porcelain") == "" and r.drafted() == ["board recruit x", "board dismiss x"]


def test_a_board_deleted_in_the_draft_is_not_born_again_from_the_roots_file(drafted_repo):
    r = drafted_repo
    r.world.boards.delete("x", DIRECTOR)
    r.world.boards.sync()
    assert [b.id for b in r.world.boards.list().boards if b.id == "x"] == []


def test_a_draft_with_nothing_waiting_is_not_published(drafted_repo):
    from debussy.kernel.errors import DomainError

    with pytest.raises(DomainError) as e:
        publish(drafted_repo)
    assert e.value.code == "NOTHING_TO_PUBLISH"


def test_publish_is_the_directors_alone(drafted_repo):
    from debussy.kernel.caller import Caller
    from debussy.kernel.errors import DomainError

    r = drafted_repo
    edit(r, "Deux")
    with pytest.raises(DomainError) as e:
        r.world.keeper(r.settings).publish(Caller(kind="session", ref="s"), follows)
    assert e.value.code == "DIRECTOR_ONLY" and r.drafted() == ["board edit x"]


def test_a_board_edited_then_published_is_merged_aligned_and_the_draft_starts_again(drafted_repo):
    r = drafted_repo
    edit(r, "Deux")
    done = publish(r)
    assert [p["title"] for p in merged(r)] == ["board edit x"] and done.title == "board edit x"
    assert r.head() == r.origin() and git(r.root, "status", "--porcelain") == ""
    assert r.world.boards.get("x").board.name == "Deux"
    assert r.drafted() == []
    edit(r, "Trois")
    assert r.drafted() == ["board edit x"]


@pytest.mark.proves("331:C12")
def test_a_draft_that_conflicts_with_main_is_refused_and_stays_and_a_second_publish_takes_the_open_pull_up(drafted_repo):
    import json

    from debussy.kernel.errors import DomainError

    r = drafted_repo
    r.land({"boards/x.toml": BOARD.format(name="Distant")}, "someone else")
    edit(r, "Deux")
    head = r.head()
    for _ in range(2):
        with pytest.raises(DomainError) as e:
            publish(r)
        assert e.value.code == "CONFLICT" and "git" not in e.value.why.lower()
    assert r.drafted() == ["board edit x"] and r.head() == head and git(r.root, "status", "--porcelain") == ""
    assert len(json.loads((r.remote.parent / "gh-state" / "prs.json").read_text())) == 1


def gh_refuses_the_merge(repo, view):
    """The fake `gh`, but `pr merge` is refused as a branch rule refuses it and `pr view` answers as the shell line `view` does."""
    real = repo.gh.with_name("gh-real")
    repo.gh.rename(real)
    repo.gh.write_text(
        '#!/bin/sh\ncase "$1 $2" in\n'
        '"pr merge") echo "X Pull request #1 is not mergeable: the base branch policy prohibits the merge." >&2; exit 1;;\n'
        f'"pr view") {view};;\n'
        f'esac\nexec {real} "$@"\n'
    )
    repo.gh.chmod(0o755)


@pytest.mark.parametrize(
    "view",
    [
        """echo '{"mergeable": "MERGEABLE"}'""",
        """echo '{"mergeable": "UNKNOWN"}'""",
        "echo no such pull request >&2; exit 1",
        "echo not json",
    ],
    ids=["mergeable", "unknown", "view-refused", "view-unreadable"],
)
def test_a_merge_refused_without_github_saying_a_conflict_is_githubs_refusal_with_what_gh_said(drafted_repo, view):
    from debussy.kernel.errors import DomainError

    r = drafted_repo
    edit(r, "Deux")
    gh_refuses_the_merge(r, view)
    with pytest.raises(DomainError) as e:
        publish(r)
    assert e.value.code == "GITHUB" and "base branch policy" in e.value.why


def test_a_gh_that_does_not_answer_the_merge_is_not_asked_a_second_time(drafted_repo, monkeypatch):
    import subprocess

    from debussy.kernel.errors import DomainError

    r = drafted_repo
    edit(r, "Deux")
    run, asked = subprocess.run, []

    def silent_on_merge(args, **kwargs):
        if args[0] == str(r.gh):
            asked.append(args[1:3])
            if args[1:3] == ["pr", "merge"]:
                raise subprocess.TimeoutExpired(args, 30)
        return run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", silent_on_merge)
    with pytest.raises(DomainError) as e:
        publish(r)
    assert e.value.code == "GITHUB" and asked[-1] == ["pr", "merge"]


def test_a_post_board_the_pass_writes_waits_in_the_draft_and_is_not_written_again_at_each_pass(drafted_repo, monkeypatch):
    from debussy.board import poste

    r = drafted_repo
    [stub] = [p for p in (r.root / "boards").glob("*.toml") if poste.addressee_of(p.read_text()) == ("instance", "")]
    git(r.root, "rm", "-q", f"boards/{stub.name}")
    git(r.root, "commit", "-qm", "the post's board goes")
    monkeypatch.setenv("FAKE_GH_MERGE", "1")  # as a merged pull request lands it
    git(r.root, "push", "-q", "origin", "HEAD:main")
    r.world.boards.sync()
    r.world.boards.sync()
    assert r.drafted() == [f"board stub {stub.stem}"]
    assert not stub.exists() and git(r.root, "status", "--porcelain") == ""


def test_a_publication_does_not_erase_a_write_whose_gesture_is_not_yet_recorded(drafted_repo):
    """A verb that wrote its file and has not yet recorded it: the publisher refuses and the write stays (a `reset --hard` would erase it)."""
    from debussy.kernel.errors import DomainError

    r = drafted_repo
    edit(r, "Deux")
    written = r.draft / "boards" / "x.toml"
    written.write_text(BOARD.format(name="Trois"))
    with pytest.raises(DomainError) as e:
        publish(r)
    assert e.value.code == "DRAFT_WRITING" and written.read_text() == BOARD.format(name="Trois")
    assert r.drafted() == ["board edit x"]


def test_a_verb_refuses_before_it_changes_anything_while_the_draft_is_being_resolved(drafted_repo):
    """`board delete` retires agents, purges the work and removes rows: a busy draft refuses it at the start, not when it records."""
    from debussy.kernel.errors import DomainError

    r = drafted_repo
    edit(r, "Deux")
    marker = git(r.draft, "rev-parse", "--absolute-git-dir").strip() + "/rebase-merge"
    import os

    os.makedirs(marker)
    with pytest.raises(DomainError) as e:
        r.world.boards.delete("x", DIRECTOR)
    assert e.value.code == "DRAFT_BUSY"
    assert [b.id for b in r.world.boards.list().boards if b.id == "x"] == ["x"]


def test_a_board_that_reaches_the_root_while_the_draft_is_loaded_is_adopted_by_the_sweep(drafted_repo):
    """The sweep reads the root: a board a merge brought is not taken for a deletion waiting in the draft because the draft lacks it."""
    r = drafted_repo
    edit(r, "Deux")  # the draft holds a commit: it is not put back on the remote
    r.land({"boards/y.toml": BOARD.format(name="Neuf")}, "a board from a card's pull request")
    git(r.root, "pull", "-q", "--ff-only")
    r.world.boards.sync()
    assert {"x", "y"} <= {b.id for b in r.world.boards.list().boards}


def test_a_write_that_arrives_during_the_publication_survives_it(drafted_repo, monkeypatch):
    """`board delete` writes outside the lock: its deletion lands while the publisher pushes and merges. The put-back keeps it, not erases it."""
    import sys

    r = drafted_repo
    edit(r, "Deux")
    merge = sys.modules["debussy.git.draft"].merge_pull

    def merging_while_a_verb_deletes(*args, **kwargs):
        (r.draft / "boards" / "x.toml").unlink()
        return merge(*args, **kwargs)

    monkeypatch.setattr("debussy.git.draft.merge_pull", merging_while_a_verb_deletes)
    publish(r)
    assert not (r.draft / "boards" / "x.toml").exists()
    assert "boards/x.toml" in git(r.draft, "status", "--porcelain")


def test_the_draft_says_a_file_waits_until_it_is_published_then_its_short_id(drafted_repo):
    r = drafted_repo
    edit(r, "Deux")
    drafting = r.world.draft
    assert drafting.published("boards/x.toml") == ""  # recorded in the draft, nobody has it yet
    publish(r)
    assert drafting.published("boards/x.toml") == git(r.draft, "log", "-1", "--format=%h", "--", "boards/x.toml").strip()
    (r.draft / "boards" / "x.toml").write_text("changed")
    assert drafting.published("boards/x.toml") == ""
    assert drafting.published("boards/nowhere.toml") is None


def test_a_conflict_resolved_aside_and_replayed_on_the_draft_keeps_every_gesture_and_publishes(drafted_repo, tmp_path):
    """Steps 2 and 3 of the skill `fix-instance` (card 662), in the words of git: resolve in a worktree of its own, then `rebase --onto`,
    which replays what the draft gained meanwhile."""
    from debussy.kernel.errors import DomainError

    r = drafted_repo
    r.land({"boards/x.toml": BOARD.format(name="Distant")}, "someone else")
    edit(r, "Deux")
    with pytest.raises(DomainError) as e:
        publish(r)
    assert e.value.code == "CONFLICT"
    git(r.draft, "fetch", "-q")
    old = git(r.draft, "rev-parse", "HEAD").strip()
    aside = tmp_path / "aside"
    git(r.draft, "worktree", "add", "-q", "--detach", str(aside), old)
    with pytest.raises(subprocess.CalledProcessError):
        git(aside, "rebase", "origin/main")
    (aside / "boards" / "x.toml").write_text(BOARD.format(name="Deux"))
    git(aside, "add", "boards/x.toml")
    git(aside, "-c", "core.editor=true", "rebase", "--continue")
    new = git(aside, "rev-parse", "HEAD").strip()

    (r.drafting.root / "note.toml").write_text("meanwhile = true\n")  # a gesture made during the resolution
    r.drafting.record(["note.toml"], "a note", Caller(kind="session", ref="s"))

    git(r.draft, "merge-base", "--is-ancestor", old, "HEAD")
    git(r.draft, "rebase", "-q", "--onto", new, old)
    git(r.draft, "push", "-q", "--force-with-lease", "origin", "HEAD:debussy/draft")
    git(r.draft, "worktree", "remove", "--force", str(aside))
    publish(r)
    assert (r.root / "note.toml").read_text() == "meanwhile = true\n"
    assert (r.root / "boards" / "x.toml").read_text() == BOARD.format(name="Deux") and r.head() == r.origin()


def committed(repo, ref="main"):
    """The whole message of the last commit of the remote's `ref`."""
    return git(repo.remote, "log", "-1", "--format=%B", ref).strip()


def gesture(repo, path, caller, said):
    file = repo.drafting.root / path
    file.write_text(file.read_text() + f"# {said}\n" if file.exists() else f"# {said}\n")
    repo.drafting.record([path], said, caller)


SESSION = Caller(kind="session", ref="s-1")


@pytest.mark.proves("677:C4")
def test_two_authors_on_two_boards_published_together_each_keep_their_own_file(drafted_repo):
    r = drafted_repo
    gesture(r, "boards/x.toml", DIRECTOR, "board edit x")
    gesture(r, "boards/y.toml", SESSION, "board edit y")
    publish(r)
    assert committed(r) == (
        "board edit x (+1)\n\n"
        "* board edit x\n\nDebussy-By: director boards/x.toml\n\n"
        "* board edit y\n\nDebussy-By: session:s-1 boards/y.toml"
    )


@pytest.mark.proves("677:C5")
def test_two_authors_on_one_board_published_together_are_both_kept(drafted_repo):
    r = drafted_repo
    gesture(r, "boards/x.toml", DIRECTOR, "board edit x")
    gesture(r, "boards/x.toml", SESSION, "board recruit x")
    publish(r)
    said = committed(r)
    assert "Debussy-By: director boards/x.toml" in said and "Debussy-By: session:s-1 boards/x.toml" in said


def test_one_gesture_published_keeps_its_signature_and_does_not_repeat_its_subject(drafted_repo):
    r = drafted_repo
    edit(r, "Deux")
    publish(r)
    assert committed(r) == "board edit x\n\nDebussy-By: director boards/x.toml"


def test_what_waits_and_the_pull_requests_title_carry_no_signature(drafted_repo):
    r = drafted_repo
    gesture(r, "boards/x.toml", SESSION, "board edit x")
    assert r.world.draft.waiting() == ["board edit x"]
    assert publish(r).title == "board edit x"

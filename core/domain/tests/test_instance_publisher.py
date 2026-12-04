"""The Director's gesture published of its own accord (card 331, T5): a gesture of the Director leaves a request in the runtime, the one
publisher (the loop of `debussy start`) takes it, publishes, aligns, and keeps how it went. A session's or the engine's gesture waits."""

import json

import pytest

from conftest import BOARD, git
from debussy.kernel.caller import DIRECTOR, Caller


def follows(version):
    raise AssertionError(f"the pin moved to {version}")


def merged_titles(repo):
    prs = json.loads((repo.remote.parent / "gh-state" / "prs.json").read_text())
    return [p["title"] for p in prs if p["state"] == "merged"]


@pytest.mark.proves("331:C10")
def test_a_board_the_director_edits_is_published_aligned_and_shown_with_no_other_gesture(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    keeper = r.world.keeper(r.settings)
    done = keeper.publish_asked(follows)
    assert done is not None and done.state == "published" and "board edit x" in done.title
    assert "board edit x" in merged_titles(r)[-1]
    assert r.head() == r.origin() and git(r.root, "status", "--porcelain") == ""
    assert r.world.boards.get("x").board.name == "Deux"
    assert keeper.draft().outcome == done
    assert keeper.publish_asked(follows) is None  # the request was taken: nothing more to do


def test_a_gesture_of_a_session_asks_nothing_of_the_publisher(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), Caller(kind="session", ref="s"))
    assert r.world.keeper(r.settings).publish_asked(follows) is None
    assert r.drafted() == ["board edit x"]


def test_a_root_dirtied_between_the_merge_and_the_alignment_is_said_and_the_pull_request_stays_merged(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    keeper = r.world.keeper(r.settings)
    (r.root / "pyproject.toml").write_text("# dirtied\n")
    done = keeper.publish_asked(follows)
    assert done.state == "align_refused" and "pyproject.toml" in "".join(done.files)
    assert "board edit x" in merged_titles(r)[-1] and keeper.draft().outcome == done


def test_a_draft_that_conflicts_is_said_as_the_outcome(drafted_repo):
    r = drafted_repo
    r.land({"boards/x.toml": BOARD.format(name="Distant")}, "someone else")
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    done = r.world.keeper(r.settings).publish_asked(follows)
    assert done.state == "conflict" and r.drafted() == ["board edit x"]

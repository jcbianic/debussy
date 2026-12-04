"""The pin goes through a pull request (card 331, T7): « Mettre à jour » writes the pin and its lock in the draft, the Director's gesture
is published, and the alignment then asks the update. Nothing of Debussy's own is pushed to the instance's `main`."""

import json

import pytest

from conftest import BOARD, PYPROJECT, git
from debussy.kernel.caller import DIRECTOR
from debussy.runtime import Cycle


def lock(folder):
    (folder / "uv.lock").write_text(f"lock of {(folder / 'pyproject.toml').read_text()}")


def prs(repo):
    return json.loads((repo.remote.parent / "gh-state" / "prs.json").read_text())


@pytest.mark.proves("331:C14")
def test_an_update_is_a_pull_request_merged_then_asked_with_the_version_it_pins(drafted_repo):
    r = drafted_repo
    r.world.published = ["0.0.2"]
    keeper = r.world.keeper(r.settings)
    runtime = r.world.runtime_for(r.settings)

    def follow(version):
        runtime.update(version)  # what the loop of `debussy start` does with the pin that moved
        return "asked"

    keeper.update(DIRECTOR, "0.0.2", lock=lock)
    assert r.drafted() == ["Pin Debussy 0.0.2"]  # the gesture: nothing on the root, nothing pushed
    assert (r.root / "pyproject.toml").read_text() == PYPROJECT.format(pin="0.0.1")
    done = keeper.publish_asked(follow)
    assert done is not None and done.state == "published" and done.title == "Pin Debussy 0.0.2"
    assert [p["title"] for p in prs(r) if p["state"] == "merged"] == ["Pin Debussy 0.0.2"]
    assert git(r.remote, "show", "--name-only", "--format=", "main").split() == ["pyproject.toml", "uv.lock"]
    assert Cycle(r.state).phase().state == "asked" and Cycle(r.state).phase().target == "0.0.2"
    assert (r.root / "pyproject.toml").read_text() == PYPROJECT.format(pin="0.0.2")  # the root follows what was merged


@pytest.mark.proves("331:C15")
def test_an_update_an_edit_and_a_publication_in_a_row_are_each_a_merge_the_remote_let_through(drafted_repo):
    r = drafted_repo
    r.world.published = ["0.0.2"]
    keeper = r.world.keeper(r.settings)
    runtime = r.world.runtime_for(r.settings)
    before = git(r.remote, "rev-list", "--count", "main")

    def follow(version):
        runtime.update(version, agreed=True)
        return "asked"

    keeper.update(DIRECTOR, "0.0.2", lock=lock)
    assert keeper.publish_asked(follow).state == "published"
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    done = keeper.publish_asked(follow)
    assert done.state == "published" and "board edit x" in done.title
    # the remote refuses any direct push to `main` (its hook): two commits landed, each one the merge of a pull request the fake `gh` made
    assert int(git(r.remote, "rev-list", "--count", "main")) == int(before) + 2
    merged = [p["title"] for p in prs(r) if p["state"] == "merged"]
    assert merged[0] == "Pin Debussy 0.0.2" and "board edit x" in merged[1]
    assert git(r.remote, "log", "-2", "--format=%s", "main").splitlines() == list(reversed(merged))  # each commit is a merge's squash
    assert r.head() == r.origin() and git(r.root, "status", "--porcelain") == ""

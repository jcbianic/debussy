"""The draft and `publish` (card 331, T3; ADR 0063 D3 amended): what Debussy writes of the instance's definition waits in a worktree of its
own, one commit a gesture, and is published as a pull request; the root has one writer. Checked on a real repository: a bare remote that
refuses a direct push to `main`, a clone that is the instance's folder, and a `gh` that plays GitHub (fixtures/fake-gh.py)."""

import pytest

from conftest import BOARD, git
from debussy.kernel.caller import DIRECTOR


def edit(repo, name):
    return repo.world.boards.edit("x", BOARD.format(name=name), DIRECTOR)


@pytest.mark.proves("331:C13")
def test_a_board_edit_leaves_the_root_alone_and_is_one_commit_of_the_draft(drafted_repo):
    r = drafted_repo
    edit(r, "Deux")
    assert git(r.root, "status", "--porcelain") == ""
    assert r.drafted() == ["board edit x"]
    assert (r.draft / "boards" / "x.toml").read_text() == BOARD.format(name="Deux")

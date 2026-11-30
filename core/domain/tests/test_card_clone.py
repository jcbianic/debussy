"""`Cards.clone` (card 254): the tree of a board's clone, through the interface, on real clones of a board's repositories."""

import os
import subprocess
from pathlib import Path

import pytest

from debussy.kernel.errors import DomainError, Kind

ACT = """
[board]
name = "Act"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "framing"
"""
APP_API = (
    ACT + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n[[repositories]]\nid = "api"\nrepository = "acme/api"\n'
)


def git(where, *args, date=""):
    env = {**os.environ, **({"GIT_COMMITTER_DATE": date} if date else {})}
    subprocess.run(["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True, env=env)


def branches(repo, names):
    """A branch of one commit each from the clone's head, the later names the newer commits."""
    home = subprocess.run(["git", "-C", str(repo), "branch", "--show-current"], check=True, capture_output=True, text=True).stdout.strip()
    for i, name in enumerate(names):
        git(repo, "checkout", "-q", "--no-track", "-b", name, "origin/HEAD")
        git(repo, "commit", "-q", "--allow-empty", "-m", name, date=f"2030-01-{i + 1:02d}T00:00:00Z")
    git(repo, "checkout", "-q", home)


@pytest.fixture
def two(world):
    for r in ("acme/app", "acme/api"):
        world.remote(r)
    world.define("act", APP_API)
    return world


def test_fifteen_branches_are_drawn_the_ones_with_a_worktree_first_and_the_rest_counted(two, tmp_path):
    app = Path(two.clone("act").path)
    names = [f"b{i:02d}" for i in range(20)]
    branches(app, names)
    for n in ("b00", "b01", "b02"):  # the three oldest are the ones worked on
        git(app, "worktree", "add", "-q", str(tmp_path / n), n)
    t = two.cards.clone("act")
    assert (t.state, t.board_name, t.repository, t.repositories) == ("read", "Act", "app", ["app", "api"])
    assert [b.name for b in t.branches][:3] == ["b02", "b01", "b00"]  # newest first inside the group
    assert [b.side for b in t.branches] == ["work"] * 3 + ["rest"] * 12 and len(t.branches) == 15
    assert [b.name for b in t.branches][3:] == [f"b{i:02d}" for i in range(19, 7, -1)]
    assert (t.at_work, t.at_rest, len(t.others)) == (3, 17, 5) and {b.side for b in t.others} == {"rest"}
    assert t.trunk_from == "origin" and t.path == str(app) and t.read_at.endswith("Z")
    assert t.fetched_at == ""  # a clone is made without a fetch: never fetched, and reading it fetches nothing
    git(app, "fetch", "-q")
    assert two.cards.clone("act").fetched_at.endswith("Z")


def test_the_branch_of_the_root_is_drawn_first_and_is_at_work(two):
    app = Path(two.clone("act").path)
    branches(app, ["old", "new"])
    git(app, "checkout", "-q", "old")
    t = two.cards.clone("act")
    assert [(b.name, b.current, b.side) for b in t.branches] == [("old", True, "work"), ("new", False, "rest")]


def test_each_branch_says_its_figures_against_the_trunk(two):
    app = Path(two.clone("act").path)
    branches(app, ["x"])
    [b] = two.cards.clone("act").branches
    assert (b.ahead, b.behind, b.subject, b.upstream, b.gone, b.unpushed) == (1, 0, "x", "", False, 0)


def test_a_board_with_no_repository_is_absent_and_a_clone_that_is_not_there_is_missing(world):
    world.define("mail", '[board]\nmodel = "poste"\nname = "Courrier"\n')  # a board that takes a model has no repository
    assert (world.cards.clone("mail").state, world.cards.clone("mail").repositories) == ("absent", [])
    world.define("act", ACT)  # the instance's Product is its repository, not cloned yet
    assert world.cards.clone("act").state == "missing"
    for r in ("acme/app", "acme/api"):
        world.remote(r)
    world.define("act", APP_API)
    t = world.cards.clone("act")
    assert (t.state, t.repository, t.branches) == ("missing", "app", [])


def test_a_clone_git_does_not_answer_on_is_mute(two):
    app = Path(two.clone("act").path)
    (app / ".git").rename(app / ".gone")
    assert two.cards.clone("act").state == "mute"


def test_a_repository_is_chosen_by_its_id_and_an_unknown_one_is_refused(two):
    two.clone("act"), two.clone("act", repository="api")
    api = Path(two.clone("act", repository="api").path)
    branches(api, ["only-api"])
    t = two.cards.clone("act", repository="api")
    assert (t.repository, [b.name for b in t.branches]) == ("api", ["only-api"])
    with pytest.raises(DomainError) as e:
        two.cards.clone("act", repository="nope")
    assert e.value.kind is Kind.NOT_FOUND


def test_an_unknown_board_is_refused(world):
    with pytest.raises(DomainError) as e:
        world.cards.clone("nowhere")
    assert e.value.kind is Kind.NOT_FOUND


def test_the_root_and_the_drawn_branches_say_their_worktree_and_a_branch_not_drawn_leaves_its_own_unread(two, tmp_path):
    app = Path(two.clone("act").path)
    names = [f"b{i:02d}" for i in range(20)]
    branches(app, names)
    for n in ("b00", "b19"):  # the oldest and the newest each have a worktree; 15 of 20 are drawn, b00 (the oldest, at work) too
        git(app, "worktree", "add", "-q", str(tmp_path / n), n)
    (tmp_path / "b00" / "dirty.txt").write_text("x\n")
    (app / "dirty.txt").write_text("x\n")
    t = two.cards.clone("act")
    assert (t.root.path, t.root.modified, t.root.answered, t.root.missing) == (str(app), 1, True, False)
    by = {b.name: b for b in [*t.branches, *t.others]}
    assert (by["b00"].state.modified, by["b19"].state.modified) == (1, 0)
    assert by["b18"].state is None  # drawn, no worktree
    assert [b.name for b in t.others] and all(b.state is None for b in t.others)


def test_a_worktree_of_a_branch_not_drawn_is_not_read(two, tmp_path):
    app = Path(two.clone("act").path)
    branches(app, [f"b{i:02d}" for i in range(20)])
    for i in range(20):
        git(app, "worktree", "add", "-q", str(tmp_path / f"w{i:02d}"), f"b{i:02d}")
    t = two.cards.clone("act")
    assert len(t.branches) == 15 and all(b.state is not None for b in t.branches)
    assert len(t.others) == 5 and all(b.worktree and b.state is None for b in t.others)


def test_the_detached_heads_are_listed_and_not_drawn(two, tmp_path):
    app = Path(two.clone("act").path)
    git(app, "worktree", "add", "-q", "--detach", str(tmp_path / "loose"), "HEAD")
    t = two.cards.clone("act")
    assert [Path(d.path).name for d in t.detached] == ["loose"] and len(t.detached[0].commit) == 7
    assert t.branches == [] and t.at_work == 0

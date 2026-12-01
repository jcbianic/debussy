"""`Cards.clone` (card 254): the tree of a board's clone, through the interface, on real clones of a board's repositories."""

import os
import subprocess
from pathlib import Path

import pytest

from debussy.card import Branch, Change, NewCard
from debussy.kernel.errors import DomainError, Kind

ACT = """
[board]
name = "Act"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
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


def card(world, head="", title="Une carte"):
    """A card of the board with its handler's session, which declares `head` as its branch when given."""
    c = world.cards.create(NewCard(title=title, board="act"))
    if head:
        world.cards.write(str(c.id), Branch(head=head, repository="app"))
    return c.id


def rest(world, card_id):
    """The card's handler ends its run: the session is no more alive."""
    handler = world.cards.get(str(card_id)).handler
    world.agent.finish(world.sessions.get(handler.name).runs[-1].id)
    world.sessions.sweep()


def by_name(t):
    return {b.name: b for b in [*t.branches, *t.others]}


def test_a_branch_with_a_worktree_alone_is_at_work_and_one_with_nothing_is_at_rest(two, tmp_path):
    app = Path(two.clone("act").path)
    branches(app, ["wt", "none"])
    git(app, "worktree", "add", "-q", str(tmp_path / "wt"), "wt")
    by = by_name(two.cards.clone("act"))
    assert (by["wt"].side, by["wt"].card, by["wt"].sessions) == ("work", 0, [])
    assert (by["none"].side, by["none"].card) == ("rest", 0)


def test_an_open_card_that_declares_a_branch_puts_it_at_work_without_a_worktree_and_is_its_leaf(two):
    app = Path(two.clone("act").path)
    branches(app, ["feature-x", "other"])
    n = card(two, "feature-x", "Faire x")
    by = by_name(two.cards.clone("act"))
    assert (by["feature-x"].side, by["feature-x"].card, by["feature-x"].card_title) == ("work", n, "Faire x")
    assert (by["other"].side, by["other"].card) == ("rest", 0)


def test_the_live_sessions_of_the_card_are_on_its_branch_and_an_ended_one_is_no_leaf(two):
    app = Path(two.clone("act").path)
    branches(app, ["feature-x"])
    n = card(two, "feature-x")
    handler = two.cards.get(str(n)).handler
    [b] = two.cards.clone("act").branches
    assert [s.id for s in b.sessions] == [handler.id]
    rest(two, n)
    [b] = two.cards.clone("act").branches
    assert (b.sessions, b.card, b.side) == ([], n, "work")  # the card is still open: the branch stays at work


def test_a_card_not_declaring_its_head_is_tied_to_the_newest_branch_of_its_prefix(two):
    app = Path(two.clone("act").path)
    n = card(two)
    branches(app, [f"card-{n}-old", f"card-{n}-new", f"card-{n}0", "card-9"])
    by = by_name(two.cards.clone("act"))
    assert (by[f"card-{n}-new"].card, by[f"card-{n}-old"].card) == (n, 0)
    assert by[f"card-{n}0"].card == 0  # `card-10` is not card 1's


def test_a_card_that_declares_its_head_is_not_tied_to_the_branch_of_its_prefix(two):
    app = Path(two.clone("act").path)
    n = card(two, "feature-x")
    branches(app, [f"card-{n}-old", "feature-x"])
    by = by_name(two.cards.clone("act"))
    assert (by["feature-x"].card, by[f"card-{n}-old"].card) == (n, 0)


def test_the_branch_of_a_finished_card_is_never_drawn_even_with_a_worktree(two, tmp_path):
    app = Path(two.clone("act").path)
    branches(app, ["old-work", "live-work"])
    finished = card(two, "old-work")
    card(two, "live-work")
    git(app, "worktree", "add", "-q", str(tmp_path / "old"), "old-work")
    two.cards.set(str(finished), Change.to_state("done"))
    t = two.cards.clone("act")
    assert [b.name for b in t.branches] == ["live-work"]
    assert [(b.name, b.card, b.side) for b in t.others] == [("old-work", finished, "work")] and t.others[0].sessions == []


def test_an_archived_card_is_finished_for_the_tree(two):
    app = Path(two.clone("act").path)
    branches(app, ["gone-work"])
    n = card(two, "gone-work")
    two.cards.set(str(n), Change.archived())
    t = two.cards.clone("act")
    assert (t.branches, [b.name for b in t.others]) == ([], ["gone-work"])


def test_open_cards_come_before_worktrees_beyond_fifteen_branches(two, tmp_path):
    app = Path(two.clone("act").path)
    names = [f"b{i:02d}" for i in range(20)]
    branches(app, names)
    for n in ("b17", "b18", "b19"):
        git(app, "worktree", "add", "-q", str(tmp_path / n), n)
    c = card(two, "b00")  # the oldest of all, but a card is open on it
    t = two.cards.clone("act")
    assert t.branches[0].name == "b00" and t.branches[0].card == c
    assert {b.name for b in t.branches[1:4]} == {"b17", "b18", "b19"} and len(t.branches) == 15


def test_a_branch_ahead_of_nothing_the_card_reads_is_read_through_reach_never_the_page_of_sessions(two):
    app = Path(two.clone("act").path)
    branches(app, ["feature-x"])
    card(two, "feature-x")
    asked = []
    real = two.sessions.list

    def watched(*a, **k):
        asked.append(1)
        return real(*a, **k)

    two.sessions.list = watched
    two.cards.clone("act")
    assert asked == []

"""`Cards.clones.tree` (card 254): the tree of a board's clone, through the interface, on real clones of a board's repositories."""

import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import git
from debussy.card import Branch, Change, NewCard, Pulled
from debussy.git import Pull
from debussy.kernel.caller import DIRECTOR, Caller, director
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
REVIEW = """
[board]
name = "Relecture"

[[types]]
id = "work"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
"""
APP_API = (
    ACT + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n[[repositories]]\nid = "api"\nrepository = "acme/api"\n'
)


def branches(repo, names):
    """A branch of one empty commit each from the clone's `origin/HEAD`, the later names the newer commits; the tree stays where it is."""
    said = "".join(
        f"commit refs/heads/{name}\ncommitter t <t@t> {1893456000 + i * 86400} +0000\ndata <<.\n{name}\n.\nfrom refs/remotes/origin/HEAD^0\n"
        for i, name in enumerate(names)
    )
    subprocess.run(["git", "-C", str(repo), "fast-import", "--quiet"], input=said, check=True, capture_output=True, text=True)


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
    for n in ("b00", "b01", "b02"):
        git(app, "worktree", "add", "-q", str(tmp_path / n), n)
    t = two.cards.clones.tree("act")
    assert (t.state, t.board_name, t.repository, t.repositories) == ("read", "Act", "app", ["app", "api"])
    assert [b.name for b in t.branches][:3] == ["b02", "b01", "b00"]
    assert [b.side for b in t.branches] == ["work"] * 3 + ["rest"] * 12 and len(t.branches) == 15
    assert [b.name for b in t.branches][3:] == [f"b{i:02d}" for i in range(19, 7, -1)]
    assert (t.at_work, t.at_rest, len(t.others)) == (3, 17, 5) and {b.side for b in t.others} == {"rest"}
    assert t.trunk_from == "origin" and t.path == str(app) and t.read_at.endswith("Z")
    assert t.fetched_at == ""  # a clone is made without a fetch: never fetched, and reading it fetches nothing
    git(app, "fetch", "-q")
    assert two.cards.clones.tree("act").fetched_at.endswith("Z")


def test_the_branch_of_the_root_is_drawn_first_and_is_at_work(two):
    app = Path(two.clone("act").path)
    branches(app, ["old", "new"])
    git(app, "checkout", "-q", "old")
    t = two.cards.clones.tree("act")
    assert [(b.name, b.current, b.side) for b in t.branches] == [("old", True, "work"), ("new", False, "rest")]


def test_each_branch_says_its_figures_against_the_trunk(two):
    app = Path(two.clone("act").path)
    branches(app, ["x"])
    [b] = two.cards.clones.tree("act").branches
    assert (b.ahead, b.behind, b.subject, b.upstream, b.gone, b.unpushed) == (1, 0, "x", "", False, 0)


def test_a_board_with_no_repository_is_absent_and_a_clone_that_is_not_there_is_missing(world):
    world.define("mail", '[board]\nmodel = "poste"\nname = "Courrier"\n')
    assert (world.cards.clones.tree("mail").state, world.cards.clones.tree("mail").repositories) == ("absent", [])
    world.define("act", ACT)
    assert world.cards.clones.tree("act").state == "missing"
    for r in ("acme/app", "acme/api"):
        world.remote(r)
    world.define("act", APP_API)
    t = world.cards.clones.tree("act")
    assert (t.state, t.repository, t.branches) == ("missing", "app", [])


def test_a_clone_git_does_not_answer_on_is_mute(two):
    app = Path(two.clone("act").path)
    (app / ".git").rename(app / ".gone")
    assert two.cards.clones.tree("act").state == "mute"


def test_a_repository_is_chosen_by_its_id_and_an_unknown_one_is_refused(two):
    two.clone("act"), two.clone("act", repository="api")
    api = Path(two.clone("act", repository="api").path)
    branches(api, ["only-api"])
    t = two.cards.clones.tree("act", repository="api")
    assert (t.repository, [b.name for b in t.branches]) == ("api", ["only-api"])
    with pytest.raises(DomainError) as e:
        two.cards.clones.tree("act", repository="nope")
    assert e.value.kind is Kind.NOT_FOUND


def test_an_unknown_board_is_refused(world):
    with pytest.raises(DomainError) as e:
        world.cards.clones.tree("nowhere")
    assert e.value.kind is Kind.NOT_FOUND


def test_the_root_and_the_drawn_branches_say_their_worktree_and_a_branch_not_drawn_leaves_its_own_unread(two, tmp_path):
    app = Path(two.clone("act").path)
    names = [f"b{i:02d}" for i in range(20)]
    branches(app, names)
    for n in ("b00", "b19"):  # the oldest and the newest each have a worktree; 15 of 20 are drawn, b00 (the oldest, at work) too
        git(app, "worktree", "add", "-q", str(tmp_path / n), n)
    (tmp_path / "b00" / "dirty.txt").write_text("x\n")
    (app / "dirty.txt").write_text("x\n")
    t = two.cards.clones.tree("act")
    assert (t.root.path, t.root.modified, t.root.answered, t.root.missing) == (str(app), 1, True, False)
    by = {b.name: b for b in [*t.branches, *t.others]}
    assert (by["b00"].state.modified, by["b19"].state.modified) == (1, 0)
    assert by["b18"].state is None
    assert [b.name for b in t.others] and all(b.state is None for b in t.others)


def test_a_worktree_of_a_branch_not_drawn_is_not_read(two, tmp_path):
    app = Path(two.clone("act").path)
    branches(app, [f"b{i:02d}" for i in range(20)])
    for i in range(20):
        git(app, "worktree", "add", "-q", str(tmp_path / f"w{i:02d}"), f"b{i:02d}")
    t = two.cards.clones.tree("act")
    assert len(t.branches) == 15 and all(b.state is not None for b in t.branches)
    assert len(t.others) == 5 and all(b.worktree and b.state is None for b in t.others)


def test_the_detached_heads_are_listed_and_not_drawn(two, tmp_path):
    app = Path(two.clone("act").path)
    git(app, "worktree", "add", "-q", "--detach", str(tmp_path / "loose"), "HEAD")
    t = two.cards.clones.tree("act")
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
    by = by_name(two.cards.clones.tree("act"))
    assert (by["wt"].side, by["wt"].card, by["wt"].sessions) == ("work", 0, [])
    assert (by["none"].side, by["none"].card) == ("rest", 0)


def test_an_open_card_that_declares_a_branch_puts_it_at_work_without_a_worktree_and_is_its_leaf(two):
    app = Path(two.clone("act").path)
    branches(app, ["feature-x", "other"])
    n = card(two, "feature-x", "Faire x")
    by = by_name(two.cards.clones.tree("act"))
    assert (by["feature-x"].side, by["feature-x"].card, by["feature-x"].card_title) == ("work", n, "Faire x")
    assert (by["other"].side, by["other"].card) == ("rest", 0)


def test_the_live_sessions_of_the_card_are_on_its_branch_and_an_ended_one_is_no_leaf(two):
    app = Path(two.clone("act").path)
    branches(app, ["feature-x"])
    n = card(two, "feature-x")
    handler = two.cards.get(str(n)).handler
    [b] = two.cards.clones.tree("act").branches
    assert [s.id for s in b.sessions] == [handler.id]
    rest(two, n)
    [b] = two.cards.clones.tree("act").branches
    assert (b.sessions, b.card, b.side) == ([], n, "work")


def test_a_card_not_declaring_its_head_is_tied_to_the_newest_branch_of_its_prefix(two):
    app = Path(two.clone("act").path)
    n = card(two)
    branches(app, [f"card-{n}-old", f"card-{n}-new", f"card-{n}0", "card-9"])
    by = by_name(two.cards.clones.tree("act"))
    assert (by[f"card-{n}-new"].card, by[f"card-{n}-old"].card) == (n, n)  # the name owns every branch of its prefix
    assert by[f"card-{n}0"].card == 0  # `card-10` is not the first card's


def test_a_card_that_declares_its_head_is_not_tied_to_the_branch_of_its_prefix(two):
    app = Path(two.clone("act").path)
    n = card(two, "feature-x")
    branches(app, [f"card-{n}-old", "feature-x"])
    by = by_name(two.cards.clones.tree("act"))
    assert (by["feature-x"].card, by[f"card-{n}-old"].card) == (n, n)  # owned by its name, the head is `feature-x`
    assert by[f"card-{n}-old"].sessions == [] and by["feature-x"].sessions


def test_the_branch_of_a_finished_card_is_never_drawn_even_with_a_worktree(two, tmp_path):
    app = Path(two.clone("act").path)
    branches(app, ["old-work", "live-work"])
    finished = card(two, "old-work")
    card(two, "live-work")
    git(app, "worktree", "add", "-q", str(tmp_path / "old"), "old-work")
    rest(two, finished)  # a live session on a card keeps its branch at work, so the handler ends its run first
    two.cards.set(str(finished), Change.to_state("done"))
    t = two.cards.clones.tree("act")
    assert [b.name for b in t.branches] == ["live-work"]
    assert t.others == [] and [(b.name, b.card, b.side) for b in t.spent] == [("old-work", finished, "spent")]  # spent, not "others"


def test_an_archived_card_is_finished_for_the_tree(two):
    app = Path(two.clone("act").path)
    branches(app, ["gone-work"])
    n = card(two, "gone-work")
    rest(two, n)  # the handler has ended its run (a live session would keep the branch at work)
    two.cards.set(str(n), Change.archived())
    t = two.cards.clones.tree("act")
    assert (t.branches, [b.name for b in t.others]) == ([], ["gone-work"])


def test_open_cards_come_before_worktrees_beyond_fifteen_branches(two, tmp_path):
    app = Path(two.clone("act").path)
    names = [f"b{i:02d}" for i in range(20)]
    branches(app, names)
    for n in ("b17", "b18", "b19"):
        git(app, "worktree", "add", "-q", str(tmp_path / n), n)
    c = card(two, "b00")
    t = two.cards.clones.tree("act")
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
    two.cards.clones.tree("act")
    assert asked == []


# the off-circuit group: worktrees nobody's card owns, on a branch that is still on the remote, with work in advance


def follow(app, name, upstream=None, gone=False):
    """`name` follows `origin/<upstream>` (its own name by default), a remote-tracking ref made for the purpose; `gone`: the remote has deleted
    it (the branch is configured to follow it, the ref is not there)."""
    target = upstream or name
    if not gone:
        git(app, "update-ref", f"refs/remotes/origin/{target}", name)
    git(app, "config", f"branch.{name}.remote", "origin")
    git(app, "config", f"branch.{name}.merge", f"refs/heads/{target}")


def worktree(app, where, name):
    git(app, "worktree", "add", "-q", str(where), name)


def off(t):
    return [b.name for b in t.off]


@pytest.fixture
def sites(two, tmp_path):
    """The cards' folders are `tmp_path/sites/<card>`; a hand-made worktree is anywhere else."""
    two.worksites = two.with_servers(tmp_path / "sites")
    return tmp_path


@pytest.mark.proves("472:C2")
def test_a_branch_with_a_worktree_and_work_in_advance_on_a_remote_branch_is_off_circuit_whatever_its_upstream(sites, two):
    app = Path(two.clone("act").path)
    branches(app, ["mine", "on-main"])
    follow(app, "mine")
    follow(app, "on-main", upstream="main")  # the upstream may be the trunk's: the work is pending all the same
    worktree(app, sites / "w-mine", "mine")
    worktree(app, sites / "w-main", "on-main")
    t = two.cards.clones.tree("act")
    assert off(t) == ["on-main", "mine"]
    assert [(b.name, b.own, b.upstream) for b in t.off] == [("on-main", False, "origin/main"), ("mine", True, "origin/mine")]
    assert [b for b in [*t.branches, *t.others] if b.name in ("mine", "on-main")] == []
    assert (t.at_work, len(t.off), t.at_rest) == (0, 2, 0)


@pytest.mark.proves("472:C2")
def test_a_branch_stays_out_of_the_group_for_each_rule_it_fails(sites, two):
    app = Path(two.clone("act").path)
    n = card(two, "declared")
    m = card(two)
    names = ["declared", f"card-{m}-t1", f"card-{m}-t2", "in-card-home", "gone-up", "no-up", "level", "no-tree", "kept"]
    branches(app, names)
    for name in names:
        if name not in ("gone-up", "no-up"):
            follow(app, name)
    follow(app, "gone-up", gone=True)
    git(app, "update-ref", "refs/heads/level", "origin/HEAD")
    for name in names:
        if name != "no-tree":
            worktree(app, sites / "w" / name, name)
    # the card's own folder: a worktree made by hand there still belongs to the card
    (sites / "sites" / str(m)).mkdir(parents=True, exist_ok=True)
    git(app, "worktree", "move", str(sites / "w" / "in-card-home"), str(sites / "sites" / str(m) / "in-card-home"))
    t = two.cards.clones.tree("act")
    assert off(t) == ["kept"] and n and m  # the head a card declares, `card-<n>-…` (every one, not the newest alone), the folder of a card,
    # an upstream deleted, no upstream, nothing in advance, no worktree: each keeps a branch out; "kept" had none of them


@pytest.mark.proves("472:C2")
def test_card_names_are_matched_whole_so_card_70_is_not_card_7s(sites, two):
    app = Path(two.clone("act").path)
    n = card(two)
    other = f"card-{n}0-t1"
    branches(app, [other])
    follow(app, other)
    worktree(app, sites / "w", other)
    assert off(two.cards.clones.tree("act")) == [other]


@pytest.mark.proves("472:C2")
def test_the_name_a_card_claims_is_the_one_model_branch_gives(sites, two, monkeypatch):
    monkeypatch.setattr("debussy.card.model.branch", lambda n: f"work-{n}")
    app = Path(two.clone("act").path)
    n = card(two)
    claimed, plain = f"work-{n}-t1", f"card-{n}-t1"
    branches(app, [claimed, plain])
    for name in (claimed, plain):
        follow(app, name)
        worktree(app, sites / name, name)
    assert off(two.cards.clones.tree("act")) == [plain]  # the claim follows the rule's one place, not a copy of it


@pytest.mark.proves("472:C1")
def test_every_branch_of_the_group_is_listed_beyond_the_limit_and_the_counts_are_a_partition(sites, two):
    app = Path(two.clone("act").path)
    names = [f"w{i:02d}" for i in range(20)]
    branches(app, names)
    for name in names:
        follow(app, name)
        worktree(app, sites / name, name)
    branches(app, [f"r{i:02d}" for i in range(5)])
    t = two.cards.clones.tree("act")
    assert sorted(off(t)) == names and all(b.name not in off(t) for b in [*t.branches, *t.others])
    assert (t.at_work, len(t.off), t.at_rest) == (0, 20, 5) and len(t.branches) + len(t.others) == 5


def test_a_worktree_of_the_group_is_read_whatever_the_limit(sites, two):
    app = Path(two.clone("act").path)
    branches(app, ["a", "b"])
    for name in ("a", "b"):
        follow(app, name)
        worktree(app, sites / name, name)
    (sites / "a" / "dirty.txt").write_text("x\n")
    t = two.cards.clones.tree("act")
    assert {b.name: b.state.modified for b in t.off} == {"a": 1, "b": 0}


@pytest.mark.proves("472:C5")
def test_a_pull_request_on_the_branch_makes_it_armable_and_a_fork_s_does_not(sites, two):
    app = Path(two.clone("act").path)
    branches(app, ["with-pr", "forked", "bare"])
    for name in ("with-pr", "forked", "bare"):
        follow(app, name)
        worktree(app, sites / name, name)
    base = "https://github.com/acme/app/pull/"
    two.on_pulls[f"{base}7"] = Pull(state="open", title="Le travail", head="with-pr", base="main", number=7, url=f"{base}7")
    two.on_pulls[f"{base}8"] = Pull(state="open", title="Fork", head="forked", base="main", number=8, url=f"{base}8", cross=True)
    t = two.cards.clones.tree("act")
    by = {b.name: b for b in t.off}
    assert (by["with-pr"].armable.number, by["with-pr"].armable.url, by["with-pr"].armable.ref) == (7, f"{base}7", "acme/app#7")
    assert by["with-pr"].armable.refusal == "" and by["forked"].armable is None and by["bare"].armable is None
    assert t.off[0].name == "with-pr"
    assert t.pulls_why == ""


def test_a_pull_request_a_card_holds_says_so(sites, two):
    app = Path(two.clone("act").path)
    branches(app, ["held"])
    follow(app, "held")
    worktree(app, sites / "held", "held")
    url = "https://github.com/acme/app/pull/9"
    two.on_pulls[url] = Pull(state="open", title="T", head="held", base="main", number=9, url=url)
    two.define("rev", REVIEW)  # another board's card holds it, by the `pr` artifact it deposited
    holder = two.cards.create(NewCard(title="Relecture", board="rev", type="work"))
    two.cards.deposits.deposit(str(holder.id), "pr", caller=DIRECTOR, url=url)
    [b] = two.cards.clones.tree("act").off
    assert (b.armable.refusal, b.armable.card) == ("HELD", holder.id)


def test_when_github_does_not_answer_the_read_goes_on_and_says_why(sites, two):
    app = Path(two.clone("act").path)
    branches(app, ["x"])
    follow(app, "x")
    worktree(app, sites / "x", "x")
    two.github_down = "pas de réseau"
    t = two.cards.clones.tree("act")
    assert off(t) == ["x"] and t.off[0].armable is None and "pas de réseau" in t.pulls_why


def test_an_empty_group_asks_nothing_of_github(sites, two):
    app = Path(two.clone("act").path)
    branches(app, ["rest"])
    two.cards.clones.tree("act")
    assert two.pull_lists == []


@pytest.mark.proves("472:C5")
def test_arming_the_pull_request_of_a_branch_takes_it_out_of_the_group_and_ties_it_to_the_new_card(sites, two):
    app = Path(two.clone("act").path)
    branches(app, ["resume"])
    follow(app, "resume")
    worktree(app, sites / "resume", "resume")
    url = "https://github.com/acme/app/pull/5"
    two.on_pulls[url] = Pull(state="open", title="Reprendre", head="resume", base="main", number=5, url=url)
    [b] = two.cards.clones.tree("act").off
    armed = two.cards.create(Pulled(board="act", pull=b.armable.ref))
    t = two.cards.clones.tree("act")
    assert t.off == [] and by_name(t)["resume"].card == armed.id


@pytest.mark.proves("476:C4")
def test_the_clone_alerts_on_a_conflict_a_rebase_a_merge_a_vanished_worktree_or_a_mute_git(two, tmp_path):
    app = Path(two.clone("act").path)
    branches(app, ["w1"])
    assert two.cards.clones.tree("act").alert is False
    git(app, "worktree", "add", "-q", str(tmp_path / "w1"), "w1")
    (tmp_path / "w1" / "dirty.txt").write_text("x\n")
    (app / "dirty.txt").write_text("x\n")
    assert two.cards.clones.tree("act").alert is False
    shutil.rmtree(tmp_path / "w1")
    assert two.cards.clones.tree("act").alert is True
    git(app, "worktree", "prune")
    assert two.cards.clones.tree("act").alert is False
    gitdir = Path(
        subprocess.run(
            ["git", "-C", str(app), "rev-parse", "--absolute-git-dir"], check=True, capture_output=True, text=True
        ).stdout.strip()
    )
    (gitdir / "MERGE_HEAD").write_text("0" * 40 + "\n")
    assert two.cards.clones.tree("act").alert is True
    (gitdir / "MERGE_HEAD").unlink()
    (gitdir / "rebase-merge").mkdir()
    assert two.cards.clones.tree("act").alert is True
    (gitdir / "rebase-merge").rmdir()
    (app / ".git").rename(app / ".gone")
    assert two.cards.clones.tree("act").alert is True


@pytest.mark.proves("476:C4")
def test_a_conflict_in_the_root_alerts(two):
    app = Path(two.clone("act").path)
    (app / "f.txt").write_text("a\n")
    git(app, "add", "f.txt")
    git(app, "commit", "-q", "-m", "a")
    git(app, "checkout", "-q", "-b", "other", "HEAD~1")
    (app / "f.txt").write_text("b\n")
    git(app, "add", "f.txt")
    git(app, "commit", "-q", "-m", "b")
    git(app, "checkout", "-q", "-")
    subprocess.run(["git", "-C", str(app), "-c", "user.name=t", "-c", "user.email=t@t", "merge", "other"], capture_output=True)
    assert two.cards.clones.tree("act").alert is True


@pytest.mark.proves("476:C4")
def test_an_absent_or_missing_clone_does_not_alert(world):
    world.define("mail", '[board]\nmodel = "poste"\nname = "Courrier"\n')
    assert world.cards.clones.tree("mail").alert is False
    world.define("act", ACT)
    assert world.cards.clones.tree("act").alert is False


# the spent group: the worktree of a finished card, read apart from the work


def finish(world, n):
    world.cards.set(str(n), Change.to_state("done"))


def test_the_worktree_of_a_delegation_branch_of_a_delivered_card_is_spent_and_not_at_work(sites, two):
    app = Path(two.clone("act").path)
    n = card(two)
    branches(app, [f"card-{n}-t2"])
    worktree(app, sites / "w", f"card-{n}-t2")
    rest(two, n)
    assert (two.cards.clones.tree("act").at_work, two.cards.clones.tree("act").at_spent) == (1, 0)
    finish(two, n)
    t = two.cards.clones.tree("act")
    assert (t.at_work, t.at_spent, t.at_rest) == (0, 1, 0)
    assert [(b.name, b.card, b.side, b.state) for b in t.spent] == [(f"card-{n}-t2", n, "spent", None)]
    assert t.branches == [] and t.others == [] and t.off == []


def test_a_worktree_in_the_folder_of_a_finished_card_is_spent_whatever_its_name(sites, two):
    app = Path(two.clone("act").path)
    n = card(two)
    branches(app, ["odd-name"])
    (sites / "sites").mkdir(parents=True, exist_ok=True)
    worktree(app, sites / "sites" / str(n), "odd-name")
    rest(two, n)
    finish(two, n)
    t = two.cards.clones.tree("act")
    assert [(b.name, b.card) for b in t.spent] == [("odd-name", n)]


def statements(world) -> int:
    """How many SQL statements one read of the board's clone sends."""
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        world.cards.clones.tree("act")
    finally:
        world.ledger.db.set_trace_callback(None)
    return len(sent)


def delivered(world):
    n = card(world)
    rest(world, n)
    finish(world, n)


@pytest.mark.proves("656:C2")
def test_reading_the_clone_sends_as_many_statements_whatever_the_number_of_delivered_cards(sites, two):
    two.clone("act")
    delivered(two)
    one = statements(two)
    for _ in range(11):
        delivered(two)
    assert statements(two) == one


def test_a_worktree_in_the_local_folder_of_a_card_placed_elsewhere_is_not_its_own(sites, two):
    app = Path(two.clone("act").path)
    n = card(two)
    branches(app, ["odd-name"])
    (sites / "sites").mkdir(parents=True, exist_ok=True)
    worktree(app, sites / "sites" / str(n), "odd-name")
    rest(two, n)
    finish(two, n)
    two.atelier[str(n)] = "far"
    t = two.cards.clones.tree("act")
    assert t.spent == [] and [(b.name, b.side) for b in t.branches] == [("odd-name", "work")]


def test_a_worktree_in_the_local_folder_of_a_card_at_a_runner_is_not_its_own_even_once_the_runner_is_retired(sites, two):
    app = Path(two.clone("act").path)
    two.runners.join("alice", "laptop")
    hers = two.cards.create(NewCard(title="À Alice", board="act"), director("alice")).id
    shared = card(two)
    branches(app, ["hers", "shared"])
    (sites / "sites").mkdir(parents=True, exist_ok=True)
    for n, name in ((hers, "hers"), (shared, "shared")):
        worktree(app, sites / "sites" / str(n), name)
        rest(two, n)
        finish(two, n)
    two.runners.join("alice", "desk")  # her other machine: the first is retired, where her handler was born for good
    t = two.cards.clones.tree("act")
    assert [b.name for b in t.spent] == ["shared"] and [(b.name, b.side) for b in t.branches] == [("hers", "work")]


def test_with_no_runner_but_the_hubs_no_session_is_read_to_say_where_the_cards_work(two, monkeypatch):
    two.clone("act")
    delivered(two)
    asked, read = [], two.assignments.owned_by

    def owned_by(owners, **how):
        asked.append(owners)
        return read(owners, **how)

    monkeypatch.setattr(two.assignments, "owned_by", owned_by)
    two.cards.clones.tree("act")
    assert asked == []
    two.runners.join("alice", "laptop")
    two.cards.clones.tree("act")
    assert len(asked) == 1  # one read for every card of the board


def test_the_head_wins_over_the_name_for_the_card_that_owns_a_branch(two):
    app = Path(two.clone("act").path)
    a = card(two, "feature-x")
    b = card(two)
    branches(app, ["feature-x"])
    assert by_name(two.cards.clones.tree("act"))["feature-x"].card == a and a != b


def test_a_branch_without_a_worktree_of_a_finished_card_is_at_rest_among_the_others(two):
    app = Path(two.clone("act").path)
    n = card(two)
    branches(app, [f"card-{n}-t1"])
    rest(two, n)
    finish(two, n)
    t = two.cards.clones.tree("act")
    assert [(b.name, b.side) for b in t.others] == [(f"card-{n}-t1", "rest")] and t.spent == [] and t.at_rest == 1


def test_a_worktree_with_no_card_is_still_at_work(two, tmp_path):
    app = Path(two.clone("act").path)
    branches(app, ["hand-made"])
    git(app, "worktree", "add", "-q", str(tmp_path / "hm"), "hand-made")
    t = two.cards.clones.tree("act")
    assert (t.at_work, t.at_spent) == (1, 0) and t.spent == []


def test_the_branch_of_the_root_is_never_spent(two):
    app = Path(two.clone("act").path)
    n = card(two, "feature-x")
    branches(app, ["feature-x"])
    git(app, "checkout", "-q", "feature-x")
    rest(two, n)
    finish(two, n)
    t = two.cards.clones.tree("act")
    assert t.spent == [] and (t.at_work, t.at_spent) == (1, 0) and [b.name for b in t.branches] == ["feature-x"]


def test_a_finished_card_with_a_live_session_is_at_work_and_drawn(sites, two):
    app = Path(two.clone("act").path)
    n = card(two, "feature-x")
    branches(app, ["feature-x"])
    worktree(app, sites / "w", "feature-x")
    finish(two, n)
    t = two.cards.clones.tree("act")
    assert [(b.name, b.side) for b in t.branches] == [("feature-x", "work")] and t.spent == [] and t.at_work == 1
    assert [s.id for s in t.branches[0].sessions] == [two.cards.get(str(n)).handler.id]


def test_a_card_closed_without_delivery_stays_for_its_reason_and_a_delivered_one_does_not(sites, two):
    app = Path(two.clone("act").path)
    dropped, delivered = card(two), card(two)
    branches(app, [f"card-{dropped}-t1", f"card-{delivered}-t1"])
    worktree(app, sites / "a", f"card-{dropped}-t1")
    worktree(app, sites / "b", f"card-{delivered}-t1")
    for n in (dropped, delivered):
        rest(two, n)
    two.cards.set(str(dropped), Change.archived())
    finish(two, delivered)
    by = {b.name: b for b in two.cards.clones.tree("act").spent}
    assert (by[f"card-{dropped}-t1"].stays, by[f"card-{delivered}-t1"].stays) == ("undelivered", "")


from debussy.session import Start, Tell  # noqa: E402


def spent_worktree(two, sites, app, tag="t1", delivered=True):
    """A card with a branch and a worktree outside its folder, its handler's run over; delivered (at `done`) or closed without delivery."""
    n = card(two)
    name = f"card-{n}-{tag}"
    branches(app, [name])
    where = sites / f"w{n}{tag}"
    worktree(app, where, name)
    rest(two, n)
    if delivered:
        finish(two, n)
    else:
        two.cards.set(str(n), Change.archived())
    return n, name, where


def listed(app):
    out = git(app, "worktree", "list", "--porcelain")
    return [Path(line.removeprefix("worktree ")).resolve() for line in out.splitlines() if line.startswith("worktree ")]


def local_branches(app):
    return git(app, "branch", "--format=%(refname:short)").split()


def kept_by_branch(done):
    return {k.branch: k for k in done.kept}


def test_tidy_removes_the_worktree_of_a_delivered_card_and_keeps_its_branch(sites, two):
    app = Path(two.clone("act").path)
    _, name, where = spent_worktree(two, sites, app)
    done = two.cards.clones.tidy("act", [name])
    assert (done.removed, done.kept, done.left) == ([name], [], 0)
    assert not where.exists() and where.resolve() not in listed(app) and name in local_branches(app)
    assert two.cards.clones.tree("act").at_spent == 0


def test_tidy_keeps_a_worktree_with_a_modified_or_an_untracked_file_and_says_so(sites, two):
    app = Path(two.clone("act").path)
    _, a, wa = spent_worktree(two, sites, app)
    _, b, wb = spent_worktree(two, sites, app)
    (wa / "new.txt").write_text("untracked\n")
    (wb / "tracked.txt").write_text("one\n")
    git(wb, "add", "tracked.txt")
    git(wb, "commit", "-q", "-m", "tracked")
    (wb / "tracked.txt").write_text("two\n")
    done = two.cards.clones.tidy("act", [a, b])
    kept = kept_by_branch(done)
    assert done.removed == [] and {k: v.why for k, v in kept.items()} == {a: "modified", b: "modified"}
    assert wa.exists() and wb.exists() and {wa.resolve(), wb.resolve()} <= set(listed(app))
    assert (kept[a].card, kept[a].worktree) == (int(a.split("-")[1]), str(wa.resolve()))


def test_tidy_keeps_a_worktree_in_a_rebase_or_a_merge(sites, two):
    app = Path(two.clone("act").path)
    _, a, wa = spent_worktree(two, sites, app)
    _, b, wb = spent_worktree(two, sites, app)

    def admin(w):
        out = git(w, "rev-parse", "--absolute-git-dir")
        return Path(out.strip())

    (admin(wa) / "rebase-merge").mkdir()
    (admin(wb) / "MERGE_HEAD").write_text("0" * 40 + "\n")
    done = two.cards.clones.tidy("act", [a, b])
    assert done.removed == [] and {k: v.why for k, v in kept_by_branch(done).items()} == {a: "rebase", b: "merge"}


def test_tidy_keeps_the_worktree_of_a_card_closed_without_delivery(sites, two):
    app = Path(two.clone("act").path)
    _, name, where = spent_worktree(two, sites, app, delivered=False)
    done = two.cards.clones.tidy("act", [name])
    assert done.removed == [] and [(k.branch, k.why) for k in done.kept] == [(name, "undelivered")] and where.exists()


def test_tidy_keeps_a_worktree_a_live_session_was_launched_in_or_below(sites, two):
    app = Path(two.clone("act").path)
    _, a, wa = spent_worktree(two, sites, app)
    _, b, wb = spent_worktree(two, sites, app)
    _, c, wc = spent_worktree(two, sites, app)
    (wb / "sub").mkdir()
    two.sessions.tell(Tell(name="inside", text="x", start=Start(cwd=str(wa))))
    two.sessions.tell(Tell(name="below", text="x", start=Start(cwd=str(wb / "sub"))))
    two.sessions.tell(Tell(name="at-root", text="x", start=Start(cwd=str(app))))
    done = two.cards.clones.tidy("act", [a, b, c])
    assert {k.branch: k.why for k in done.kept} == {a: "occupied", b: "occupied"} and done.removed == [c]
    assert wa.exists() and wb.exists() and not wc.exists()


def test_tidy_removes_only_what_it_was_shown(sites, two):
    app = Path(two.clone("act").path)
    _, shown, ws = spent_worktree(two, sites, app)
    _, _other, wo = spent_worktree(two, sites, app)
    done = two.cards.clones.tidy("act", [shown])
    assert done.removed == [shown] and wo.exists() and not ws.exists()


def test_tidy_says_changed_for_a_name_that_is_no_longer_to_clean(sites, two):
    app = Path(two.clone("act").path)
    n, name, where = spent_worktree(two, sites, app)
    two.cards.set(str(n), Change.to_state("framing"))  # the card is reopened between the reading and the gesture
    done = two.cards.clones.tidy("act", [name, "never-was"])
    assert done.removed == [] and {k.branch: k.why for k in done.kept} == {name: "changed", "never-was": "changed"} and where.exists()


def test_tidy_starts_no_removal_past_its_budget_and_counts_what_is_left(sites, two):
    app = Path(two.clone("act").path)
    _, a, wa = spent_worktree(two, sites, app)
    _, b, wb = spent_worktree(two, sites, app)
    done = two.cards.clones.tidy("act", [a, b], within=0)
    assert (done.removed, done.kept, done.left) == ([], [], 2) and wa.exists() and wb.exists()


def test_tidy_keeps_a_worktree_whose_folder_is_gone_and_one_in_conflict(sites, two):
    app = Path(two.clone("act").path)
    _, gone, wg = spent_worktree(two, sites, app)
    _, clash, wc = spent_worktree(two, sites, app)
    shutil.rmtree(wg)
    (wc / "f.txt").write_text("base\n")
    git(wc, "add", "f.txt")
    git(wc, "commit", "-q", "-m", "base")
    (wc / "f.txt").write_text("two\n")
    git(wc, "commit", "-q", "-am", "two")
    subprocess.run(
        ["git", "-C", str(wc), "-c", "user.name=t", "-c", "user.email=t@t", "revert", "--no-commit", "HEAD~1"], capture_output=True
    )
    done = two.cards.clones.tidy("act", [gone, clash])
    assert done.removed == [] and {k.branch: k.why for k in done.kept} == {gone: "missing", clash: "conflict"}


def test_a_tidy_started_during_a_tidy_is_refused(sites, two):
    app = Path(two.clone("act").path)
    _, a, _wa = spent_worktree(two, sites, app)
    refused = []
    retire = two.worksites.retire

    def meanwhile(root, folder, keep):
        with pytest.raises(DomainError) as e:
            two.cards.clones.tidy("act", [a])
        refused.append((e.value.kind, e.value.code))
        return retire(root, folder, keep)

    two.worksites.retire = meanwhile
    done = two.cards.clones.tidy("act", [a])
    assert refused == [(Kind.REFUSED, "TIDYING")] and done.removed == [a]
    assert two.cards.clones.tidy("act", [a]).kept[0].why == "changed"  # the lock was let go: a later tidy runs, and finds nothing to do


def test_tidy_refuses_a_repository_the_board_does_not_have(two):
    with pytest.raises(DomainError) as e:
        two.cards.clones.tidy("act", ["x"], repository="nope")
    assert e.value.kind == Kind.NOT_FOUND


def test_tidy_reads_the_live_sessions_again_before_each_removal(sites, two):
    app = Path(two.clone("act").path)
    _, a, _wa = spent_worktree(two, sites, app)
    _, b, wb = spent_worktree(two, sites, app)
    retire = two.worksites.retire

    def meanwhile(root, folder, keep):
        why = retire(root, folder, keep)
        if not why[0] and "late" not in [s.name for s in two.sessions.find(archived=None)]:
            two.sessions.tell(Tell(name="late", text="x", start=Start(cwd=str(wb))))
        return why

    two.worksites.retire = meanwhile
    done = two.cards.clones.tidy("act", [a, b])
    assert done.removed == [a] and [(k.branch, k.why) for k in done.kept] == [(b, "occupied")] and wb.exists()


def test_tidy_is_the_directors_alone(sites, two):
    app = Path(two.clone("act").path)
    _, name, where = spent_worktree(two, sites, app)
    with pytest.raises(DomainError) as e:
        two.cards.clones.tidy("act", [name], caller=Caller("session", "card-1"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR_ONLY") and where.exists()
    assert two.cards.clones.tidy("act", [name], caller=director("alice")).removed == [name]


def test_an_open_card_that_holds_the_folder_wins_over_the_finished_card_the_name_says(sites, two):
    app = Path(two.clone("act").path)
    done, working = card(two), card(two)
    branches(app, [f"card-{done}-x"])
    (sites / "sites").mkdir(parents=True, exist_ok=True)
    worktree(app, sites / "sites" / str(working), f"card-{done}-x")
    rest(two, done)
    finish(two, done)
    t = two.cards.clones.tree("act")
    assert t.spent == [] and [(b.name, b.card, b.side) for b in t.branches] == [(f"card-{done}-x", working, "work")]
    assert two.cards.clones.tidy("act", [f"card-{done}-x"]).kept[0].why == "changed"


def test_tidy_reads_a_card_again_before_removing_its_worktree(sites, two):
    app = Path(two.clone("act").path)
    _, a, _wa = spent_worktree(two, sites, app)
    n, b, wb = spent_worktree(two, sites, app)
    retire = two.worksites.retire

    def meanwhile(root, folder, keep):
        two.cards.set(str(n), Change.to_state("framing"))
        return retire(root, folder, keep)

    two.worksites.retire = meanwhile
    done = two.cards.clones.tidy("act", [a, b])
    assert done.removed == [a] and [(k.branch, k.why) for k in done.kept] == [(b, "changed")] and wb.exists()

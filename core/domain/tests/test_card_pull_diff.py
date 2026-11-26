"""The diff of a card reads its head and base in the pull request deposited (ADR 0099, card 189 T3): the field-by-field strength of a
declaration, the pull request, the default; GitHub asked once, outside the lock. On real clones, GitHub faked by `world.on_pulls`."""

from debussy.card import Branch, NewCard
from debussy.git import Pull
from debussy.kernel.caller import Caller

from .test_card_branch import ACT, based, commit, git, paths, stacked

HANDLER = Caller("session", "id-0001")
BOARD = (
    ACT.replace('label = "Idée"', 'label = "Idée"\n\n[[types.artifacts]]\nid = "pr"\nlabel = "La PR"\nform = "link"')
    + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n'
)
PR = "https://github.com/acme/app/pull/5"
OTHER = "https://github.com/acme/other/pull/9"


def card(w):
    w.define("act", BOARD)
    c = str(w.cards.create(NewCard(title="T", board="act")).id)
    return c


def deposit(w, c, url):
    w.cards.deposit(c, "pr", caller=Caller("session", f"id-{int(c):04d}"), url=url)


def test_a_pull_request_deposited_gives_head_and_base_without_a_declaration(world):
    c = card(world)
    stacked(world.folder.parent)
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "fix/x", "epic")
    assert paths(world, c) == ["b.py"]
    [s] = world.cards.diff(c).sources
    assert (s.source, s.head, s.base, s.pull, s.pull_url, s.pull_state) == ("pull", "fix/x", "epic", 5, PR, "open")


def test_a_declaration_wins_over_the_pull_request_field_by_field(world):
    c = card(world)
    stacked(world.folder.parent)
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "nope", "epic")
    world.cards.branch(c, Branch(head="fix/x"))  # the head declared, the base left to the pull request
    [s] = world.cards.diff(c).sources
    assert (s.head, s.base, s.source) == ("fix/x", "epic", "declared") and paths(world, c) == ["b.py"]


def test_github_is_not_asked_when_the_declaration_gives_both(world):
    c = card(world)
    stacked(world.folder.parent)
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "x", "y")
    world.cards.branch(c, Branch(head="fix/x", base="epic"))
    world.pulls_read.clear()
    assert paths(world, c) == ["b.py"] and world.pulls_read == []


def test_a_pull_request_of_another_repository_gives_nothing_here(world):
    c = card(world)
    stacked(world.folder.parent)
    deposit(world, c, OTHER)
    world.on_pulls[OTHER] = Pull("open", "t", "fix/x", "epic")
    [s] = world.cards.diff(c).sources
    assert (s.source, s.pull, s.pull_url) == ("default", 0, "") and world.pulls_read == []


def test_the_last_pull_request_deposited_for_a_repository_wins(world):
    c = card(world)
    stacked(world.folder.parent)
    old = "https://github.com/acme/app/pull/4"
    deposit(world, c, old)
    deposit(world, c, PR)
    world.on_pulls[old] = Pull("closed", "", "epic", "main")
    world.on_pulls[PR] = Pull("open", "", "fix/x", "epic")
    assert paths(world, c) == ["b.py"] and world.cards.diff(c).sources[0].pull == 5


def test_a_pull_request_github_cannot_read_falls_to_the_default_and_says_so(world):
    c = card(world)
    based(world.folder.parent)
    deposit(world, c, PR)  # GitHub knows nothing of it
    [s] = world.cards.diff(c).sources
    assert (s.pull, s.pull_url, s.pull_state, s.source) == (5, PR, "", "default")


def test_a_declared_base_found_only_on_the_remote_is_stale_and_the_default_never_is(world):
    c = card(world)
    repo = world.folder.parent
    stacked(repo)
    git(repo, "update-ref", "refs/remotes/origin/up", "epic")
    git(repo, "branch", "-D", "epic")
    world.cards.branch(c, Branch(head="fix/x", base="up"))
    [s] = world.cards.diff(c).sources
    assert (s.stale, s.base) == (True, "origin/up")
    world.cards.branch(c, Branch(head="fix/x"))
    assert world.cards.diff(c).sources[0].stale is False  # origin/HEAD is on the remote too: no alarm


def test_card_21_reads_only_the_fix_against_the_epic(world):
    c = card(world)
    repo = world.folder.parent
    based(repo)
    commit(repo, "feature/4569-x", {"f1.py": "1\n"}, "main")
    commit(repo, "feature/4569-x", {"f2.py": "2\n"})
    commit(repo, "fix/4575-y", {"fix.py": "F\n"}, "feature/4569-x")
    deposit(world, c, PR)
    world.on_pulls[PR] = Pull("open", "t", "fix/4575-y", "feature/4569-x")
    assert paths(world, c) == ["fix.py"]

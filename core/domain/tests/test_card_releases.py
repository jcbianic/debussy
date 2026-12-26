"""`Cards.reads.releases` (card 280, T4): the release of each delivered card of a board: the first tag of the board's repository that holds the
merge commit of its pull request. Through the interface, on a real clone, GitHub faked by `world.on_merges`."""

import os
import subprocess

import pytest

from debussy.card import Change, NewCard
from debussy.kernel.caller import DIRECTOR

BOARD = """
[board]
name = "Livré"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[states]]
id = "build"
label = "En cours"

[[states]]
id = "done"
label = "Livrée"
end = "success"

[[repositories]]
id = "app"
repository = "acme/app"
default = true
"""


def git(path, *args, date=""):
    env = {**os.environ, **({"GIT_COMMITTER_DATE": date} if date else {})}
    return subprocess.run(
        ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    ).stdout.strip()


@pytest.fixture
def livre(world):
    """The board, its repository's remote with the commits c1 and c2 in v1, c3 in v2, c4 in no tag, and its clone."""
    world.define("livre", BOARD)
    remote = world.remote("acme/app")
    shas = {"c1": git(remote, "rev-parse", "HEAD")}
    for name, tag, day in (("c2", "v1", "2026-11-01"), ("c3", "v2", "2026-11-02"), ("c4", "", "")):
        git(remote, "commit", "-q", "--allow-empty", "-m", name)
        shas[name] = git(remote, "rev-parse", "HEAD")
        if tag:
            git(remote, "tag", "-a", "-m", tag, tag, date=f"{day}T12:00:00")
    world.merges = {"acme/app": {1: shas["c1"], 2: shas["c2"], 3: shas["c3"], 4: shas["c4"]}}
    world.clone("livre")
    return world


def delivered(w, *urls, state="done") -> int:
    n = w.cards.create(NewCard(title="Une carte", board="livre")).id
    for url in urls:
        w.cards.deposits.deposit(str(n), "pr", caller=DIRECTOR, url=url)
    w.cards.set(str(n), Change.to_state(state))
    return int(n)


def pull(n: int, repo="acme/app") -> str:
    return f"https://github.com/{repo}/pull/{n}"


def test_a_card_is_in_the_first_release_that_holds_the_merge_commit_of_its_pull_request(livre):
    a, b = delivered(livre, pull(2)), delivered(livre, pull(3))
    found = livre.cards.reads.releases("livre")
    assert found.answered and found.tags == ["v1", "v2"]
    assert (found.cards[a], found.cards[b]) == ("v1", "v2")


def test_a_card_with_two_pull_requests_takes_the_latest_release(livre):
    a = delivered(livre, pull(2), pull(3))
    assert livre.cards.reads.releases("livre").cards[a] == "v2"


def test_a_merge_in_no_tag_is_not_yet_published_and_a_card_with_no_merged_pull_request_has_no_release(livre):
    unpublished, none, other, unmerged = (
        delivered(livre, pull(4)),
        delivered(livre),
        delivered(livre, pull(2, "acme/other")),
        delivered(livre, pull(99)),
    )
    found = livre.cards.reads.releases("livre").cards
    assert (found[unpublished], found[none], found[other], found[unmerged]) == ("unreleased", "", "", "")


def test_a_github_that_does_not_answer_leaves_the_view_whole_and_says_so(livre):
    a = delivered(livre, pull(2))
    livre.github_down = "pas connecté"
    found = livre.cards.reads.releases("livre")
    assert (found.answered, found.tags, found.cards[a]) == (False, [], "")


def test_a_card_that_is_not_delivered_is_not_placed(livre):
    a = delivered(livre, pull(2), state="build")
    assert a not in livre.cards.reads.releases("livre").cards

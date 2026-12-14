"""The pull requests of a board's pull group, read on GitHub now through `Cards.pullables`, each with the card that arms it (ARMED) or holds
it (HELD) and why it cannot be armed (card 442, T4); one pull request read by its address (`Cards.pullable`). GitHub is played by the world
(`world.on_pulls`, `world.pull_labels`). Through the interface, on an in-memory ledger."""

import pytest

from debussy.board import GroupIssues
from debussy.card import Change, NewCard, Pulled
from debussy.git import Pull
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError

PRODUIT = """
[board]
name = "Produit"

[[types]]
id = "idea"
label = "Idée"

[[types]]
id = "reprise"
label = "Reprise"
states = ["build"]

[[states]]
id = "framing"

[[states]]
id = "build"
"""

HOLDER = """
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

REPO = "https://github.com/acme/produit/pull/"
LABELS = ("remise:backend",)


def put(world, n, labels=LABELS, **kw):
    world.on_pulls[f"{REPO}{n}"] = Pull(
        **{"state": "open", "title": f"PR {n}", "head": f"equipe/{n}", "base": "main", "number": n, "url": f"{REPO}{n}", **kw}
    )
    world.pull_labels[f"{REPO}{n}"] = labels


@pytest.fixture
def listed(world):
    world.define("p", PRODUIT)
    world.boards.group("p", GroupIssues(id="remises", label="Remises", kind="pulls", labels=list(LABELS)))
    return world


def row(got, n):
    return next(x for x in got.pulls if x.number == n)


@pytest.mark.proves("442:C8")
def test_a_pull_group_lists_its_open_pull_requests_each_with_the_card_that_arms_or_holds_it(listed):
    for n in (1, 2, 3, 4):
        put(listed, n)
    put(listed, 5, labels=("autre",))  # not this group's label
    listed.define("r", HOLDER)
    armed = listed.cards.create(Pulled(board="p", pull="1"))
    holder = listed.cards.create(NewCard(board="r", title="Relecture", type="work"))
    listed.cards.deposits.deposit(str(holder.id), "pr", caller=DIRECTOR, url=f"{REPO}2")
    got = listed.cards.pullables("p")
    assert (got.board, got.repository, got.group.id, got.group.kind) == ("p", "acme/produit", "remises", "pulls")
    assert [(x.ref, x.card, x.refusal) for x in got.pulls] == [
        ("acme/produit#1", armed.id, "ARMED"),
        ("acme/produit#2", holder.id, "HELD"),
        ("acme/produit#3", None, ""),
        ("acme/produit#4", None, ""),
    ]
    assert str(armed.id) in row(got, 1).why and str(holder.id) in row(got, 2).why and row(got, 3).why == ""
    assert listed.pull_lists[-1] == ("acme/produit", LABELS, "")


@pytest.mark.proves("473:C7")
def test_a_pull_group_without_labels_lists_every_open_pull_request_with_its_card(world):
    world.define("p", PRODUIT)
    world.boards.group("p", GroupIssues(id="ouvertes", label="Ouvertes", kind="pulls"))
    for n in (1, 2, 3):
        put(world, n, labels=("autre",) if n == 3 else ())
    armed = world.cards.create(Pulled(board="p", pull="1"))
    got = world.cards.pullables("p")
    assert [(x.ref, x.card, x.refusal) for x in got.pulls] == [
        ("acme/produit#1", armed.id, "ARMED"),
        ("acme/produit#2", None, ""),
        ("acme/produit#3", None, ""),
    ]
    assert world.pull_lists[-1] == ("acme/produit", (), "")


@pytest.mark.proves("442:C8")
def test_a_fork_is_listed_and_not_armable_a_closed_or_merged_one_is_not_listed(listed):
    put(listed, 1, cross=True)
    put(listed, 2, state="closed")
    put(listed, 3, state="merged")  # a pull request GitHub says anyway: not listed
    got = listed.cards.pullables("p")
    assert [(x.number, x.refusal) for x in got.pulls] == [(1, "FORK")]
    assert "fork" in row(got, 1).why


@pytest.mark.proves("442:C8")
def test_arming_from_the_list_gives_the_card_its_address_gives(listed):
    put(listed, 7, title="Reprendre", body="Le contexte.")
    (x,) = listed.cards.pullables("p").pulls
    from_list = listed.cards.create(Pulled(board="p", pull=x.url))
    assert (from_list.pull, from_list.title, from_list.brief) == ("acme/produit#7", "Reprendre", "Le contexte.")
    assert listed.cards.pullables("p").pulls[0].card == from_list.id


def test_a_pull_request_read_by_its_address_says_its_refusal_and_arms_nothing(listed):
    put(listed, 7, cross=True)
    put(listed, 8, labels=())  # outside any group: an address needs none
    assert listed.cards.pullable("p", "#7").refusal == "FORK"
    free = listed.cards.pullable("p", f"{REPO}8")
    assert (free.ref, free.title, free.refusal, free.card) == ("acme/produit#8", "PR 8", "", None)
    assert listed.cards.list().cards == []
    with pytest.raises(DomainError) as e:
        listed.cards.pullable("p", "#99")
    assert (e.value.kind.name, e.value.code) == ("NOT_FOUND", "PULL")


def test_last_type_is_the_type_of_the_last_card_armed_from_a_pull_request_on_the_board(listed):
    for n in (1, 2, 3):
        put(listed, n)
    assert listed.cards.pullables("p").last_type == "" and listed.cards.pullable("p", "#3").last_type == ""
    listed.cards.create(Pulled(board="p", pull="1", type="reprise"))
    listed.cards.create(NewCard(board="p", title="Une idée", type="idea"))  # not armed from a pull request
    assert listed.cards.pullables("p").last_type == "reprise" and listed.cards.pullable("p", "#3").last_type == "reprise"
    listed.cards.set(str(listed.cards.list().cards[0].id), Change.archived(reason="x"), DIRECTOR)  # the register keeps archived cards too
    assert listed.cards.pullable("p", "#3").last_type == "reprise"

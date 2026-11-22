"""A link deposited on a card as an artifact (a pull request, a ticket): its form, its address and title in the journal's line, what
GitHub says of it read on demand and never kept, and a board's guard that a link opens. On an in-memory ledger shared with `Boards`."""

import pytest

from debussy.card import NewCard
from debussy.git import Pull
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Livraison"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "pr"
label = "La PR"
group = "Livraison"
form = "link"

[[types.artifacts]]
id = "ticket"
label = "Le ticket"
form = "link"

[[types.artifacts]]
id = "notes"
label = "Les notes"

[[states]]
id = "build"
label = "Construction"

[[states]]
id = "landing"
label = "Atterrissage"
from = ["build"]
when = { artifact = "pr" }

"""

PR = "https://github.com/acme/produit/pull/12"
HANDLER = Caller("session", "id-0001")


def refused(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def landing(world):
    world.define("livraison", BOARD)
    world.cards.create(NewCard(title="La PR", board="livraison"))  # its handler, id-0001
    return world


def test_a_link_is_deposited_with_its_address_and_its_title_in_the_journal(landing):
    a = landing.cards.deposit("1", "pr", caller=HANDLER, url=f" {PR} ", title=" Le tableau ")
    assert (a.type, a.label, a.name, a.url, a.actor) == ("pr", "La PR", "Le tableau", PR, "id-0001")
    assert landing.cards.deposit("1", "ticket", caller=HANDLER, url=PR).name == PR  # no title: the address
    assert [(x.id, x.url) for x in landing.cards.get("1").artifacts] == [(a.id, PR), (a.id + 1, PR)]
    assert not (landing.media / "1").exists()  # a link keeps no file


def test_a_link_opens_the_guard_of_its_type_and_a_new_deposit_dates_the_type_without_replacing(landing):
    assert any(m.state == "landing" and m.refused for m in landing.cards.get("1").moves)
    landing.cards.deposit("1", "pr", caller=HANDLER, url=PR)
    assert landing.cards.set_state("1", "landing", HANDLER).state == "landing"
    landing.cards.deposit("1", "pr", caller=HANDLER, url=PR + "0")
    shelf = next(t for g in landing.cards.get("1").groups for t in g.types if t.type == "pr")
    assert (shelf.form, shelf.count) == ("link", 2)


def test_a_link_type_takes_no_file_and_another_type_no_address(landing, tmp_path):
    f = tmp_path / "n.md"
    f.write_text("x")
    assert refused(lambda: landing.cards.deposit("1", "pr", f, HANDLER)) == (Kind.INVALID, "ARTIFACT")
    assert refused(lambda: landing.cards.deposit("1", "pr", f, HANDLER, url=PR)) == (Kind.INVALID, "ARTIFACT")
    assert refused(lambda: landing.cards.deposit("1", "pr", caller=HANDLER)) == (Kind.INVALID, "ARTIFACT")
    assert refused(lambda: landing.cards.deposit("1", "notes", caller=HANDLER, url=PR)) == (Kind.INVALID, "ARTIFACT")
    assert refused(lambda: landing.cards.deposit("1", "notes", f, HANDLER, title="t")) == (Kind.INVALID, "ARTIFACT")
    assert refused(lambda: landing.cards.deposit("1", "notes", caller=HANDLER)) == (Kind.INVALID, "FILE")
    with pytest.raises(DomainError) as e:
        landing.cards.deposit("1", "pr", f, HANDLER)
    assert "est un lien : donnez --url" in e.value.why
    assert landing.cards.get("1").artifacts == []


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/a/b/pull/1",
        "ftp://x.org/a",
        "github.com/a/b/pull/1",
        "https://",
        "https://a b.org",
        "https://[x",
        "https://x.org/" + "a" * 2000,
    ],
)
def test_an_address_that_is_not_https_or_too_long_is_refused(landing, url):
    assert refused(lambda: landing.cards.deposit("1", "pr", caller=HANDLER, url=url)) == (Kind.INVALID, "URL")


def test_a_title_is_one_line(landing):
    assert refused(lambda: landing.cards.deposit("1", "pr", caller=HANDLER, url=PR, title="a\nb")) == (Kind.INVALID, "TITLE")


def test_a_link_is_no_file_to_fetch(landing):
    a = landing.cards.deposit("1", "pr", caller=HANDLER, url=PR)
    assert refused(lambda: landing.cards.artifact("1", str(a.id))) == (Kind.NOT_FOUND, "ARTIFACT")


def test_every_link_says_whether_it_is_a_pull_request_and_its_state_read_on_demand_for_each_address(landing):
    other = "https://github.com/acme/produit/pull/7"
    first = landing.cards.deposit("1", "pr", caller=HANDLER, url=other)
    last = landing.cards.deposit("1", "pr", caller=HANDLER, url=PR)
    ticket = landing.cards.deposit("1", "ticket", caller=HANDLER, url="https://example.org/t/3")
    landing.on_pulls[PR] = Pull("merged", "Le tableau")
    landing.on_pulls[other] = Pull("open", "Ancienne")
    assert [(x.id, x.pull, x.state, x.title) for x in landing.cards.links("1").links] == [
        (first.id, True, "open", "Ancienne"),  # an older pull request has its state too
        (last.id, True, "merged", "Le tableau"),
        (ticket.id, False, "", ""),
    ]
    assert "state" not in landing.cards.get("1").artifacts[0].model_dump()  # `get`, which the console polls, never asks GitHub


def test_the_same_address_deposited_twice_is_one_element_of_deposited_and_each_address_a_line(landing):
    other = "https://github.com/acme/produit/pull/7"
    landing.cards.deposit("1", "pr", caller=HANDLER, url=PR, title="Un")
    landing.cards.deposit("1", "pr", caller=HANDLER, url=other, title="Deux")
    landing.cards.deposit("1", "pr", caller=HANDLER, url=PR + "/", title="Un, revu")
    got = landing.cards.deposited("1", "pr")
    assert [(f.name, f.url) for f in got.files] == [("Un, revu", PR), ("Deux", other)]


def test_the_tile_counts_the_addresses_of_a_link_not_its_deposits(landing):
    landing.cards.deposit("1", "pr", caller=HANDLER, url=PR)
    landing.cards.deposit("1", "pr", caller=HANDLER, url=PR)
    assert [(x.id, x.count) for x in landing.cards.get("1").activity.deposited if x.id == "pr"] == [("pr", 1)]
    landing.cards.deposit("1", "pr", caller=HANDLER, url=PR + "#x")
    landing.cards.deposit("1", "pr", caller=HANDLER, url="https://github.com/acme/produit/pull/8")
    assert [(x.id, x.count) for x in landing.cards.get("1").activity.deposited if x.id == "pr"] == [("pr", 2)]


def test_a_link_that_github_cannot_say_comes_without_a_state_and_without_an_error(landing):
    a = landing.cards.deposit("1", "pr", caller=HANDLER, url=PR)
    landing.github_down = "gh auth login"
    assert [(x.id, x.pull, x.state, x.title) for x in landing.cards.links("1").links] == [
        (a.id, True, "", "")
    ]  # still known as a pull request
    assert refused(lambda: landing.cards.links("9")) == (Kind.NOT_FOUND, "UNKNOWN")

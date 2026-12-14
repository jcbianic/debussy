"""A link deposited on a card as an artifact (a pull request, a ticket): its form, its address and title in the journal's line, its
source and what GitHub says of a pull request, read on demand and never kept, and a board's guard that a link opens. On an in-memory ledger shared with `Boards`."""

import pytest

from debussy.card import Change, NewCard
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
    a = landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=f" {PR} ", title=" Le tableau ")[0]
    assert (a.type, a.label, a.name, a.url, a.actor) == ("pr", "La PR", "Le tableau", PR, "id-0001")
    assert landing.cards.deposits.deposit("1", "ticket", caller=HANDLER, url=PR)[0].name == PR  # no title: the address
    assert [(x.id, x.url) for x in landing.cards.get("1").artifacts] == [(a.id, PR), (a.id + 1, PR)]
    assert not (landing.media / "1").exists()  # a link keeps no file


def test_a_pull_request_is_asked_anew_only_when_the_director_asks(landing):
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR)
    landing.on_pulls[PR] = Pull("open", "Le tableau")
    landing.cards.links("1")
    assert landing.fresh_asked == []
    assert landing.cards.links("1", fresh=True).links[0].state == "open"
    assert landing.fresh_asked == [PR]


def test_a_link_opens_the_guard_of_its_type_and_a_new_deposit_dates_the_type_without_replacing(landing):
    assert any(m.state == "landing" and m.refused for m in landing.cards.get("1").moves)
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR)
    assert landing.cards.set("1", Change.to_state("landing"), HANDLER).state == "landing"
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR + "0")
    shelf = next(t for g in landing.cards.get("1").groups for t in g.types if t.type == "pr")
    assert (shelf.form, shelf.count) == ("link", 2)


def test_a_link_type_takes_no_file_and_another_type_no_address(landing, tmp_path):
    f = tmp_path / "n.md"
    f.write_text("x")
    assert refused(lambda: landing.cards.deposits.deposit("1", "pr", [f], HANDLER)[0]) == (Kind.INVALID, "ARTIFACT")
    assert refused(lambda: landing.cards.deposits.deposit("1", "pr", [f], HANDLER, url=PR)[0]) == (Kind.INVALID, "ARTIFACT")
    assert refused(lambda: landing.cards.deposits.deposit("1", "pr", caller=HANDLER)[0]) == (Kind.INVALID, "ARTIFACT")
    assert refused(lambda: landing.cards.deposits.deposit("1", "notes", caller=HANDLER, url=PR)[0]) == (Kind.INVALID, "ARTIFACT")
    assert refused(lambda: landing.cards.deposits.deposit("1", "notes", [f], HANDLER, title="t")[0]) == (Kind.INVALID, "ARTIFACT")
    assert refused(lambda: landing.cards.deposits.deposit("1", "notes", caller=HANDLER)[0]) == (Kind.INVALID, "FILE")
    with pytest.raises(DomainError) as e:
        landing.cards.deposits.deposit("1", "pr", [f], HANDLER)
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
    assert refused(lambda: landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=url)[0]) == (Kind.INVALID, "URL")


def test_a_title_is_one_line(landing):
    assert refused(lambda: landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR, title="a\nb")[0]) == (Kind.INVALID, "TITLE")


def test_a_link_is_no_file_to_fetch(landing):
    a = landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR)[0]
    assert refused(lambda: landing.cards.deposits.artifact("1", str(a.id))) == (Kind.NOT_FOUND, "ARTIFACT")


def test_every_link_says_its_source_and_a_pull_request_its_state_read_on_demand_for_each_address(landing):
    other = "https://github.com/acme/produit/pull/7"
    first = landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=other)[0]
    last = landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR)[0]
    ticket = landing.cards.deposits.deposit("1", "ticket", caller=HANDLER, url="https://example.org/t/3")[0]
    issue = landing.cards.deposits.deposit("1", "ticket", caller=HANDLER, url="https://github.com/acme/produit/issues/3")[0]
    landing.on_pulls[PR] = Pull("merged", "Le tableau")
    landing.on_pulls[other] = Pull("open", "Ancienne")
    assert [(x.id, x.kind, x.state, x.title) for x in landing.cards.links("1").links] == [
        (first.id, "pull", "open", "Ancienne"),  # an older pull request has its state too
        (last.id, "pull", "merged", "Le tableau"),
        (ticket.id, "link", "", ""),
        (issue.id, "link", "", ""),  # GitHub, but no pull request: a link
    ]
    assert "state" not in landing.cards.get("1").artifacts[0].model_dump()  # `get`, which the console polls, never asks GitHub


def test_a_notion_page_deposited_as_the_pull_request_is_told_notion_and_nothing_is_rewritten(landing):
    page = "https://www.notion.so/acme/Feuille-de-route-2b41"
    a = landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=page, title="Feuille de route")[0]

    def kept():
        card = landing.cards.get("1")
        return [x.model_dump() for x in (*card.journal, *card.artifacts)]

    before = kept()
    assert [(x.id, x.kind, x.state, x.title) for x in landing.cards.links("1").links] == [(a.id, "notion", "", "")]
    assert kept() == before and landing.pulls_read == []  # the source is read at each look, never kept, and nothing leaves


def test_only_the_addresses_of_pull_requests_are_asked_of_github(landing):
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR)
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR)
    landing.cards.deposits.deposit("1", "ticket", caller=HANDLER, url="https://claude.ai/public/artifacts/a")
    landing.cards.deposits.deposit("1", "ticket", caller=HANDLER, url="https://github.com/acme/produit/issues/3")
    assert [x.kind for x in landing.cards.links("1").links] == ["pull", "pull", "claude", "link"]
    assert landing.pulls_read == [PR]  # each pull request once, nothing else leaves


def test_the_same_address_deposited_twice_is_one_element_of_deposited_and_each_address_a_line(landing):
    other = "https://github.com/acme/produit/pull/7"
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR, title="Un")
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=other, title="Deux")
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR + "/", title="Un, revu")
    got = landing.cards.deposits.deposited("1", "pr")
    assert [(f.name, f.url) for f in got.files] == [("Un, revu", PR), ("Deux", other)]


def test_the_tile_counts_the_addresses_of_a_link_not_its_deposits(landing):
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR)
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR)
    assert [(x.id, x.count) for x in landing.cards.get("1").activity.deposited if x.id == "pr"] == [("pr", 1)]
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR + "#x")
    landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url="https://github.com/acme/produit/pull/8")
    assert [(x.id, x.count) for x in landing.cards.get("1").activity.deposited if x.id == "pr"] == [("pr", 2)]


def test_a_link_that_github_cannot_say_comes_without_a_state_and_without_an_error(landing):
    a = landing.cards.deposits.deposit("1", "pr", caller=HANDLER, url=PR)[0]
    landing.github_down = "gh auth login"
    assert [(x.id, x.kind, x.state, x.title) for x in landing.cards.links("1").links] == [
        (a.id, "pull", "", "")
    ]  # still known as a pull request
    assert refused(lambda: landing.cards.links("9")) == (Kind.NOT_FOUND, "UNKNOWN")

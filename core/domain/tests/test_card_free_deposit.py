"""A free deposit (card 340, ADR 0021 amended): `free:<word>` is always deposited on a card of a board, as a file or a link, with the
rights of a declared type; it opens no gate and moves none; an unknown type without the prefix is still refused. Through the
interface, on an in-memory ledger shared with `Boards`."""

import pytest

from debussy.card import Change, NewCard
from debussy.kernel.caller import DIRECTOR, Caller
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
when = { artifact = "notes" }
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
    world.cards.create(NewCard(title="La PR", board="livraison"))
    world.cards.create(NewCard(title="Une autre", board="livraison"))
    return world


@pytest.fixture
def file(tmp_path):
    f = tmp_path / "x.md"
    f.write_text("une note")
    return f


@pytest.mark.proves("340:C1")
def test_an_undeclared_type_without_the_prefix_is_refused_as_today(landing, file):
    assert refused(lambda: landing.cards.deposits.deposit("1", "note-de-route", [file], HANDLER)) == (Kind.INVALID, "ARTIFACT")


@pytest.mark.proves("340:C2")
def test_a_free_file_is_deposited_and_its_line_carries_the_free_type(landing, file):
    a = landing.cards.deposits.deposit("1", "free:note-de-route", [file], HANDLER)[0]
    assert a.type == "free:note-de-route"
    assert landing.cards.deposits.deposited("1", "free:note-de-route").files[0].text == "une note"


@pytest.mark.proves("650:C2")
def test_a_free_piece_is_named_by_its_word_and_keeps_its_free_type(landing, file):
    landing.cards.deposits.deposit("1", "free:note-de-route", [file], HANDLER)
    shelf = next(t for g in landing.cards.get("1").groups for t in g.types if t.type == "free:note-de-route")
    assert (shelf.type, shelf.label) == ("free:note-de-route", "Note de route")
    assert [a.type for a in shelf.versions[0].deposits] == ["free:note-de-route"]  # the word an agent types again


@pytest.mark.proves("340:C3")
def test_a_free_link_is_deposited_and_read_back_as_a_link(landing):
    landing.cards.deposits.deposit("1", "free:lien", caller=HANDLER, url=PR)
    shelf = next(t for g in landing.cards.get("1").groups for t in g.types if t.type == "free:lien")
    assert shelf.form == "link"
    d = landing.cards.deposits.deposited("1", "free:lien")
    assert (d.form, [f.url for f in d.files]) == ("link", [PR])


@pytest.mark.proves("340:C3")
def test_a_free_type_takes_no_interactive_flag_and_no_commit(landing, file):
    assert refused(lambda: landing.cards.deposits.deposit("1", "free:x", [file], HANDLER, interactive=True)) == (
        Kind.INVALID,
        "INTERACTIVE",
    )
    assert refused(lambda: landing.cards.deposits.deposit("1", "free:x", [file], HANDLER, commit="abc"))[0] == Kind.INVALID


@pytest.mark.proves("340:C3")
def test_a_free_type_needs_a_file_or_an_address(landing):
    assert refused(lambda: landing.cards.deposits.deposit("1", "free:x", caller=HANDLER))[0] == Kind.INVALID


@pytest.mark.proves("340:C4")
@pytest.mark.parametrize("type", ["free:", "free:Pas Un Mot", "free:a:b", "free:" + "a" * 41])
def test_a_free_type_needs_a_word(landing, file, type):
    assert refused(lambda: landing.cards.deposits.deposit("1", type, [file], HANDLER)) == (Kind.INVALID, "ARTIFACT")


def test_a_free_deposit_is_read_by_its_word_never_by_its_prefix(landing, file):
    landing.cards.deposits.deposit("1", "free:note-de-route", [file], HANDLER)
    detail = landing.cards.get("1")
    assert [t.label for g in detail.groups for t in g.types if t.type == "free:note-de-route"] == ["Note de route"]
    assert detail.artifacts[-1].label == landing.cards.deposits.deposited("1", "free:note-de-route").label == "Note de route"
    assert [x.label for x in detail.journal if x.kind == "artifact"] == ["Note de route"]


@pytest.mark.proves("340:C5")
def test_two_free_deposits_of_a_word_are_two_versions(landing, file):
    landing.cards.deposits.deposit("1", "free:note", [file], HANDLER)
    landing.cards.deposits.deposit("1", "free:note", [file], HANDLER)
    assert landing.cards.deposits.deposited("1", "free:note").version == 2


@pytest.mark.proves("340:C6")
def test_a_free_deposit_named_after_a_declared_type_opens_no_gate(landing, file):
    shut = refused(lambda: landing.cards.set("2", Change.to_state("landing")))
    landing.cards.deposits.deposit("1", "free:notes", [file], HANDLER)
    assert shut[0] == Kind.REFUSED
    assert refused(lambda: landing.cards.set("1", Change.to_state("landing"))) == shut


@pytest.mark.proves("340:C6")
def test_a_free_deposit_does_not_move_the_gate(landing, file):
    before = landing.cards.get("1").gate
    landing.cards.deposits.deposit("1", "free:note", [file], HANDLER)
    assert landing.cards.get("1").gate == before


@pytest.mark.proves("340:C8")
def test_whoever_may_not_deposit_a_declared_type_may_not_deposit_a_free_one(landing, file):
    OTHER = Caller("session", landing.sessions.get("card-2").session.id)
    declared = refused(lambda: landing.cards.deposits.deposit("1", "notes", [file], OTHER))
    assert declared[0] != Kind.INVALID or declared[1] != "ARTIFACT"
    assert refused(lambda: landing.cards.deposits.deposit("1", "free:notes", [file], OTHER)) == declared


def test_a_card_on_no_board_refuses_a_free_type_too(landing, file):
    n = str(landing.cards.create(NewCard(title="Libre")).id)
    assert refused(lambda: landing.cards.deposits.deposit(n, "free:x", [file], DIRECTOR))[1] == "NO_BOARD"

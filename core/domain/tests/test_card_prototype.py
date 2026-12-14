"""A prototype, the form of an artifact: one HTML page, checked at its deposit and kept as it is, which the gateway serves apart
(`Cards.deposits.artifact` says its form). Through `Cards`, on an in-memory ledger."""

import pytest

from debussy.artifact.model import PROTOTYPE_MAX
from debussy.card import NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"

[[types.artifacts]]
id = "maquette"
label = "La maquette"
form = "prototype"

[[types.artifacts]]
id = "notes"
label = "Les notes"

[[states]]
id = "framing"
label = "Cadrage"
"""

PAGE = "<!doctype html><title>Trois variantes</title><script>document.body.textContent = 'é'</script>"
HANDLER = Caller("session", "id-0001")


@pytest.fixture
def card(world):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    return world


def refused(w, files, why=""):
    with pytest.raises(DomainError, match=why) as e:
        w.cards.deposits.deposit("1", "maquette", files, HANDLER)
    return e.value.kind, e.value.code


def test_an_html_page_is_a_prototype_and_the_card_says_its_form(card, tmp_path):
    page = tmp_path / "variantes.html"
    page.write_text(PAGE, encoding="utf-8")
    deposited = card.cards.deposits.deposit("1", "maquette", [page], HANDLER)[0]
    assert card.cards.deposits.artifact("1", str(deposited.id)).form == "prototype"
    note = tmp_path / "notes.txt"
    note.write_text("x")
    other = card.cards.deposits.deposit("1", "notes", [note], HANDLER)[0]
    assert card.cards.deposits.artifact("1", str(other.id)).form == "file"


def test_a_prototype_is_refused_with_why_and_nothing_is_kept(card, tmp_path):
    def html(name, body):
        (tmp_path / name).write_bytes(body)
        return tmp_path / name

    one, two = html("a.html", PAGE.encode()), html("b.html", PAGE.encode())
    assert refused(card, [one, two], "un prototype est un seul fichier .html") == (Kind.INVALID, "PROTOTYPE")  # one page, not two
    assert refused(card, [html("a.png", PAGE.encode())], "a.png : un prototype est un fichier .html") == (Kind.INVALID, "PROTOTYPE")
    assert refused(card, [html("big.html", b"x" * (PROTOTYPE_MAX + 1))], "big.html : un prototype fait 200 Ko au plus") == (
        Kind.INVALID,
        "PROTOTYPE",
    )
    assert refused(card, [html("latin.html", "é".encode("latin-1"))], "latin.html : un prototype est en UTF-8") == (
        Kind.INVALID,
        "PROTOTYPE",
    )
    assert refused(card, [], "aucun fichier à déposer") == (Kind.INVALID, "FILE")
    assert card.cards.get("1").artifacts == [] and not card.media.exists()
    just = html("limit.html", b"x" * PROTOTYPE_MAX)
    assert card.cards.deposits.deposit("1", "maquette", [just], HANDLER)[0].id


def test_an_artifact_whose_type_the_board_no_longer_declares_is_a_file(card, tmp_path):
    page = tmp_path / "a.html"
    page.write_text(PAGE)
    deposited = card.cards.deposits.deposit("1", "maquette", [page], HANDLER)[0]
    card.define("self", BOARD.replace('[[types.artifacts]]\nid = "maquette"\nlabel = "La maquette"\nform = "prototype"\n', ""))
    with pytest.raises(DomainError):
        card.cards.deposits.deposit("1", "maquette", [page], HANDLER)  # the type is gone, as the test means
    assert card.cards.deposits.artifact("1", str(deposited.id)).form == "file"

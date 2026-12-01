"""A card's theme (ADR 0111): the subject of the product the card moved forward, one short name, one line of the journal (`theme`) that
says who and from what. The Director's theme is his alone to change; an archived card takes one; a theme folds onto the board's.
Through the interface, on an in-memory ledger."""

import json

import pytest

from debussy import card as card_brick
from debussy.card import Change, NewCard
from debussy.card import model as d
from debussy.kernel.caller import Caller, key
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS

BOARD = """
[board]
name = "Thèmes"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def session_of(w, card):
    return Caller("session", w.cards.get(str(card)).handler.id)


def written(w, card):
    """What the card's `theme` lines hold, raw: the ledger's own, since a view of the journal does not carry a line's data."""
    sql = "SELECT text, data FROM journal WHERE owner_kind='card' AND owner_ref=? AND kind='theme' ORDER BY id"
    return [(text, json.loads(data)["from"]) for text, data in w.ledger.db.execute(sql, (str(card),))]


@pytest.fixture
def themes(world):
    """Three cards on the board `themes`; the first two are the handlers' (sessions `card-1`, `card-2`)."""
    world.define("themes", BOARD)
    for title in ("Une", "Deux", "Trois"):
        world.cards.create(NewCard(title=title, board="themes"))
    return world


def test_a_theme_is_read_in_the_view_and_in_the_journal_with_its_author_and_what_it_replaced(themes):
    assert themes.cards.get("1").card.theme == ""
    themes.cards.set("1", Change.themed("La conversation"), session_of(themes, 1))
    themes.cards.set("1", Change.themed("Le quota"), session_of(themes, 1))
    read = themes.cards.get("1")
    assert read.card.theme == "Le quota"
    first, last = [e for e in read.journal if e.kind == "theme"]
    assert (first.text, first.actor, last.text) == ("La conversation", key(session_of(themes, 1)), "Le quota")
    assert written(themes, 1) == [("La conversation", ""), ("Le quota", "La conversation")]


def test_the_same_theme_again_writes_no_line_and_a_long_or_two_line_theme_is_invalid(themes):
    themes.cards.set("1", Change.themed("La conversation"))
    n = len(themes.cards.get("1").journal)
    themes.cards.set("1", Change.themed("  La   conversation "))
    assert len(themes.cards.get("1").journal) == n
    assert refusal(lambda: themes.cards.set("1", Change.themed("x" * 41))) == (Kind.INVALID, "TEXT")
    assert refusal(lambda: themes.cards.set("1", Change.themed("deux\nlignes"))) == (Kind.INVALID, "TEXT")
    assert len(themes.cards.get("1").journal) == n
    themes.cards.set("1", Change.themed("x" * 40))  # the bound is inclusive


def test_an_empty_theme_takes_the_theme_away(themes):
    themes.cards.set("1", Change.themed("La conversation"))
    themes.cards.set("1", Change.themed("  "))
    assert themes.cards.get("1").card.theme == ""
    assert written(themes, 1)[-1] == ("", "La conversation")


def test_after_the_directors_theme_a_session_is_refused_and_only_the_director_changes_it(themes):
    themes.cards.set("1", Change.themed("La conversation"))
    assert refusal(lambda: themes.cards.set("1", Change.themed("Autre"), session_of(themes, 1))) == (Kind.REFUSED, "DIRECTOR_THEME")
    assert themes.cards.get("1").card.theme == "La conversation"
    themes.cards.set("1", Change.themed("Autre"))  # the Director may
    assert refusal(lambda: themes.cards.set("1", Change.themed("Encore"), session_of(themes, 1))) == (Kind.REFUSED, "DIRECTOR_THEME")
    assert themes.cards.get("1").card.theme == "Autre"  # his word stands: the last line is still his


def test_a_session_of_another_card_is_refused_its_theme(themes):
    assert refusal(lambda: themes.cards.set("1", Change.themed("Le quota"), session_of(themes, 2))) == (Kind.REFUSED, "NOT_YOURS")
    assert themes.cards.get("1").card.theme == ""


def test_an_archived_card_takes_a_theme_but_not_a_state_nor_a_title(themes):
    themes.cards.set("1", Change.archived())
    themes.cards.set("1", Change.themed("La conversation"))
    assert themes.cards.get("1").card.theme == "La conversation"
    assert refusal(lambda: themes.cards.set("1", Change.to_state("done")))[1] == "ARCHIVED"
    assert refusal(lambda: themes.cards.set("1", Change.titled("Autre")))[1] == "ARCHIVED"


def test_a_theme_folds_onto_the_spelling_the_board_already_has(themes):
    themes.cards.set("1", Change.themed("La conversation"))
    themes.cards.set("2", Change.themed("la  Conversation"))
    themes.cards.set("3", Change.themed("LA CONVERSATIÔN".replace("Ô", "O")))
    assert [themes.cards.get(str(n)).card.theme for n in (1, 2, 3)] == ["La conversation"] * 3
    themes.cards.set("3", Change.themed("Le quota"))  # another board's card is no concern; a new word is kept as written
    assert themes.cards.get("3").card.theme == "Le quota"


def test_a_theme_is_not_an_intervention_and_the_handler_is_not_told(themes):
    told = len(themes.sessions.get("card-1").messages)
    themes.cards.set("1", Change.themed("La conversation"))
    read = themes.cards.get("1")
    assert d.interventions(read.journal) == 0
    assert len(themes.sessions.get("card-1").messages) == told


def test_a_ledger_from_before_themes_is_migrated_with_no_theme_on_any_card(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V25)], migrate=True)
    old.db.execute(
        "INSERT INTO cards (title, created_at, updated_at, requester_kind, requester_ref) VALUES ('Une', 't', 't', 'director', '')"
    )
    del old
    migrated = Ledger(path, MIGRATIONS, migrate=True)
    assert [r["theme"] for r in migrated.db.execute("SELECT theme FROM cards")] == [""]

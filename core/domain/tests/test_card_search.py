"""The search of cards ignores case and accents (card 99): `fold` and the filter of `list` and `on_board`, through the interface."""

from debussy.card import NewCard
from debussy.card.model import fold
from debussy.card.store import CardStore


def card(w, title, brief="", board="self"):
    return w.cards.create(NewCard(title=title, brief=brief, board=board))


def found(w, query):
    return sorted(c.title for c in w.cards.list(query=query).cards)


def test_fold_removes_accents_and_case():
    assert fold("Évolution") == "evolution"
    assert fold("ÉVOLUTION à la Française") == "evolution a la francaise"
    assert fold("Straße") == "strasse"
    assert fold("") == ""


def test_an_unaccented_query_finds_an_accented_title_and_the_other_way_round(world):
    world.add_board("self", "draft")
    card(world, "Évolution")
    card(world, "evolution du brief")
    assert found(world, "evolution") == ["evolution du brief", "Évolution"]
    assert found(world, "ÉVOLUTION") == ["evolution du brief", "Évolution"]


def test_an_accented_word_only_in_the_brief_is_found(world):
    world.add_board("self", "draft")
    card(world, "Sans rapport", brief="Une réflexion sur la mémoire")
    assert found(world, "reflexion") == ["Sans rapport"]
    assert found(world, "MEMOIRE") == ["Sans rapport"]


def test_the_count_equals_the_cards_listed(world):
    world.add_board("self", "draft")
    card(world, "Évolution")
    card(world, "Autre")
    listing = world.cards.list(query="evolution")
    assert listing.total == len(listing.cards) == 1


def test_the_board_search_ignores_case_and_accents(world):
    world.add_board("self", "draft")
    card(world, "Évolution")
    on = world.cards.on_board("self", query="evolution")
    assert on.total == 1
    assert [p.card.title for col in on.columns for s in col.states for p in s.cards] == ["Évolution"]


def test_a_card_is_still_found_by_its_number(world):
    world.add_board("self", "draft")
    first = card(world, "Une carte")
    card(world, "Une autre")
    assert found(world, str(first.id)) == ["Une carte"]
    assert found(world, f"#{first.id}") == ["Une carte"]


def test_a_second_store_on_the_same_ledger_searches_too(world):
    world.add_board("self", "draft")
    card(world, "Évolution")
    other = CardStore(world.ledger)
    assert [c.title for c in other.listed(query="evolution")] == ["Évolution"]
    assert other.counted(query="EVOLUTION") == 1

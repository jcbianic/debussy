"""The search of cards ignores case and accents (card 99): `fold` and the filter of `list` and `on_board`, through the interface."""

from debussy.card import Change, NewCard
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
    on = world.cards.reads.on_board("self", query="evolution")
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


# --- the verb `Cards.search` (card 99, T2) ---


def titles(found):
    return [c.title for c in found.cards]


def test_the_exact_number_comes_first_before_a_title_that_contains_it(world):
    world.add_board("self", "draft")
    target = card(world, "Cible")
    card(world, f"Version {target.id} du plan")  # newer, and its title contains the number
    for text in (str(target.id), f"#{target.id}"):
        assert world.cards.search(text).cards[0].id == target.id


def test_the_order_is_title_starts_then_title_contains_then_brief(world):
    world.add_board("self", "draft")
    card(world, "Sans rapport", brief="parle de tableau")
    card(world, "Le tableau des sessions")
    card(world, "Tableau de bord")
    assert titles(world.cards.search("tableau")) == ["Tableau de bord", "Le tableau des sessions", "Sans rapport"]


def test_on_a_tie_the_latest_modified_comes_first(world):
    world.add_board("self", "draft")
    old = card(world, "Plan A")
    card(world, "Plan B")
    world.cards.set(str(old.id), Change.titled("Plan A bis"))
    assert titles(world.cards.search("plan")) == ["Plan A bis", "Plan B"]


def test_an_archived_card_comes_after_the_living_unless_it_is_the_exact_number(world):
    world.add_board("self", "draft")
    old = card(world, "Plan ancien")
    card(world, "Un plan vivant dedans")
    world.cards.set(str(old.id), Change.archived())
    assert titles(world.cards.search("plan")) == ["Un plan vivant dedans", "Plan ancien"]
    assert world.cards.search(str(old.id)).cards[0].archived is True


def test_eight_results_by_default_and_the_limit_is_kept(world):
    world.add_board("self", "draft")
    for i in range(12):
        card(world, f"Carte {i}")
    assert len(world.cards.search("carte").cards) == 8
    assert len(world.cards.search("carte", limit=3).cards) == 3


def test_the_results_span_boards_and_carry_names_and_state_labels(world):
    world.add_board("self", "draft", name="Mon board")
    world.add_board("other", "draft", name="Autre")
    card(world, "Idée un")
    card(world, "Idée deux", board="other")
    found = world.cards.search("idee").cards
    assert {c.board for c in found} == {"self", "other"}
    one = next(c for c in found if c.board == "self")
    assert one.board_name == "Mon board" and one.state == "draft" and one.state_label
    assert one.archived is False


def test_an_empty_text_gives_the_latest_living_cards(world):
    world.add_board("self", "draft")
    a = card(world, "Ancienne")
    card(world, "Récente")
    gone = card(world, "Rangée")
    world.cards.set(str(gone.id), Change.archived())
    assert titles(world.cards.search("")) == ["Récente", "Ancienne"]
    assert a.id


def test_a_limit_out_of_bounds_is_refused(world):
    import pytest

    from debussy.kernel.errors import DomainError

    for bad in (0, 51):
        with pytest.raises(DomainError) as e:
            world.cards.search("x", limit=bad)
        assert e.value.code == "PAGE"


def test_search_reads_no_activity(world, monkeypatch):
    world.add_board("self", "draft")
    card(world, "Évolution")

    def trap(*a, **k):
        raise AssertionError("on_board must not be called")

    monkeypatch.setattr(world.cards.reads, "on_board", trap)
    assert titles(world.cards.search("evolution")) == ["Évolution"]

"""The search of cards ignores case and accents (card 99): `fold` and the filter of `list` and `on_board`, through the interface."""

import time

import pytest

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


def titles(found):
    return [c.title for c in found.cards]


def test_the_exact_number_comes_first_before_a_title_that_contains_it(world):
    world.add_board("self", "draft")
    target = card(world, "Cible")
    card(world, f"Version {target.id} du plan")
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


@pytest.mark.parametrize(
    "typed",
    ["tablau", "tabbleau", "tabloau", "talbeau", "atbleau", "tableua", "tableauu", "TABLÉUA", "tablx"],
    ids=["missing", "added", "changed", "swapped", "swapped first", "swapped last", "added last", "accented", "a start"],
)
def test_one_typo_is_forgiven_to_a_word_of_4_to_7_letters_in_a_title_or_a_brief(world, typed):
    world.add_board("self", "draft")
    card(world, "Le tableau des sessions")
    card(world, "Sans rapport")
    card(world, "Le brief le dit", brief="Ce que l'on lit d'un Tableau, d'un coup d'œil")
    assert titles(world.cards.search(typed)) == ["Le brief le dit", "Le tableau des sessions"]


def test_two_typos_are_forgiven_past_7_letters_and_none_under_4(world):
    world.add_board("self", "draft")
    card(world, "Évolution du plan")
    card(world, "Le dix")
    assert titles(world.cards.search("evlutoin")) == ["Évolution du plan"]  # a letter missing, two swapped
    assert titles(world.cards.search("evlutoim")) == []  # and one changed: three
    assert titles(world.cards.search("evlutn")) == []  # two, for 6 letters
    assert titles(world.cards.search("dux")) == []


def test_the_cards_a_typo_away_come_after_the_exact_ones_the_archived_last_up_to_the_limit(world):
    world.add_board("self", "draft")
    gone = card(world, "Révolution rangée")
    card(world, "Une évolution")
    card(world, "Révolution un")
    card(world, "Révolution deux")
    world.cards.set(str(gone.id), Change.archived())
    assert titles(world.cards.search("evolution")) == ["Révolution deux", "Révolution un", "Une évolution", "Révolution rangée"]
    assert titles(world.cards.search("evolutiom")) == ["Révolution deux", "Révolution un", "Une évolution", "Révolution rangée"]
    assert titles(world.cards.search("revolutiom", limit=2)) == ["Révolution deux", "Révolution un"]
    assert titles(world.cards.search("une evolution", limit=2)) == ["Une évolution"]


@pytest.mark.slow  # it times what it asserts
def test_a_word_no_card_has_is_answered_in_a_blink(world):
    """A search is asked at every pause of the typing, and weighs the words of every brief: 300 cards, 36 000 words, 21 500 of them apart.
    It takes 0.03 s of CPU, and took 1.1 s when each word had its distance."""
    world.add_board("self", "draft")
    for n in range(300):
        words = " ".join(f"{'aeiou'[i % 5]}{'bcdfglmnprstv'[(i * 7 + n) % 13]}{(i * n) % 97:02}{'aeiou'[n % 5]}tion" for i in range(120))
        card(world, f"Carte {n}", brief=words)
    started = time.process_time()
    assert titles(world.cards.search("facturation")) == []
    took = time.process_time() - started
    print(f"a word that no card of 300 has: {took:.2f} s")
    assert took < 0.5

"""What the core tells an agent of the instance's own board, as data (ADR 0101; ADR 0017, A12): the Board Steward's and a handler's briefs name
it, and the way to ask for an evolution from where they are, when the instance has one, and say nothing when it has none. What to do with it
is the agents' instructions, written by the instance."""

import pytest

from debussy.board import grammar, prompts
from debussy.card import NewCard

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "todo"

[[states]]
id = "done"
end = "success"
"""
SELF = BOARD.replace('name = "Auto"', 'name = "Meta"\nself = true')


@pytest.fixture
def instance(world):
    """An instance whose own board is `own`, and another board `other`."""
    world.define("own", SELF)
    world.define("other", BOARD)
    return world


def test_a_board_steward_brief_names_the_own_board_and_where_a_request_comes_from():
    d = grammar.parse(BOARD)
    told = prompts.brief("auto", d, own="meta")
    assert "Le board de l'instance : `meta`" in told and "l'origine `board:auto`" in told
    assert "debussy " not in told.split("Le board de l'instance")[1]  # data, no command: the instance's instructions say what to do with it
    assert "meta" not in prompts.brief("auto", d) and "origine" not in prompts.brief("auto", d)


def test_a_handler_brief_names_the_own_board_and_asks_from_its_card():
    d = grammar.parse(BOARD)
    told = prompts.handler("auto", d, d.cards.types[0], own="meta")
    assert "Le board de l'instance : `meta`" in told and "l'origine `card:<n>`" in told and "card request" not in told
    assert "origine" not in prompts.handler("auto", d, d.cards.types[0])


def test_a_handler_born_in_an_instance_with_an_own_board_is_told_it(instance):
    w = instance
    w.define("work", BOARD.replace("Auto", "Travail"))
    card = w.cards.create(NewCard(title="Un travail", board="work"))
    first = w.sessions.get(w.cards.get(str(card.id)).handler.id).messages[0].body
    assert "`own`" in first and "l'origine `card:<n>`" in first


def test_a_handler_born_in_an_instance_without_one_is_told_nothing(world):
    world.define("work", BOARD.replace("Auto", "Travail"))
    card = world.cards.create(NewCard(title="Un travail", board="work"))
    first = world.sessions.get(world.cards.get(str(card.id)).handler.id).messages[0].body
    assert "card request" not in first


def test_a_board_steward_is_told_the_own_board_when_it_is_spoken_to(instance):
    w = instance
    w.boards.tell("other", "Une idée")
    first = w.agent.launches[-1][0].prompt
    assert "`own`" in first and "l'origine `board:other`" in first

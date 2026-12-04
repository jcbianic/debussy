"""`Cards.outgoing` (card 334, T7): the repositories of a card's board that may leave for a cloud harness, read from the board's file."""

from debussy.card import NewCard

ACT = '[board]\nname = "Act"\n[[types]]\nid = "idea"\nhandler = "card-handler"\n[[states]]\nid = "framing"\n[[states]]\nid = "done"\nend = "success"\n'
REPOS = (
    '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\noutgoing = true\n'
    '[[repositories]]\nid = "api"\nrepository = "acme/api"\n'
    '[[repositories]]\nid = "docs"\nrepository = "acme/docs"\noutgoing = true\n'
)


def card(world, board):
    return f"card:{world.cards.create(NewCard(title='Une carte', board=board)).id}"


def test_a_card_outgoing_repositories_are_those_its_board_marks_and_no_other(world):
    world.define("act", ACT + REPOS)
    assert world.cards.outgoing(card(world, "act")) == ("acme/app", "acme/docs")


def test_a_board_that_marks_none_sends_nothing(world):
    world.define("quiet", ACT + REPOS.replace("outgoing = true\n", ""))
    assert world.cards.outgoing(card(world, "quiet")) == ()


def test_an_owner_that_is_no_card_sends_nothing(world):
    assert world.cards.outgoing("ticket:1") == ()
    assert world.cards.outgoing("card:999") == ()

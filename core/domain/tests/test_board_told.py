"""What Board kept of what it told its stage stewards (card 410, T2): the proof of each entry, `Boards.holding(...).staged`, which Card reads to
say who has a card in hand. Through the interface, on an in-memory ledger."""

from debussy.card import Change, NewCard

TEMPO = """
[board]
name = "Tempo"

[[types]]
id = "work"
label = "Travail"

[[states]]
id = "build"

[[states]]
id = "staging"
steward = "promoter"

[[states]]
id = "prod"
end = "success"
"""


def test_the_entry_told_to_the_stage_steward_is_held_by_board(world):
    world.define("tempo", TEMPO)
    c = world.cards.create(NewCard(title="a", board="tempo")).id
    assert world.boards.holding("tempo").staged == {}
    world.cards.set(str(c), Change.to_state("staging"))
    at = world.cards.get(str(c)).card.state_at
    assert world.boards.holding("tempo").staged == {c: ("staging", at)}
    assert world.boards.holding("other").staged == {}

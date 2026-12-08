"""What Board reads of a board's cards to run its stewards (card 410, T2): `Cards.signals`, one read of the ledger by the board's name. It grows by
fields, never by verbs (D2). Through the interface, on an in-memory ledger."""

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

[[states]]
id = "prod"
end = "success"
"""


def test_the_signals_carry_the_cards_alive_the_ones_put_aside_and_the_states_asked_for(world):
    world.define("tempo", TEMPO)
    a, b, gone = (world.cards.create(NewCard(title=t, board="tempo")).id for t in ("a", "b", "gone"))
    world.cards.set(str(a), Change.to_state("staging"))
    world.cards.set(str(gone), Change.archived())
    world.cards.set(str(b), Change.aside())
    seen = world.cards.signals("tempo", entered=[a])
    assert sorted((c.id, c.state) for c in seen.cards) == [(a, "staging"), (b, "build")]  # an archived card is not alive
    assert seen.aside == [b]
    assert seen.entered == {a: ["build", "staging"]}  # only the cards asked for
    assert world.cards.signals("tempo").entered == {}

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


def test_holding_says_who_keeps_each_card_the_stop_told_and_the_figures_judged(world):
    world.define("tempo", TEMPO)
    with world.ledger.lock, world.ledger.transaction():
        world.boards._store.set_watch("tempo", 7, "task-tempo-1")
        world.boards._store.set_told("tempo", 7, "watch", ("x", "1", "y"))
        world.boards._store.set_told("tempo", 7, "target-cost", ("work",))
        world.boards._store.set_told("other", 8, "watch", ("z",))
    held = world.boards.holding("tempo")
    assert (held.kept, held.stopped, held.judged) == ({7: "task-tempo-1"}, {7: ("x", "1", "y")}, {"target-cost": {7: ("work",)}})
    assert world.boards.holding("other").kept == {}

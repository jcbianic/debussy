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
    seen = world.cards.reads.signals("tempo", entered=[a])
    assert sorted((c.id, c.state) for c in seen.cards) == [(a, "staging"), (b, "build")]  # an archived card is not alive
    assert seen.aside == [b]
    assert seen.entered == {a: ["build", "staging"]}  # only the cards asked for
    assert world.cards.reads.signals("tempo").entered == {}


WATCHED = """
[board]
name = "Veille"

[[types]]
id = "idea"
handler = "card-handler"

[watch]
steward = "gardien"
stalled = "1m"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""

TARGETED = """
[board]
name = "Cibles"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"

[targets]
cost = { work = 2.0 }
"""


def test_the_stops_are_read_when_asked_for_and_say_since_when_and_whether_the_card_is_silent(world):
    world.define("veille", WATCHED)
    n = world.cards.create(NewCard(title="Une carte", board="veille")).id
    world.agent.finish(world.sessions.get(f"card-{n}").runs[-1].id)
    world.sessions.sweep()
    for _ in range(120):  # two minutes at a second a reading: past `stalled = "1m"`
        world.clock()
    assert world.cards.reads.signals("veille").stops == []  # asked for, never by default
    [stop] = world.cards.reads.signals("veille", stops=True).stops
    assert (stop.card, stop.silent) == (n, False)
    assert stop.since and stop.at >= stop.since


def test_the_gaps_over_their_targets_are_read_when_asked_for(world):
    world.define("cibles", TARGETED)
    n = world.cards.create(NewCard(title="Une carte", board="cibles", type="work")).id
    world.agent.finish(world.sessions.get(f"card-{n}").runs[0].id, cost=3.0)
    world.sessions.sweep()
    assert world.cards.reads.signals("cibles").gaps == []
    [gap] = [g for g in world.cards.reads.signals("cibles", gaps=True).gaps if g.over]
    assert (gap.card, gap.measure, gap.target) == (n, "cost", 2.0) and gap.value == 3.0

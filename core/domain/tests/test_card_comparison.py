"""The work of a handler post (ADR 0042, D9): a post per card type of a board, its holders, and each card of that type with how it
ended (its outcome) and how often the Director stepped in, which the Agent brick compares its agents on. Through the interface, on an
in-memory ledger."""

import itertools

import pytest

from debussy.card import NewCard
from debussy.kernel.caller import Caller

DUO = """
[board]
name = "Duo"

[[types]]
id = "feature"
label = "Fonctionnalité"
handler = { satie = 1, poulenc = 1 }

[[types]]
id = "bug"
label = "Bogue"
handler = ["satie"]

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"

[[states]]
id = "dropped"
end = "failure"

"""


@pytest.fixture
def duo(world):
    world.define("duo", DUO)
    drawn = itertools.cycle(["satie", "poulenc"])
    world.chance = lambda ids, weights: next(drawn)  # the feature cards go to satie, then poulenc, in turn
    return world


def new(w, type):
    return str(w.cards.create(NewCard(title="Une carte", board="duo", type=type)).id)


def card_handler(w, card):
    """The card's handler, as the caller it is inside its session."""
    a = w.assignments.list(owner=f"card:{card}").assignments[0]
    return Caller("session", a.current.id)


def test_the_work_of_each_handler_post_an_agent_holds_is_each_card_of_its_type_its_outcome_and_the_directors_interventions(duo):
    first, second, bug = new(duo, "feature"), new(duo, "feature"), new(duo, "bug")
    duo.cards.set_state(first, "done")  # the Director moves it: he stepped in
    duo.cards.archive(first, reason="livrée")  # its archiving is no intervention, nor its creation
    duo.cards.set_state(second, "dropped", card_handler(duo, second))
    feature, fixes = duo.cards.works("satie")
    assert (feature.scope, feature.scope_name, feature.post, feature.function) == (
        "board:duo",
        "Duo",
        "Handler des cartes « Fonctionnalité »",
        "handler",
    )
    assert [(h.agent, h.weight, h.share) for h in feature.holders] == [("satie", 1, 50), ("poulenc", 1, 50)]
    assert [(o.owner, o.outcome, o.interventions) for o in feature.owners] == [
        (f"card:{second}", "failure", 0),
        (f"card:{first}", "success", 1),
    ]
    assert (fixes.post, [(o.owner, o.outcome) for o in fixes.owners]) == ("Handler des cartes « Bogue »", [(f"card:{bug}", "")])
    assert [w.post for w in duo.cards.works("poulenc")] == ["Handler des cartes « Fonctionnalité »"]
    assert duo.cards.works("ravel") == []
    assert [(w.post, w.owners) for w in duo.cards.works("poulenc", owners=False)] == [("Handler des cartes « Fonctionnalité »", [])]


def test_an_agents_page_compares_it_with_those_who_share_its_posts(duo):
    first, second = new(duo, "feature"), new(duo, "feature")
    duo.cards.set_state(first, "done", card_handler(duo, first))
    duo.cards.set_state(second, "done", card_handler(duo, second))
    assert duo.assignments.agent("satie").counts.comparisons == 2
    feature, _ = duo.assignments.compared("satie").posts
    assert [(a.agent, a.share, a.assignments, a.finished, a.outcomes, a.interventions) for a in feature.agents] == [
        ("satie", 50, 1, 1, {"success": 1}, 0.0),
        ("poulenc", 50, 1, 1, {"success": 1}, 0.0),
    ]


def test_a_rename_by_the_director_is_no_intervention_on_the_work_of_its_post(duo):
    card = new(duo, "bug")
    _, fixes = duo.cards.works("satie")
    assert [o.interventions for o in fixes.owners] == [0]
    duo.cards.set_state(card, "done")  # a move is one
    duo.cards.rename(card, "Un autre titre")  # the Director renames: its life, not its work
    _, fixes = duo.cards.works("satie")
    assert [o.interventions for o in fixes.owners] == [1]
    assert duo.cards.get(card).card.title == "Un autre titre"

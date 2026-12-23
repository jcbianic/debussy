"""The delivered of a board (`Cards.delivered`, ADR 0111): the cards that ended in success, archived or not, in clusters by theme.
Through the interface, on an in-memory ledger, the clock held still by the test."""

import pytest

from debussy.card import Change, NewCard, Split, SubCard
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Livré"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "build"
label = "En cours"

[[states]]
id = "done"
label = "Livrée"
end = "success"
when = { children = "ended" }

[[states]]
id = "shipped"
label = "Publiée"
end = "success"

[[states]]
id = "dropped"
label = "Close"
end = "failure"
"""


def at(day: int) -> str:
    return f"2026-11-{day:02d}T12:00:00Z"


def card(w, day, state="done", theme="", title="Une carte") -> int:
    w.at = at(day)
    n: int = w.cards.create(NewCard(title=title, board="livre")).id
    if theme:
        w.cards.set(str(n), Change.themed(theme))
    if state != "build":
        w.cards.set(str(n), Change.to_state(state))
    return n


@pytest.fixture
def livre(world):
    world.define("livre", BOARD)
    return world


def test_a_board_with_no_delivered_card_says_so(livre):
    card(livre, 1, state="build")
    card(livre, 2, state="dropped")
    shown = livre.cards.reads.delivered("livre")
    assert (shown.board, shown.board_name, shown.total, shown.themes, shown.cards) == ("livre", "Livré", 0, [], [])


def test_the_clusters_add_up_to_every_card_of_every_success_state_and_leave_out_the_others(livre):
    a = card(livre, 1, theme="Quota")
    b = card(livre, 2, state="shipped", theme="Quota")
    card(livre, 3, state="dropped", theme="Quota")
    card(livre, 4, state="build", theme="Quota")
    shown = livre.cards.reads.delivered("livre")
    wanted = sum(livre.cards.list(board="livre", state=s, archived=None).total for s in ("done", "shipped"))
    assert sum(t.cards for t in shown.themes) == shown.total == wanted == 2
    assert {c.id for c in shown.cards} == {a, b}


def test_a_card_archived_after_its_delivery_counts_and_one_archived_before_its_end_does_not(livre):
    kept = card(livre, 1)
    gone = card(livre, 2, state="build")
    livre.cards.set(str(kept), Change.archived())
    livre.cards.set(str(gone), Change.archived())
    shown = livre.cards.reads.delivered("livre")
    assert [(c.id, c.archived) for c in shown.cards] == [(kept, True)]


def test_a_card_with_no_theme_falls_in_the_cluster_with_no_name(livre):
    n = card(livre, 1)
    assert [(t.theme, t.cards) for t in livre.cards.reads.delivered("livre").themes] == [("", 1)]
    assert livre.cards.reads.delivered("livre").cards[0].id == n


def test_the_themes_go_by_size_then_name_with_no_theme_last_and_the_cards_by_delivery_newest_first(livre):
    card(livre, 1)
    card(livre, 2, theme="Zèbre")
    card(livre, 3, theme="Abeille")
    card(livre, 4, theme="Zèbre")
    first = card(livre, 5, theme="Zèbre")
    last = card(livre, 6, theme="Abeille")
    shown = livre.cards.reads.delivered("livre")
    assert [(t.theme, t.cards) for t in shown.themes] == [("Zèbre", 3), ("Abeille", 2), ("", 1)]
    assert [c.id for c in shown.cards][:2] == [last, first]
    top = shown.cards[0]
    assert (top.title, top.theme, top.type, top.type_label, top.state, top.state_label, top.delivered_at) == (
        "Une carte",
        "Abeille",
        "work",
        "Travail",
        "done",
        "Livrée",
        at(6),
    )


def test_a_query_keeps_the_cards_it_matches(livre):
    card(livre, 1, title="Le quota")
    other = card(livre, 2, title="La file")
    assert [c.id for c in livre.cards.reads.delivered("livre", query="file").cards] == [other]


def test_a_mother_that_is_not_delivered_is_named_with_her_outcome_and_a_delivered_one_is_not(livre):
    made = {}
    for state, title in (("build", "Mère ouverte"), ("dropped", "Mère close"), ("done", "Mère livrée")):
        livre.at = at(1)
        mother = livre.cards.create(NewCard(title=title, board="livre")).id
        kids = livre.cards.split(str(mother), Split(cards=[SubCard(title="Fille"), SubCard(title="Sœur")]))
        for kid in kids:
            livre.cards.set(str(kid.id), Change.to_state("done"))
        if state != "build":
            livre.cards.set(str(mother), Change.to_state(state))
        made[mother] = [k.id for k in kids]
    open_, closed, won = made
    shown = livre.cards.reads.delivered("livre")
    assert {c.id: c.parent for c in shown.cards if c.parent} == {k: m for m, ks in made.items() for k in ks}
    assert {(p.id, p.title, p.state_label, p.outcome) for p in shown.parents} == {
        (open_, "Mère ouverte", "En cours", ""),
        (closed, "Mère close", "Close", "failure"),
    }
    assert won in {c.id for c in shown.cards}


def test_a_delivered_card_says_what_it_cost_its_sub_cards_included(livre):
    livre.at = at(1)
    mother = livre.cards.create(NewCard(title="Mère", board="livre")).id
    kid, _ = livre.cards.split(str(mother), Split(cards=[SubCard(title="Fille"), SubCard(title="Sœur")]))
    for n, cost in ((mother, 1.0), (kid.id, 0.5)):
        livre.agent.finish(livre.sessions.get(f"card-{n}").runs[0].id, cost=cost)
    livre.sessions.sweep()
    livre.cards.set(str(kid.id), Change.to_state("done"))
    assert {c.id: c.cost_usd for c in livre.cards.reads.delivered("livre").cards} == {kid.id: 0.5}
    alone = card(livre, 2)
    assert {c.id: c.cost_usd for c in livre.cards.reads.delivered("livre").cards} == {kid.id: 0.5, alone: 0.0}


def test_an_unknown_board_is_not_found(livre):
    with pytest.raises(DomainError) as e:
        livre.cards.reads.delivered("nope")
    assert e.value.kind == Kind.NOT_FOUND

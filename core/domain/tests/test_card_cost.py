"""What a card cost and how that splits (`Cards.cost`): by who worked, by model and by phase, each adding up to one total; the
delegations below its handler one line per agent delegated to; what belongs to no card never imputed to it. Through the
interface, on an in-memory ledger; the handler is the session `card-<n>`, the delegations are made up on its assignment."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.card import Change, NewCard, Split, SubCard
from debussy.card import model as d
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Coûts"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""


def spend(depth, agent, cost):
    return d.Spend(depth, agent, cost)


def test_the_handler_the_delegations_and_the_hand_are_told_apart_a_line_for_each_agent_delegated_to():
    rows = d.interveners(
        [
            spend(1, "satie", 1.0),
            spend(0, "card-handler", 4.0),
            spend(2, "poulenc", 0.5),
            spend(1, "satie", 0.5),
            spend(None, "", 0.25),
        ]
    )
    assert [(r.part, r.agent, r.count, r.cost) for r in rows] == [
        ("handler", "card-handler", 1, 4.0),
        ("delegation", "satie", 2, 1.5),
        ("delegation", "poulenc", 1, 0.5),
        ("direct", "", 1, 0.25),
    ]
    assert d.interveners([]) == []


@pytest.fixture
def card(world):
    """Card 1: its handler's run cost 4 (opus served 3, sonnet 1), and `ravel` delegated 1 then `satie` 0.5 and 0.25."""
    world.define("costs", BOARD)
    world.at = "2026-11-08T10:00:00Z"
    n = world.cards.create(NewCard(title="Une carte", board="costs")).id
    run = world.sessions.get(f"card-{n}").runs[0].id
    world.agent.served(run, "claude-opus-5-5", 3.0)
    world.agent.served(run, "claude-sonnet-5-5", 1.0)
    world.agent.finish(run, cost=4.0)
    world.sessions.sweep()
    owner = world.assignments.list(owner=f"card:{n}").assignments[0].key
    world.delegated = {}
    for name, role, cost in (("rev-1", "ravel", 1.0), ("rev-2", "satie", 0.5), ("rev-3", "satie", 0.25)):
        told = world.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=role, owner=owner, cwd="/w")))
        world.agent.finish(told.run, cost=cost)
        world.sessions.sweep()
    return n


def test_a_card_splits_its_cost_by_who_worked_one_line_per_agent_delegated_to(world, card):
    got = world.cards.cost(str(card))
    assert [(p.part, p.agent, p.count, p.cost_usd) for p in got.parts] == [
        ("handler", "card-handler", 1, 4.0),
        ("delegation", "ravel", 1, 1.0),
        ("delegation", "satie", 2, 0.75),
    ]
    assert got.total_usd == pytest.approx(5.75)


def test_the_three_splits_add_up_to_the_total_and_the_handlers_share_is_the_cards_activity(world, card):
    got = world.cards.cost(str(card))
    assert sum(m.cost_usd for m in got.models) == pytest.approx(got.total_usd)
    assert sum(f.cost_usd for f in got.families) == pytest.approx(got.total_usd)
    assert sum(p.cost_usd for p in got.phases) == pytest.approx(got.total_usd)
    assert got.parts[0].cost_usd == 4.0  # the handler's share: the activity's cost is the card's, delegations in
    assert world.cards.timeline(str(card)).cost_usd == pytest.approx(got.total_usd)


def test_by_model_the_served_one_first_then_the_asked_for_estimated_and_grouped_in_families(world, card):
    got = world.cards.cost(str(card))
    assert [(m.model, m.family, m.cost_usd, m.estimated) for m in got.models] == [
        ("claude-opus-5-5", "opus", 3.0, False),  # what the run says it served
        ("sonnet", "sonnet", 1.75, True),  # the delegations' runs said nothing: the model their sessions asked for stands in
        ("claude-sonnet-5-5", "sonnet", 1.0, False),
    ]
    assert [(f.family, f.cost_usd, f.estimated) for f in got.families] == [("opus", 3.0, False), ("sonnet", 2.75, True)]


def test_by_phase_it_reads_the_timeline_it_does_not_compute_it_again(world, card):
    world.at = "2026-11-08T10:30:00Z"
    got = world.cards.cost(str(card))
    told = world.cards.timeline(str(card))
    assert [(p.state, p.label, p.cost_usd) for p in got.phases] == [(p.state, p.label, p.cost_usd) for p in told.phases]


def test_what_is_owned_by_another_card_or_by_no_card_is_never_imputed(world, card):
    world.cards.create(NewCard(title="Deux", board="costs"))
    world.agent.finish(world.sessions.get("card-2").runs[0].id, cost=9.0)
    world.sessions.sweep()
    free = world.sessions.tell(Tell(name="libre", text="x", start=Start(cwd="/w")))
    world.agent.finish(free.run, cost=7.0)
    world.sessions.sweep()
    assert world.cards.cost("1").total_usd == pytest.approx(5.75)
    assert world.cards.cost("2").total_usd == pytest.approx(9.0)


def test_a_session_given_to_the_card_by_hand_is_a_part_of_its_own(world, card):
    helper = world.sessions.tell(Tell(name="aide", text="x", start=Start(owner=f"card:{card}", cwd="/w")))
    world.agent.finish(helper.run, cost=2.0)
    world.sessions.sweep()
    got = world.cards.cost(str(card))
    assert [(p.part, p.agent, p.count, p.cost_usd) for p in got.parts][-1] == ("direct", "", 1, 2.0)
    assert got.total_usd == pytest.approx(7.75)
    assert sum(m.cost_usd for m in got.models) == pytest.approx(got.total_usd)


def test_a_card_with_no_cost_says_zeros(world):
    world.define("costs", BOARD)
    world.cards.create(NewCard(title="Une carte", board="costs"))
    got = world.cards.cost("1")
    assert got.total_usd == 0 and [(p.part, p.cost_usd) for p in got.parts] == [("handler", 0.0)]
    assert got.models == [] and got.families == []
    assert world.cards.cost("1").card == 1


def test_runs_that_say_the_cumulative_are_added_once_by_the_card_its_parts_models_and_phases(world):
    """The handler's three runs and a delegation's two each cost what they added to their session's cumulative: the card's cost
    is the last cumulative of each session, never a cumulative added again."""
    world.define("costs", BOARD)
    world.at = "2026-11-08T10:00:00Z"
    n = world.cards.create(NewCard(title="Une carte", board="costs")).id
    name = f"card-{n}"
    for i, cost in enumerate((1.0, 1.5, 0.5)):
        run = world.sessions.get(name).runs[0].id if i == 0 else world.sessions.tell(Tell(name=name, text="x")).run
        world.agent.served(run, "claude-opus-5-5", cost)
        world.agent.finish(run, cost=cost)
        world.sessions.sweep()  # the handler's runs read 1.0, 2.5 and 3.0 in the stream
    owner = world.assignments.list(owner=f"card:{n}").assignments[0].key
    told = world.assignments.tell(AssignmentTell(name="rev", text="x", birth=Birth(role="ravel", owner=owner, cwd="/w")))
    world.agent.finish(told.run, cost=0.6)
    world.sessions.sweep()
    again = world.assignments.tell(AssignmentTell(name="rev", text="encore"))
    world.agent.finish(again.run, cost=0.4)
    world.sessions.sweep()
    got = world.cards.cost(str(n))
    assert [(p.part, p.agent, p.count, p.cost_usd) for p in got.parts] == [
        ("handler", "card-handler", 1, 3.0),
        ("delegation", "ravel", 1, 1.0),
    ]
    assert got.total_usd == pytest.approx(4.0)
    assert sum(m.cost_usd for m in got.models) == pytest.approx(4.0)
    assert sum(p.cost_usd for p in got.phases) == pytest.approx(4.0)
    handler = world.sessions.get(name).session
    assert handler.cost_usd == handler.tree_cost_usd == pytest.approx(3.0)  # the tree is the sum of its sessions' own costs


def test_a_card_costs_the_same_in_its_activity_its_stats_and_its_cost(world, card):
    helper = world.sessions.tell(Tell(name="aide", text="x", start=Start(owner=f"card:{card}", cwd="/w")))
    world.agent.finish(helper.run, cost=2.0)
    world.sessions.sweep()
    total = world.cards.cost(str(card)).total_usd  # the handler 4, a delegation 1.75, a session by hand 2
    assert total == pytest.approx(7.75)
    assert world.cards.get(str(card)).activity.cost_usd == pytest.approx(total)
    assert world.cards.reads.on_board("costs").columns[0].states[0].cards[0].activity.cost_usd == pytest.approx(total)
    world.cards.set(str(card), Change.to_state("done"))
    assert world.cards.reads.stats("costs").budget_per_card_usd == pytest.approx(total)


@pytest.fixture
def mother(world, card):
    """Card 1 (cost 5.75) cut into cards 2 and 3, whose handlers cost 1 and 2.5; card 4 is another's, 9."""
    world.cards.split(str(card), Split(cards=[SubCard(title="A"), SubCard(title="B")]))
    for n, cost in ((2, 1.0), (3, 2.5)):
        run = world.sessions.get(f"card-{n}").runs[0].id
        world.agent.served(run, "claude-opus-5-5", cost)
        world.agent.finish(run, cost=cost)
        world.sessions.sweep()
    world.cards.create(NewCard(title="Autre", board="costs"))
    world.agent.finish(world.sessions.get("card-4").runs[0].id, cost=9.0)
    world.sessions.sweep()
    return card


def test_a_mother_costs_its_sub_cards_too(world, mother):
    got = world.cards.cost(str(mother))
    assert [(p.part, p.agent, p.count, p.cost_usd) for p in got.parts][-1] == ("sub-cards", "", 2, 3.5)
    assert got.total_usd == pytest.approx(9.25)
    assert world.cards.get(str(mother)).activity.cost_usd == pytest.approx(9.25)
    assert world.cards.cost("2").total_usd == pytest.approx(1.0)  # a sub-card costs its own work
    assert world.cards.get("2").activity.cost_usd == pytest.approx(1.0)
    assert world.cards.timeline(str(mother)).cost_usd == pytest.approx(5.75)  # its own work: not aligned with its cost


def test_a_mother_s_parts_models_and_families_add_up_to_its_total(world, mother):
    got = world.cards.cost(str(mother))
    assert sum(p.cost_usd for p in got.parts) == pytest.approx(got.total_usd)
    assert sum(m.cost_usd for m in got.models) == pytest.approx(got.total_usd)
    assert sum(f.cost_usd for f in got.families) == pytest.approx(got.total_usd)
    assert sum(p.cost_usd for p in got.phases) == pytest.approx(5.75)  # the phases are its own work


def test_a_board_s_cost_counts_each_run_once(world, mother):
    world.at = "2026-11-08T11:00:00Z"
    got = world.cards.reads.stats("costs")
    assert got.cost_usd == pytest.approx(5.75 + 3.5 + 9.0)  # the sum of the runs, not of the cards' costs: no sub-card twice
    assert got.cost_7d_usd == pytest.approx(got.cost_usd)

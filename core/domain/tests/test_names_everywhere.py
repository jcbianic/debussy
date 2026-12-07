"""A party is shown by its id and its name, whatever the view (ADR 0076): an id is what a command takes, the name is what a person reads,
and renaming changes the name alone. The board and the agent are named by the views of Board, Card and Agent."""

import pytest
from pydantic import BaseModel

from conftest import write_agent
from debussy.agent import AssignmentTell, Birth
from debussy.card import Change, NewCard

TWO = '[board]\nname = "Deux"\nsteward = "ravel"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'
CARD = '[[types]]\nid = "carte"\nhandler = "lucie"\n[watch]\nsteward = "faure"\nstalled = "30m"\n'


def persona(world, id, name):
    write_agent(world.folder.parent / "agents", id, persona=f'name = "{name}"\n' if name else None)


def test_an_assignment_names_the_agent_it_plays_and_renaming_the_persona_changes_the_name_alone(world):
    persona(world, "lead", "Lena")
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    a = world.assignments.get("lead-7").assignment
    assert (a.role, a.role_name) == ("lead", "Lena")
    persona(world, "lead", "Léa")
    b = world.assignments.get("lead-7").assignment
    assert (b.key, b.role, b.role_name) == (a.key, "lead", "Léa")
    assert [x.role_name for x in world.assignments.list().assignments] == ["Léa"]


def test_an_agent_with_no_cast_line_is_named_by_its_id(world):
    persona(world, "lead", "")
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    assert world.assignments.get("lead-7").assignment.role_name == "lead"


def test_a_card_names_its_board_and_renaming_the_board_changes_the_name_alone(world):
    world.define("b", TWO + '[[types]]\nid = "carte"\n')
    world.cards.create(NewCard(title="T", board="b"))
    assert [(c.board, c.board_name) for c in world.cards.list().cards] == [("b", "Deux")]
    world.define("b", (TWO + '[[types]]\nid = "carte"\n').replace("Deux", "Trois"))
    card = world.cards.get("1")
    assert (card.card.board, card.card.board_name, card.board_name) == ("b", "Trois", "Trois")
    assert world.cards.create(NewCard(title="Libre")).board_name == ""


def test_the_holders_of_a_post_are_named(world):
    persona(world, "ravel", "Ravel")
    persona(world, "faure", "Fauré")
    world.define("b", TWO + CARD)
    b = world.boards.get("b").board
    assert (b.steward.agent, b.steward.agent_name) == ("ravel", "Ravel")
    assert (b.watch.steward.agent, b.watch.steward.agent_name) == ("faure", "Fauré")
    assert (b.types[0].handler.agent, b.types[0].handler.agent_name) == ("lucie", "lucie")  # no persona: its id


def test_every_view_a_listing_of_boards_or_agents_shows_carries_the_name_beside_the_id():
    from debussy.agent import AssignmentView
    from debussy.board import BoardView, Recruit, Recruitable
    from debussy.card import CardView

    shown: dict[type[BaseModel], list[tuple[str, str]]] = {
        CardView: [("board", "board_name")],
        AssignmentView: [("role", "role_name"), ("owner", "owner_name")],
        Recruit: [("agent", "agent_name")],
        Recruitable: [("agent", "agent_name")],
        BoardView: [("id", "name")],
    }
    assert [m.__name__ for m, pairs in shown.items() if any(not set(f) <= set(m.model_fields) for f in pairs)] == []


def test_a_card_and_a_board_name_their_assignments_in_list_get_and_the_agents_page_and_renaming_changes_the_name_alone(world):
    persona(world, "lead", "Lena")
    world.define("b", TWO + '[[types]]\nid = "carte"\n')
    world.cards.create(NewCard(title="Première", board="b"))
    world.assignments.tell(AssignmentTell(name="on-card", text="x", birth=Birth(role="lead", owner="card:1")))
    world.assignments.tell(AssignmentTell(name="on-board", text="x", birth=Birth(role="lead", owner="board:b")))

    def seen():
        listed = {a.name: (a.owner, a.owner_name) for a in world.assignments.list().assignments}
        got = {n: world.assignments.get(n).assignment for n in listed}
        page = {a.name: (a.owner, a.owner_name) for a in world.assignments.agent_assignments("lead").assignments}
        assert listed == {n: (a.owner, a.owner_name) for n, a in got.items()} == page
        return listed

    assert seen() == {"on-card": ("card:1", "Première"), "on-board": ("board:b", "Deux")}
    world.cards.set("1", Change.titled("Seconde"))
    assert seen() == {"on-card": ("card:1", "Seconde"), "on-board": ("board:b", "Deux")}


@pytest.mark.proves("393:C10")
def test_every_view_that_lists_agents_for_a_person_carries_their_title_and_description():
    from typing import get_args

    from debussy.agent import AgentCosts, AgentDelegations, AgentLink, AgentListing, AgentPersona
    from debussy.board import Checked, Recruit, Recruitable
    from debussy.plan import PlanRecruit

    def item(model: object, field: str) -> type[BaseModel]:  # the view a list field holds, when the package does not export it
        assert isinstance(model, type) and issubclass(model, BaseModel)
        held: type[BaseModel] = get_args(model.model_fields[field].annotation)[0]
        return held

    views: list[type[BaseModel]] = [
        item(AgentListing, "agents"),  # `AgentView`
        AgentPersona,
        Recruit,
        Recruitable,
        PlanRecruit,
        item(Checked.model_fields["workflow"].annotation, "agents"),  # `WorkflowAgent`
        item(AgentDelegations, "partners"),  # `DelegationPartner`
        item(AgentCosts, "delegations"),  # `DelegatedCosts`
        AgentLink,
    ]  # each ticket of card 393 adds its views here
    assert [m.__name__ for m in views if not {"title", "description"} <= set(m.model_fields)] == []

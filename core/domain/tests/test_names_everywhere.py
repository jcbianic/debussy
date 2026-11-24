"""A party is shown by its id and its name, whatever the view (ADR 0076): an id is what a command takes, the name is what a person reads,
and renaming changes the name alone. The board and the agent are named by the views of Board, Card and Agent."""

from pydantic import BaseModel

from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard

TWO = '[board]\nname = "Deux"\nsteward = "ravel"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'
CARD = '[[types]]\nid = "carte"\nhandler = "lucie"\n[watch]\nsteward = "faure"\nstalled = "30m"\n'


def persona(world, id, name):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(f'[persona]\nname = "{name}"\n' if name else "")


def test_an_assignment_names_the_agent_it_plays_and_renaming_the_persona_changes_the_name_alone(world):
    persona(world, "lead", "Lena")
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    a = world.assignments.get("lead-7").assignment
    assert (a.role, a.role_name) == ("lead", "Lena")
    persona(world, "lead", "Léa")
    b = world.assignments.get("lead-7").assignment
    assert (b.key, b.role, b.role_name) == (a.key, "lead", "Léa")
    assert [x.role_name for x in world.assignments.list().assignments] == ["Léa"]


def test_an_agent_without_persona_is_named_by_its_id(world):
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
    assert [(h.agent, h.agent_name) for h in b.steward.agents] == [("ravel", "Ravel")]
    assert [(h.agent, h.agent_name) for h in b.watch.steward.agents] == [("faure", "Fauré")]
    assert [(h.agent, h.agent_name) for h in b.types[0].handler.agents] == [("lucie", "lucie")]  # no persona: its id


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
    world.cards.rename("1", "Seconde")
    assert seen() == {"on-card": ("card:1", "Seconde"), "on-board": ("board:b", "Deux")}

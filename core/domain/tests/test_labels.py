"""How a person reads a session (card 87, 87b-1): `<agent> · <what it holds> · <where>`, worked out by Agent from what its assignment
kept (its agent, its thread, its owner), served by Session in `names` and `SessionView.label`. The name stays the address."""

from debussy.agent import AssignmentTell, Birth, NewAgent
from debussy.kernel.caller import DIRECTOR
from debussy.session import Start, Tell


def agent(world, persona):
    id = world.assignments.create(NewAgent(name="x"), DIRECTOR).id
    (world.folder.parent / "agents" / f"{id}.toml").write_text(f'[persona]\nname = "{persona}"\n')
    return id


def born(world, role, owner, thread, name):
    world.assignments.tell(AssignmentTell(name=name, text="bonjour", birth=Birth(role=role, owner=owner, thread=thread)))
    return world.assignments.get(name).assignment.current


def test_a_stage_steward_reads_its_agent_what_it_holds_and_its_board(world):
    board = world.add_board("landing-board", "landing", "done", name="Debussy")
    verdi = agent(world, "Verdi")
    s = born(world, verdi, f"board:{board.id}", "stage:landing", "stage-x-landing")
    expected = "Verdi · steward d'étape landing · Debussy"
    assert world.sessions.names([s.id]) == {s.id: expected}
    assert world.sessions.get(s.id).session.label == expected
    assert world.sessions.get(s.id).session.name == s.name == "stage-x-landing"


def test_the_label_follows_a_rename_of_the_board_or_the_persona_and_the_name_does_not_move(world):
    board = world.add_board("lb", "landing", "done", name="Debussy")
    verdi = agent(world, "Verdi")
    s = born(world, verdi, f"board:{board.id}", "stage:landing", "stage-lb-landing")
    (world.folder.parent / "agents" / f"{verdi}.toml").write_text('[persona]\nname = "Satie"\n')
    world.define(
        "lb",
        '[board]\nname = "Atelier"\n' + '[[states]]\nid = "landing"\n[[states]]\nid = "done"\n[[types]]\nid = "card"\nlabel = "Carte"\n',
    )
    assert world.sessions.names([s.id])[s.id] == "Satie · steward d'étape landing · Atelier"
    assert world.sessions.get(s.id).session.name == "stage-lb-landing"


def test_a_conversation_and_a_talk_about_another_agent_read_by_agent_names(world):
    verdi, rameau = agent(world, "Verdi"), agent(world, "Rameau")
    talk = born(world, verdi, "director", "talk", "talk-1")
    about = born(world, rameau, "director", f"about:{verdi}", "about-1")
    assert world.sessions.names([talk.id, about.id]) == {talk.id: "Verdi · conversation", about.id: "Rameau · à propos de Verdi"}


def test_a_delegation_reads_for_the_agent_of_its_owner_and_an_unknown_thread_says_nothing(world):
    verdi, rameau = agent(world, "Verdi"), agent(world, "Rameau")
    born(world, verdi, "director", "", "boss")
    sub = born(world, rameau, world.assignments.get("boss").assignment.key, "mystery", "sub")
    assert world.sessions.names([sub.id])[sub.id] == "Rameau · pour Verdi"


def test_a_session_of_the_director_keeps_its_name(world):
    world.sessions.tell(Tell(name="demo", text="bonjour", start=Start(cwd=".")), DIRECTOR)
    s = world.sessions.get("demo").session
    assert (s.label, world.sessions.names([s.id])) == ("demo", {s.id: "demo"})


def test_an_assignment_is_shown_by_its_label_and_keeps_its_key(world):
    """Agent: `AssignmentView.label` is its sessions' label; key and name stay the address (87b-2)."""
    board = world.add_board("lc", "landing", "done", name="Debussy")
    verdi = agent(world, "Verdi")
    born(world, verdi, f"board:{board.id}", "stage:landing", "stage-lc-landing")
    a = world.assignments.get("stage-lc-landing").assignment
    assert (a.label, a.name, a.key.startswith("assignment:")) == ("Verdi · steward d'étape landing · Debussy", "stage-lc-landing", True)


def test_a_node_of_a_tree_carries_its_label_and_keeps_its_name(world):
    """Session: `TreeNode.label` is what a person reads, `name` the address (87b-3)."""
    board = world.add_board("lt", "landing", "done", name="Debussy")
    verdi = agent(world, "Verdi")
    s = born(world, verdi, f"board:{board.id}", "stage:landing", "stage-lt-landing")
    node = world.sessions.tree(s.id).sessions[0]
    assert (node.label, node.name) == ("Verdi · steward d'étape landing · Debussy", "stage-lt-landing")

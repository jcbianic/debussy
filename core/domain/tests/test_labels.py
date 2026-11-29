"""How a person reads a session (card 87, 87b-1): `<agent> · <what it holds> · <where>`, worked out by Agent from what its assignment
kept (its agent, its thread, its owner), served by Session in `names` and `SessionView.label`. The name stays the address."""

from debussy.agent import AgentEdit, AssignmentTell, Birth, NewAgent
from debussy.kernel.caller import DIRECTOR
from debussy.session import Start, Tell


def agent(world, persona):
    id = world.assignments.create(NewAgent(name="x"), DIRECTOR).id
    world.assignments.edit(id, AgentEdit(persona=""), DIRECTOR)
    world.assignments.edit(id, AgentEdit(persona=world.assignments.personas.write("", persona, "", "", DIRECTOR).word), DIRECTOR)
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
    world.assignments.personas.write("verdi", "Satie", "", "", DIRECTOR)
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


# Non-regression of `Assignments.labels` (card 148): the same dictionary whatever the way the missions are read.


def test_labels_leaves_out_what_is_not_a_known_mission(world):
    verdi = agent(world, "Verdi")
    s = born(world, verdi, "director", "talk", "talk-1")
    key = world.assignments.get("talk-1").assignment.key
    asked = ["assignment:999", "session:12", "director", "assignment:abc", "assignment:", key]
    assert world.assignments.labels(asked) == {key: "Verdi · conversation"}
    assert s is not None
    assert world.assignments.labels(["assignment:999", "assignment:abc", "session:1"]) == {}


def test_labels_gives_one_entry_for_a_repeated_owner_and_says_where_a_mission_sits_asking_places_once(world, monkeypatch):
    board = world.add_board("lp", "landing", "done", name="Debussy")
    verdi = agent(world, "Verdi")
    born(world, verdi, f"board:{board.id}", "stage:landing", "stage-lp-landing")
    born(world, verdi, f"board:{board.id}", "steward", "steward-lp")
    keys = [world.assignments.get(n).assignment.key for n in ("stage-lp-landing", "steward-lp")]
    asked: list[list[str]] = []
    real = world.assignments._places

    def spy(owners):
        asked.append(list(owners))
        return real(owners)

    monkeypatch.setattr(world.assignments, "_places", spy)
    got = world.assignments.labels([keys[0], keys[1], keys[0]])
    assert got == {keys[0]: "Verdi · steward d'étape landing · Debussy", keys[1]: "Verdi · steward · Debussy"}
    assert len(asked) == 1


def test_labels_of_a_delegation_says_for_the_owner_agent_and_nothing_when_the_parent_is_missing(world):
    verdi, rameau = agent(world, "Verdi"), agent(world, "Rameau")
    born(world, verdi, "director", "", "boss")
    boss = world.assignments.get("boss").assignment.key
    born(world, rameau, boss, "", "sub")
    born(world, verdi, "director", "", "gone")
    gone = world.assignments.get("gone").assignment.key
    born(world, rameau, gone, "", "orphan")
    born(world, rameau, "director", "", "odd")
    keys = {n: world.assignments.get(n).assignment.key for n in ("boss", "sub", "orphan", "odd")}
    with world.ledger.transaction():  # the parent is no longer there (and one reference is not a number)
        world.ledger.db.execute("PRAGMA foreign_keys = OFF")
        world.ledger.db.execute("DELETE FROM assignments WHERE id = ?", (int(gone.removeprefix("assignment:")),))
        world.ledger.db.execute("UPDATE assignments SET owner_kind = 'assignment', owner_ref = 'abc' WHERE name = 'odd'")
    got = world.assignments.labels(list(keys.values()))
    assert got == {
        keys["boss"]: "Verdi",
        keys["sub"]: "Rameau · pour Verdi",
        keys["orphan"]: "Rameau",
        keys["odd"]: "Rameau",
    }


def test_labels_names_the_agent_a_talk_is_about(world):
    verdi, rameau = agent(world, "Verdi"), agent(world, "Rameau")
    born(world, rameau, "director", f"about:{verdi}", "about-1")
    key = world.assignments.get("about-1").assignment.key
    assert world.assignments.labels([key]) == {key: "Rameau · à propos de Verdi"}


def test_labels_asked_from_within_its_own_calculation_answers_nothing(world, monkeypatch):
    board = world.add_board("lr", "landing", "done", name="Debussy")
    verdi = agent(world, "Verdi")
    born(world, verdi, f"board:{board.id}", "stage:landing", "stage-lr-landing")
    key = world.assignments.get("stage-lr-landing").assignment.key
    inner: list[dict[str, str]] = []
    real = world.assignments._places

    def reentrant(owners):
        inner.append(world.assignments.labels([key]))
        return real(owners)

    monkeypatch.setattr(world.assignments, "_places", reentrant)
    assert world.assignments.labels([key]) == {key: "Verdi · steward d'étape landing · Debussy"}
    assert inner == [{}]


def test_labels_reads_assignments_at_most_twice_whatever_the_number_of_owners(world):
    verdi, rameau = agent(world, "Verdi"), agent(world, "Rameau")
    keys: list[str] = []
    for i in range(100):
        born(world, verdi, "director", "", f"boss-{i}")
        boss = world.assignments.get(f"boss-{i}").assignment.key
        born(world, rameau, boss, "", f"sub-{i}")
        keys += [world.assignments.get(f"sub-{i}").assignment.key, boss]

    def reads(n: int) -> int:
        sent: list[str] = []
        world.ledger.db.set_trace_callback(sent.append)
        try:
            got = world.assignments.labels(keys[:n])
        finally:
            world.ledger.db.set_trace_callback(None)
        assert len(got) == n
        return sum(1 for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH")) and "assignments" in s)

    counts = [reads(n) for n in (1, 10, 100)]
    assert counts[0] <= 2 and len(set(counts)) == 1

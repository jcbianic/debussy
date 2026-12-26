"""How a person reads a session (card 87, 87b-1): `<agent> · <what it holds> · <where>`, worked out by Agent from what its assignment
kept (its agent, its thread, its owner), served by Session in `names` and `SessionView.label`. The name stays the address."""

from conftest import stamped
from debussy.agent import AgentEdit, AssignmentTell, Birth, NewAgent
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR, Called
from debussy.session import Start, Tell


def agent(world, persona):
    id = world.assignments.create(NewAgent(name="x"), DIRECTOR).id
    world.assignments.edit(id, AgentEdit(persona=""), DIRECTOR)
    world.assignments.edit(id, AgentEdit(persona=world.library.personas.write("", persona, "", "", DIRECTOR).word), DIRECTOR)
    return id


def born(world, role, owner, thread, name):
    world.assignments.tell(AssignmentTell(name=name, text="bonjour", birth=Birth(role=role, owner=owner, thread=thread)))
    return world.assignments.get(name).assignment.current


def said(world, owners):
    """The label of what each of these owners holds, by owner."""
    return {o: c.label for o, c in world.assignments.chains.labels(owners).items()}


def test_a_stage_steward_reads_its_agent_what_it_holds_and_its_board(world):
    world.add_board("landing-board", "landing", "done", name="Debussy")
    board = world.boards.get("landing-board").board
    verdi = agent(world, "Verdi")
    s = born(world, verdi, f"board:{board.id}", "stage:landing", "stage-x-landing")
    expected = "Verdi · steward d'étape landing · Debussy"
    assert world.sessions.names([s.id]) == {s.id: expected}
    assert world.sessions.get(s.id).session.label == expected
    assert world.sessions.get(s.id).session.name == s.name == "stage-x-landing"


def test_the_label_follows_a_rename_of_the_board_or_the_persona_and_the_name_does_not_move(world):
    world.add_board("lb", "landing", "done", name="Debussy")
    board = world.boards.get("lb").board
    verdi = agent(world, "Verdi")
    s = born(world, verdi, f"board:{board.id}", "stage:landing", "stage-lb-landing")
    world.library.personas.write("verdi", "Satie", "", "", DIRECTOR)
    stamped(world.folder.parent / "personas")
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


def test_a_delegation_reads_by_what_it_was_asked_never_for_whom_and_an_unknown_thread_says_nothing(world):
    verdi, rameau = agent(world, "Verdi"), agent(world, "Rameau")
    born(world, verdi, "director", "", "boss")
    sub = born(world, rameau, world.assignments.get("boss").assignment.key, "mystery", "sub")
    assert world.sessions.names([sub.id])[sub.id] == "Rameau"  # born with no title: nothing more to say of it
    shown = world.sessions.get(sub.id).session
    assert (shown.agent_name, shown.for_name, shown.place, shown.place_name) == ("Rameau", "Verdi", "director", "")


def test_a_session_of_the_director_keeps_its_name(world):
    world.sessions.tell(Tell(name="demo", text="bonjour", start=Start(cwd=".")), DIRECTOR)
    s = world.sessions.get("demo").session
    assert (s.label, world.sessions.names([s.id])) == ("demo", {s.id: "demo"})


def test_an_assignment_is_shown_by_its_label_and_keeps_its_key(world):
    """Agent: `AssignmentView.label` is its sessions' label; key and name stay the address (87b-2)."""
    world.add_board("lc", "landing", "done", name="Debussy")
    board = world.boards.get("lc").board
    verdi = agent(world, "Verdi")
    born(world, verdi, f"board:{board.id}", "stage:landing", "stage-lc-landing")
    a = world.assignments.get("stage-lc-landing").assignment
    assert (a.label, a.name, a.key.startswith("assignment:")) == ("Verdi · steward d'étape landing · Debussy", "stage-lc-landing", True)


def test_a_node_of_a_tree_carries_its_label_and_keeps_its_name(world):
    """Session: `TreeNode.label` is what a person reads, `name` the address (87b-3)."""
    world.add_board("lt", "landing", "done", name="Debussy")
    board = world.boards.get("lt").board
    verdi = agent(world, "Verdi")
    s = born(world, verdi, f"board:{board.id}", "stage:landing", "stage-lt-landing")
    node = world.sessions.tree(s.id).sessions[0]
    assert (node.label, node.name) == ("Verdi · steward d'étape landing · Debussy", "stage-lt-landing")


def test_a_delegation_says_the_card_it_works_for_whatever_the_depth_and_who_asked_it_apart(world):
    """UX 81, 82: what a delegation works for climbs through its mother missions; the edges word « pour {name} »."""
    world.add_board("ld", "framing", "done", name="Boutique")
    verdi, rameau, satie = agent(world, "Verdi"), agent(world, "Rameau"), agent(world, "Satie")
    n = world.cards.create(NewCard(title="Panier", board="ld")).id
    top = born(world, verdi, f"card:{n}", "", "top")
    sub = born(world, rameau, world.assignments.get("top").assignment.key, "", "sub")
    deep = born(world, satie, world.assignments.get("sub").assignment.key, "", "deep")
    assert world.sessions.names([top.id, sub.id, deep.id]) == {
        top.id: "Verdi · Panier",
        sub.id: f"Rameau · #{n} Panier",
        deep.id: f"Satie · #{n} Panier",
    }
    key = world.assignments.get("deep").assignment.key
    assert world.assignments.chains.labels([key]) == {key: Called(f"Satie · #{n} Panier", "Satie", "Rameau", f"card:{n}", "Panier")}
    shown = {s.name: (s.for_name, s.place, s.place_name) for s in world.sessions.find(archived=None)}
    assert shown["top"] == ("", f"card:{n}", "Panier") and shown["deep"] == ("Rameau", f"card:{n}", "Panier")
    assert {s.name for s in world.sessions.list(query="panier", archived=None).sessions} == {
        "top",
        "sub",
        "deep",
    }  # a search finds what is read
    assert {s.name for s in world.sessions.list(query="satie", archived=None).sessions} == {"deep"}
    assert world.sessions.list(query="rameau", archived=None).total == 2
    missions = {a.name: (a.place, a.place_name) for a in world.assignments.list().assignments}
    assert missions == {"top": ("", ""), "sub": (f"card:{n}", "Panier"), "deep": (f"card:{n}", "Panier")}


def test_a_stage_stewards_mission_carries_the_label_of_the_state_it_keeps(world):
    world.define(
        "ls",
        '[board]\nname = "Boutique"\n[[states]]\nid = "landing"\nlabel = "Atterrissage"\n[[states]]\nid = "done"\nend = "success"\n[[types]]\nid = "card"\nlabel = "Carte"\n',
    )
    verdi = agent(world, "Verdi")
    born(world, verdi, "board:ls", "stage:landing", "kept")
    born(world, verdi, "board:ls", "stage:gone", "gone")
    found = {a.name: (a.owner_name, a.thread_name) for a in world.assignments.list().assignments}
    assert found == {"kept": ("Boutique", "Atterrissage"), "gone": ("Boutique", "")}


# Non-regression of `Chains.labels`: the same dictionary whatever the way the missions are read.


def test_labels_leaves_out_what_is_not_a_known_mission(world):
    verdi = agent(world, "Verdi")
    s = born(world, verdi, "director", "talk", "talk-1")
    key = world.assignments.get("talk-1").assignment.key
    asked = ["assignment:999", "session:12", "director", "assignment:abc", "assignment:", key]
    assert said(world, asked) == {key: "Verdi · conversation"}
    assert s is not None
    assert said(world, ["assignment:999", "assignment:abc", "session:1"]) == {}


def test_labels_gives_one_entry_for_a_repeated_owner_and_says_where_a_mission_sits_asking_places_once(world, monkeypatch):
    world.add_board("lp", "landing", "done", name="Debussy")
    board = world.boards.get("lp").board
    verdi = agent(world, "Verdi")
    born(world, verdi, f"board:{board.id}", "stage:landing", "stage-lp-landing")
    born(world, verdi, f"board:{board.id}", "steward", "steward-lp")
    keys = [world.assignments.get(n).assignment.key for n in ("stage-lp-landing", "steward-lp")]
    asked: list[list[str]] = []
    real = world.assignments.chains._places

    def spy(owners):
        asked.append(list(owners))
        return real(owners)

    monkeypatch.setattr(world.assignments.chains, "_places", spy)
    got = said(world, [keys[0], keys[1], keys[0]])
    assert got == {keys[0]: "Verdi · steward d'étape landing · Debussy", keys[1]: "Verdi · steward · Debussy"}
    assert len(asked) == 1


def test_labels_of_a_delegation_says_no_owner_and_does_without_a_parent_that_is_missing(world):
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
    got = said(world, list(keys.values()))
    assert got == {
        keys["boss"]: "Verdi",
        keys["sub"]: "Rameau",
        keys["orphan"]: "Rameau",
        keys["odd"]: "Rameau",
    }


def test_labels_names_the_agent_a_talk_is_about(world):
    verdi, rameau = agent(world, "Verdi"), agent(world, "Rameau")
    born(world, rameau, "director", f"about:{verdi}", "about-1")
    key = world.assignments.get("about-1").assignment.key
    assert said(world, [key]) == {key: "Rameau · à propos de Verdi"}


def test_labels_asked_from_within_its_own_calculation_answers_nothing(world, monkeypatch):
    world.add_board("lr", "landing", "done", name="Debussy")
    board = world.boards.get("lr").board
    verdi = agent(world, "Verdi")
    born(world, verdi, f"board:{board.id}", "stage:landing", "stage-lr-landing")
    key = world.assignments.get("stage-lr-landing").assignment.key
    inner: list[dict[str, str]] = []
    real = world.assignments.chains._places

    def reentrant(owners):
        inner.append(said(world, [key]))
        return real(owners)

    monkeypatch.setattr(world.assignments.chains, "_places", reentrant)
    assert said(world, [key]) == {key: "Verdi · steward d'étape landing · Debussy"}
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
            got = said(world, keys[:n])
        finally:
            world.ledger.db.set_trace_callback(None)
        assert len(got) == n
        return sum(1 for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH")) and "assignments" in s)

    counts = [reads(n) for n in (1, 10, 100)]
    assert counts[0] <= 2 and len(set(counts)) == 1


def test_the_players_of_sessions_are_the_agents_that_play_them_and_where_they_work(world):
    """Card 677: who a signature names, as a person reads it; a session no agent plays is left out, an archived one is not."""
    world.add_board("lp", "framing", "done", name="Boutique")
    verdi, rameau = agent(world, "Verdi"), agent(world, "Rameau")
    n = world.cards.create(NewCard(title="Panier", board="lp")).id
    top = born(world, verdi, f"card:{n}", "", "top")
    sub = born(world, rameau, world.assignments.get("top").assignment.key, "", "sub")
    world.sessions.tell(Tell(name="demo", text="bonjour", start=Start(cwd=".")), DIRECTOR)
    demo = world.sessions.get("demo").session
    world.sessions.archive(top.id, DIRECTOR)
    found = world.assignments.chains.players([top.id, sub.id, demo.id, "no-such-session"], placed=True)
    assert {id: (p.persona.name, p.place, p.place_name) for id, p in found.items()} == {
        top.id: ("Verdi", f"card:{n}", "Panier"),
        sub.id: ("Rameau", f"card:{n}", "Panier"),
    }

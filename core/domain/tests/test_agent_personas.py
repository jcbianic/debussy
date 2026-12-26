"""Who plays an agent (ADR 0096), through `Assignments`: a persona is `personas/<word>.toml`, `cast.toml` says which agent it plays, the
persona of the day is read at each display and each launch; with no line in `cast.toml` an agent has none. Reading writes nothing."""

import hashlib

import pytest

from conftest import write_persona
from debussy.agent import AgentEdit, AssignmentTell, Birth, NewAgent
from debussy.kernel.caller import DIRECTOR
from debussy.session import Start, Tell

FARRENC = 'name = "Farrenc"\nface = "avatars/farrenc.png"\npersonality = "Rigoureuse."\n'
CLARA = 'name = "Clara"\npersonality = "Vive."\n'


def root(world):
    return world.folder.parent


def agent(world, text="", name="x"):
    id = world.assignments.create(NewAgent(name=name), DIRECTOR).id
    world.assignments.edit(id, AgentEdit(persona=""), DIRECTOR)
    (root(world) / "agents" / f"{id}.toml").write_text(text)
    return id


def persona(world, word, text):
    write_persona(root(world), word, text)


def cast(world, **lines):
    (root(world) / "cast.toml").write_text("".join(f'{k} = "{v}"\n' for k, v in lines.items()))


def launch(world, id, name="n-1", owner="ticket:1"):
    world.assignments.tell(AssignmentTell(name=name, text="Go.", birth=Birth(role=id, owner=owner, cwd="/w")))
    return world.assignments.terms(f"assignment:{world.assignments.get(name).assignment.id}", id)


def test_the_persona_cast_names_the_agent_everywhere(world):
    id = agent(world)
    persona(world, "farrenc", FARRENC)
    cast(world, **{id: "farrenc"})
    (root(world) / "avatars").mkdir()
    (root(world) / "avatars" / "farrenc.png").write_bytes(b"png")
    launch(world, id)
    assert world.assignments.agent_names([id]) == {id: "Farrenc"}
    listed = next(a for a in world.assignments.agents().agents if a.id == id)
    assert (listed.shown, listed.name, listed.persona, listed.face) == ("Farrenc", "Farrenc", "farrenc", "avatars/farrenc.png")
    p = world.assignments.persona("assignment:1")
    assert p is not None and (p.name, p.has_face) == ("Farrenc", True)


def test_a_persona_file_changed_is_read_at_the_next_read(world):
    id = agent(world)
    persona(world, "farrenc", FARRENC)
    persona(world, "clara", CLARA)
    cast(world, **{id: "farrenc"})
    assert world.assignments.agent_names([id]) == {id: "Farrenc"}
    persona(world, "farrenc", FARRENC.replace("Farrenc", "Farrenc II"))
    assert world.assignments.agent_names([id]) == {id: "Farrenc II"}
    cast(world, **{id: "clara"})
    assert world.assignments.agent_names([id]) == {id: "Clara"}


def test_an_agent_with_no_cast_line_is_named_by_its_title_then_its_template_then_unnamed(world):
    titled = agent(world, 'title = "Chef"\ntemplate = "hr"\n')
    templated = agent(world, 'template = "hr"\n')
    bare = agent(world, "")
    assert world.assignments.agent_names([titled, templated, bare]) == {titled: "Chef", templated: "hr", bare: "agent sans nom"}
    assert world.assignments.persona(f"assignment:{launch_id(world, bare)}").has_face is False
    instructions = launch(world, bare, "b-1", "ticket:2").kit.prompt()
    assert "Tu t'appelles" not in instructions and "Rigoureuse" not in instructions


def launch_id(world, id):
    launch(world, id, f"l-{id}", f"ticket:{id}")
    return world.assignments.get(f"l-{id}").assignment.id


def test_without_a_line_of_cast_an_agent_has_no_persona(world):
    id = agent(world)
    assert world.assignments.agent_names([id]) == {id: "agent sans nom"}
    persona(world, "farrenc", FARRENC)
    cast(world, **{id: "farrenc"})
    assert world.assignments.agent_names([id]) == {id: "Farrenc"}


def test_a_line_to_an_unknown_word_gives_no_persona_and_is_signalled(world):
    id = agent(world)
    cast(world, **{id: "ghost"})
    assert world.assignments.agent_names([id]) == {id: "agent sans nom"}
    assert world.assignments.miscast().unknown == ["ghost"]


def test_an_orphan_line_is_ignored_and_signalled(world):
    id = agent(world)
    persona(world, "farrenc", FARRENC)
    cast(world, **{id: "farrenc"})
    (root(world) / "agents" / f"{id}.toml").unlink()
    assert world.assignments.miscast().orphans == ["farrenc"]
    assert id not in world.assignments.agent_names([]) and world.assignments.miscast().unknown == []


def test_a_double_written_by_hand_is_signalled_and_both_agents_launch(world):
    one, two = agent(world), agent(world)
    persona(world, "farrenc", FARRENC)
    cast(world, **{one: "farrenc", two: "farrenc"})
    for n, id in enumerate((one, two)):
        assert "Tu t'appelles Farrenc." in launch(world, id, f"d-{n}", f"ticket:{n}").kit.prompt()
    assert world.assignments.miscast().doubles == ["farrenc"]


def test_an_unreadable_cast_casts_nobody_and_stops_nothing(world):
    id = agent(world)
    (root(world) / "cast.toml").write_text("not = [toml")
    assert world.assignments.agent_names([id]) == {id: "agent sans nom"}
    assert world.assignments.miscast().unreadable.startswith("cast.toml")
    assert launch(world, id).kit is not None


def test_an_unreadable_persona_file_gives_no_persona_and_says_why(world):
    id = agent(world)
    persona(world, "farrenc", 'name = "Farrenc"\nsurnom = "x"\n')
    cast(world, **{id: "farrenc"})
    assert world.assignments.agent_names([id]) == {id: "agent sans nom"}
    assert "personas/farrenc.toml" in world.assignments.miscast().unreadable


def test_replacing_a_pulled_agent_file_keeps_its_persona(world):
    id = agent(world, 'instructions = "Un."\n')
    persona(world, "farrenc", FARRENC)
    cast(world, **{id: "farrenc"})
    (root(world) / "agents" / f"{id}.toml").write_text('instructions = "Deux."\nmodel = "opus"\n')
    assert world.assignments.agent_names([id]) == {id: "Farrenc"}


def test_reading_writes_nothing(world):
    id = agent(world)
    persona(world, "farrenc", FARRENC)
    cast(world, **{agent(world): "farrenc"})
    (root(world) / "avatars").mkdir()
    (root(world) / "avatars" / "farrenc.png").write_bytes(b"png")

    def digest():
        return sorted(
            (str(f.relative_to(root(world))), hashlib.sha256(f.read_bytes()).hexdigest())
            for d in ("agents", "personas", "avatars", "cast.toml")
            for f in ([root(world) / d] if (root(world) / d).is_file() else (root(world) / d).glob("*"))
        )

    before = digest()
    world.assignments.agents()
    world.assignments.agent(id)
    launch(world, id)
    world.assignments.persona("assignment:1")
    world.assignments.miscast()
    assert digest() == before


def test_players_gives_each_session_the_agent_that_plays_it(world):
    id = agent(world)
    persona(world, "farrenc", FARRENC)
    cast(world, **{id: "farrenc"})
    launch(world, id)
    played = world.sessions.get("n-1").session.id
    world.sessions.tell(Tell(name="bob", text="bonjour", start=Start(cwd=".")))
    alone = world.sessions.get("bob").session.id
    found = world.assignments.chains.players([played, alone, "id-9999"])
    assert {k: (p.persona.id, p.persona.name, p.persona.has_face) for k, p in found.items()} == {played: (id, "Farrenc", True)}


def test_players_of_nobody_reads_nothing(world, monkeypatch):
    monkeypatch.setattr(world.sessions, "states", lambda ids: pytest.fail("lu"))
    assert world.assignments.chains.players([]) == {}


def test_the_calls_of_a_day_are_those_of_the_sessions_an_agent_plays_under_its_name(world):
    id = agent(world)
    persona(world, "farrenc", FARRENC)
    cast(world, **{id: "farrenc"})
    launch(world, id)
    played = world.sessions.get("n-1")
    world.sessions.tell(Tell(name="bob", text="bonjour", start=Start(cwd=".")))
    alone = world.sessions.get("bob")
    for s in (played, alone):
        world.agent.call(s.runs[0].id, "Skill", "tdd", skill="tdd")
        world.agent.finish(s.runs[0].id, result="ok")
    world.sessions.sweep()
    [got] = world.assignments.trace.calls(played.runs[0].started_at[:10])
    assert (got.player, got.player_name, got.has_face, got.at, got.skills, got.servers) == (
        id,
        "Farrenc",
        True,
        played.runs[0].started_at,
        {"tdd": 1},
        {},
    )

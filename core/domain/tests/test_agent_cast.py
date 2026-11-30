"""The Director casts (ADR 0096): `Assignments.cast` and `Assignments.personas` write `cast.toml` and `personas/` alone, one key at
a time, and no agent's file, avatar or lockfile ever."""

import hashlib

import pytest

from debussy.agent import AgentEdit, AssignmentTell, Birth, NewAgent
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

SESSION = Caller("session", "s1")


def root(world):
    return world.folder.parent


def agent(world, text="", name="x"):
    id = world.assignments.create(NewAgent(name=name), DIRECTOR).id
    (root(world) / "agents" / f"{id}.toml").write_text(text)
    return id


def bare(world, name):
    """An agent with an empty file and no persona (create gives one: it is taken off)."""
    id = agent(world, "", name)
    world.assignments.edit(id, AgentEdit(persona=""), DIRECTOR)
    world.assignments.personas.drop(name.lower(), DIRECTOR)
    return id


def prints(world):
    found = {}
    for sub in ("agents", "personas", "avatars"):
        folder = root(world) / sub
        for f in sorted(folder.glob("*")) if folder.is_dir() else []:
            found[f"{sub}/{f.name}"] = hashlib.sha256(f.read_bytes()).hexdigest()
    lock = root(world) / "library.toml"
    found["library.toml"] = hashlib.sha256(lock.read_bytes()).hexdigest() if lock.exists() else ""
    return found


def write(world, name, face="", personality=""):
    return world.assignments.personas.write("", name, face, personality, DIRECTOR)


def code(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind.name, e.value.code, e.value.why


def test_associating_changing_and_dissociating_write_cast_alone(world):
    a = bare(world, "Role")
    (root(world) / "avatars").mkdir()
    (root(world) / "avatars" / "f.png").write_bytes(b"png")
    write(world, "Farrenc", face="avatars/f.png", personality="Rigoureuse.")
    write(world, "Clara")
    before = prints(world)
    cast_before = (root(world) / "cast.toml").read_text() if (root(world) / "cast.toml").exists() else ""
    view = world.assignments.edit(a, AgentEdit(persona="farrenc"), DIRECTOR).agent
    assert (view.persona, view.name) == ("farrenc", "Farrenc")
    assert world.assignments.edit(a, AgentEdit(persona="clara"), DIRECTOR).agent.name == "Clara"
    assert world.assignments.edit(a, AgentEdit(persona=""), DIRECTOR).agent.persona == ""
    assert prints(world) == before
    assert (root(world) / "cast.toml").read_text() != cast_before or cast_before == ""


def test_cast_keeps_the_rest_of_a_hand_written_file(world):
    a, b = bare(world, "A"), bare(world, "B")
    write(world, "Farrenc")
    (root(world) / "cast.toml").write_text(f'# who plays whom\n{b} = "other"   # kept\n')
    world.assignments.edit(a, AgentEdit(persona="farrenc"), DIRECTOR)
    text = (root(world) / "cast.toml").read_text()
    assert text.startswith(f'# who plays whom\n{b} = "other"   # kept\n') and f'{a} = "farrenc"' in text
    world.assignments.edit(a, AgentEdit(persona=""), DIRECTOR)
    assert (root(world) / "cast.toml").read_text() == f'# who plays whom\n{b} = "other"   # kept\n'


def test_casting_a_persona_held_elsewhere_is_refused_naming_the_agent(world):
    a, b = bare(world, "Alpha"), bare(world, "Beta")
    write(world, "Farrenc")
    world.assignments.edit(a, AgentEdit(persona="farrenc"), DIRECTOR)
    kind, c, why = code(lambda: world.assignments.edit(b, AgentEdit(persona="farrenc"), DIRECTOR).agent)
    assert (kind, c) == ("REFUSED", "HELD") and "Farrenc" in why
    assert world.assignments.edit(a, AgentEdit(persona="farrenc"), DIRECTOR).agent.persona == "farrenc"  # its own: no refusal


def test_casting_refuses_an_unknown_persona_and_an_agent_without_file(world):
    a = bare(world, "A")
    assert code(lambda: world.assignments.edit(a, AgentEdit(persona="nope"), DIRECTOR).agent)[:2] == ("NOT_FOUND", "NO_PERSONA")
    assert code(lambda: world.assignments.edit("ghost", AgentEdit(persona=""), DIRECTOR).agent)[:2] == ("NOT_FOUND", "NO_FILE")


def test_after_a_change_the_next_launch_has_the_new_personality(world):
    a = bare(world, "A")
    write(world, "Farrenc", personality="Rigoureuse.")
    write(world, "Clara", personality="Vive.")
    world.assignments.edit(a, AgentEdit(persona="farrenc"), DIRECTOR)
    world.assignments.tell(AssignmentTell(name="n-1", text="Go.", birth=Birth(role=a, owner="ticket:1", cwd="/w")))
    key = f"assignment:{world.assignments.get('n-1').assignment.id}"
    assert "Rigoureuse." in world.assignments.terms(key, a).kit.prompt()
    world.assignments.edit(a, AgentEdit(persona="clara"), DIRECTOR)
    instructions = world.assignments.terms(key, a).kit.prompt()
    assert "Vive." in instructions and "Rigoureuse." not in instructions


def test_renaming_is_one_act(world):
    a, b = bare(world, "A"), bare(world, "B")
    write(world, "Farrenc")
    write(world, "Clara")
    world.assignments.edit(a, AgentEdit(persona="farrenc"), DIRECTOR)
    view = world.assignments.personas.rename("farrenc", "ravel", DIRECTOR)
    assert (view.word, view.agent) == ("ravel", a)
    assert (root(world) / "personas" / "ravel.toml").is_file() and not (root(world) / "personas" / "farrenc.toml").exists()
    assert "farrenc" not in (root(world) / "cast.toml").read_text()
    assert world.assignments.agent_names([a]) == {a: "Farrenc"}
    before = prints(world)
    assert code(lambda: world.assignments.personas.rename("ravel", "clara", DIRECTOR))[:2] == ("REFUSED", "EXISTS")
    assert prints(world) == before
    del b


def test_dropping_a_held_persona_is_refused_with_the_agent_s_name(world):
    a = bare(world, "Alpha")
    write(world, "Farrenc")
    write(world, "Libre")
    world.assignments.edit(a, AgentEdit(persona="farrenc"), DIRECTOR)
    kind, c, why = code(lambda: world.assignments.personas.drop("farrenc", DIRECTOR))
    assert (kind, c) == ("REFUSED", "HELD") and "Farrenc" in why and (root(world) / "personas" / "farrenc.toml").is_file()
    world.assignments.personas.drop("libre", DIRECTOR)
    assert not (root(world) / "personas" / "libre.toml").exists()


def test_write_derives_the_word_from_the_name_with_a_suffix_on_a_double(world):
    assert write(world, "Élise Dupont").word == "elise-dupont"
    assert write(world, "Élise Dupont").word == "elise-dupont-2"
    listed = {p.word: p for p in world.assignments.personas.list()}
    assert listed["elise-dupont-2"].name == "Élise Dupont"


def test_write_rewrites_a_persona_and_refuses_what_is_wrong(world):
    write(world, "Farrenc", personality="Un.")
    view = world.assignments.personas.write("farrenc", "Farrenc II", "", "Deux.", DIRECTOR)
    assert (view.name, view.personality) == ("Farrenc II", "Deux.")
    assert code(lambda: world.assignments.personas.write("nope", "X", "", "", DIRECTOR))[:2] == ("NOT_FOUND", "NO_PERSONA")
    assert code(lambda: world.assignments.personas.write("farrenc", "", "", "", DIRECTOR))[:2] == ("INVALID", "BAD_PERSONA")


@pytest.mark.parametrize("face", ["/etc/passwd.png", "../x.png"])
def test_write_refuses_a_face_outside_the_repository(world, face):
    assert code(lambda: write(world, "Farrenc", face=face))[:2] == ("INVALID", "BAD_PERSONA")
    assert world.assignments.personas.list() == []


def test_a_session_cannot_cast_nor_write(world):
    a = bare(world, "A")
    write(world, "Farrenc")
    p = world.assignments.personas
    assert code(lambda: world.assignments.edit(a, AgentEdit(persona="farrenc"), SESSION).agent)[1] == "DIRECTOR"
    assert code(lambda: p.write("", "X", "", "", SESSION))[1] == "DIRECTOR"
    assert code(lambda: p.rename("farrenc", "x", SESSION))[1] == "DIRECTOR"
    assert code(lambda: p.drop("farrenc", SESSION))[1] == "DIRECTOR"


def test_create_by_name_writes_an_agent_a_persona_and_its_line(world):
    id = world.assignments.create(NewAgent(name="Ravel"), DIRECTOR).id
    assert (root(world) / "agents" / f"{id}.toml").read_text() == ""
    assert (root(world) / "personas" / "ravel.toml").is_file()
    assert f'{id} = "ravel"' in (root(world) / "cast.toml").read_text()
    assert world.assignments.agent_names([id]) == {id: "Ravel"}
    twin = world.assignments.create(NewAgent(name="Ravel"), DIRECTOR).id
    assert f'{twin} = "ravel-2"' in (root(world) / "cast.toml").read_text()


def test_the_list_says_who_holds_each_persona(world):
    a = bare(world, "Alpha")
    write(world, "Farrenc")
    write(world, "Libre")
    world.assignments.edit(a, AgentEdit(persona="farrenc"), DIRECTOR)
    held = {p.word: (p.agent, p.agent_name) for p in world.assignments.personas.list()}
    assert held == {"farrenc": (a, "Farrenc"), "libre": ("", "")}

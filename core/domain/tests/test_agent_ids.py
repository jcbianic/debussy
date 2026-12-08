"""The ids of the agents are emitted (ADR 0076, PR 4b): an agent is born by `create` (a name) or by `pull` (a template), at an id the system
emits and the registry holds; a file at the form of an emitted id that nothing emitted is refused with its reason; a ledger new on this
machine adopts the files of the repository at that form; a word, the former id, is still read until the migration."""

import tomllib

import pytest

from debussy import agent as agent_brick
from debussy.agent import AssignmentTell, Birth, FromTemplate, NewAgent
from debussy.ids import is_issued
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def agents_of(world):
    return world.folder.parent / "agents"


def test_an_agent_created_by_its_name_has_an_emitted_id_and_a_file_with_its_persona_alone(world):
    made = world.assignments.create(NewAgent(name="Farrenc"), DIRECTOR)
    assert is_issued(made.id) and len(made.id) == 6 and world.registry.known(made.id, "agent")
    assert tomllib.loads((agents_of(world) / f"{made.id}.toml").read_text()) == {}
    assert (world.folder.parent / "personas" / "farrenc.toml").is_file()
    [listed] = world.assignments.agents().agents
    assert (listed.id, listed.name, listed.error) == (made.id, "Farrenc", "")


def test_two_agents_may_bear_the_same_name_and_a_name_is_quoted_as_it_is(world):
    one = world.assignments.create(NewAgent(name="Farrenc"), DIRECTOR)
    two = world.assignments.create(NewAgent(name='Louise "la" Farrenc'), DIRECTOR)
    assert one.id != two.id
    assert sorted(a.name for a in world.assignments.agents().agents) == ["Farrenc", 'Louise "la" Farrenc']


def test_a_name_that_is_empty_or_on_two_lines_is_refused_and_nothing_is_born(world):
    for name in ("", "  ", "un\ndeux", "x" * 61):
        assert refusal(lambda n=name: world.assignments.create(NewAgent(name=n), DIRECTOR))[0] == Kind.INVALID
    assert not agents_of(world).exists() or not list(agents_of(world).glob("*.toml"))


def test_an_agent_is_created_in_an_instance_only(world, tmp_path):
    from debussy.kernel.settings import Settings

    bare = agent_brick.wire(world.ledger, Settings(home=None, runtime=tmp_path), world.sessions)
    assert refusal(lambda: bare.create(NewAgent(name="Farrenc"), DIRECTOR)) == (Kind.REFUSED, "NO_INSTANCE")


def test_a_pull_writes_the_agent_at_an_emitted_id_under_the_template_it_comes_from(world):
    pulled = world.assignments.create(FromTemplate(word="archivist"), DIRECTOR)
    assert is_issued(pulled.id) and world.registry.known(pulled.id, "agent") and pulled.name == "archivist"
    written = (agents_of(world) / f"{pulled.id}.toml").read_text()
    assert written.startswith('template = "archivist"\n') and not (agents_of(world) / "archivist.toml").exists()
    assert [(t.id, t.state, t.agent) for t in world.assignments.templates() if t.id == "archivist"] == [("archivist", "pulled", pulled.id)]
    assert refusal(lambda: world.assignments.create(FromTemplate(word="archivist"), DIRECTOR)) == (
        Kind.REFUSED,
        "EXISTS",
    )  # the same template, twice


def test_a_refused_pull_names_the_agent_that_already_comes_from_the_template(world):
    pulled = world.assignments.create(FromTemplate(word="archivist"), DIRECTOR)
    with pytest.raises(DomainError) as e:
        world.assignments.create(FromTemplate(word="archivist"), DIRECTOR)
    assert pulled.id in e.value.why


def test_an_id_is_never_a_template_s_word_nor_a_file_that_is_there(world, monkeypatch):
    from debussy.ids import Ids

    drawn = iter(["archivist", "p3d9ra", "p3d9ra", "k7m2qx"])  # a word of a template, a taken id, its twin, then a free one
    agents_of(world).mkdir()
    (agents_of(world) / "p3d9ra.toml").write_text('instructions = "à la main"\n')
    registry = Ids(world.ledger, draw=lambda: next(drawn))
    a = agent_brick.Assignments(world.ledger, world.sessions, agents=agents_of(world), ids=registry)
    assert a.create(NewAgent(name="N"), DIRECTOR).id == "k7m2qx"


def test_a_file_at_the_form_of_an_emitted_id_that_nothing_emitted_is_adopted(world):
    agents_of(world).mkdir()
    (agents_of(world) / "p3d9ra.toml").write_text('instructions = "Écrit à la main."\n')
    [listed] = world.assignments.agents().agents
    assert listed.id == "p3d9ra" and listed.error == "" and listed.declared_by == ["instance"]
    assert "p3d9ra" in world.assignments.declared()
    assert world.assignments.agent("p3d9ra").agent.id == "p3d9ra"


def test_an_id_with_no_file_is_inscribed_by_no_read(world):
    agents_of(world).mkdir()
    refusal(lambda: world.assignments.agent("p3d9ra"))
    assert world.ledger.db.execute("SELECT count(*) FROM ids WHERE id = 'p3d9ra'").fetchone()[0] == 0


def test_a_file_at_a_word_is_refused_with_its_reason_and_a_reference_to_what_is_neither_an_id_nor_a_template_is_invalid(world):
    world.registry.lenient = False  # nothing adopts the word: `ravel` is a file written by hand
    agents_of(world).mkdir()
    (agents_of(world) / "ravel.toml").write_text('instructions = "Écrit à la main."\n')
    [listed] = world.assignments.agents().agents
    assert listed.id == "ravel" and "n'a pas émis cet id" in listed.error and "ravel" not in world.assignments.declared()
    answered = world.assignments.answers(["ravel", "archivist"]).agents
    assert [(a.word, a.state) for a in answered] == [
        ("ravel", "unknown"),
        ("archivist", "generic"),
    ]  # a template's word names the generic agent
    emitted = world.assignments.create(NewAgent(name="Ravel"), DIRECTOR).id
    assert [a.state for a in world.assignments.answers([emitted]).agents] == ["here"]


def test_a_hand_written_file_at_the_form_of_an_id_that_bears_a_template_is_the_agent_of_that_template(world):
    agents_of(world).mkdir()
    (agents_of(world) / "p3d9ra.toml").write_text('template = "archivist"\ninstructions = "Écrit à la main."\n')
    assert [a.state for a in world.assignments.answers(["archivist"]).agents] == ["here"]
    assert refusal(lambda: world.assignments.create(FromTemplate(word="archivist"), DIRECTOR))[0] == Kind.REFUSED


def test_a_file_named_by_a_word_is_still_read_until_the_ids_are_issued(world):
    agents_of(world).mkdir()
    (agents_of(world) / "ravel.toml").write_text('instructions = "Tu es là."\n')
    [listed] = world.assignments.agents().agents
    assert (listed.id, listed.error, listed.declared_by) == ("ravel", "", ["instance"])
    assert "ravel" in world.assignments.declared()


def test_a_registry_that_holds_an_agent_already_adopts_the_other_files_at_the_form_of_an_emitted_id(world):
    agents_of(world).mkdir()
    held = world.assignments.create(NewAgent(name="Déjà là"), DIRECTOR).id  # the registry knows this one
    (agents_of(world) / "p3d9ra.toml").write_text('title = "Venue d\'ailleurs"\n')
    (agents_of(world) / "ravel.toml").write_text('instructions = "Tu es là."\n')
    fresh = agent_brick.Assignments(world.ledger, world.sessions, agents=agents_of(world))
    by = {a.id: a for a in fresh.agents().agents}
    assert by["p3d9ra"].error == "" and by["p3d9ra"].title == "Venue d'ailleurs" and by[held].error == ""
    world.registry.lenient = False
    assert world.registry.known("p3d9ra", "agent") and not world.registry.known("ravel", "agent")  # the word is no emission


def test_an_agent_created_is_played_like_any_other(world):
    made = world.assignments.create(NewAgent(name="Farrenc"), DIRECTOR)
    world.assignments.tell(AssignmentTell(name="n", text="go", birth=Birth(role=made.id, owner="ticket:7")), DIRECTOR)
    assert world.assignments.list().assignments[0].role == made.id
    assert world.assignments.agent(made.id).agent.name == "Farrenc"


def test_a_session_may_create_an_agent_as_it_may_create_a_board(world):
    assert world.assignments.create(NewAgent(name="Farrenc"), Caller("session", "s1")).id

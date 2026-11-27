"""The Director sets the model and the effort of an agent from its page (`Assignments.edit`, `AgentEdit`; read in `AgentDetail.settings`):
one key of the file moves, the rest stays byte for byte, a field absent is left alone, and no version is made. A Vibe agent reads its
harness's defaults and takes no value (card 196, T3)."""

import pytest

from debussy.agent import AgentEdit, AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

FILE = '# Lead\ninstructions = "Tu mènes."  # keep\nmodel = "sonnet"\n\n[persona]\nname = "Léa"\n'
SESSION = Caller("session", "s1")


def code(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind.name, e.value.code


@pytest.fixture
def lead(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text(FILE)
    return folder / "lead.toml"


def settings(world, id="lead"):
    return world.assignments.agent(id).settings


def test_a_click_from_sonnet_to_opus_changes_the_model_line_alone(world, lead):
    world.assignments.edit("lead", AgentEdit(model="opus"), DIRECTOR)
    assert lead.read_text() == FILE.replace('"sonnet"', '"opus"')
    assert (settings(world).model, settings(world).model_from) == ("opus", "agent")


def test_default_removes_the_key_and_the_page_says_the_instance_s_model(world, lead):
    world.assignments.edit("lead", AgentEdit(model="", effort="high"), DIRECTOR)
    assert "model" not in lead.read_text().split("[persona]")[0].replace("instructions", "")
    s = settings(world)
    assert (s.model, s.model_from, s.effort, s.effort_from) == ("sonnet", "instance", "high", "agent")
    world.assignments.edit("lead", AgentEdit(effort=""), DIRECTOR)
    s = settings(world)
    assert (s.effort, s.effort_from) == ("", "harness")


def test_the_instance_s_model_is_the_one_session_is_wired_with(world, lead):
    world.sessions._model = "opus"  # DEBUSSY_MODEL
    world.assignments.edit("lead", AgentEdit(model=""), DIRECTOR)
    assert (settings(world).model, settings(world).model_from) == ("opus", "instance")


def test_the_next_mission_runs_on_the_model_written(world, lead):
    world.assignments.edit("lead", AgentEdit(model="opus", effort="high"), DIRECTOR)
    world.assignments.tell(AssignmentTell(name="lead-1", text="x", birth=Birth(role="lead", owner="ticket:1")))
    session = world.sessions.get("lead-1").session
    assert (session.model, session.effort) == ("opus", "high")


def test_an_edit_makes_no_version(world, lead):
    world.assignments.tell(AssignmentTell(name="lead-1", text="x", birth=Birth(role="lead", owner="ticket:1")))
    world.assignments.edit("lead", AgentEdit(model="opus", effort="max"), DIRECTOR)
    world.assignments.tell(AssignmentTell(name="lead-2", text="x", birth=Birth(role="lead", owner="ticket:2")))
    assert [v.number for v in world.assignments.agent("lead").versions] == [1]


def test_a_field_absent_is_left_alone(world, lead):
    world.assignments.edit("lead", AgentEdit(effort="low"), DIRECTOR)
    assert lead.read_text() == FILE.replace('model = "sonnet"\n', 'model = "sonnet"\neffort = "low"\n')
    world.assignments.edit("lead", AgentEdit(model="haiku"), DIRECTOR)
    assert 'effort = "low"' in lead.read_text() and 'model = "haiku"' in lead.read_text()


def test_an_effort_outside_the_list_is_invalid_and_the_file_unchanged(world, lead):
    assert code(lambda: world.assignments.edit("lead", AgentEdit(effort="enormous"), DIRECTOR)) == ("INVALID", "BAD_AGENT")
    assert lead.read_text() == FILE


def test_a_vibe_agent_reads_its_harness_s_default_and_refuses_a_value(world, lead):
    text = 'harness = "vibe"\ninstructions = "x"\n'
    lead.write_text(text)
    s = settings(world)
    assert (s.model, s.model_from, s.effort, s.effort_from) == ("", "harness", "", "harness")
    assert code(lambda: world.assignments.edit("lead", AgentEdit(model="opus"), DIRECTOR)) == ("REFUSED", "HARNESS")
    assert code(lambda: world.assignments.edit("lead", AgentEdit(effort="high"), DIRECTOR)) == ("REFUSED", "HARNESS")
    assert lead.read_text() == text
    world.assignments.edit("lead", AgentEdit(model="", effort=""), DIRECTOR)  # « Défaut » is allowed
    assert lead.read_text() == text


def test_only_the_director_edits_and_the_file_stays_as_it_was(world, lead):
    assert code(lambda: world.assignments.edit("lead", AgentEdit(model="opus"), SESSION)) == ("REFUSED", "DIRECTOR")
    assert lead.read_text() == FILE


def test_an_agent_with_no_file_is_not_found_and_an_atypical_file_refused_for_the_hand(world, lead):
    assert code(lambda: world.assignments.edit("ghost", AgentEdit(model="opus"), DIRECTOR)) == ("NOT_FOUND", "NO_FILE")
    text = '[persona]\ntitle = """\nun\ndeux"""\nname = "Léa"\n'
    lead.write_text(text)
    assert code(lambda: world.assignments.edit("lead", AgentEdit(model="opus"), DIRECTOR)) == ("INVALID", "BAD_AGENT")
    assert lead.read_text() == text

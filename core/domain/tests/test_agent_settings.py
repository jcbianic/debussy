"""The Director sets the model, the effort and the harness of an agent from its page (`Assignments.edit`, `AgentEdit`; read in
`AgentDetail.settings` and `.harnesses`): one key of the file moves, the rest stays byte for byte, a field absent is left alone, and no
version is made. A Vibe agent reads its harness's defaults and takes no value. A switch of harness removes the model and
the effort in the same write, and is refused while the harness cannot launch."""

import os
from pathlib import Path

import pytest

from debussy.agent import AgentEdit, AssignmentTell, Birth, Relief, Tuning
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

FILE = '# Lead\ninstructions = "Tu mènes."  # keep\nmodel = "sonnet"\n\n[[requires]]\nsources = ["a/b"]\n'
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
    assert "model" not in lead.read_text().split("[[requires]]")[0].replace("instructions", "")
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
    text = 'title = """\nun\ndeux"""\nmodel = "opus"\n'
    lead.write_text(text)
    assert code(lambda: world.assignments.edit("lead", AgentEdit(model="opus"), DIRECTOR)) == ("INVALID", "BAD_AGENT")
    assert lead.read_text() == text


# the harness

WHY = "Mistral Vibe n'est pas connecté : sa clé manque."
BOTH = '# Lead\ninstructions = "Tu mènes."  # keep\nmodel = "opus"\neffort = "xhigh"\n\n[[requires]]\nsources = ["a/b"]\n'


@pytest.fixture
def full(world, lead):
    lead.write_text(BOTH)
    return lead


def test_switching_to_vibe_removes_model_and_effort_in_the_same_write(world, full, monkeypatch):
    writes: list[str] = []
    real = os.replace

    def spy(src, dst):
        writes.append(Path(src).read_text())
        real(src, dst)

    monkeypatch.setattr(os, "replace", spy)
    edited = world.assignments.edit("lead", AgentEdit(harness="vibe"), DIRECTOR)
    assert len(writes) == 1  # one replace: the file never says vibe and opus
    assert full.read_text() == '# Lead\ninstructions = "Tu mènes."  # keep\nharness = "vibe"\n\n[[requires]]\nsources = ["a/b"]\n'
    assert [(k.key, k.value) for k in edited.dropped] == [("model", "opus"), ("effort", "xhigh")]
    assert edited.agent.harness == "vibe"


def test_back_to_claude_removes_the_harness_key(world, lead):
    lead.write_text('harness = "vibe"\ninstructions = "x"\n')
    edited = world.assignments.edit("lead", AgentEdit(harness="claude"), DIRECTOR)
    assert lead.read_text() == 'instructions = "x"\n' and edited.dropped == []
    lead.write_text('harness = "vibe"\ninstructions = "x"\n')
    world.assignments.edit("lead", AgentEdit(harness=""), DIRECTOR)  # "" is claude too
    assert lead.read_text() == 'instructions = "x"\n'


def test_asking_the_harness_in_place_writes_nothing(world, full):
    before = full.read_bytes()
    edited = world.assignments.edit("lead", AgentEdit(harness="claude"), DIRECTOR)
    world.assignments.edit("lead", AgentEdit(harness=""), DIRECTOR)
    assert full.read_bytes() == before and edited.dropped == []


def test_a_switch_with_a_model_given_keeps_it_on_claude_and_refuses_it_on_vibe(world, full):
    vibe = 'harness = "vibe"\ninstructions = "x"\n'
    full.write_text(vibe)
    world.assignments.edit("lead", AgentEdit(harness="claude", model="haiku"), DIRECTOR)
    assert full.read_text() == 'instructions = "x"\nmodel = "haiku"\n'
    full.write_text(BOTH)
    assert code(lambda: world.assignments.edit("lead", AgentEdit(harness="vibe", model="opus"), DIRECTOR)) == ("REFUSED", "HARNESS")
    assert full.read_text() == BOTH


def test_without_vibe_ready_the_switch_is_refused_with_session_s_words_and_the_file_unchanged(world, full):
    world.agent.unready("vibe", WHY)
    with pytest.raises(DomainError) as e:
        world.assignments.edit("lead", AgentEdit(harness="vibe"), DIRECTOR)
    assert (e.value.kind.name, e.value.code, WHY in str(e.value)) == ("REFUSED", "HARNESS", True)
    assert full.read_text() == BOTH


def test_a_harness_the_grammar_does_not_know_is_invalid_and_the_file_unchanged(world, full):
    assert code(lambda: world.assignments.edit("lead", AgentEdit(harness="gpt"), DIRECTOR)) == ("INVALID", "BAD_AGENT")
    assert full.read_text() == BOTH


def test_a_file_that_names_a_harness_session_does_not_run_does_not_read_and_says_which_it_runs(world, lead):
    lead.write_text('harness = "gpt"\n')
    (shown,) = [a for a in world.assignments.agents().agents if a.id == "lead"]
    assert "lead.toml.harness : parmi claude, vibe, pas 'gpt'" in shown.error and shown.declared_by == []


def test_an_agent_whose_file_names_no_harness_is_shown_on_session_s_default_one(world, lead):
    (shown,) = [a for a in world.assignments.agents().agents if a.id == "lead"]
    assert shown.harness == "claude"
    assert world.assignments.agent("lead").connectors.harness == "claude"


def test_the_page_says_why_vibe_cannot_be_chosen_and_what_a_switch_drops(world, full):
    world.agent.unready("vibe", WHY)
    shown = {h.harness: h for h in world.assignments.agent("lead").harnesses}
    assert (shown["claude"].why, shown["vibe"].why) == ("", WHY)
    assert shown["claude"].drops == [] and shown["claude"].unheld == []  # the harness it is on drops nothing
    assert [(k.key, k.value) for k in shown["vibe"].drops] == [("model", "opus"), ("effort", "xhigh")]


def test_vibe_does_not_hold_the_patterns_and_the_connectors_claude_holds_all(world, lead):
    lead.write_text('disallowed_tools = ["Bash(rm *)", "WebFetch"]\nmcp = ["github", "linear"]\n')
    shown = {h.harness: h for h in world.assignments.agent("lead").harnesses}
    assert [(u.kind, u.name) for u in shown["vibe"].unheld] == [
        ("pattern", "Bash(rm *)"),
        ("connector", "github"),
        ("connector", "linear"),
    ]
    assert shown["claude"].unheld == []


def test_a_mission_in_progress_keeps_its_harness_and_its_relief_is_born_on_vibe(world, full):
    birth = Birth(role="lead", owner="ticket:1")
    first = world.assignments.tell(AssignmentTell(name="lead-1", text="x", birth=birth))
    world.assignments.edit("lead", AgentEdit(harness="vibe"), DIRECTOR)
    assert world.sessions.get(first.session).session.harness == "claude"
    told = world.assignments.tell(
        Relief(key="lead-1", tell=AssignmentTell(name="lead-1", text="La passation.", birth=birth), why="relevée"), DIRECTOR
    )
    assert world.sessions.get(first.session).session.harness == "claude"
    assert world.sessions.get(told.session).session.harness == "vibe"


def test_only_the_director_switches_and_the_file_stays_as_it_was(world, full):
    assert code(lambda: world.assignments.edit("lead", AgentEdit(harness="vibe"), SESSION)) == ("REFUSED", "DIRECTOR")
    assert full.read_text() == BOTH


def test_one_edit_writes_its_title_its_model_and_its_instructions_and_answers_their_new_fingerprint(world, lead):
    fp = world.assignments.instructions("lead").fingerprint
    done = world.assignments.edit("lead", AgentEdit(title="Cheffe", model="opus", instructions="Tu tranches.", fingerprint=fp), DIRECTOR)
    text = lead.read_text()
    assert 'title = "Cheffe"' in text and 'model = "opus"' in text and "Tu tranches." in text and "# keep" in text
    assert done.agent.title == "Cheffe" and done.instructions is not None and done.instructions.text == "Tu tranches."
    assert done.instructions.fingerprint == world.assignments.instructions("lead").fingerprint != fp  # the file as it is now
    assert done.skills is None and done.dropped == []


def test_a_stale_fingerprint_refuses_the_whole_edit_before_anything_is_written(world, lead):
    stale = world.assignments.instructions("lead").fingerprint
    lead.write_text(FILE + "# moved\n")
    kept = lead.read_bytes()
    assert code(lambda: world.assignments.edit("lead", AgentEdit(title="T", instructions="x", fingerprint=stale), DIRECTOR)) == (
        "REFUSED",
        "CHANGED",
    )
    assert lead.read_bytes() == kept


def test_an_edit_that_asks_nothing_writes_nothing_and_answers_the_agent(world, lead):
    done = world.assignments.edit("lead", AgentEdit(), DIRECTOR)
    assert lead.read_text() == FILE and done.agent.id == "lead" and (done.instructions, done.skills) == (None, None)


# an owner's tuning, laid over the agent where its assignment is born (ADR 0115)


def test_a_birth_with_a_tuning_works_with_it_and_a_harness_the_instance_does_not_run_is_invalid(world, lead):
    world.assignments.tell(
        AssignmentTell(name="lead-1", text="x", birth=Birth(role="lead", owner="ticket:1", tuning=Tuning(model="haiku")))
    )
    assert (settings(world).model, world.sessions.get("lead-1").session.model) == ("sonnet", "haiku")  # the file is the agent's, untouched
    asked = AssignmentTell(name="lead-2", text="x", birth=Birth(role="lead", owner="ticket:2", tuning=Tuning(harness="gpt")))
    assert code(lambda: world.assignments.tell(asked)) == ("INVALID", "BAD_TUNING")


def test_an_effort_outside_the_list_is_no_tuning():
    with pytest.raises(DomainError) as e:
        Tuning(effort="enormous")
    assert (e.value.kind.name, e.value.code) == ("INVALID", "TUNING")

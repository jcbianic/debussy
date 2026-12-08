"""A plugin installed on an agent: the same gesture as a skill, the same key `skills`, and a session that receives the plugin
whole, at its pinned folder, beside the plugin `debussy`: no other agent gets it."""

import json
import tomllib
from pathlib import Path

import pytest

from conftest import LocalLibrary as Remote
from conftest import write_agent
from debussy import git
from debussy.agent import Assignments, Birth
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Kit

SESSION = Caller("session", "s1")


@pytest.fixture
def remote(tmp_path):
    r = Remote(tmp_path / "remote")
    r.skill("tdd", "Test first", folder="skills/tdd")
    (r.root / "plugin" / ".claude-plugin").mkdir(parents=True)
    (r.root / "plugin" / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "impeccable", "description": "design"}))
    r.skill("impeccable", "Design", folder="plugin/skills/impeccable")
    r.commit()
    return r


@pytest.fixture
def library(world, tmp_path, remote):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    lib = world.fonds(tmp_path / "rt", lambda url, here: git.clone(f"file://{remote.root}", here))
    lib.add("acme/skills", DIRECTOR)
    lib.pin_plugin("acme/skills", "plugin", DIRECTOR)
    return lib


def agent_file(world, id, text):
    write_agent(world.folder.parent / "agents", id, text, f'name = "{id}"\n')


def kit_of(world, name, repo):
    assignments = Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        upstream=world.library,
        isolated=True,
        clock=world.assignments._clock,
    )
    assignments.birth(name, Birth(role=name.split("-")[0], owner=f"ticket:{name}", cwd=str(repo)), DIRECTOR)
    return Kit.model_validate_json(assignments._store.assignment(name).entry.kit)  # type: ignore[union-attr]


@pytest.mark.proves("427:C4")
def test_an_agent_that_does_not_install_the_plugin_is_launched_with_the_debussy_plugin_alone(world, library, tmp_path):
    repo = tmp_path / "work"
    repo.mkdir()
    agent_file(world, "chopin", 'skills = ["tdd", "impeccable"]\n')
    agent_file(world, "ravel", 'skills = ["tdd"]\n')
    library.pull(["tdd"], DIRECTOR)
    has, hasnt = kit_of(world, "chopin-1", repo), kit_of(world, "ravel-1", repo)
    assert list(has.plugins) == ["impeccable"] and list(has.folders) == ["tdd"]  # the plugin is no skill of the debussy plugin
    assert (Path(has.plugins["impeccable"]) / ".claude-plugin" / "plugin.json").is_file()
    assert hasnt.plugins == {} and list(hasnt.folders) == ["tdd"]


def test_a_kit_kept_before_plugins_reads_with_none():
    assert Kit.model_validate_json('{"agent": "lead", "isolated": true, "folders": {}}').plugins == {}


def test_a_launch_refuses_a_plugin_given_as_a_path_and_not_a_key():
    from debussy.session.runner import Launch, LaunchError  # noqa: F401  (the guard is Launch's own)

    with pytest.raises(DomainError) as e:
        Launch(run="r", session="s", model="m", cwd="here:x", told=(), kit=Kit(plugins={"impeccable": "/abs/impeccable"}))  # type: ignore[dict-item,arg-type]
    assert e.value.code == "PLACE"


@pytest.mark.proves("427:C7")
def test_installing_a_plugin_from_a_session_is_refused_and_leaves_the_agent_s_file_as_it_was(world, library):
    agent_file(world, "chopin", 'instructions = "x"\n')
    file = world.folder.parent / "agents" / "chopin.toml"
    before = file.read_text()
    with pytest.raises(DomainError) as e:
        world.assignments._skills.install("chopin", ["impeccable"], SESSION)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR")
    assert file.read_text() == before


def test_installing_a_plugin_writes_its_name_in_skills_and_adds_the_skill_tool(world, library):
    agent_file(world, "chopin", 'instructions = "x"\nallowed_tools = ["Read"]\n')
    assert world.assignments._skills.install("chopin", ["impeccable"], DIRECTOR, denied=()) == ["impeccable"]
    text = (world.folder.parent / "agents" / "chopin.toml").read_text()
    assert tomllib.loads(text)["skills"] == ["impeccable"] and "Skill" in tomllib.loads(text)["allowed_tools"]
    assert "plugin" not in tomllib.loads((world.folder.parent / "library.toml").read_text()).get("skill", [])


def test_the_recorded_stream_of_two_plugins_and_their_hook_events_reads_without_error():
    from debussy.session.claude import read_stream

    summary, steps, trace = read_stream(Path(__file__).parent / "fixtures" / "claude" / "plugins" / "two-plugins-init-and-hooks.jsonl")
    assert summary is not None and steps and trace is not None


# ------------------------------------------------------------------------------------------------------------ a harness that holds none


@pytest.mark.proves("427:C6")
def test_installing_a_plugin_on_an_agent_whose_harness_does_not_hold_plugins_is_refused_naming_the_trait(world, library):
    from debussy.agent import AgentEdit

    agent_file(world, "chopin", 'harness = "vibe"\ninstructions = "x"\n')
    file = world.folder.parent / "agents" / "chopin.toml"
    before = file.read_text()
    with pytest.raises(DomainError) as e:
        world.assignments.edit("chopin", AgentEdit(install=["impeccable"]), DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "UNHELD")
    assert "plugin" in e.value.why and "impeccable" in e.value.why and "chopin" in e.value.why
    assert file.read_text() == before


def test_installing_a_skill_on_a_vibe_agent_is_still_allowed(world, library):
    from debussy.agent import AgentEdit

    agent_file(world, "chopin", 'harness = "vibe"\ninstructions = "x"\n')
    library.pull(["tdd"], DIRECTOR)
    world.assignments.edit("chopin", AgentEdit(install=["tdd"]), DIRECTOR)
    assert tomllib.loads((world.folder.parent / "agents" / "chopin.toml").read_text())["skills"] == ["tdd"]


def test_switching_an_agent_with_a_plugin_to_vibe_says_the_plugin_unheld(world, library):
    agent_file(world, "chopin", 'skills = ["impeccable"]\ninstructions = "x"\n')
    shown = {h.harness: h for h in world.assignments.agent("chopin").harnesses}
    assert [(u.kind, u.name) for u in shown["vibe"].unheld] == [("plugin", "impeccable")]
    assert shown["claude"].unheld == []


def test_a_tuning_to_a_harness_without_plugins_writes_the_plugin_in_the_journal_s_warning(world, library):
    from debussy.agent import Tuning
    from debussy.card import NewCard

    board = '[board]\nname = "Missions"\n\n[[types]]\nid = "work"\nhandler = { agents = "lead", tunable = true }\n\n[[states]]\nid = "build"\n\n[[states]]\nid = "done"\nend = "success"\nwhen = { children = "ended" }\n'
    world.define("ms", board)
    agent_file(world, "lead", 'instructions = "x"\nskills = ["impeccable"]\n')
    card = world.cards.create(NewCard(title="Une carte", board="ms", type="work", tuning=Tuning(harness="vibe"))).id
    line = next(e.text for e in world.cards.get(str(card)).journal if "non tenu" in e.text)
    assert line.startswith("⚠ non tenu par Mistral Vibe :") and "plugin impeccable" in line

"""An agent's settings page (card 196): the harness it runs on is read from its file, absent meaning Claude Code (ADR 0090, D5)."""

import pytest


@pytest.fixture
def agents(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    return folder


def harness(world, id):
    return world.assignments.agent(id).agent.harness


def test_an_agent_with_no_harness_key_runs_on_claude(world, agents):
    (agents / "lead.toml").write_text('model = "opus"\n')
    assert harness(world, "lead") == "claude"


def test_an_agent_that_writes_vibe_says_vibe(world, agents):
    (agents / "lead.toml").write_text('harness = "vibe"\n')
    assert harness(world, "lead") == "vibe"


def test_an_agent_with_no_file_or_an_unreadable_one_says_claude(world, agents):
    (agents / "broken.toml").write_text("harness = \n")
    assert harness(world, "broken") == "claude"
    assert {a.id: a.harness for a in world.assignments.agents().agents}["broken"] == "claude"

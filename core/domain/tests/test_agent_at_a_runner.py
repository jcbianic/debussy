"""An agent is born at a runner and its sessions stay there (ADR 0106, 300-4.1): the runner is kept at its birth, a
delegation of one of its sessions is born at the same runner, a relief keeps it, and an agent born with none is the Hub's. The owners
are made up (`ticket:7`): Agent names no brick above it."""

import pytest

from debussy.agent import AssignmentTell, Birth, Delegation, Relief
from debussy.kernel.caller import DIRECTOR, Caller


@pytest.fixture
def runner(world):
    return world.runners.join("jc", "laptop").id


def test_an_agent_born_at_a_runner_has_its_sessions_there(world, runner):
    told = world.assignments.tell(AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7", runner=runner)))
    assert world.sessions.get(told.session).session.runner == runner
    again = world.assignments.tell(AssignmentTell(name="ravel-7", text="encore"))
    assert world.sessions.get(again.session).session.runner == runner


@pytest.fixture
def line(world):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    for id in ("ravel", "satie"):
        (folder / f"{id}.toml").write_text("")
    return world


def test_a_delegation_of_a_session_at_a_runner_is_born_at_the_same_runner(line, runner):
    told = line.assignments.tell(
        AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7", runner=runner, cwd="runtime:work/1"))
    )
    delegated = line.assignments.tell(Delegation(to="satie", text="Relis."), Caller("session", told.session))
    assert line.sessions.get(delegated.session).session.runner == runner


def test_a_relieved_agent_stays_at_its_runner(line, runner):
    line.assignments.tell(AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7", runner=runner)))
    line.agent.finish(line.sessions.get("ravel-7").runs[-1].id)
    line.sessions.sweep()
    told = line.assignments.tell(
        Relief(key="ravel-7", tell=AssignmentTell(text="suite", birth=Birth(role="ravel", owner="ticket:7")), why="plein"), DIRECTOR
    )
    assert line.sessions.get(told.session).session.runner == runner


def test_an_agent_born_with_no_runner_is_the_hub_s(line):
    told = line.assignments.tell(AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7")))
    assert line.sessions.get(told.session).session.runner == ""
    delegated = line.assignments.tell(Delegation(to="satie", text="Relis."), Caller("session", told.session))
    assert line.sessions.get(delegated.session).session.runner == ""

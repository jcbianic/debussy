"""`debussy assignment …` through typer, on the in-memory bricks: each verb calls `Assignments` and prints its view. The owners are made up
(`ticket:7`): Agent names no brick above it."""

import json

from typer.testing import CliRunner

from debussy.agent import AssignmentTell, Birth, Role
from debussy_cli import app as debussy
from debussy_cli import wiring

run = CliRunner()


def agent(world, monkeypatch, *args):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    return run.invoke(debussy.app, ["assignment", *args])


def born(world):
    lead = Birth(role="lead", owner="ticket:7", title="Mène le ticket 7", default=Role("lead", model="opus"))
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=lead))
    world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:8"))


def test_list_prints_each_agent_its_role_its_owner_and_its_current_session(world, monkeypatch):
    born(world)
    r = agent(world, monkeypatch, "list")
    assert r.exit_code == 0
    lines = r.output.splitlines()
    assert lines[0].split() == ["assignment:2", "keeper", "keeper", "for", "ticket:8", "no", "session", "$0.00"]
    assert lines[1].split() == ["assignment:1", "lead-7", "lead", "for", "ticket:7", "lead-7", "starting", "$0.00"]
    assert lines[-1] == "-- 2 of 2 assignment(s)"
    assert agent(world, monkeypatch, "list", "--owner", "ticket:7").output.splitlines()[-1] == "-- 1 of 1 assignment(s)"
    assert json.loads(agent(world, monkeypatch, "list", "--role", "keeper", "-a", "--json").output)["total"] == 1


def test_show_prints_an_agent_and_its_sessions(world, monkeypatch):
    born(world)
    out = agent(world, monkeypatch, "show", "--name", "lead-7").output.splitlines()
    assert out[0] == "assignment:1  lead-7  « Mène le ticket 7 »"
    assert out[1].startswith("role lead  for ticket:7  asked by director  born 2026-11-08T10:")
    assert out[2:] == ["model opus  effort -  in -  cost $0.00", "current session lead-7 starting", "session lead-7 starting  $0.00"]
    assert agent(world, monkeypatch, "show", "--name", "assignment:2").output.splitlines()[-1].startswith("no session yet")
    world.sessions.archive("lead-7")
    assert agent(world, monkeypatch, "show", "--name", "lead-7").output.splitlines()[0].endswith("archived")
    assert agent(world, monkeypatch, "list").output.splitlines()[-1] == "-- 1 of 1 assignment(s)"
    assert "archived" in agent(world, monkeypatch, "list", "-a").output


def test_an_agent_is_named_or_it_is_an_exit_code(world, monkeypatch):
    assert agent(world, monkeypatch, "show").exit_code == 2
    assert agent(world, monkeypatch, "show", "--name", "personne").exit_code == 1

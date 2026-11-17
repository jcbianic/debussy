"""`debussy agent skill …` and `debussy skills source …` through typer, on the in-memory bricks: libraries plugged in, the catalogue read,
skills installed and uninstalled, a name nobody holds refused with its exit code."""

import json

import pytest

from debussy.agent import AssignmentTell, Birth


@pytest.fixture
def library(tmp_path):
    root = tmp_path / "lib"
    for name in ("tdd", "pr"):
        (root / name).mkdir(parents=True)
        (root / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: The {name} skill\n---\nBody of {name}\n")
    (root / "tdd" / "extra.md").write_text("x")
    return str(root)


@pytest.fixture
def lead(world):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    (folder / "lead.toml").write_text('instructions = "Tu mènes."\n')


def test_a_library_is_plugged_listed_and_unplugged_and_an_empty_one_is_refused(cli, library, tmp_path):
    (tmp_path / "empty").mkdir()
    assert cli("skills", "source", "add", "--source", str(tmp_path / "empty")).exit_code == 2
    assert cli("skills", "source", "add", "--source", "nope").exit_code == 2
    r = cli("skills", "source", "add", "--source", library)
    assert r.exit_code == 0 and "2 skill(s)" in r.output
    assert cli("skills", "source", "add", "--source", library).exit_code == 3  # plugged already
    assert json.loads(cli("skills", "source", "list", "--json").output)[0]["skills"] == 2
    assert library in cli("skills", "source", "list").output
    assert cli("skills", "source", "update").exit_code == 0
    assert cli("skills", "source", "remove", "--source", "elsewhere").exit_code == 1
    assert cli("skills", "source", "remove", "--source", library).exit_code == 0
    assert "no library" in cli("skills", "source", "list").output


def test_skills_are_installed_read_and_uninstalled_and_a_name_nobody_holds_is_refused(cli, library, lead):
    cli("skills", "source", "add", "--source", library)
    r = cli("agent", "skill", "add", "--id", "lead", "--skill", "tdd", "--skill", "pr")
    assert r.exit_code == 0 and r.output.strip() == "lead: tdd, pr"
    unknown = cli("agent", "skill", "add", "--id", "lead", "--skill", "ghost")
    assert unknown.exit_code == 1 and "aucun skill de ce nom" in unknown.output and "pr, tdd" in unknown.output
    marked = cli("agent", "skill", "list", "--id", "lead").output.splitlines()
    assert [line[0] for line in marked] == ["*", "*"]
    assert {s["name"]: s["installed"] for s in json.loads(cli("agent", "skill", "list", "--json").output)} == {"pr": False, "tdd": False}
    shown = cli("agent", "skill", "show", "--skill", "tdd")
    assert "Body of tdd" in shown.output and "files: extra.md" in shown.output
    assert json.loads(cli("agent", "skill", "show", "--skill", "tdd", "--json").output)["files"] == ["extra.md"]
    assert cli("agent", "skill", "show", "--skill", "ghost").exit_code == 1
    assert cli("agent", "skill", "remove", "--id", "lead", "--skill", "tdd").output.strip() == "lead: pr"
    assert cli("agent", "skill", "remove", "--id", "lead", "--skill", "tdd").exit_code == 1
    assert cli("agent", "skill", "add", "--id", "ravel", "--skill", "tdd").exit_code == 1  # no file


def test_a_session_may_not_plug_a_library_nor_install_a_skill(cli, library, lead, spawn):
    cli("skills", "source", "add", "--source", library)
    sid = spawn("alpha").session
    assert cli("skills", "source", "remove", "--source", library, env={"DEBUSSY_SESSION_ID": sid}).exit_code == 3
    assert cli("agent", "skill", "add", "--id", "lead", "--skill", "tdd", env={"DEBUSSY_SESSION_ID": sid}).exit_code == 3


def test_the_usage_of_an_agents_skills_is_read_with_never_used_said(cli, world, library, lead):
    (world.folder.parent / "agents" / "lead.toml").write_text('skills = ["tdd", "pr"]\n')
    cli("skills", "source", "add", "--source", library)
    told = world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    world.agent.call(told.run, "Skill", "debussy:tdd", skill="debussy:tdd")
    lines = cli("agent", "skill", "usage", "--id", "lead").output.splitlines()
    assert lines[0].startswith("tdd") and "1 call(s)" in lines[0] and lines[1].split() == ["pr", "never", "used"]
    assert [u["name"] for u in json.loads(cli("agent", "skill", "usage", "--id", "lead", "--json").output)] == ["tdd", "pr"]
    shown = cli("agent", "show", "--name", "lead").output
    assert "skill tdd" in shown and "skill pr" in shown and "never used" in shown

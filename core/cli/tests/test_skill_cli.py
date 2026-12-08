"""`debussy agent skill …` and `debussy skills …` through typer, on the in-memory bricks (ADR 0066, ADR 0077): a library plugged in
(a local Git repository plays it), skills pulled, upgraded, made the instance's own, written and dropped, installed and uninstalled, a
name nobody holds refused with its exit code."""

import json
import subprocess

import pytest

from debussy import git
from debussy.agent import AssignmentTell, Birth


def commit(root):
    ident = ["-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), *ident, "commit", "-q", "-m", "skills"], check=True)


@pytest.fixture
def remote(world, tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    for name in ("tdd", "pr"):
        (root / name).mkdir(parents=True)
        (root / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: The {name} skill\n---\nBody of {name}\n")
    (root / "tdd" / "extra.md").write_text("x")
    commit(root)
    world.fonds(tmp_path / "rt", lambda url, here: git.clone(f"file://{root}", here))
    return root


@pytest.fixture
def lead(world):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    (folder / "lead.toml").write_text('instructions = "Tu mènes."\n')


def test_a_library_is_plugged_listed_checked_and_unplugged_and_a_folder_is_refused(cli, remote, tmp_path):
    assert cli("library", "source", "add", "--source", str(tmp_path)).exit_code == 2
    assert cli("library", "source", "add", "--source", "nope").exit_code == 2
    r = cli("library", "source", "add", "--source", "acme/skills")
    assert r.exit_code == 0 and "2 skill(s) offered" in r.output
    assert cli("library", "source", "add", "--source", "acme/skills").exit_code == 3  # plugged already
    assert json.loads(cli("library", "source", "list", "--json").stdout)[0]["available"] == 2
    listed = cli("library", "source", "list").output
    assert "acme/skills" in listed and "available 2  pulled 0  adopted 0" in listed
    assert "acme/skills: 2 skill(s)" in cli("library", "source", "update").output
    assert cli("library", "source", "remove", "--source", "elsewhere").exit_code == 1
    assert cli("library", "source", "remove", "--source", "acme/skills").exit_code == 0
    assert "no library" in cli("library", "source", "list").output


def test_a_library_said_with_its_problem(cli, world, remote, tmp_path):
    (world.folder.parent / "library.toml").write_text(f'[[source]]\nsource = "{tmp_path}"\n')
    listed = cli("library", "source", "list").output
    assert "un dossier" in listed and "available -  pulled 0" in listed


def test_skills_are_pulled_upgraded_made_own_written_and_dropped(cli, world, remote):
    cli("library", "source", "add", "--source", "acme/skills")
    assert cli("skills", "pull", "--skill", "ghost").exit_code == 1
    assert cli("skills", "pull", "--skill", "tdd").output.strip() == "pulled: tdd"
    assert cli("skills", "pull", "--skill", "tdd").output.strip() == "pulled: nothing new"
    (remote / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: The tdd skill\n---\nNew body\n")
    commit(remote)
    cli("library", "source", "update")
    lines = cli("agent", "skill", "list").output.splitlines()
    assert "offered" in lines[0] and lines[1].split()[0] == "tdd" and "update" in lines[1]
    shown = cli("agent", "skill", "show", "--skill", "tdd").output
    assert "Body of tdd" in shown and "files: extra.md" in shown and "+New body" in shown
    assert cli("skills", "upgrade", "--skill", "pr").exit_code == 3  # not pulled
    assert cli("skills", "upgrade").output.strip() == "upgraded: tdd"
    assert cli("skills", "upgrade").output.strip() == "upgraded: nothing"
    assert cli("skills", "own", "--skill", "tdd").output.strip() == "skills/tdd: the instance's own"
    assert "own" in cli("agent", "skill", "list").output.splitlines()[0]
    assert cli("skills", "write", "--skill", "review", "--description", "Check a diff").exit_code == 0
    assert (world.folder.parent / "skills" / "review" / "SKILL.md").is_file()
    assert cli("skills", "write", "--skill", "review").exit_code == 3
    assert cli("skills", "drop", "--skill", "review", "--skill", "tdd").output.strip() == "dropped: review, tdd"


def test_skills_are_installed_read_and_uninstalled_and_a_name_nobody_holds_is_refused(cli, remote, lead):
    cli("library", "source", "add", "--source", "acme/skills")
    r = cli("agent", "edit", "--id", "lead", "--add-skill", "tdd", "--add-skill", "pr")
    assert r.exit_code == 0 and r.output.strip() == "lead: tdd, pr"
    unknown = cli("agent", "edit", "--id", "lead", "--add-skill", "ghost")
    assert unknown.exit_code == 1 and "aucun skill de ce nom" in unknown.output and "pr, tdd" in unknown.output
    marked = cli("agent", "skill", "list", "--id", "lead").output.splitlines()
    assert [line[0] for line in marked] == ["*", "*"]
    assert {s["name"]: s["installed"] for s in json.loads(cli("agent", "skill", "list", "--json").output)} == {"pr": False, "tdd": False}
    assert json.loads(cli("agent", "skill", "show", "--skill", "tdd", "--json").output)["files"] == ["extra.md"]
    assert cli("agent", "skill", "show", "--skill", "ghost").exit_code == 1
    assert cli("skills", "drop", "--skill", "tdd").exit_code == 3  # installed
    assert cli("agent", "edit", "--id", "lead", "--remove-skill", "tdd").output.strip() == "lead: pr"
    assert cli("agent", "edit", "--id", "lead", "--remove-skill", "tdd").exit_code == 1
    assert cli("agent", "edit", "--id", "lead", "--remove-skill", "pr").output.strip() == "lead: no skill"
    assert cli("agent", "edit", "--id", "ravel", "--add-skill", "tdd").exit_code == 1  # no file


def test_a_session_may_not_plug_a_library_nor_pull_nor_install_a_skill(cli, remote, lead, spawn):
    cli("library", "source", "add", "--source", "acme/skills")
    sid = spawn("alpha").session
    env = {"DEBUSSY_SESSION_ID": sid}
    assert cli("library", "source", "remove", "--source", "acme/skills", env=env).exit_code == 3
    assert cli("skills", "pull", "--skill", "tdd", env=env).exit_code == 3
    assert cli("agent", "edit", "--id", "lead", "--add-skill", "tdd", env=env).exit_code == 3


def test_the_usage_of_an_agents_skills_is_read_with_never_used_said(cli, world, remote, lead):
    (world.folder.parent / "agents" / "lead.toml").write_text('skills = ["tdd", "pr"]\n')
    cli("library", "source", "add", "--source", "acme/skills")
    cli("skills", "pull", "--skill", "tdd", "--skill", "pr")
    told = world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    world.agent.call(told.run, "Skill", "debussy:tdd", skill="debussy:tdd")
    lines = cli("agent", "skill", "usage", "--id", "lead").output.splitlines()
    assert lines[0].startswith("tdd") and "1 call(s)" in lines[0] and lines[1].split() == ["pr", "never", "used"]
    assert [u["name"] for u in json.loads(cli("agent", "skill", "usage", "--id", "lead", "--json").output)] == ["tdd", "pr"]
    shown = cli("agent", "show", "--name", "lead").output
    assert "skill tdd" in shown and "skill pr" in shown and "never used" in shown


def test_a_skill_the_agent_cannot_call_says_so_in_usage_and_show_and_a_callable_one_says_nothing(cli, world, remote, lead):
    path = world.folder.parent / "agents" / "lead.toml"
    path.write_text('skills = ["tdd"]\nallowed_tools = ["Read"]\n')
    cli("library", "source", "add", "--source", "acme/skills")
    cli("skills", "pull", "--skill", "tdd")
    assert "not callable: no Skill tool: " in cli("agent", "skill", "usage", "--id", "lead").output
    assert "not callable: no Skill tool: " in cli("agent", "show", "--name", "lead").output
    path.write_text('skills = ["tdd"]\nallowed_tools = ["Read", "Skill"]\n')
    assert "not callable" not in cli("agent", "skill", "usage", "--id", "lead").output
    assert "not callable" not in cli("agent", "show", "--name", "lead").output


def test_a_skill_reserved_to_the_human_says_so_in_usage_and_show_until_its_lock_is_removed(cli, world, remote, lead):
    (remote / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: d\ndisable-model-invocation: true\n---\nBody\n")
    commit(remote)
    (world.folder.parent / "agents" / "lead.toml").write_text('skills = ["tdd"]\n')
    cli("library", "source", "add", "--source", "acme/skills")
    cli("skills", "pull", "--skill", "tdd")
    assert "not callable: human only: " in cli("agent", "skill", "usage", "--id", "lead").output
    assert "not callable: human only: " in cli("agent", "show", "--name", "lead").output
    cli("skills", "own", "--skill", "tdd")
    own = world.folder.parent / "skills" / "tdd" / "SKILL.md"
    own.write_text(own.read_text().replace("disable-model-invocation: true\n", ""))
    assert "not callable" not in cli("agent", "skill", "usage", "--id", "lead").output


def test_add_warns_on_stderr_of_a_skill_the_agent_cannot_call_and_exits_0(cli, world, remote, lead):
    cli("library", "source", "add", "--source", "acme/skills")
    agent = world.folder.parent / "agents" / "lead.toml"
    called = cli("agent", "edit", "--id", "lead", "--add-skill", "pr")
    assert called.exit_code == 0 and called.stderr == ""  # callable: nothing said
    agent.write_text('allowed_tools = ["Read"]\ndisallowed_tools = ["Skill"]\n')
    r = cli("agent", "edit", "--id", "lead", "--add-skill", "tdd")
    assert r.exit_code == 0 and r.stdout.strip() == "lead: tdd"
    assert r.stderr.startswith("lead: tdd not callable: no Skill tool: ") and "allowed_tools" in r.stderr
    assert 'skills = ["tdd"]' in agent.read_text()
    agent.write_text('allowed_tools = ["Read"]\n')  # Skill is not forbidden: install gives it
    assert cli("agent", "edit", "--id", "lead", "--add-skill", "pr").stderr == ""
    assert '"Skill"' in agent.read_text()
    assert cli("agent", "edit", "--id", "lead", "--add-skill", "ghost").exit_code == 1


def test_a_skill_reserved_to_the_human_is_made_callable_and_its_message_says_how(cli, world, remote, lead):
    (remote / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: d\ndisable-model-invocation: true\n---\nBody\n")
    commit(remote)
    (world.folder.parent / "agents" / "lead.toml").write_text('skills = ["tdd"]\n')
    cli("library", "source", "add", "--source", "acme/skills")
    cli("skills", "pull", "--skill", "tdd")
    assert "skills unlock --skill tdd" in cli("agent", "skill", "usage", "--id", "lead").output
    assert cli("skills", "unlock", "--skill", "tdd").output.strip() == "skills/tdd: callable by the model"
    assert "disable-model-invocation" not in (world.folder.parent / "skills" / "tdd" / "SKILL.md").read_text()
    assert "not callable" not in cli("agent", "skill", "usage", "--id", "lead").output
    assert cli("skills", "unlock", "--skill", "ghost").exit_code == 1


def test_a_plugin_is_pinned_by_its_folder_and_says_what_it_brings_and_a_folder_without_manifest_is_refused(cli, remote):  # 427:C1
    (remote / "plug" / ".claude-plugin").mkdir(parents=True)
    (remote / "plug" / ".claude-plugin" / "plugin.json").write_text('{"name": "plug"}')
    (remote / "plug" / "agents").mkdir()
    (remote / "plug" / "agents" / "a.md").write_text("---\nname: a\n---\n")
    commit(remote)
    cli("library", "source", "add", "--source", "acme/skills")
    cli("library", "source", "update")
    r = cli("skills", "plugin", "--source", "acme/skills", "--folder", "plug")
    assert r.exit_code == 0 and r.output.split()[:2] == ["plug", "@" + (git.revision(remote) or "")[:7]] and "plugin: 1 agent" in r.output
    refused = cli("skills", "plugin", "--source", "acme/skills", "--folder", "tdd")
    assert refused.exit_code == 2 and "tdd/.claude-plugin/plugin.json" in refused.output + refused.stderr


def test_a_plugin_that_brings_one_other_component_says_other_not_others(cli, remote):
    (remote / "plug" / ".claude-plugin").mkdir(parents=True)
    (remote / "plug" / ".claude-plugin" / "plugin.json").write_text('{"name": "plug", "outputStyles": "./styles"}')
    commit(remote)
    cli("library", "source", "add", "--source", "acme/skills")
    cli("library", "source", "update")
    r = cli("skills", "plugin", "--source", "acme/skills", "--folder", "plug")
    assert "plugin: 1 other" in r.output and "others" not in r.output

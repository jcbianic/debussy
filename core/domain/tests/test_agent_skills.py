"""An agent's skills (ADR 0066), through `Assignments.skills`: libraries plugged in (a folder, a Git repository played by a copy), the
catalogue, skills installed and uninstalled in the agent's file, and the session that runs on those alone, the repository's own given back."""

import json
import shutil
from pathlib import Path

import pytest

from debussy.agent import Assignments, AssignmentTell, Birth, Library
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def skill(root: Path, name: str, description: str = "", folder: str | None = None) -> None:
    where = root / (folder or name)
    where.mkdir(parents=True)
    (where / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {description or name + ' skill'}\n---\nBody of {name}\n")


@pytest.fixture
def library(world, tmp_path):
    (tmp_path / "agents").mkdir(exist_ok=True)
    world.fetched = []

    def fetch(url, here):
        world.fetched.append(url)
        shutil.copytree(tmp_path / "remote", here)

    lib = Library(
        world.folder.parent / "agents", tmp_path / "rt", fetch=fetch, refresh=lambda here: world.fetched.append(f"update {here.name}")
    )
    return lib


@pytest.fixture
def local(tmp_path):
    root = tmp_path / "libs" / "mine"
    skill(root, "tdd", "Test first")
    skill(root, "pr", "Write a PR body", folder="nested/pr")
    (root / "tdd" / "notes.md").write_text("more")
    return root


def agent_file(world, text='instructions = "Tu mènes."\n[persona]\nname = "Ravel"\n'):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text(text)


def test_a_folder_is_plugged_in_and_its_skills_make_the_catalogue(library, local):
    s = library.add(str(local), DIRECTOR)
    assert (s.kind, s.skills) == ("path", 2)
    assert [(x.name, x.description, x.source) for x in library.catalogue()] == [
        ("pr", "Write a PR body", str(local)),
        ("tdd", "Test first", str(local)),
    ]
    detail = library.show("tdd")
    assert "Body of tdd" in detail.text and detail.files == ["notes.md"] and detail.description == "Test first"
    assert [x.source for x in library.sources()] == [str(local)]


def test_a_source_is_refused_when_empty_unknown_plugged_already_or_asked_by_a_session(library, local, tmp_path):
    (tmp_path / "empty").mkdir()
    assert refusal(lambda: library.add(str(tmp_path / "empty"), DIRECTOR)) == (Kind.INVALID, "EMPTY_SOURCE")
    assert refusal(lambda: library.add(str(tmp_path / "nowhere"), DIRECTOR)) == (Kind.NOT_FOUND, "NO_FOLDER")
    assert refusal(lambda: library.add("not a source", DIRECTOR)) == (Kind.INVALID, "BAD_SOURCE")
    assert refusal(lambda: library.add(str(local), Caller("session", "s1"))) == (Kind.REFUSED, "DIRECTOR")
    library.add(str(local), DIRECTOR)
    assert refusal(lambda: library.add(str(local), DIRECTOR)) == (Kind.REFUSED, "EXISTS")
    assert refusal(lambda: library.remove("elsewhere", DIRECTOR)) == (Kind.NOT_FOUND, "NO_SOURCE")
    library.remove(str(local), DIRECTOR)
    assert library.sources() == [] and library.catalogue() == []


def test_a_git_source_is_cloned_into_the_runtime_updated_and_removed_with_its_copy(library, tmp_path):
    skill(tmp_path / "remote", "review", "Review a diff")
    s = library.add("acme/skills", DIRECTOR)
    assert (s.kind, s.skills) == ("remote", 1)
    assert Path(s.path).is_dir() and Path(s.path).is_relative_to(tmp_path / "rt")
    library.update("", DIRECTOR)
    assert library.update("acme/skills", DIRECTOR)[0].skills == 1
    assert refusal(lambda: library.update("other/repo", DIRECTOR)) == (Kind.NOT_FOUND, "NO_SOURCE")
    library.remove("acme/skills", DIRECTOR)
    assert not Path(s.path).exists()


def test_a_skill_is_read_only_when_the_catalogue_holds_it_and_the_first_source_wins(library, local, tmp_path):
    other = tmp_path / "libs" / "other"
    skill(other, "tdd", "Other tdd")
    library.add(str(local), DIRECTOR)
    library.add(str(other), DIRECTOR)
    assert next(x for x in library.catalogue() if x.name == "tdd").source == str(local)
    assert refusal(lambda: library.show("nope")) == (Kind.NOT_FOUND, "NO_SKILL")


def test_skills_are_installed_in_the_agents_file_and_an_unknown_name_is_refused_before_anything_is_written(world, library, local):
    agent_file(world)
    library.add(str(local), DIRECTOR)
    file = world.folder.parent / "agents" / "lead.toml"
    before = file.read_text()
    code = refusal(lambda: library.install("lead", ["tdd", "ghost"], DIRECTOR))
    assert code == (Kind.NOT_FOUND, "NO_SKILL") and file.read_text() == before
    assert library.install("lead", ["tdd"], DIRECTOR) == ["tdd"]
    assert library.install("lead", ["pr", "tdd"], DIRECTOR) == ["tdd", "pr"]
    assert library.installed("lead") == ["tdd", "pr"] and file.read_text().endswith(before)
    assert library.uninstall("lead", ["tdd"], DIRECTOR) == ["pr"]
    assert refusal(lambda: library.uninstall("lead", ["tdd"], DIRECTOR)) == (Kind.NOT_FOUND, "NOT_INSTALLED")
    assert library.uninstall("lead", ["pr"], DIRECTOR) == [] and library.installed("lead") == []
    assert refusal(lambda: library.install("lead", ["tdd"], Caller("session", "s"))) == (Kind.REFUSED, "DIRECTOR")
    assert refusal(lambda: library.install("ravel", ["tdd"], DIRECTOR)) == (Kind.NOT_FOUND, "NO_FILE")


def test_an_existing_skills_line_is_replaced_where_it_is(world, library, local):
    agent_file(world, 'skills = ["tdd"]  # mine\ninstructions = "x"\n')
    library.add(str(local), DIRECTOR)
    library.install("lead", ["pr"], DIRECTOR)
    assert (world.folder.parent / "agents" / "lead.toml").read_text() == 'skills = ["tdd", "pr"]\ninstructions = "x"\n'


def test_a_session_of_an_agent_runs_on_its_installed_skills_and_the_repositorys_instructions_given_back(world, library, local, tmp_path):
    repo = tmp_path / "work"
    (repo / ".claude" / "skills" / "mine").mkdir(parents=True)
    (repo / ".claude" / "skills" / "mine" / "SKILL.md").write_text("---\nname: mine\n---\nthe repository's own")
    (repo / "CLAUDE.md").write_text("@AGENTS.md\nSee `@not/imported.md`.\n")
    (repo / "AGENTS.md").write_text("Rule: tests first.\n")
    agent_file(world, 'skills = ["tdd"]\ninstructions = "Tu mènes."\n')
    library.add(str(local), DIRECTOR)
    assignments = Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        skills=library,
        clock=world.assignments._clock,
    )
    assignments.birth("lead-1", Birth(role="lead", owner="ticket:1", cwd=str(repo)), DIRECTOR)
    args = json.loads(assignments._store.assignment("lead-1").entry.args)  # type: ignore[union-attr]
    flag = {args[i]: args[i + 1] for i in range(len(args) - 1) if args[i].startswith("--")}
    assert flag["--setting-sources"] == "" and flag["--append-system-prompt"] == "Tu mènes."
    assert "--agents" not in args or "skills" not in json.loads(flag["--agents"])["lead"]
    plugin = Path(flag["--plugin-dir"])
    assert [p.name for p in (plugin / "skills").iterdir()] == ["tdd"]  # the repository's skill is not there
    assert json.loads((plugin / ".claude-plugin" / "plugin.json").read_text())["name"] == "debussy"
    prompt = Path(flag["--append-system-prompt-file"]).read_text()
    assert "Rule: tests first." in prompt and "imported.md" in prompt


def _launch_flags(world, library, local, tmp_path):
    agent_file(world, 'skills = ["tdd"]\ninstructions = "Tu mènes."\n')
    library.add(str(local), DIRECTOR)
    assignments = Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        skills=library,
        clock=world.assignments._clock,
    )
    assignments.birth("lead-1", Birth(role="lead", owner="ticket:1", cwd=str(tmp_path)), DIRECTOR)
    args = json.loads(assignments._store.assignment("lead-1").entry.args)  # type: ignore[union-attr]
    return {args[i]: args[i + 1] for i in range(len(args) - 1) if args[i].startswith("--")}


def test_a_session_of_an_agent_runs_the_instance_s_hooks_and_nothing_else_of_its_settings(world, library, local, tmp_path):
    hooks = {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "/abs/guard.sh"}]}]}
    claude = tmp_path / "instance-claude"
    claude.mkdir()
    (claude / "settings.json").write_text(
        json.dumps(
            {"hooks": hooks, "enabledPlugins": {"x@y": True}, "permissions": {"allow": ["Bash"]}, "env": {"A": "1"}, "model": "opus"}
        )
    )
    library._claude = claude
    flag = _launch_flags(world, library, local, tmp_path)
    assert json.loads(flag["--settings"]) == {"hooks": hooks}
    assert flag["--setting-sources"] == ""


@pytest.mark.parametrize("content", [None, "{}", '{"model": "x"}', "not json", '{"hooks": {}}', "[1]"])
def test_without_hooks_in_the_instance_s_settings_a_session_gets_no_settings_flag(world, library, local, tmp_path, content):
    claude = tmp_path / "instance-claude"
    claude.mkdir()
    if content is not None:
        (claude / "settings.json").write_text(content)
    library._claude = claude
    flag = _launch_flags(world, library, local, tmp_path)
    assert "--settings" not in flag and flag["--setting-sources"] == ""


def test_without_a_library_a_session_is_launched_as_before(world):
    agent_file(world, 'skills = ["tdd"]\n')
    world.assignments.birth("lead-1", Birth(role="lead", owner="ticket:1"), DIRECTOR)
    args = json.loads(world.assignments._store.assignment("lead-1").entry.args)
    assert "--setting-sources" not in args and "--agents" in args


# ---- what an agent did with its skills


def test_the_usage_of_an_agents_skills_adds_up_over_its_sessions_and_says_never_used_for_the_rest(world, library, local):
    agent_file(world, 'skills = ["tdd", "pr"]\n')
    library.add(str(local), DIRECTOR)
    world.assignments.skills = library  # the world's agents read the library a test plugged
    one = world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    world.agent.call(one.run, "Skill", "debussy:tdd", skill="debussy:tdd")
    world.agent.call(one.run, "Skill", "debussy:tdd", skill="debussy:tdd")
    world.agent.call(one.run, "Skill", "verify", skill="verify")
    world.agent.finish(one.run, result="ok")
    world.sessions.sweep()
    two = world.assignments.tell(AssignmentTell(name="lead-2", text="go", birth=Birth(role="lead", owner="ticket:2")))
    world.agent.call(two.run, "Skill", "tdd", skill="tdd")  # called as the catalogue says it: the same skill
    usage = {u.name: u for u in world.assignments.skill_usage("lead")}
    assert list(usage) == ["tdd", "pr", "verify"]  # installed first, in the file's order, then what was called without
    assert (usage["tdd"].calls, usage["tdd"].installed, usage["tdd"].in_catalogue, usage["tdd"].never_used) == (3, True, True, False)
    assert usage["tdd"].last_used.startswith("2026-")
    assert (usage["pr"].calls, usage["pr"].last_used, usage["pr"].never_used) == (0, "", True)
    assert (usage["verify"].calls, usage["verify"].installed, usage["verify"].in_catalogue) == (1, False, False)


def test_an_agent_with_no_file_and_no_session_has_no_usage(world):
    assert world.assignments.skill_usage("ravel") == []


def test_a_launch_of_an_isolated_agent_writes_nothing_when_what_it_gives_has_not_changed(world, library, local, tmp_path):
    repo = tmp_path / "work"
    repo.mkdir()
    (repo / "CLAUDE.md").write_text("Rule: tests first.\n")
    agent_file(world, 'skills = ["tdd"]\ninstructions = "Tu mènes."\n')
    library.add(str(local), DIRECTOR)
    assignments = Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        skills=library,
        clock=world.assignments._clock,
    )
    assignments.birth("lead-1", Birth(role="lead", owner="ticket:1", cwd=str(repo)), DIRECTOR)
    first = assignments.terms("assignment:1", "lead")
    assert first is not None and first.args is not None

    folders = [p for p in (tmp_path / "rt").rglob("*") if p.is_dir()]
    for p in (tmp_path / "rt").rglob("*"):  # what a rewrite would need: write permission
        p.chmod(0o555 if p.is_dir() else 0o444)
    try:
        again = assignments.terms("assignment:1", "lead")  # the pass reads it for each session that waits
    finally:
        for p in folders:
            p.chmod(0o755)
        for p in (tmp_path / "rt").rglob("*"):
            p.chmod(0o755 if p.is_dir() else 0o644)
    assert again is not None and again.args == first.args

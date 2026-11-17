"""An agent's skills (ADR 0066), through `Assignments.skills`: libraries plugged in (a folder, a Git repository played by a copy), the
catalogue, skills installed and uninstalled in the agent's file, and the session that runs on those alone, the repository's own given back."""

import json
import shutil
from pathlib import Path

import pytest

from debussy.agent import Assignments, Birth, Library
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
        world.ledger, world.sessions, agents=world.folder.parent / "agents", skills=library, clock=world.assignments._clock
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


def test_without_a_library_a_session_is_launched_as_before(world):
    agent_file(world, 'skills = ["tdd"]\n')
    world.assignments.birth("lead-1", Birth(role="lead", owner="ticket:1"), DIRECTOR)
    args = json.loads(world.assignments._store.assignment("lead-1").entry.args)  # type: ignore[union-attr]
    assert "--setting-sources" not in args and "--agents" in args

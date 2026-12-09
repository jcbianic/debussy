"""An agent's skills (ADR 0066, ADR 0077, ADR 0116): installed and uninstalled in its file, and the session that runs on those alone, the
repository's own given back, what it did with them and whether they can be called. The catalogue they are installed from is the fonds' (`test_library_skills.py`)."""

import shutil
import tomllib
from pathlib import Path
from typing import Any

import pytest

from conftest import LocalLibrary as Remote
from conftest import write_agent
from debussy import git
from debussy.agent import AgentEdit, Assignments, AssignmentTell, Birth, parse_agent
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Kit

SESSION = Caller("session", "s1")


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def remote(tmp_path):
    r = Remote(tmp_path / "remote")
    r.skill("tdd", "Test first", folder="skills/tdd")
    r.skill("pr", "Write a PR body", folder="skills/pr")
    (r.root / "skills" / "tdd" / "notes.md").write_text("more")
    r.commit()
    return r


@pytest.fixture
def library(world, tmp_path, remote):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    world.fetched = []

    def fetch(url, here):  # every library is the local one: what an address says, a test does not reach
        world.fetched.append(url)
        git.clone(f"file://{remote.root}", here)

    return world.fonds(tmp_path / "rt", fetch)


def agent_file(world, text='instructions = "Tu mènes."\n', id="lead"):
    write_agent(world.folder.parent / "agents", id, text, 'name = "Ravel"\n')


def toml(world) -> dict[str, Any]:
    return tomllib.loads((world.folder.parent / "library.toml").read_text())


def installable(library):
    """The names an agent may install: the catalogue's skills the instance owns or has pulled."""
    return {s.name for s in library.catalogue() if s.state != "library"}


def by_name(library, id=""):
    return {s.name: s for s in library.catalogue(id)}


# ---- installed


def test_skills_are_installed_in_the_agents_file_a_librarys_pulled_first_an_unknown_refused_before_anything(world, library):
    agent_file(world)
    library.add("acme/skills", DIRECTOR)
    file = world.folder.parent / "agents" / "lead.toml"
    before = file.read_text()
    assert refusal(lambda: world.assignments._skills.install("lead", ["tdd", "ghost"], DIRECTOR)) == (Kind.NOT_FOUND, "NO_SKILL")
    assert file.read_text() == before and "skill" not in toml(world)
    assert world.assignments._skills.install("lead", ["tdd"], DIRECTOR) == ["tdd"]
    assert by_name(library, "lead")["tdd"].state == "pulled" and by_name(library, "lead")["tdd"].installed
    assert world.assignments._skills.install("lead", ["pr", "tdd"], DIRECTOR) == ["tdd", "pr"]
    assert world.assignments._skills.read("lead") == ["tdd", "pr"] and file.read_text() == before + 'skills = ["tdd", "pr"]\n'
    assert world.assignments._skills.uninstall("lead", ["tdd"], DIRECTOR) == ["pr"]
    assert refusal(lambda: world.assignments._skills.uninstall("lead", ["tdd"], DIRECTOR)) == (Kind.NOT_FOUND, "NOT_INSTALLED")
    assert refusal(lambda: world.assignments._skills.install("lead", ["tdd"], SESSION)) == (Kind.REFUSED, "DIRECTOR")
    assert refusal(lambda: world.assignments._skills.install("ravel", ["tdd"], DIRECTOR)) == (Kind.NOT_FOUND, "NO_FILE")


def test_an_existing_skills_line_is_replaced_where_it_is(world, library):
    agent_file(world, 'skills = ["tdd"]  # mine\ninstructions = "x"\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    world.assignments._skills.install("lead", ["pr"], DIRECTOR)
    assert (world.folder.parent / "agents" / "lead.toml").read_text() == 'skills = ["tdd", "pr"]\ninstructions = "x"\n'


# ---- a session


def isolated(world, library, repo, name="lead-1"):
    assignments = Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        upstream=world.library,
        isolated=True,
        clock=world.assignments._clock,
    )
    assignments.birth(name, Birth(role="lead", owner=f"ticket:{name}", cwd=str(repo)), DIRECTOR)
    return assignments, Kit.model_validate_json(assignments._store.assignment(name).entry.kit)  # type: ignore[union-attr]


def test_a_session_of_an_agent_runs_on_its_installed_skills_and_the_repositorys_instructions_given_back(world, library, tmp_path):
    repo = tmp_path / "work"
    (repo / ".claude" / "skills" / "mine").mkdir(parents=True)
    (repo / ".claude" / "skills" / "mine" / "SKILL.md").write_text("---\nname: mine\n---\nthe repository's own")
    (repo / "CLAUDE.md").write_text("@AGENTS.md\nSee `@not/imported.md`.\n")
    (repo / "AGENTS.md").write_text("Rule: tests first.\n")
    agent_file(world, 'skills = ["tdd", "review", "gone"]\ninstructions = "Tu mènes."\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    library.write("review", "Ours", DIRECTOR)
    _, kit = isolated(world, library, repo)
    assert kit.isolated and kit.instructions == "Tu mènes."
    assert kit.skills is None  # its skills are the folders of those installed, not a list of names
    assert sorted(kit.folders) == ["review", "tdd"]  # the repository's skill is not there, nor one gone
    assert (Path(kit.folders["tdd"]) / "notes.md").is_file()
    prompt = kit.context
    assert "Rule: tests first." in prompt and "imported.md" in prompt


def test_a_session_on_a_machine_without_the_pulled_skill_downloads_it_or_starts_without(world, library, remote, tmp_path):
    repo = tmp_path / "work"
    repo.mkdir()
    agent_file(world, 'skills = ["tdd"]\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    shutil.rmtree(tmp_path / "rt")
    _, kit = isolated(world, library, repo)
    assert list(kit.folders) == ["tdd"] and (Path(kit.folders["tdd"]) / "SKILL.md").is_file()
    shutil.rmtree(tmp_path / "rt")
    shutil.rmtree(remote.root)  # the library is gone: the session starts without the skill
    _, kit = isolated(world, library, repo, "lead-2")
    assert kit.folders == {} and kit.isolated


def test_isolation_says_an_installed_skill_with_no_folder_is_missing(world, library):
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    role = parse_agent("lead", {"skills": ["tdd", "pr", "gone"]}, "lead")
    got = world.assignments._skills.isolation(role, "")
    assert list(got.folders) == ["tdd"]
    assert got.missing == ("pr", "gone")  # `pr` is offered, not pinned; `gone` is offered by none: neither is dropped in silence


def test_the_agent_view_lists_its_missing_skills(world, library):
    agent_file(world, 'skills = ["tdd", "pr", "gone"]\ninstructions = "Tu mènes."\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    assert world.assignments.agent("lead").agent.skills_missing == ["pr", "gone"]


def test_without_a_library_a_session_is_launched_as_before(world):
    agent_file(world, 'skills = ["tdd"]\n')
    world.assignments.birth("lead-1", Birth(role="lead", owner="ticket:1"), DIRECTOR)
    kit = Kit.model_validate_json(world.assignments._store.assignment("lead-1").entry.kit)
    assert not kit.isolated and kit.skills == ("tdd",) and kit.folders == {}


# ---- what an agent did with its skills


def test_the_usage_of_an_agents_skills_adds_up_over_its_sessions_and_says_never_used_for_the_rest(world, library):
    agent_file(world, 'skills = ["tdd", "pr"]\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd", "pr"], DIRECTOR)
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


def test_a_launch_of_an_isolated_agent_writes_nothing_when_what_it_gives_has_not_changed(world, library, tmp_path):
    repo = tmp_path / "work"
    repo.mkdir()
    (repo / "CLAUDE.md").write_text("Rule: tests first.\n")
    agent_file(world, 'skills = ["tdd"]\ninstructions = "Tu mènes."\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    assignments, _ = isolated(world, library, repo)
    first = assignments.terms("assignment:1", "lead")
    assert first is not None and first.kit is not None and first.kit.folders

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
    assert again is not None and again.kit == first.kit


# ---- whether an installed skill can be called (ADR 0066 §5, amended)


def uncallable(world, library, text: str) -> dict[str, str]:
    agent_file(world, text)
    if not library.sources():
        library.add("acme/skills", DIRECTOR)
        library.pull(["tdd", "pr"], DIRECTOR)
    return {u.name: u.uncallable for u in world.assignments.skill_usage("lead")}


def test_a_skill_installed_on_an_agent_without_the_skill_tool_says_no_tool(world, library):
    assert uncallable(world, library, 'skills = ["tdd"]\nallowed_tools = ["Read"]\n') == {"tdd": "no_tool"}


def test_a_callable_skill_and_one_called_without_being_installed_say_nothing(world, library):
    assert uncallable(world, library, 'skills = ["tdd"]\nallowed_tools = ["Read", "Skill"]\n') == {"tdd": ""}
    assert uncallable(world, library, 'skills = ["tdd"]\n') == {"tdd": ""}  # no tool written: every tool
    agent_file(world, 'allowed_tools = ["Read"]\n')
    one = world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    world.agent.call(one.run, "Skill", "verify", skill="verify")
    assert {u.name: u.uncallable for u in world.assignments.skill_usage("lead")} == {"verify": ""}


def test_the_reason_reads_the_agent_s_file_of_today_not_what_an_assignment_kept(world, library):
    agent_file(world, 'skills = ["tdd"]\nallowed_tools = ["Read"]\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    assert world.assignments.skill_usage("lead")[0].uncallable == "no_tool"
    agent_file(world, 'skills = ["tdd"]\nallowed_tools = ["Read", "Skill"]\n')  # the assignment keeps the agent of its birth
    assert world.assignments.skill_usage("lead")[0].uncallable == ""


def test_an_agent_file_that_does_not_read_gives_no_reason(world, library):
    agent_file(world, 'skills = ["tdd"]\nallowed_tools = ["Read"]\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    assert world.assignments._uncallable("lead") == {"tdd": "no_tool"}
    agent_file(world, "skills = [\n")
    assert world.assignments._uncallable("lead") == {}


# ---- a skill reserved to the human


def lock(remote, name="tdd", head="disable-model-invocation: true"):
    """The skill `name` of the remote rewritten with `head` among its front matter, committed."""
    folder = remote.root / "skills" / name
    (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\n{head}\n---\nBody\n")
    return remote.commit("lock")


def pulled(world, library, remote, head="disable-model-invocation: true", skills='skills = ["tdd"]\n'):
    lock(remote, head=head)
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    agent_file(world, skills)
    return world.assignments._uncallable("lead")


@pytest.mark.parametrize("value", ["true", "True", '"true"', "'true'"])
def test_a_skill_whose_head_says_disable_model_invocation_is_human_only(world, library, remote, value):
    assert pulled(world, library, remote, f"disable-model-invocation: {value}") == {"tdd": "human_only"}
    assert world.assignments.skill_usage("lead")[0].uncallable == "human_only"


@pytest.mark.parametrize("head", ["user-invocable: false", "disable-model-invocation: false", "disable-model-invocation: no"])
def test_user_invocable_false_or_disable_false_is_not_a_lock(world, library, remote, head):
    assert pulled(world, library, remote, head) == {}


def test_the_lock_is_read_in_the_instance_s_copy_before_the_pulled_one(world, library, remote):
    assert pulled(world, library, remote) == {"tdd": "human_only"}
    library.own("tdd", DIRECTOR)
    skill = world.folder.parent / "skills" / "tdd" / "SKILL.md"
    skill.write_text(skill.read_text().replace("disable-model-invocation: true\n", ""))  # the Director unlocks it in the instance
    assert world.assignments._uncallable("lead") == {}


def test_a_pulled_skill_is_read_at_its_version_when_the_runtime_has_no_folder(world, library, remote, tmp_path):
    assert pulled(world, library, remote) == {"tdd": "human_only"}
    shutil.rmtree(tmp_path / "rt" / "library" / "pulled")
    lock(remote, head="user-invocable: true")  # the source moved on; the copy of the source is still checked out at the pin
    library.update("acme/skills", DIRECTOR)
    world.fetched.clear()
    assert world.assignments._uncallable("lead") == {"tdd": "human_only"}
    assert world.fetched == [] and not (tmp_path / "rt" / "library" / "pulled").exists()


def test_nothing_readable_gives_no_reason_and_downloads_nothing(world, library, remote, tmp_path):
    assert pulled(world, library, remote) == {"tdd": "human_only"}
    shutil.rmtree(tmp_path / "rt" / "library" / "pulled")
    shutil.rmtree(tmp_path / "rt" / "library" / "sources")
    world.fetched.clear()
    assert world.assignments._uncallable("lead") == {}
    assert world.fetched == []


def test_no_tool_comes_before_the_lock(world, library, remote):
    assert pulled(world, library, remote, skills='skills = ["tdd"]\nallowed_tools = ["Read"]\n') == {"tdd": "no_tool"}


# ---- the warning at install


def installing(world, library, remote, names, skills="", tools='allowed_tools = ["Read"]\n'):
    if not library.sources():
        lock(remote, "tdd")
        library.add("acme/skills", DIRECTOR)
    agent_file(world, skills + tools)
    return world.assignments.edit("lead", AgentEdit(install=names), DIRECTOR)


def test_installing_a_skill_the_agent_cannot_call_installs_it_and_says_why(world, library, remote):
    done = installing(world, library, remote, ["tdd"], tools='allowed_tools = ["Read"]\ndisallowed_tools = ["Skill"]\n')
    assert done.skills == ["tdd"] and done.uncallable == {"tdd": "no_tool"}
    assert world.assignments._skills.read("lead") == ["tdd"]
    locked = installing(world, library, remote, ["tdd"], tools='allowed_tools = ["Read", "Skill"]\n')
    assert locked.uncallable == {"tdd": "human_only"}


def test_only_the_skills_just_installed_are_announced(world, library, remote):
    done = installing(
        world, library, remote, ["pr"], skills='skills = ["tdd"]\n', tools='allowed_tools = ["Read"]\ndisallowed_tools = ["Skill"]\n'
    )
    assert done.skills == ["tdd", "pr"] and done.uncallable == {"pr": "no_tool"}  # tdd, installed before, is not announced
    assert installing(world, library, remote, ["tdd"], tools="").uncallable == {"tdd": "human_only"}
    assert installing(world, library, remote, ["pr"], tools="").uncallable == {}  # callable: nothing said


def test_installing_reads_no_session(world, library, remote, monkeypatch):
    def fail(*a, **k):
        raise AssertionError("install read a session")

    monkeypatch.setattr(world.assignments._sessions, "skill_calls", fail)
    assert installing(world, library, remote, ["tdd"], tools='allowed_tools = ["Read"]\ndisallowed_tools = ["Skill"]\n').uncallable == {
        "tdd": "no_tool"
    }


# ---- the Skill tool given at install


def tools_of(world):
    return tomllib.loads((world.folder.parent / "agents" / "lead.toml").read_text()).get("allowed_tools")


def test_installing_a_skill_adds_the_skill_tool_to_the_tools_the_file_writes(world, library, remote):
    done = installing(world, library, remote, ["pr"])  # allowed_tools = ["Read"]
    assert tools_of(world) == ["Read", "Skill"] and done.uncallable == {}
    installing(world, library, remote, ["pr"])  # again: not added twice
    assert tools_of(world) == ["Read", "Skill"]


def test_installing_touches_no_tool_when_none_is_written_or_the_file_has_skill_already(world, library, remote):
    installing(world, library, remote, ["pr"], tools="allowed_tools = []\n")
    assert tools_of(world) == []
    installing(world, library, remote, ["pr"], tools="")
    assert tools_of(world) is None
    installing(world, library, remote, ["pr"], tools='allowed_tools = ["Skill(pr)"]\n')
    assert tools_of(world) == ["Skill(pr)"]


def test_installing_adds_no_skill_tool_the_agent_or_the_instance_forbids_and_still_says_no_tool(world, library, remote):
    done = installing(world, library, remote, ["pr"], tools='allowed_tools = ["Read"]\ndisallowed_tools = ["Skill"]\n')
    assert tools_of(world) == ["Read"] and done.uncallable == {"pr": "no_tool"}
    world.assignments._denied = ("Skill",)
    done = installing(world, library, remote, ["pr"])
    assert tools_of(world) == ["Read"] and done.uncallable == {"pr": "no_tool"}


# ---- making a pulled skill callable


def unlockable(world, library, remote, head="disable-model-invocation: true\nuser-invocable: false"):
    pulled(world, library, remote, head)
    return world.folder.parent / "skills" / "tdd" / "SKILL.md"


def test_making_a_pulled_skill_callable_adopts_it_and_removes_the_one_line_of_its_head(world, library, remote):
    skill = unlockable(world, library, remote)
    library.unlock("tdd", DIRECTOR)
    assert skill.read_text() == "---\nname: tdd\ndescription: d\nuser-invocable: false\n---\nBody\n"
    assert (skill.parent / "notes.md").read_text() == "more"
    assert by_name(library)["tdd"].state == "own" and world.assignments._uncallable("lead") == {}


def test_making_callable_leaves_a_body_that_cites_the_line_and_a_skill_already_the_instance_s(world, library, remote):
    skill = unlockable(world, library, remote)
    library.own("tdd", DIRECTOR)
    skill.write_text("---\nname: tdd\ndisable-model-invocation: true\n---\ndisable-model-invocation: true\n")
    library.unlock("tdd", DIRECTOR)
    assert skill.read_text() == "---\nname: tdd\n---\ndisable-model-invocation: true\n"


def test_making_callable_refuses_as_own_does(world, library, remote):
    assert refusal(lambda: library.unlock("tdd", SESSION))[0] == Kind.REFUSED
    assert refusal(lambda: library.unlock("nope", DIRECTOR)) == (Kind.NOT_FOUND, "NO_SKILL")
    library.add("acme/skills", DIRECTOR)
    assert refusal(lambda: library.unlock("tdd", DIRECTOR)) == (Kind.REFUSED, "NOT_PULLED")


def test_the_libraries_usage_reads_the_names_the_sessions_called(world, library):
    agent_file(world, 'skills = ["tdd"]\n')
    library.add("acme/skills", DIRECTOR)
    library.pull(["tdd", "pr"], DIRECTOR)
    one = world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    world.agent.call(one.run, "Skill", "debussy:tdd", skill="debussy:tdd")
    world.agent.call(one.run, "Skill", "verify", skill="verify")
    (shown,) = library.sources(used=True)
    assert (shown.available, shown.pulled, shown.adopted, shown.used) == (2, 2, 1, 1)


def test_a_hidden_folder_of_a_repository_is_a_library_and_its_skills_are_offered(world, library, remote):
    remote.skill("hid", "Hidden one", folder=".claude/skills/hid")
    remote.commit()
    for source in ("acme/skills", "acme/skills/.claude", "https://github.com/acme/skills/tree/main/.claude"):
        library.add(source, DIRECTOR)
        found = by_name(library)
        assert found["hid"].path == ".claude/skills/hid", source
        assert ("tdd" in found) == (source == "acme/skills"), source
        library.remove(library.sources()[0].source, DIRECTOR)
    library.add("acme/skills/.claude", DIRECTOR)
    assert library.pull(["hid"], DIRECTOR) == ["hid"]
    agent_file(world, 'skills = ["hid"]\n')
    repo = world.folder.parent / "work"
    repo.mkdir()
    _, kit = isolated(world, library, repo)
    assert (Path(kit.folders["hid"]) / "SKILL.md").is_file()


@pytest.mark.proves("427:C8")
def test_a_call_of_a_plugin_s_skill_counts_for_the_plugin_installed():
    from debussy.library import bare

    assert (bare("impeccable:impeccable"), bare("debussy:tdd"), bare("tdd")) == ("impeccable", "tdd", "tdd")

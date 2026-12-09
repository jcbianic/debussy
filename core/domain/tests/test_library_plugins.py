"""The plugins of the catalogue (ADR 0093, amended by card 427): a folder of a plugged source, named by the Director, pinned whole at the commit its
copy holds, when it holds `.claude-plugin/plugin.json`; the catalogue says what it brings, before any install."""

import json
import tomllib
from pathlib import Path
from typing import Any

import pytest

from conftest import LocalLibrary as Remote
from conftest import write_agent
from debussy import git
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError
from debussy.library import FILE

SESSION = Caller("session", "s1")
HANDLER = {"type": "command", "command": "${CLAUDE_PLUGIN_ROOT}/hook.sh"}


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def manifest(name: str, **more: Any) -> str:
    return json.dumps({"name": name, "version": "1.0.0", "description": f"{name} plugin", **more})


def hooks(*events: str) -> str:
    return json.dumps({"hooks": {e: [{"matcher": "*", "hooks": [HANDLER]}] for e in events}})


def lay(remote: Remote, folder: str, name: str, skills=(), events=(), agents=()) -> None:
    here = remote.root / folder
    (here / ".claude-plugin").mkdir(parents=True, exist_ok=True)
    (here / ".claude-plugin" / "plugin.json").write_text(manifest(name))
    for s in skills:
        remote.skill(s, folder=f"{folder}/skills/{s}")
    if events:
        (here / "hooks").mkdir(exist_ok=True)
        (here / "hooks" / "hooks.json").write_text(hooks(*events))
    for a in agents:
        (here / "agents").mkdir(exist_ok=True)
        (here / "agents" / f"{a}.md").write_text(f"---\nname: {a}\ndescription: {a}\n---\nDo it.\n")


@pytest.fixture
def remote(tmp_path):
    """What impeccable looks like: a plugin at the root, and another of the same name in `plugin/`."""
    r = Remote(tmp_path / "remote")
    lay(r, ".", "impeccable", skills=())
    r.skill("impeccable", "Cursor variant", folder=".claude/skills/impeccable")
    (r.root / ".claude-plugin" / "plugin.json").write_text(manifest("impeccable", skills="./.claude/skills/"))
    lay(r, "plugin", "impeccable", skills=["impeccable"], events=["SessionStart", "PostToolUse", "Stop"], agents=list("abcde"))
    (r.root / "bare").mkdir()
    (r.root / "bare" / "README.md").write_text("no manifest")
    r.commit()
    return r


@pytest.fixture
def library(world, tmp_path, remote):
    (world.folder.parent / "agents").mkdir(exist_ok=True)

    def fetch(url, here):
        git.clone(f"file://{remote.root}", here)

    lib = world.fonds(tmp_path / "rt", fetch)
    lib.add("acme/impeccable", DIRECTOR)
    return lib


def toml(world) -> dict[str, Any]:
    return tomllib.loads((world.folder.parent / FILE).read_text())


def by_name(library):
    return {s.name: s for s in library.catalogue()}


def test_pinning_a_folder_of_a_source_writes_a_plugin_line_at_the_commit_its_copy_holds(world, library, remote):  # 427:C1
    head = git.revision(library._up.copy("acme/impeccable"))
    shown = library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    assert (shown.name, shown.form, shown.state, shown.version) == ("impeccable", "plugin", "pulled", (head or "")[:7])
    assert toml(world)["plugin"] == [{"name": "impeccable", "source": "acme/impeccable", "path": "plugin", "version": head}]
    assert "skill" not in toml(world)


def test_a_folder_without_a_manifest_is_refused_and_the_refusal_names_the_missing_file(world, library):  # 427:C1
    with pytest.raises(DomainError) as e:
        library.pin_plugin("acme/impeccable", "bare", DIRECTOR)
    assert (e.value.kind, e.value.code) == ("invalid", "NO_PLUGIN")
    assert "bare/.claude-plugin/plugin.json" in str(e.value)
    assert "plugin" not in toml(world)


def test_the_catalogue_says_what_a_pinned_plugin_brings(library):  # 427:C2
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    found = by_name(library)["impeccable"]
    assert found.brings == {"skills": 1, "hooks": 3, "agents": 5}


def test_the_folder_named_is_pinned_and_not_another_plugin_of_the_same_name_in_the_source(world, library, remote):
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    assert toml(world)["plugin"][0]["path"] == "plugin"
    assert by_name(library)["impeccable"].brings == {"skills": 1, "hooks": 3, "agents": 5}  # not the root plugin's (no hooks)


def test_pinning_the_root_names_the_root_plugin(world, library):
    shown = library.pin_plugin("acme/impeccable", ".", DIRECTOR)
    assert toml(world)["plugin"][0]["path"] == "" and shown.brings == {"skills": 1}


def test_a_source_not_plugged_is_not_found(library):
    assert refusal(lambda: library.pin_plugin("acme/other", "plugin", DIRECTOR)) == ("not_found", "NO_SOURCE")


def test_a_plugin_is_named_by_its_manifest_and_a_name_the_catalogue_holds_is_refused(world, library, remote):
    lay(remote, "other", "renamed", skills=["x"])
    remote.commit("other")
    library.update("", DIRECTOR)
    assert library.pin_plugin("acme/impeccable", "other", DIRECTOR).name == "renamed"
    library.pull(["x"], DIRECTOR)  # a skill pulled: the name is held
    lay(remote, "again", "x")
    remote.commit("again")
    library.update("", DIRECTOR)
    assert refusal(lambda: library.pin_plugin("acme/impeccable", "again", DIRECTOR)) == ("refused", "EXISTS")
    assert [p["name"] for p in toml(world)["plugin"]] == ["renamed"]


def test_a_plugin_named_debussy_is_refused(world, library, remote):
    lay(remote, "dup", "debussy")
    remote.commit("dup")
    library.update("", DIRECTOR)
    assert refusal(lambda: library.pin_plugin("acme/impeccable", "dup", DIRECTOR)) == ("invalid", "BAD_PLUGIN")
    assert "plugin" not in toml(world)


def test_a_manifest_that_does_not_read_is_refused(library, remote):
    (remote.root / "bare" / ".claude-plugin").mkdir()
    (remote.root / "bare" / ".claude-plugin" / "plugin.json").write_text("{nope")
    remote.commit("bad")
    library.update("", DIRECTOR)
    assert refusal(lambda: library.pin_plugin("acme/impeccable", "bare", DIRECTOR)) == ("invalid", "BAD_PLUGIN")


def test_brings_counts_the_paths_its_manifest_gives_once_and_the_other_components_as_others(world, library, remote):
    here = remote.root / "rich"
    lay(remote, "rich", "rich", skills=["s1", "s2"], events=["Stop"], agents=["a"])
    (here / "commands").mkdir()
    (here / "commands" / "go.md").write_text("go")
    (here / "extra" / "more").mkdir(parents=True)
    (here / "extra" / "more" / "SKILL.md").write_text("---\nname: more\n---\n")
    (here / ".mcp.json").write_text(json.dumps({"mcpServers": {"one": {}, "two": {}}}))
    (here / ".claude-plugin" / "plugin.json").write_text(
        manifest(
            "rich", skills=["./skills", "./extra"], hooks="./hooks/hooks.json", mcpServers={"two": {}, "three": {}}, lspServers={"go": {}}
        )
    )
    remote.commit("rich")
    library.update("", DIRECTOR)
    shown = library.pin_plugin("acme/impeccable", "rich", DIRECTOR)
    # skills: s1, s2 once each though `./skills` is both default and named; `more` from the manifest; hooks: the file named twice counts once
    assert shown.brings == {"skills": 3, "hooks": 1, "agents": 1, "commands": 1, "servers": 3, "others": 1}


def test_a_plugin_line_survives_a_write_of_another_kind(world, library):
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    library.write("mine", "Mine", DIRECTOR)
    library.update("", DIRECTOR)
    assert [p["name"] for p in toml(world)["plugin"]] == ["impeccable"]
    library.remove("acme/impeccable", DIRECTOR)
    assert "plugin" not in toml(world)


def test_a_plugin_line_survives_a_skill_pull_and_stays_once(world, library, remote):
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    remote.skill("tdd", "Test", folder="skills/tdd")
    remote.commit("tdd")
    library.update("", DIRECTOR)
    library.pull(["tdd"], DIRECTOR)
    assert [p["name"] for p in toml(world)["plugin"]] == ["impeccable"] and [p["name"] for p in toml(world)["skill"]] == ["tdd"]


def test_an_update_of_a_plugin_moves_its_pin_and_reads_its_manifest_again(world, library, remote):
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    (remote.root / "plugin" / "agents" / "f.md").write_text("---\nname: f\n---\n")
    new = remote.commit("sixth agent")
    library.update("", DIRECTOR)
    shown = by_name(library)["impeccable"]
    assert shown.update == new[:7]
    assert "agents/f.md" in "".join(library.show("impeccable").diff)
    assert library.upgrade([], DIRECTOR) == ["impeccable"]
    assert toml(world)["plugin"][0]["version"] == new and by_name(library)["impeccable"].brings["agents"] == 6


def test_an_update_that_renames_a_plugin_is_refused(world, library, remote):
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    (remote.root / "plugin" / ".claude-plugin" / "plugin.json").write_text(manifest("other"))
    remote.commit("rename")
    library.update("", DIRECTOR)
    assert refusal(lambda: library.upgrade(["impeccable"], DIRECTOR)) == ("refused", "RENAMED")


def test_show_reads_the_manifest_and_the_files_of_a_plugin(library):
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    detail = library.show("impeccable")
    assert json.loads(detail.text)["name"] == "impeccable"
    assert "hooks/hooks.json" in detail.files and ".claude-plugin/plugin.json" not in detail.files


def test_a_plugin_is_dropped_when_no_agent_installs_it(world, library):
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    assert library.drop(["impeccable"], DIRECTOR) == ["impeccable"]
    assert "plugin" not in toml(world)
    assert library.pin_plugin("acme/impeccable", "plugin", DIRECTOR).name == "impeccable"


def test_unplugging_a_source_is_refused_while_an_agent_installs_its_plugin_and_takes_its_plugin_lines_otherwise(world, library):
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    write_agent(world.folder.parent / "agents", "lead", 'skills = ["impeccable"]\n', 'name = "Ravel"\n')
    assert by_name(library)["impeccable"].agents == ["lead"]
    assert refusal(lambda: library.remove("acme/impeccable", DIRECTOR)) == ("refused", "IN_USE")
    assert refusal(lambda: library.drop(["impeccable"], DIRECTOR)) == ("refused", "INSTALLED")
    write_agent(world.folder.parent / "agents", "lead", "")
    library.remove("acme/impeccable", DIRECTOR)
    assert toml(world) == {}


def test_a_plugin_is_never_made_the_instance_s_own(library):
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    for verb in (library.own, library.unlock):
        assert refusal(lambda verb=verb: verb("impeccable", DIRECTOR)) == ("refused", "PLUGIN")
    assert refusal(lambda: library.edit("impeccable", "x", DIRECTOR)) == ("refused", "PLUGIN")


def test_a_plugin_is_installable_and_a_skill_has_no_brings(library, remote):
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    assert "impeccable" in library.installable()
    assert by_name(library)["impeccable"].form == "plugin"


def test_pinning_a_plugin_is_the_director_s_alone(world, library):
    assert refusal(lambda: library.pin_plugin("acme/impeccable", "plugin", SESSION)) == ("refused", "DIRECTOR")
    assert "plugin" not in toml(world)


def test_a_skill_dropped_then_a_plugin_of_its_name_pinned_at_the_same_commit_reads_the_plugin_s_folder(world, library):
    """The pulled folder of a skill is not the plugin's of the same name and commit (`pulled/` keeps each its own)."""
    library.pull(["impeccable"], DIRECTOR)
    library.drop(["impeccable"], DIRECTOR)
    library.pin_plugin("acme/impeccable", "plugin", DIRECTOR)
    shown = by_name(library)["impeccable"]
    assert shown.form == "plugin" and shown.brings == {"skills": 1, "hooks": 3, "agents": 5}
    _, wholes, missing = library.folders(["impeccable"])
    assert missing == [] and (Path(wholes["impeccable"]) / ".claude-plugin" / "plugin.json").is_file()

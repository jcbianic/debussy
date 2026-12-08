"""The plugins of the catalogue (ADR 0093, amended by card 427): a folder of a plugged source, named by the Director, pinned whole at the commit its
copy holds, when it holds `.claude-plugin/plugin.json`; the catalogue says what it brings, before any install."""

import json
import tomllib
from typing import Any

import pytest

from conftest import LocalLibrary as Remote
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
    assert (shown.name, shown.form, shown.state, shown.version) == ("impeccable", "plugin", "pulled", head[:7])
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

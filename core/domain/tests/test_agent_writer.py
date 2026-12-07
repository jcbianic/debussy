"""The one door that writes the keys of an agent's file (`Folder.write`, `identity.with_keys`): several keys in one write, under the
agents' lock, by a temporary file and a `replace`, and a file the grammar refuses never reaches the disk. Reached through the package:
the title (`Assignments.edit`) and the skills (`Installed.install`) are its two callers."""

import fcntl
import os
import threading

import pytest

from debussy.agent import AgentEdit
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError

FILE = 'instructions = "Tu mènes."  # keep\nmodel = "opus"\n\n[[requires]]\nsources = ["a/b"]\n'


@pytest.fixture
def lead(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text(FILE)
    return folder / "lead.toml"


@pytest.fixture
def skills(world, lead):
    """A library over the world's agents, holding 20 skills of the instance's own: nothing to pull, `install` only writes the file."""
    names = [f"s{i}" for i in range(20)]
    for n in names:
        (lead.parent.parent / "skills" / n).mkdir(parents=True)
        (lead.parent.parent / "skills" / n / "SKILL.md").write_text(f"---\nname: {n}\ndescription: d\n---\n")
    installer = world.assignments._skills  # the skills of the world's agents, the instance's own
    installer.names = names  # type: ignore[attr-defined]
    return installer


def test_the_title_and_the_description_are_written_in_one_replace(world, lead, monkeypatch):
    replaced = []
    real = os.replace

    def replace(a, b):
        replaced.append(b)
        real(a, b)

    monkeypatch.setattr(os, "replace", replace)
    world.assignments.edit("lead", AgentEdit(title="Cheffe", description="Elle mène."), DIRECTOR)
    assert replaced == [lead] and 'title = "Cheffe"' in lead.read_text() and 'description = "Elle mène."' in lead.read_text()


def test_the_agents_lock_is_held_while_the_file_is_replaced(world, lead, monkeypatch):
    held = []
    real = os.replace

    def replace(a, b):
        with (world.folder.parent / "runtime" / "agents.lock").open("w") as other:
            try:
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held.append(False)
            except BlockingIOError:
                held.append(True)
        real(a, b)

    monkeypatch.setattr(os, "replace", replace)
    world.assignments.edit("lead", AgentEdit(title="T", description=""), DIRECTOR)
    assert held == [True]


def test_concurrent_writers_lose_no_key(skills, lead):
    errors = []

    def install(name):
        try:
            skills.install("lead", [name], DIRECTOR)
        except Exception as e:  # pragma: no cover - the failure is the assertion below
            errors.append(e)

    threads = [threading.Thread(target=install, args=(n,)) for n in skills.names]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors and sorted(skills.read("lead")) == sorted(skills.names)


def test_a_write_that_fails_before_its_replace_leaves_the_file_byte_for_byte_and_no_temporary_file(world, lead, monkeypatch):
    def boom(a, b):
        raise OSError("disk gone")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError, match="disk gone"):
        world.assignments.edit("lead", AgentEdit(title="T", description="d"), DIRECTOR)
    assert lead.read_bytes() == FILE.encode() and sorted(p.name for p in lead.parent.iterdir()) == ["lead.toml"]


def test_a_file_the_grammar_refuses_is_never_written(skills, lead):
    text = FILE.replace('model = "opus"', 'effort = "ultra"')
    lead.write_text(text)
    with pytest.raises(DomainError) as e:
        skills.install("lead", ["s1"], DIRECTOR)
    assert e.value.code == "BAD_AGENT" and lead.read_text() == text and sorted(p.name for p in lead.parent.iterdir()) == ["lead.toml"]


def test_a_write_is_read_back_at_once(world, lead):
    assert world.assignments.agents().agents[0].title == ""
    world.assignments.edit("lead", AgentEdit(title="Cheffe", description=""), DIRECTOR)
    assert world.assignments.agents().agents[0].title == "Cheffe"


def test_a_new_key_goes_after_the_last_line_before_the_first_table_and_a_line_is_replaced_whole(skills, lead):
    lead.write_text('instructions = "x"\nskills = ["s0"]  # mine\n\n[[requires]]\nsources = ["a/b"]\n')
    skills.install("lead", ["s1"], DIRECTOR)
    assert lead.read_text() == 'instructions = "x"\nskills = ["s0", "s1"]\n\n[[requires]]\nsources = ["a/b"]\n'
    skills.uninstall("lead", ["s0", "s1"], DIRECTOR)
    assert lead.read_text() == 'instructions = "x"\nskills = []\n\n[[requires]]\nsources = ["a/b"]\n'
    lead.write_text('instructions = "x"\n\n[[requires]]\nsources = ["a/b"]\n')
    skills.install("lead", ["s2"], DIRECTOR)
    assert lead.read_text() == 'instructions = "x"\nskills = ["s2"]\n\n[[requires]]\nsources = ["a/b"]\n'


def test_a_value_the_grammar_refuses_is_refused_before_anything_is_written(world, lead):
    with pytest.raises(DomainError) as e:
        world.assignments.edit("lead", AgentEdit(title="x" * 200, description=""), DIRECTOR)
    assert e.value.code == "BAD_AGENT" and lead.read_text() == FILE

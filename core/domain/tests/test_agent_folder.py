"""The instance's agent files are read once until they change: the console reads the agents again and again, and each read parsed every
file and asked the registry of ids about each, some several times. A file whose stamp settled is read again when its mtime or its size
moves, the folder listed again when its own mtime does; what changed in the last seconds is read every time."""

import os
import time

from conftest import touching
from debussy.agent import AgentEdit, NewAgent
from debussy.ids import Ids
from debussy.kernel.caller import DIRECTOR

LONG_AGO = 1_000_000_000.0  # a stamp settled long ago


def agents_of(world):
    return world.folder.parent / "agents"


def settle(*paths, at=LONG_AGO):
    for p in paths:
        os.utime(p, (at, at))


def names(world):
    return {a.id: a.name for a in world.assignments.agents().agents}


def titles(world):
    return {a.id: a.title for a in world.assignments.agents().agents}


def test_settled_files_are_read_again_neither_from_disk_nor_from_the_registry(world, monkeypatch):
    made = [world.assignments.create(NewAgent(name=f"Agent {n}"), DIRECTOR).id for n in range(4)]
    folder = agents_of(world)
    keeper = folder / f"{made[0]}.toml"
    keeper.write_text('owns = ["repo:docs/a/"]\n' + keeper.read_text())  # a keeper: the others are read against it
    settle(*folder.glob("*.toml"), folder)
    asked = []
    known = Ids.known

    def counted(self, id, kind):
        asked.append(id)
        return known(self, id, kind)

    monkeypatch.setattr(Ids, "known", counted)
    first = names(world)
    asked.clear()
    with touching() as touched:
        assert names(world) == first and world.assignments.agent_names(made) == {id: first[id] for id in made}
    assert touched == [] and asked == []


def born(world, name):
    """An agent whose file carries a title alone (no persona cast): what a read of its file shows."""
    id = world.assignments.create(NewAgent(name=name), DIRECTOR).id
    world.assignments.edit(id, AgentEdit(persona=""), DIRECTOR)
    (agents_of(world) / f"{id}.toml").write_text(f'title = "{name}"\n')
    return id


def test_a_settled_file_edited_is_read_again(world):
    made = born(world, "Farrenc")
    path = agents_of(world) / f"{made}.toml"
    settle(path, agents_of(world))
    assert titles(world)[made] == "Farrenc"
    path.write_text('title = "Bonis"\n')  # its size moved
    settle(path, at=LONG_AGO + 1)
    assert titles(world)[made] == "Bonis"
    path.write_text('title = "Boulanger"\n')
    settle(path, at=LONG_AGO + 2)  # its mtime moved
    assert titles(world)[made] == "Boulanger"


def test_a_file_added_to_a_settled_folder_is_listed(world):
    one = world.assignments.create(NewAgent(name="Farrenc"), DIRECTOR).id
    settle(*agents_of(world).glob("*.toml"), agents_of(world))
    assert set(names(world)) == {one}
    two = world.assignments.create(NewAgent(name="Bonis"), DIRECTOR).id
    assert set(names(world)) == {one, two}


def test_a_file_changed_within_its_stamp_s_tick_is_read_again(world):
    """An edit that keeps the size and the stamp (the file system's tick is coarse) is not missed while the stamp is recent."""
    made = born(world, "Farrenc")
    path = agents_of(world) / f"{made}.toml"
    now = time.time()
    settle(path, at=now)
    assert titles(world)[made] == "Farrenc"
    path.write_text(path.read_text().replace("Farrenc", "Bonisx"))
    settle(path, at=now)
    assert titles(world)[made] == "Bonisx"


def test_a_file_that_does_not_read_says_so_at_every_read_and_is_read_again_once_mended(world):
    made = born(world, "Farrenc")
    path = agents_of(world) / f"{made}.toml"
    path.write_text("[persona\n")
    settle(path, agents_of(world))
    errors = [next(a.error for a in world.assignments.agents().agents if a.id == made) for _ in range(2)]
    assert errors[0] and errors[0] == errors[1]
    path.write_text('title = "Bonis"\n')
    settle(path, at=LONG_AGO + 1)
    assert titles(world)[made] == "Bonis"


def test_a_file_removed_from_a_settled_folder_is_no_longer_read(world):
    one = world.assignments.create(NewAgent(name="Farrenc"), DIRECTOR).id
    two = world.assignments.create(NewAgent(name="Bonis"), DIRECTOR).id
    settle(*agents_of(world).glob("*.toml"), agents_of(world))
    assert set(names(world)) == {one, two}
    (agents_of(world) / f"{two}.toml").unlink()
    assert set(names(world)) == {one}

"""The references of the boards' files that lead nowhere (card 322, T3): `Boards.orphans` says them, corrects none."""

import pytest

from debussy.board import Orphan, poste

TWO = '[board]\nname = "Livraison"\n[[types]]\nid = "carte"\n[[states]]\nid = "todo"\n'


@pytest.mark.proves("322:C6")
def test_a_board_of_post_for_a_board_that_is_gone_is_an_orphan(world):
    world.define("zz9", poste.stub("Requêtes du Board Steward de Meta", "steward:meta"))
    assert world.boards.orphans() == [Orphan(file="boards/zz9.toml", key="for", target="steward:meta")]


def put(world, id, text):
    """A file in the instance's folder that nothing declared the agents of: a pulled file, a checkout, a restored backup."""
    world.folder.mkdir(parents=True, exist_ok=True)
    (world.folder / f"{id}.toml").write_text(text)
    world.registry.adopt([id], "board")


@pytest.mark.proves("322:C6")
def test_a_sound_instance_has_no_orphan(world):
    world.define("livraison", TWO)
    assert world.boards.orphans() == []


@pytest.mark.proves("322:C6")
def test_a_post_that_names_an_agent_nobody_declares_is_an_orphan(world):
    put(world, "livraison", TWO.replace('name = "Livraison"', 'name = "Livraison"\nsteward = "parti"'))
    assert world.boards.orphans() == [Orphan(file="boards/livraison.toml", key="posts.Board Steward", target="parti")]


@pytest.mark.proves("322:C6")
def test_a_recruit_nobody_declares_is_an_orphan(world):
    put(world, "livraison", TWO.replace('name = "Livraison"', 'name = "Livraison"\nrecruits = ["parti"]'))
    assert world.boards.orphans() == [Orphan(file="boards/livraison.toml", key="recruits", target="parti")]


@pytest.mark.proves("322:C6")
def test_a_group_that_names_a_board_that_is_not_there_is_an_orphan(world):
    world.define("livraison", TWO)
    world.groups = (("Cœur", ("livraison", "parti")),)
    assert world.boards.orphans() == [Orphan(file="debussy.toml", key="[[groups]] boards", target="parti")]

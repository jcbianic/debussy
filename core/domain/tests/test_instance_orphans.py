"""What `debussy.instance` adds to the orphans of the boards (card 322, T3): the references of `debussy.toml` and of the cast that lead
nowhere. It says them, corrects none."""

import pytest

from debussy.board import Orphan, poste
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings

TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/app"\n'


def keeper(world, tmp_path, extra="", steward=""):
    """The instance's module for an instance whose `debussy.toml` is `TOML` with `extra` after it (and `steward` in its table)."""
    folder = tmp_path / "demo"
    folder.mkdir(exist_ok=True)
    (folder / FILE).write_text(TOML + steward + extra)
    return world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=read(folder)))


@pytest.mark.proves("322:C6")
def test_a_sound_instance_has_no_orphan(world, tmp_path):
    world.define("livraison", '[board]\nname = "Livraison"\n[[types]]\nid = "carte"\n[[states]]\nid = "todo"\n')
    assert keeper(world, tmp_path).orphans() == []


@pytest.mark.proves("322:C6")
def test_the_orphans_of_the_boards_are_the_instance_s_too(world, tmp_path):
    world.define("zz9", poste.stub("Requêtes", "steward:meta"))
    assert keeper(world, tmp_path).orphans() == [Orphan(file="boards/zz9.toml", key="for", target="steward:meta")]


@pytest.mark.parametrize(
    ("extra", "steward", "key"),
    [
        ("", 'steward = "parti"\n', "[instance] steward"),
        ('[archive]\nagent = "parti"\n', "", "[archive] agent"),
        ('[priority]\nboards = ["parti"]\n', "", "[priority] boards"),
    ],
)
@pytest.mark.proves("322:C6")
def test_a_reference_of_debussy_toml_to_something_that_is_gone_is_an_orphan(world, tmp_path, extra, steward, key):
    assert keeper(world, tmp_path, extra, steward).orphans() == [Orphan(file="debussy.toml", key=key, target="parti")]


@pytest.mark.proves("322:C6")
def test_a_line_of_the_cast_whose_agent_is_gone_is_an_orphan(world, tmp_path):
    (world.folder.parent / "cast.toml").write_text('parti = "ravel"\n')
    assert keeper(world, tmp_path).orphans() == [Orphan(file="cast.toml", key="cast", target="ravel")]

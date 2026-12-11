"""What a session of the instance on its extensions is told (ADR 0057; extensions.py, behind `Keeper.start_extensions`): how they are
declared, their state now, and that the session, not the console, edits `debussy.toml`."""

import pytest

from debussy.instance.upkeep import STEWARD
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.extension import Extension
from debussy.kernel.instance import FILE
from debussy.kernel.instance import read as definition
from debussy.kernel.settings import Settings

TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n'
REPORT = (
    Extension(name="alpha", state="loaded"),
    Extension(name="beta", state="failed", why="ne se charge pas : boom"),
    Extension(name="gamma", state="off"),
)


@pytest.fixture
def keeper(world, tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    return world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=definition(folder)), extensions=lambda: REPORT)


def test_the_keeper_says_how_the_extensions_loaded(keeper):
    assert keeper.about().extensions == REPORT


@pytest.mark.proves("456:C2")
def test_a_session_on_the_extensions_in_general_is_told_how_they_are_declared_and_their_state_now(world, keeper):
    told = keeper.start_extensions("Lesquelles existent ?")
    s = world.sessions.get(told.session).session
    assert (s.role, s.title) == (STEWARD, "Lesquelles existent ?") and s.owner.startswith("assignment:")
    [launch, _] = world.agent.launches[0]
    brief, subject, text = launch.prompt.split("\n\n---\n\n")
    assert brief.startswith("L'instance « Démo », c'est son dépôt")
    assert "[extensions.<nom>]" in subject and "enabled = false" in subject and "redémarrage" in subject
    assert "La console n'écrit jamais `debussy.toml`" in subject
    assert "- `alpha` : chargée\n- `beta` : en faute (ne se charge pas : boom)\n- `gamma` : éteinte" in subject
    assert "`manage-instance`" in subject and "committe" not in subject and "Ne décide pas" not in subject  # the method is the skill's
    assert "La conversation porte sur" not in subject and text == "Lesquelles existent ?"
    assert world.sessions.get(keeper.start_extensions("").session).session.title == "Les extensions"


def test_a_session_on_one_extension_is_told_which_and_its_cause(world, keeper):
    told = keeper.start_extensions("Répare-la", "beta")
    [launch, _] = world.agent.launches[0]
    assert "La conversation porte sur l'extension `beta` : en faute (ne se charge pas : boom)" in launch.prompt
    assert world.sessions.get(told.session).session.title == "Répare-la"
    assert world.sessions.get(keeper.start_extensions("", "beta").session).session.title == "L'extension beta"


def test_an_extension_the_instance_does_not_declare_has_no_session_and_bare_debussy_has_nowhere_to(world, keeper):
    with pytest.raises(DomainError) as e:
        keeper.start_extensions("x", "nope")
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "NO_EXTENSION")
    with pytest.raises(DomainError) as e:
        world.instance.start_extensions("x")
    assert e.value.code == "NO_INSTANCE"

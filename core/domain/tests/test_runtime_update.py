"""An installed Debussy updates itself (`debussy.runtime`, ADR 0064 D4, D6; card 12): the version it is asked to reach, the pin it rewrites in
its instance's repository after saving the ledger, and the pin it publishes once up on the new code."""

import sqlite3
from pathlib import Path

import pytest

from debussy import runtime
from debussy.kernel.errors import DomainError, Kind, refused
from debussy.kernel.instance import FILE, debussy_version, read
from debussy.kernel.settings import Settings
from debussy.runtime import Cycle

TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n'
PYPROJECT = (
    '[project]\nname = "demo"\ndependencies = ["debussy-cli"]\n\n[tool.uv.sources]\n'
    'debussy-cli = { git = "https://github.com/jcbianic/debussy.git", tag = "v0.0.0", subdirectory = "core/cli" }\n'
)


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    f = tmp_path / "demo"
    f.mkdir()
    (f / FILE).write_text(TOML)
    (f / "pyproject.toml").write_text(PYPROJECT)
    return f


def installed(world, folder, tmp_path, **kw):
    """The runtime of an installed Debussy (no checkout) for the instance in `folder`, the world's upstream, the running version 0.0.0."""
    s = Settings(home=None, runtime=tmp_path / "state", instance=read(folder))
    return world.runtime_for(s) if not kw else runtime.wire(world.ledger, s, running="0.0.0", **kw)


def test_an_installed_debussy_asks_its_update_for_the_last_version_of_its_channel_by_default(world, folder, tmp_path):
    world.published = ["0.1.0", "0.2.0"]
    here = installed(world, folder, tmp_path)
    here.update()
    p = here.phase()
    assert (p.state, p.kind, p.target) == ("asked", "update", "0.2.0")


def test_it_may_be_asked_for_another_version_above_the_running_one(world, folder, tmp_path):
    world.published = ["0.1.0", "0.2.0"]
    here = installed(world, folder, tmp_path)
    here.update("v0.1.0")  # as a tag says it
    assert here.phase().target == "0.1.0"
    here.update("0.2.0")
    assert here.phase().target == "0.2.0"


@pytest.mark.parametrize("version", ["0.9.0", "0.0.0", "banane"])
def test_a_version_the_channel_does_not_offer_above_the_running_one_is_invalid(world, folder, tmp_path, version):
    world.published = ["0.1.0"]
    here = installed(world, folder, tmp_path)
    with pytest.raises(DomainError) as e:
        here.update(version)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_VERSION") and here.phase().state == "nothing"


def test_an_installed_debussy_that_is_up_to_date_has_nothing_to_update_to(world, folder, tmp_path):
    here = installed(world, folder, tmp_path)
    with pytest.raises(DomainError) as e:
        here.update()
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "UP_TO_DATE")


def test_an_instance_that_pins_debussy_by_no_tag_is_refused_before_anything_moves(world, folder, tmp_path):
    (folder / "pyproject.toml").write_text('[tool.uv.sources]\ndebussy-cli = { path = "/src/core/cli", editable = true }\n')
    world.published = ["0.1.0"]
    here = installed(world, folder, tmp_path)
    with pytest.raises(DomainError) as e:
        here.update()
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NOT_PINNED") and here.phase().state == "nothing"
    (folder / "pyproject.toml").unlink()  # no file at all is no pin either
    with pytest.raises(DomainError) as e:
        here.update()
    assert e.value.code == "NOT_PINNED"


def test_a_checkout_updates_by_its_commits_and_names_no_version(world, folder, tmp_path):
    s = Settings(home=tmp_path / "src", runtime=tmp_path / "state", instance=read(folder))
    here = world.runtime_for(s)
    with pytest.raises(DomainError) as e:
        here.update("0.2.0")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BY_COMMITS")
    here.update()
    assert here.phase().target == ""


def test_debussy_running_bare_asks_its_update_as_it_always_did(world, tmp_path):
    here = world.runtime_for(Settings(home=None, runtime=tmp_path / "state"))
    here.update()
    assert here.phase().state == "asked"


def test_repinning_saves_the_ledger_then_moves_the_tag_and_nothing_else(world, folder, tmp_path):
    here = installed(world, folder, tmp_path)
    (folder / "uv.lock").write_text("lock 0.0.0")
    pin = here.repin("0.2.0")
    assert (folder / "pyproject.toml").read_text() == PYPROJECT.replace('tag = "v0.0.0"', 'tag = "v0.2.0"')
    saved = tmp_path / "state" / "backups" / f"debussy-{debussy_version()}.sqlite"  # named by the version the ledger was kept at
    with sqlite3.connect(saved) as db:  # a copy that opens: the ledger as it was
        assert db.execute("SELECT count(*) FROM sqlite_master WHERE name = 'sessions'").fetchone() == (1,)
    (folder / "uv.lock").write_text("lock 0.2.0")  # what `uv sync` does
    pin.undo()
    assert (folder / "pyproject.toml").read_text() == PYPROJECT and (folder / "uv.lock").read_text() == "lock 0.0.0"


def test_undoing_a_pin_removes_a_lock_that_was_not_there(world, folder, tmp_path):
    pin = installed(world, folder, tmp_path).repin("0.2.0")
    (folder / "uv.lock").write_text("born of the sync")
    pin.undo()
    assert not (folder / "uv.lock").exists()


def test_a_pin_that_cannot_be_moved_is_refused_and_the_ledger_is_saved_anyway_but_nothing_is_left_half_done(world, folder, tmp_path):
    (folder / "pyproject.toml").write_text("[project]\n")
    with pytest.raises(DomainError) as e:
        installed(world, folder, tmp_path).repin("0.2.0")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NOT_PINNED") and (folder / "pyproject.toml").read_text() == "[project]\n"


def test_the_pin_is_published_through_the_module_git_and_what_it_said_is_returned(world, folder, tmp_path):
    seen = []

    def publish(f, v):
        seen.append((f, v))
        return "pushed"

    here = installed(world, folder, tmp_path, publish=publish)
    assert here.publish("0.2.0") == "pushed" and seen == [(folder, "0.2.0")]


def test_a_pin_that_cannot_be_published_raises_what_the_module_git_said(world, folder, tmp_path):
    def refuse(f, v):
        raise refused("PIN_NOT_PUSHED", "le distant a avancé")

    with pytest.raises(DomainError) as e:
        installed(world, folder, tmp_path, publish=refuse).publish("0.2.0")
    assert e.value.code == "PIN_NOT_PUSHED"


def test_debussy_running_bare_has_no_pin_to_move_nor_to_publish(world, tmp_path):
    here = world.runtime_for(Settings(home=None, runtime=tmp_path / "state"))
    for act in (lambda: here.repin("0.2.0"), lambda: here.publish("0.2.0")):
        with pytest.raises(DomainError) as e:
            act()
        assert e.value.code == "NO_INSTANCE"


def test_the_update_asked_is_the_cycle_s_and_carries_its_target(world, folder, tmp_path):
    world.published = ["0.1.0"]
    here = installed(world, folder, tmp_path)
    here.update()
    assert Cycle(tmp_path / "state").take() == "update" and Cycle(tmp_path / "state").phase().target == "0.1.0"

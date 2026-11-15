"""An installed Debussy's update (ADR 0064 D3, D4), through `debussy.runtime`: the version the instance's `pyproject.toml` pins, moved to
the newest version its channel offers and its packages synced, or both put back whatever stops the sync; and the update asked only when
there is a pin to move and somewhere to move it."""

import pytest

from debussy import runtime
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings

PYPROJECT = """# The instance runs Debussy 0.1.0.
[project]
name = "demo"
dependencies = ["debussy-cli"]

[tool.uv.sources]
debussy-cli = {{ git = "https://example.org/debussy.git", tag = "v{tag}", subdirectory = "core/cli" }}
"""


def installed(world, tmp_path, *, tag="0.1.0", channel="stable", published=("0.1.0", "0.2.0"), pyproject=None):
    """A runtime for an installed Debussy (no checkout) running 0.1.0, its instance in `tmp_path/demo` pinning `tag`."""
    folder = tmp_path / "demo"
    folder.mkdir(exist_ok=True)
    (folder / FILE).write_text(f'[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nchannel = "{channel}"\n')
    (folder / "pyproject.toml").write_text(PYPROJECT.format(tag=tag) if pyproject is None else pyproject)
    s = Settings(home=None, runtime=tmp_path / "state", instance=read(folder))
    return runtime.wire(world.ledger, s, tags=lambda url: list(published), running="0.1.0"), folder / "pyproject.toml"


def code(call):
    with pytest.raises(DomainError) as e:
        call()
    return e.value.kind, e.value.code


def test_the_runtime_says_the_version_the_instance_pins(world, tmp_path):
    here, _ = installed(world, tmp_path, tag="0.2.0-nightly.3")
    assert here.about().pinned == "0.2.0-nightly.3"
    assert installed(world, tmp_path, pyproject="[project]\n")[0].about().pinned is None  # no tag
    assert world.debussy.runtime.about().pinned is None  # bare: no instance


def test_repin_moves_the_pin_to_the_newest_version_then_syncs_and_leaves_the_rest_of_the_file(world, tmp_path):
    here, file = installed(world, tmp_path)
    synced: list[str] = []
    moved = here.repin(lambda: synced.append(file.read_text()))
    assert (moved.before, moved.after) == ("0.1.0", "0.2.0")
    assert file.read_text() == PYPROJECT.format(tag="0.2.0") and synced == [PYPROJECT.format(tag="0.2.0")]  # synced on the new pin
    assert here.about().pinned == "0.2.0"  # what it says of the pin follows it


@pytest.mark.parametrize("stop", [RuntimeError("uv sync failed"), KeyboardInterrupt()])
def test_whatever_stops_the_sync_puts_the_file_back_as_it_was_and_syncs_again(world, tmp_path, stop):
    here, file = installed(world, tmp_path)
    before = file.read_text()
    synced: list[str] = []

    def sync():
        synced.append(file.read_text())
        if len(synced) == 1:
            raise stop

    with pytest.raises(type(stop)):
        here.repin(sync)
    assert file.read_text() == before and synced == [PYPROJECT.format(tag="0.2.0"), before]  # the packages back on the former pin


def test_a_sync_that_fails_again_on_the_way_back_still_leaves_the_file_as_it_was(world, tmp_path):
    here, file = installed(world, tmp_path)
    before = file.read_text()

    def sync():
        raise RuntimeError("no network")

    with pytest.raises(RuntimeError, match="no network"):
        here.repin(sync)
    assert file.read_text() == before


def test_a_nightly_instance_moves_to_the_newest_nightly(world, tmp_path):
    here, file = installed(world, tmp_path, channel="nightly", published=("0.1.0", "0.2.0-nightly.1", "0.2.0-nightly.2"))
    assert here.repin(lambda: None).after == "0.2.0-nightly.2" and 'tag = "v0.2.0-nightly.2"' in file.read_text()


def test_nothing_is_moved_without_a_pin_nor_above_the_newest_version(world, tmp_path):
    path = '[tool.uv.sources]\ndebussy-cli = { path = "/src/debussy/core/cli", editable = true }\n'
    here, file = installed(world, tmp_path, pyproject=path)
    assert code(lambda: here.repin(pytest.fail)) == (Kind.REFUSED, "NO_PIN") and file.read_text() == path  # nothing synced
    here, file = installed(world, tmp_path, published=("0.1.0",))
    assert code(lambda: here.repin(pytest.fail)) == (Kind.REFUSED, "UP_TO_DATE") and file.read_text() == PYPROJECT.format(tag="0.1.0")
    assert code(lambda: world.debussy.runtime.repin(pytest.fail)) == (Kind.NOT_FOUND, "NO_INSTANCE")


def test_an_installed_debussy_is_updated_when_it_has_a_pin_to_move_and_somewhere_to_move_it(world, tmp_path):
    here, _ = installed(world, tmp_path)
    assert here.update().asked_at and here.phase().kind == "update"
    assert code(installed(world, tmp_path, pyproject="[project]\n")[0].update) == (Kind.REFUSED, "NO_PIN")
    assert code(installed(world, tmp_path, published=("0.1.0",))[0].update) == (Kind.REFUSED, "UP_TO_DATE")


def test_a_pinned_instance_may_be_updated_from_the_console(world, tmp_path):
    _, file = installed(world, tmp_path)
    s = Settings(home=None, runtime=tmp_path / "state", instance=read(file.parent))
    about = world.keeper(s).about()
    assert (about.pinned, about.checkout, about.updatable) == ("0.1.0", None, True)

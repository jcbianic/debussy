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


def test_repin_moves_the_pin_to_the_newest_version_in_the_folder_it_is_given_then_locks_and_leaves_the_rest_of_the_file(world, tmp_path):
    here, file = installed(world, tmp_path)
    locked: list[str] = []
    moved = here.repin(file.parent, lambda folder: locked.append((folder / "pyproject.toml").read_text()))
    assert (moved.before, moved.after) == ("0.1.0", "0.2.0")
    assert file.read_text() == PYPROJECT.format(tag="0.2.0") and locked == [PYPROJECT.format(tag="0.2.0")]  # locked on the new pin
    assert here.pin() == "0.2.0"  # what it says of the pin follows it


def test_the_draft_s_file_is_moved_and_the_root_s_is_not(world, tmp_path):
    here, file = installed(world, tmp_path)
    draft = tmp_path / "draft"
    draft.mkdir()
    (draft / "pyproject.toml").write_text(PYPROJECT.format(tag="0.1.0"))
    assert here.repin(draft, lambda folder: None).after == "0.2.0"
    assert (draft / "pyproject.toml").read_text() == PYPROJECT.format(tag="0.2.0") and file.read_text() == PYPROJECT.format(tag="0.1.0")


@pytest.mark.parametrize("stop", [RuntimeError("uv lock failed"), KeyboardInterrupt()])
def test_whatever_stops_the_lock_puts_the_file_back_as_it_was(world, tmp_path, stop):
    here, file = installed(world, tmp_path)
    before = file.read_text()
    locked: list[str] = []

    def lock(folder):
        locked.append(file.read_text())
        raise stop

    with pytest.raises(type(stop)):
        here.repin(file.parent, lock)
    assert file.read_text() == before and locked == [PYPROJECT.format(tag="0.2.0")]  # the lock saw the new pin once, nothing is retried


def test_a_nightly_instance_moves_to_the_newest_nightly(world, tmp_path):
    here, file = installed(world, tmp_path, channel="nightly", published=("0.1.0", "0.2.0-nightly.1", "0.2.0-nightly.2"))
    assert here.repin(file.parent, lambda f: None).after == "0.2.0-nightly.2" and 'tag = "v0.2.0-nightly.2"' in file.read_text()


def test_nothing_is_moved_without_a_pin_nor_above_the_newest_version(world, tmp_path):
    path = '[tool.uv.sources]\ndebussy-cli = { path = "/src/debussy/core/cli", editable = true }\n'
    here, file = installed(world, tmp_path, pyproject=path)
    assert code(lambda: here.repin(file.parent, pytest.fail)) == (Kind.REFUSED, "NO_PIN") and file.read_text() == path  # nothing synced
    here, file = installed(world, tmp_path, published=("0.1.0",))
    assert code(lambda: here.repin(file.parent, pytest.fail)) == (Kind.REFUSED, "UP_TO_DATE") and file.read_text() == PYPROJECT.format(
        tag="0.1.0"
    )
    assert code(lambda: world.debussy.runtime.repin(tmp_path, pytest.fail)) == (Kind.NOT_FOUND, "NO_INSTANCE")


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


# ---- every `debussy-*` source of the instance moves with the pin (card 331)

ALL = """[tool.uv.sources]
debussy-cli = {{ git = "https://github.com/jcbianic/debussy.git", tag = "v{cli}", subdirectory = "core/cli" }}
debussy-extra = {{ git = "https://github.com/jcbianic/debussy.git", tag = "v{extra}", subdirectory = "core/extra" }}
other-lib = {{ git = "https://example.org/other.git", tag = "v1.0.0" }}
debussy-fork = {{ git = "https://example.org/fork.git", tag = "v0.0.1" }}
"""


def pinning(world, tmp_path, text):
    """A runtime for an instance whose `pyproject.toml` says `text`, and that file."""
    from debussy import runtime
    from debussy.kernel.instance import FILE, read
    from debussy.kernel.settings import Settings

    folder = tmp_path / "demo"
    folder.mkdir(exist_ok=True)
    (folder / FILE).write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nchannel = "nightly"\n')
    (folder / "pyproject.toml").write_text(text)
    s = Settings(home=None, runtime=tmp_path / "state", instance=read(folder))
    tags = lambda url: ["0.2.0-nightly.17", "0.2.0-nightly.18"]  # noqa: E731
    return runtime.wire(world.ledger, s, tags=tags, running="0.1.0"), folder / "pyproject.toml"


@pytest.mark.proves("331:C7")
def test_every_debussy_source_moves_with_the_pin_and_nothing_else(world, tmp_path):
    here, file = pinning(world, tmp_path, ALL.format(cli="0.2.0-nightly.17", extra="0.2.0-nightly.15"))
    assert here.about().pinned == "0.2.0-nightly.17"
    here.repin(file.parent, lambda f: None, "0.2.0-nightly.18")
    moved = file.read_text()
    assert here.pin() == "0.2.0-nightly.18"
    assert moved.count("v0.2.0-nightly.18") == 2
    assert 'tag = "v1.0.0"' in moved and 'tag = "v0.0.1"' in moved  # not Debussy's repository: left as it was


@pytest.mark.proves("331:C7")
def test_the_runtime_names_the_sources_that_disagree_with_the_cli(world, tmp_path):
    here, file = pinning(world, tmp_path, ALL.format(cli="0.2.0-nightly.17", extra="0.2.0-nightly.15"))
    assert here.about().discordant == ["debussy-extra"]
    here.repin(file.parent, lambda f: None, "0.2.0-nightly.18")
    again, _ = pinning(world, tmp_path, file.read_text())  # a process reads the pin once: the next one sees it whole
    assert again.about().discordant == []

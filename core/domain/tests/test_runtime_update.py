"""What card 12 adds to an installed Debussy's update (`debussy.runtime`, ADR 0064 D4, D6): the version it is asked to reach and the cycle that
carries it, the pin moved to a chosen version in the draft, its lock made, and the ledger copied when the pin a merge moved is followed. The
pin's own rules (what it reads, what a failed sync puts back) are in test_runtime_pin.py."""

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


def installed(world, folder, tmp_path, published=("0.1.0", "0.2.0"), **kw):
    """The runtime of an installed Debussy (no checkout) for the instance in `folder`, running 0.0.0, its channel offering `published`."""
    s = Settings(home=None, runtime=tmp_path / "state", instance=read(folder))
    return runtime.wire(world.ledger, s, tags=lambda url: list(published), running="0.0.0", **kw)


def test_an_installed_debussy_asks_its_update_for_the_newest_version_of_its_channel_by_default(world, folder, tmp_path):
    here = installed(world, folder, tmp_path)
    here.update()
    p = here.phase()
    assert (p.state, p.kind, p.target) == ("asked", "update", "0.2.0")


def test_it_may_be_asked_for_another_version_above_the_running_one(world, folder, tmp_path):
    here = installed(world, folder, tmp_path)
    here.update("v0.1.0")  # as a tag says it
    assert here.phase().target == "0.1.0"
    here.update("0.2.0")
    assert here.phase().target == "0.2.0"


@pytest.mark.parametrize("version", ["0.9.0", "0.0.0", "banane"])
def test_a_version_the_channel_does_not_offer_above_the_running_one_is_invalid(world, folder, tmp_path, version):
    here = installed(world, folder, tmp_path, published=("0.1.0",))
    with pytest.raises(DomainError) as e:
        here.update(version)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_VERSION") and here.phase().state == "nothing"


@pytest.mark.parametrize("version", [None, "0.2.0"])
def test_a_checkout_is_never_updated(world, folder, tmp_path, version):
    s = Settings(home=tmp_path / "src", runtime=tmp_path / "state", instance=read(folder))
    here = world.runtime_for(s)
    with pytest.raises(DomainError) as e:
        here.update(version)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "FROM_CHECKOUT") and here.phase().state == "nothing"


def test_the_update_asked_is_the_cycle_s_and_carries_its_target(world, folder, tmp_path):
    here = installed(world, folder, tmp_path, published=("0.1.0",))
    here.update()
    assert Cycle(tmp_path / "state").take() == "update" and Cycle(tmp_path / "state").phase().target == "0.1.0"


def test_debussy_running_bare_has_no_instance_to_repin(world, tmp_path):
    here = world.runtime_for(Settings(home=None, runtime=tmp_path / "state"))
    with pytest.raises(DomainError) as e:
        here.repin(tmp_path, lambda f: None)
    assert e.value.code == "NO_INSTANCE"
    here.update()  # as it always did: nothing to check
    assert here.phase().state == "asked"


def test_following_a_pin_copies_the_ledger_then_syncs(world, folder, tmp_path):
    seen = []
    here = installed(world, folder, tmp_path)
    assert here.follow(lambda: seen.append("sync")) == "0.0.0" and seen == ["sync"]
    saved = tmp_path / "state" / "backups" / f"debussy-{debussy_version()}.sqlite"  # named by the version the ledger was kept at
    with sqlite3.connect(saved) as db:  # a copy that opens: the ledger as it was
        assert db.execute("SELECT count(*) FROM sqlite_master WHERE name = 'sessions'").fetchone() == (1,)


def test_a_pin_a_merge_moved_is_asked_as_it_is_with_no_check_of_the_channel(world, folder, tmp_path):
    here = installed(world, folder, tmp_path, published=("0.1.0",))
    here.update("0.0.0", agreed=True)  # a pull request that pins the version that runs is the way out of an update that failed
    assert here.phase().target == "0.0.0"


def test_the_pin_may_be_moved_in_the_draft_back_to_the_version_that_runs_and_is_put_back_if_the_lock_fails(world, folder, tmp_path):
    here = installed(world, folder, tmp_path)
    draft = tmp_path / "draft"
    draft.mkdir()
    (draft / "pyproject.toml").write_text(PYPROJECT.replace('tag = "v0.0.0"', 'tag = "v0.2.0"'))
    (draft / "uv.lock").write_text("old\n")
    moved = here.repin(draft, lambda f: (f / "uv.lock").write_text("new\n"), "0.0.0")
    assert (moved.before, moved.after) == ("0.2.0", "0.0.0") and (draft / "uv.lock").read_text() == "new\n"

    def fail(f):
        (f / "uv.lock").write_text("half\n")
        raise refused("LOCK_FAILED", "no network")

    with pytest.raises(DomainError):
        here.repin(draft, fail, "0.1.0")
    assert (draft / "pyproject.toml").read_text() == PYPROJECT and (draft / "uv.lock").read_text() == "new\n"
    assert (folder / "pyproject.toml").read_text() == PYPROJECT  # the root is never written

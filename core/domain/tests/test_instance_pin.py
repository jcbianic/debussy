"""The pin goes through a pull request (card 331, T7): « Mettre à jour » writes the pin and its lock in the draft, the Director's gesture
is published, and the alignment then asks the update. Nothing of Debussy's own is pushed to the instance's `main`."""

import json

import pytest

from conftest import PYPROJECT, git
from debussy.kernel.caller import DIRECTOR
from debussy.runtime import Cycle


def lock(folder):
    (folder / "uv.lock").write_text(f"lock of {(folder / 'pyproject.toml').read_text()}")


def prs(repo):
    return json.loads((repo.remote.parent / "gh-state" / "prs.json").read_text())


@pytest.mark.proves("331:C14")
def test_an_update_is_a_pull_request_merged_then_asked_with_the_version_it_pins(drafted_repo):
    r = drafted_repo
    r.world.published = ["0.0.2"]
    keeper = r.world.keeper(r.settings)
    runtime = r.world.runtime_for(r.settings)

    def follow(version):
        runtime.update(version)  # what the loop of `debussy start` does with the pin that moved
        return "asked"

    keeper.update(DIRECTOR, "0.0.2", lock=lock)
    assert r.drafted() == ["Pin Debussy 0.0.2"]  # the gesture: nothing on the root, nothing pushed
    assert (r.root / "pyproject.toml").read_text() == PYPROJECT.format(pin="0.0.1")
    done = keeper.publish_asked(follow)
    assert done is not None and done.state == "published" and done.title == "Pin Debussy 0.0.2"
    assert [p["title"] for p in prs(r) if p["state"] == "merged"] == ["Pin Debussy 0.0.2"]
    assert git(r.remote, "show", "--name-only", "--format=", "main").split() == ["pyproject.toml", "uv.lock"]
    assert Cycle(r.state).phase().state == "asked" and Cycle(r.state).phase().target == "0.0.2"
    assert (r.root / "pyproject.toml").read_text() == PYPROJECT.format(pin="0.0.2")  # the root follows what was merged

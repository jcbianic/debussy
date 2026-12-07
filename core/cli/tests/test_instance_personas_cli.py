"""`debussy instance personas` through typer, on the in-memory bricks (ADR 0096): the personas a library offers, pulled, upgraded or kept;
`migrate` is gone."""

import json
import subprocess

import pytest

from debussy import git
from debussy.agent import Library
from debussy.kernel.caller import DIRECTOR
from debussy.library import FILE, Upstream


def test_migrate_is_no_longer_a_command(cli):
    """The former `[persona]` block is not read any more, so there is nothing left to migrate (ADR 0096)."""
    r = cli("instance", "personas", "migrate")
    assert r.exit_code == 2


FARRENC = 'name = "Farrenc"\nface = "avatars/farrenc.png"\npersonality = "Rigoureuse."\n'


def commit(root):
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "personas"], check=True)


@pytest.fixture
def remote(world, tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "avatars").mkdir(parents=True)
    (root / "personas").mkdir()
    (root / "avatars" / "farrenc.png").write_bytes(b"png")
    (root / "personas" / "farrenc.toml").write_text(FARRENC)
    (root / "personas" / "faceless.toml").write_text('name = "Sans"\nface = "avatars/ghost.png"\n')
    commit(root)

    def fetch(url, here):
        git.clone(f"file://{root}", here)

    (world.folder.parent / "agents").mkdir(exist_ok=True)
    world.assignments.skills = Library(world.folder.parent / "agents", tmp_path / "rt", fetch=fetch)
    world.library.personas = type(world.library.personas)(Upstream(world.folder.parent / FILE, tmp_path / "rt" / "library", fetch=fetch))
    return root


def test_personas_are_listed_and_pulled_with_their_avatar_and_the_refusals_have_their_codes(cli, world, remote):
    assert cli("library", "source", "add", "--source", "acme/templates").exit_code == 0
    r = cli("instance", "personas", "list")
    assert [line.split()[:2] for line in r.output.splitlines()] == [["faceless", "offered"], ["farrenc", "offered"]]
    assert cli("instance", "personas", "pull", "--persona", "ghost").exit_code == 1
    assert cli("instance", "personas", "pull", "--persona", "faceless").exit_code == 2  # a face the source does not offer
    assert cli("instance", "personas", "pull", "--persona", "farrenc").output.strip() == "pulled: farrenc"
    assert (world.folder.parent / "avatars" / "farrenc.png").read_bytes() == b"png" and not (world.folder.parent / "cast.toml").exists()
    assert cli("instance", "personas", "pull", "--persona", "farrenc").exit_code == 3  # there already
    listed = json.loads(cli("instance", "personas", "list", "--json").output)
    assert [(p["word"], p["state"]) for p in listed] == [("faceless", "offered"), ("farrenc", "pulled")]


def test_a_persona_changed_upstream_is_upgraded_or_kept_and_a_session_may_not(cli, world, remote, spawn):
    here = world.folder.parent / "personas" / "farrenc.toml"
    cli("library", "source", "add", "--source", "acme/templates")
    cli("instance", "personas", "pull", "--persona", "farrenc")
    assert cli("instance", "personas", "keep", "--persona", "farrenc").exit_code == 3  # nothing changed upstream
    (remote / "personas" / "farrenc.toml").write_text(FARRENC.replace("Farrenc", "Farrenc II"))
    commit(remote)
    world.assignments.skills.update("", DIRECTOR)
    assert "update" in next(x for x in cli("instance", "personas", "list").output.splitlines() if x.startswith("farrenc"))
    env = {"DEBUSSY_SESSION_ID": spawn("alpha").session}
    assert cli("instance", "personas", "upgrade", "--persona", "farrenc", env=env).exit_code == 3
    assert cli("instance", "personas", "keep", "--persona", "farrenc").output.strip() == "kept: farrenc"
    assert here.read_text() == FARRENC
    (remote / "personas" / "farrenc.toml").write_text(FARRENC.replace("Farrenc", "Farrenc III"))
    commit(remote)
    world.assignments.skills.update("", DIRECTOR)
    assert cli("instance", "personas", "upgrade", "--persona", "farrenc").output.strip() == "upgraded: farrenc"
    assert "Farrenc III" in here.read_text()

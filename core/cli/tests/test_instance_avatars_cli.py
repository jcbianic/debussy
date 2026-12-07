"""`debussy instance avatars …` through typer, on the in-memory bricks (ADR 0088): the avatars a plugged library offers, listed and pulled
into the instance's `avatars/`, the refusals with their exit codes."""

import json
import subprocess

import pytest

from debussy import git
from debussy.agent import Library


def commit(root):
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "avatars"], check=True)


@pytest.fixture
def remote(world, tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "avatars").mkdir(parents=True)
    (root / "avatars" / "bach.png").write_bytes(b"png")
    (root / "avatars" / "logo.svg").write_text("<svg/>")
    commit(root)

    def fetch(url, here):
        git.clone(f"file://{root}", here)

    (world.folder.parent / "agents").mkdir(exist_ok=True)
    world.assignments.skills = Library(world.folder.parent / "agents", tmp_path / "rt", fetch=fetch)
    world.library.fetch, world.library.home = fetch, tmp_path / "rt" / "library"  # the fonds the assignments share
    return root


def test_avatars_are_listed_and_pulled_and_the_refusals_have_their_codes(cli, world, remote):
    assert cli("library", "source", "add", "--source", "acme/templates").exit_code == 0
    r = cli("instance", "avatars", "list")
    assert [line.split()[:3] for line in r.output.splitlines()] == [["bach.png", "-", "offered"], ["logo.svg", "-", "offered"]]
    assert cli("instance", "avatars", "pull", "--avatar", "nope.png").exit_code == 1
    assert cli("instance", "avatars", "pull", "--avatar", "logo.svg").exit_code == 2  # no raster image
    assert cli("instance", "avatars", "pull", "--avatar", "bach.png").output.strip() == "pulled: bach.png"
    assert (world.folder.parent / "avatars" / "bach.png").read_bytes() == b"png"
    assert cli("instance", "avatars", "pull", "--avatar", "bach.png").exit_code == 3  # there already
    listed = json.loads(cli("instance", "avatars", "list", "--json").output)
    assert (listed[0]["name"], listed[0]["state"]) == ("bach.png", "pulled")


def test_a_collection_is_listed_filtered_and_pulled_whole(cli, world, remote):
    (remote / "avatars" / "musiciens").mkdir()
    for n in ("ravel.png", "chopin.png"):
        (remote / "avatars" / "musiciens" / n).write_bytes(b"png")
    commit(remote)
    assert cli("library", "source", "add", "--source", "acme/templates").exit_code == 0
    r = cli("instance", "avatars", "list", "--collection", "musiciens")
    assert [line.split()[:3] for line in r.output.splitlines()] == [
        ["chopin.png", "musiciens", "offered"],
        ["ravel.png", "musiciens", "offered"],
    ]
    assert cli("instance", "avatars", "pull").exit_code == 2  # neither an avatar nor a collection
    assert cli("instance", "avatars", "pull", "--collection", "robots").exit_code == 1
    assert cli("instance", "avatars", "pull", "--collection", "musiciens").output.strip() == "pulled: chopin.png, ravel.png"
    assert (world.folder.parent / "avatars" / "ravel.png").read_bytes() == b"png"
    assert cli("instance", "avatars", "pull", "--collection", "musiciens").output.strip() == "nothing to pull: the instance has them all"
    (remote / "avatars" / "bach.png").rename(remote / "avatars" / "musiciens" / "bach.png")
    (remote / "avatars" / "robots").mkdir()
    (remote / "avatars" / "robots" / "bach.png").write_bytes(b"png")
    commit(remote)
    cli("library", "source", "update")
    assert cli("instance", "avatars", "pull", "--collection", "musiciens").exit_code == 3  # ambiguous


def test_a_session_may_not_pull_an_avatar(cli, world, remote, spawn):
    cli("library", "source", "add", "--source", "acme/templates")
    env = {"DEBUSSY_SESSION_ID": spawn("alpha").session}
    assert cli("instance", "avatars", "pull", "--avatar", "bach.png", env=env).exit_code == 3
    assert not (world.folder.parent / "avatars").exists()


def moved(remote, world, data=b"png2"):
    (remote / "avatars" / "bach.png").write_bytes(data)
    commit(remote)
    assert cli_update(world) is None


def cli_update(world):
    from debussy.kernel.caller import DIRECTOR

    world.assignments.skills.update("", DIRECTOR)


def test_an_avatar_changed_upstream_is_shown_then_upgraded_or_kept(cli, world, remote):
    here = world.folder.parent / "avatars" / "bach.png"
    cli("library", "source", "add", "--source", "acme/templates")
    cli("instance", "avatars", "pull", "--avatar", "bach.png")
    assert cli("instance", "avatars", "keep", "--avatar", "bach.png").exit_code == 3  # nothing changed upstream
    moved(remote, world)
    assert "update" in cli("instance", "avatars", "list").output.splitlines()[0]
    shown = cli("instance", "avatars", "show", "--avatar", "bach.png").output
    assert "3 bytes" in shown and "4 bytes" in shown  # the instance's image, and the library's
    assert cli("instance", "avatars", "show", "--avatar", "ghost.png").exit_code == 1
    assert cli("instance", "avatars", "keep", "--avatar", "bach.png").output.strip() == "kept: bach.png"
    assert here.read_bytes() == b"png" and "update" not in cli("instance", "avatars", "list").output
    moved(remote, world, b"png3!")
    assert cli("instance", "avatars", "upgrade", "--avatar", "bach.png").output.strip() == "upgraded: bach.png"
    assert here.read_bytes() == b"png3!"


def test_a_session_may_not_choose_an_avatars_update(cli, world, remote, spawn):
    cli("library", "source", "add", "--source", "acme/templates")
    cli("instance", "avatars", "pull", "--avatar", "bach.png")
    moved(remote, world)
    env = {"DEBUSSY_SESSION_ID": spawn("alpha").session}
    assert cli("instance", "avatars", "upgrade", "--avatar", "bach.png", env=env).exit_code == 3
    assert cli("instance", "avatars", "keep", "--avatar", "bach.png", env=env).exit_code == 3
    assert (world.folder.parent / "avatars" / "bach.png").read_bytes() == b"png"

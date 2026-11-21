"""`debussy instance avatars …` through typer, on the in-memory bricks (ADR 0083): the avatars a plugged library offers, listed and pulled
into the instance's `avatars/`, the refusals with their exit codes."""

import json
import subprocess

import pytest

from debussy import git
from debussy.agent import Avatars, Library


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
    world.assignments.avatars = Avatars(world.folder.parent, tmp_path / "rt", fetch=fetch)
    return root


def test_avatars_are_listed_and_pulled_and_the_refusals_have_their_codes(cli, world, remote):
    assert cli("skills", "source", "add", "--source", "acme/templates").exit_code == 0
    r = cli("instance", "avatars", "list")
    assert [line.split()[:2] for line in r.output.splitlines()] == [["bach.png", "offered"], ["logo.svg", "offered"]]
    assert cli("instance", "avatars", "pull", "--avatar", "nope.png").exit_code == 1
    assert cli("instance", "avatars", "pull", "--avatar", "logo.svg").exit_code == 2  # no raster image
    assert cli("instance", "avatars", "pull", "--avatar", "bach.png").output.strip() == "pulled: bach.png"
    assert (world.folder.parent / "avatars" / "bach.png").read_bytes() == b"png"
    assert cli("instance", "avatars", "pull", "--avatar", "bach.png").exit_code == 3  # there already
    listed = json.loads(cli("instance", "avatars", "list", "--json").output)
    assert (listed[0]["name"], listed[0]["state"]) == ("bach.png", "pulled")


def test_a_session_may_not_pull_an_avatar(cli, world, remote, spawn):
    cli("skills", "source", "add", "--source", "acme/templates")
    env = {"DEBUSSY_SESSION_ID": spawn("alpha").session}
    assert cli("instance", "avatars", "pull", "--avatar", "bach.png", env=env).exit_code == 3
    assert not (world.folder.parent / "avatars").exists()

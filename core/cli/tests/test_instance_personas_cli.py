"""`debussy instance personas migrate` through typer, on the in-memory bricks (ADR 0096, T4): a line per agent migrated, `--json`, nothing to
migrate on a second run, and the Director's alone."""

import json
import subprocess

import pytest

from debussy import git
from debussy.agent import AgentEdit, AssignmentTell, Birth, Library, NewAgent
from debussy.kernel.caller import DIRECTOR


def agent(world, text):
    id = world.assignments.create(NewAgent(name="tmp"), DIRECTOR).id
    world.assignments.edit(id, AgentEdit(persona=""), DIRECTOR)
    world.assignments.personas.drop("tmp", DIRECTOR)
    (world.folder.parent / "agents" / f"{id}.toml").write_text(text)
    return id


def test_migrate_says_each_agent_then_nothing_to_migrate(cli, world):
    agent(world, 'instructions = "x."\n\n[persona]\nname = "Ravel"\n')
    agent(world, 'persona = { name = "Poulenc" }\n')
    r = cli("instance", "personas", "migrate")
    assert r.exit_code == 0, r.output
    lines = r.output.splitlines()  # in the order of the agents' ids, which are drawn
    assert len(lines) == 2
    assert any("Ravel → ravel" in x for x in lines) and any("Poulenc: to migrate by hand" in x for x in lines)
    # the inline one is still there, said again; once it is done by hand, nothing is left
    for f in (world.folder.parent / "agents").glob("*.toml"):
        if "persona = {" in f.read_text():
            f.write_text("")
    again = cli("instance", "personas", "migrate")
    assert (again.exit_code, again.output) == (0, "nothing to migrate\n")


def test_migrate_json_lists_what_was_done(cli, world):
    id = agent(world, '[persona]\nname = "Ravel"\n')
    r = cli("instance", "personas", "migrate", "--json")
    assert r.exit_code == 0 and json.loads(r.output) == [{"agent": id, "name": "Ravel", "word": "ravel", "did": "persona"}]


def test_a_session_cannot_migrate(cli, world):
    id = agent(world, '[persona]\nname = "Ravel"\n')
    told = world.assignments.tell(AssignmentTell(name="n-1", text="Go.", birth=Birth(role=id, owner="ticket:1")))
    r = cli("instance", "personas", "migrate", env={"DEBUSSY_SESSION_ID": told.session})
    assert r.exit_code == 3 and "[persona]" in (world.folder.parent / "agents" / f"{id}.toml").read_text()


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
    world.assignments.personas = type(world.assignments.personas)(world.folder.parent, tmp_path / "rt", fetch=fetch)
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

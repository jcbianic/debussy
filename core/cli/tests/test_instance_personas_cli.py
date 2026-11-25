"""`debussy instance personas migrate` through typer, on the in-memory bricks (ADR 0096, T4): a line per agent migrated, `--json`, nothing to
migrate on a second run, and the Director's alone."""

import json

from debussy.agent import AssignmentTell, Birth, NewAgent
from debussy.kernel.caller import DIRECTOR


def agent(world, text):
    id = world.assignments.create(NewAgent(name="tmp"), DIRECTOR).id
    world.assignments.cast(id, "", DIRECTOR)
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

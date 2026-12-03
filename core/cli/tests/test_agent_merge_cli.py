"""`debussy agent merge` through typer, on the in-memory bricks: without `--yes` it shows the plan and stops (exit 2, nothing moved);
with it, the agent goes under the other; the Director's alone."""

import json

from conftest import write_agent
from debussy.agent import AssignmentTell, Birth
from debussy.session import Start, Tell

SRC, DST = "jb8egn", "e3vfdd"


def files(world, *ids):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ids:
        write_agent(folder, id, f'allowed_tools = ["Read"]\n', persona=f'name = "Agent {id}"\n')
    world.registry.adopt(list(ids), "agent")
    return folder


def work(world):
    told = world.assignments.tell(AssignmentTell(name="w-1", text="Go.", birth=Birth(role=SRC, owner="ticket:9", cwd="/w", relief=True)))
    world.agent.finish(told.run, result="Fini.")
    world.sessions.sweep()


def role(world):
    return world.assignments.get("assignment:1").assignment.role


def test_without_yes_it_shows_the_plan_and_moves_nothing(world, cli):
    folder = files(world, SRC, DST)
    work(world)
    r = cli("agent", "merge", "--id", SRC, "--into", DST)
    assert r.exit_code == 2 and "--yes" in r.output and "YES" in r.output
    assert role(world) == SRC and (folder / f"{SRC}.toml").exists()
    j = cli("agent", "merge", "--id", SRC, "--into", DST, "--json")
    assert j.exit_code == 2
    plan = json.loads(j.stdout)
    assert plan["applied"] is False and plan["assignments"] == [1] and plan["source"] == SRC
    assert role(world) == SRC


def test_with_yes_the_merge_is_done_in_words_or_json(world, cli):
    folder = files(world, SRC, DST)
    work(world)
    r = cli("agent", "merge", "--id", SRC, "--into", DST, "--yes")
    assert r.exit_code == 0 and f"merged {SRC}" in r.output and "1 assignment(s)" in r.output
    assert role(world) == DST and not (folder / f"{SRC}.toml").exists()
    again = cli("agent", "merge", "--id", SRC, "--into", DST, "--yes")
    assert again.exit_code == 1
    files(world, SRC)
    done = json.loads(cli("agent", "merge", "--id", SRC, "--into", DST, "--yes", "--json").stdout)
    assert done["applied"] is True and done["assignments"] == [] and done["into"] == DST


def test_refusals_have_their_exit_codes(world, cli):
    files(world, SRC, DST)
    world.registry.lenient = False  # the fixture's registry adopts what it is asked about
    assert cli("agent", "merge", "--id", SRC, "--yes").exit_code == 2  # no --into
    assert cli("agent", "merge", "--id", SRC, "--into", "zzzzzz", "--yes").exit_code == 1
    assert cli("agent", "merge", "--id", SRC, "--into", SRC, "--yes").exit_code == 2
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    r = cli("agent", "merge", "--id", SRC, "--into", DST, "--yes", env={"DEBUSSY_SESSION_ID": t.session})
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output
    (world.folder.parent / "agents" / f"{DST}.toml").unlink()
    r = cli("agent", "merge", "--id", SRC, "--into", DST, "--yes")
    assert r.exit_code == 3 and "NO_FILE" in r.output

"""`debussy card clone` through typer, on the in-memory bricks and a real clone: the text by side, `--json` as the view, the exit codes."""

import json
import subprocess
from pathlib import Path

ACT = """
[board]
name = "Act"
[[types]]
id = "idea"
[[states]]
id = "framing"
[[repositories]]
id = "app"
repository = "acme/app"
default = true
"""


def git(where, *args):
    subprocess.run(["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


def a_clone(world):
    world.remote("acme/app")
    world.define("act", ACT)
    app = Path(world.clone("act").path)
    home = subprocess.run(["git", "-C", str(app), "branch", "--show-current"], check=True, capture_output=True, text=True).stdout.strip()
    for n in ("quiet", "busy"):
        git(app, "checkout", "-q", "--no-track", "-b", n, "origin/HEAD")
        git(app, "commit", "-q", "--allow-empty", "-m", f"work on {n}")
    git(app, "checkout", "-q", home)
    git(app, "worktree", "add", "-q", str(app.parent / "busy-wt"), "busy")
    return app


def test_the_clone_is_told_by_side_with_each_branch_on_a_line(world, cli):
    app = a_clone(world)
    r = cli("card", "clone", "--board", "act")
    assert r.exit_code == 0
    lines = r.output.splitlines()
    assert lines[0] == f"clone  app at {app}" and lines[1].startswith("trunk  ") and "never fetched" in lines[1]
    assert lines[2:] == [
        "at work  1",
        lines[3],
        "at rest  1",
        lines[5],
    ]
    assert lines[3].startswith("    busy  ↑1 ↓0  no upstream  ") and lines[3].endswith("  work on busy")
    assert lines[5].startswith("    quiet  ↑1 ↓0  no upstream  ")


def test_json_is_the_view(world, cli):
    a_clone(world)
    t = json.loads(cli("card", "clone", "--board", "act", "--json").output)
    assert (t["state"], t["repository"], t["at_work"], t["at_rest"]) == ("read", "app", 1, 1)
    assert [(b["name"], b["side"]) for b in t["branches"]] == [("busy", "work"), ("quiet", "rest")]


def test_a_clone_that_is_not_there_is_said_and_is_no_error(world, cli):
    world.remote("acme/app")
    world.define("act", ACT)
    r = cli("card", "clone", "--board", "act")
    assert r.exit_code == 0 and r.output.startswith("clone of app at ") and r.output.strip().endswith(": not there")


def test_an_unknown_board_or_repository_exits_1_and_no_board_is_invalid(world, cli):
    a_clone(world)
    assert cli("card", "clone", "--board", "nowhere").exit_code == 1
    assert cli("card", "clone", "--board", "act", "--repository", "nope").exit_code == 1
    assert cli("card", "clone").exit_code == 2

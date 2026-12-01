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
    assert lines[2] == f"root   ✓  {app}"
    assert lines[3:] == [
        "at work  1",
        lines[4],
        "at rest  1",
        lines[6],
    ]
    assert lines[4].startswith("    busy  ↑1 ↓0  no upstream  ") and lines[4].endswith("  work on busy  ✓")
    assert lines[6].startswith("    quiet  ↑1 ↓0  no upstream  ") and lines[6].endswith("  work on quiet")  # no worktree: no state


def test_the_state_of_each_worktree_is_a_glyph(world, cli):
    app = a_clone(world)
    (app.parent / "busy-wt" / "new.txt").write_text("x\n")
    (app / "loose.txt").write_text("x\n")
    git(app, "worktree", "add", "-q", "--detach", str(app.parent / "loose-wt"), "HEAD")
    out = cli("card", "clone", "--board", "act").output.splitlines()
    assert f"root   ● 1  {app}" in out and any(x.endswith("  ● 1") and "busy" in x for x in out)
    assert any(x.startswith("detached  ⌀ ") and x.endswith("loose-wt") for x in out)
    subprocess.run(["rm", "-rf", str(app.parent / "busy-wt")], check=True)
    assert any(x.endswith("  ⊘") and "busy" in x for x in cli("card", "clone", "--board", "act").output.splitlines())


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


def test_a_branch_says_its_card_and_its_live_sessions(world, cli):
    from debussy.card import Branch, NewCard

    a_clone(world)
    world.define("act", ACT.replace('id = "idea"', 'id = "idea"\nhandler = "card-handler"'))
    n = world.cards.create(NewCard(title="Faire quiet", board="act")).id
    world.cards.write(str(n), Branch(head="quiet", repository="app"))
    handler = world.cards.get(str(n)).handler
    line = next(x for x in cli("card", "clone", "--board", "act").output.splitlines() if "quiet" in x)
    assert line.endswith(f"  #{n} {handler.label or handler.name}")
    t = json.loads(cli("card", "clone", "--board", "act", "--json").output)
    [quiet] = [b for b in t["branches"] if b["name"] == "quiet"]
    assert (quiet["side"], quiet["card"], quiet["card_title"], [s["id"] for s in quiet["sessions"]]) == (
        "work",
        n,
        "Faire quiet",
        [handler.id],
    )

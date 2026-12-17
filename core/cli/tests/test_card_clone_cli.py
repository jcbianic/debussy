"""`debussy card clone` through typer, on the in-memory bricks and a real clone: the text by side, `--json` as the view, the exit codes."""

import json
import subprocess
from pathlib import Path

import pytest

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


def off_circuit(world):
    """`quiet` has a worktree, no card and its own branch on the remote; `busy-wt`'s branch follows `origin/main`: both are off circuit."""
    app = a_clone(world)
    git(app, "update-ref", "refs/remotes/origin/quiet", "quiet")
    git(app, "branch", "--set-upstream-to=origin/quiet", "quiet")
    git(app, "update-ref", "refs/remotes/origin/main", "origin/HEAD")
    git(app, "branch", "--set-upstream-to=origin/main", "busy")
    git(app, "worktree", "add", "-q", str(app.parent / "quiet-wt"), "quiet")
    return app


@pytest.mark.proves("472:C1", "472:C3")
def test_the_branches_off_circuit_are_a_block_between_work_and_rest_with_the_action_to_take(world, cli):
    off_circuit(world)
    lines = cli("card", "clone", "--board", "act").output.splitlines()
    head = lines.index("off circuit  2")
    assert lines[head - 1].startswith("    ") is False and lines[head + 3] == "at rest  0"  # before `at rest`, after `at work`
    assert lines.index("at work  0") < head
    quiet = next(x for x in lines if "quiet" in x)
    busy = next(x for x in lines if "busy" in x)
    assert quiet.startswith("    quiet  ↑1 ↓0  origin/quiet  ") and quiet.endswith("  ✓  no PR: push it, open a draft PR, then arm it")
    assert busy.startswith("    busy  ↑1 ↓0  ◌ origin/main  ") and "to push" not in busy  # not its own: nothing to push to a PR


@pytest.mark.proves("472:C3")
def test_the_json_has_the_group_in_a_key_of_its_own_with_the_pull_request(world, cli):
    from debussy.git import Pull

    off_circuit(world)
    url = "https://github.com/acme/app/pull/3"
    world.on_pulls[url] = Pull(state="open", title="Q", head="quiet", base="main", number=3, url=url)
    t = json.loads(cli("card", "clone", "--board", "act", "--json").output)
    assert [b["name"] for b in t["off"]] == ["quiet", "busy"] and t["pulls_why"] == ""
    assert (t["off"][0]["armable"]["number"], t["off"][0]["armable"]["url"], t["off"][0]["armable"]["ref"]) == (3, url, "acme/app#3")
    assert t["off"][0]["armable"]["refusal"] == "" and t["off"][1]["armable"] is None and t["branches"] == t["others"] == []
    line = next(x for x in cli("card", "clone", "--board", "act").output.splitlines() if "quiet" in x)
    assert line.endswith("  PR #3")


def test_a_github_that_does_not_answer_is_said_on_each_line(world, cli):
    off_circuit(world)
    world.github_down = "no network"
    r = cli("card", "clone", "--board", "act")
    rows = [x for x in r.output.splitlines() if "↑1" in x]
    assert r.exit_code == 0 and len(rows) == 2 and all(x.endswith("PR unknown (no network)") for x in rows)


def test_the_worktree_of_a_finished_card_is_counted_to_clean_and_listed_in_the_json(world, cli):
    from debussy.card import Change, NewCard

    app = a_clone(world)
    board = ACT.replace('id = "idea"', 'id = "idea"\nhandler = "card-handler"')
    world.define("act", board.replace('id = "framing"', 'id = "framing"\n[[states]]\nid = "done"\nend = "success"'))
    n = world.cards.create(NewCard(title="Fini", board="act")).id
    git(app, "branch", f"card-{n}-t1", "quiet")
    git(app, "worktree", "add", "-q", str(app.parent / "spent-wt"), f"card-{n}-t1")
    world.agent.finish(world.sessions.get(world.cards.get(str(n)).handler.name).runs[-1].id)
    world.sessions.sweep()
    world.cards.set(str(n), Change.to_state("done"))
    lines = cli("card", "clone", "--board", "act").output.splitlines()
    assert "to clean  1" in lines and "at work  1" in lines and not any(f"card-{n}-t1" in x for x in lines)
    t = json.loads(cli("card", "clone", "--board", "act", "--json").output)
    assert (t["at_spent"], t["at_work"]) == (1, 1)
    assert [(b["name"], b["side"], b["stays"], b["card"]) for b in t["spent"]] == [(f"card-{n}-t1", "spent", "", n)]

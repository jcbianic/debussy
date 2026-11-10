"""`debussy lane …` through typer, on the in-memory bricks: each verb parses, calls `Lanes`, prints; refusals become exit codes."""

import json

from debussy.session import Start, Tell


def test_open_and_show(world, cli):
    world.add_lane_board("flux")
    r = cli("lane", "open", "--board", "flux", "--id", "1.8.0", "--title", "La 1.8.0", "--brief", "Le scope.")
    assert r.exit_code == 0 and r.output.strip() == "opened 1.8.0 « La 1.8.0 »"
    shown = cli("lane", "show", "--id", "1.8.0").output
    assert "1.8.0  « La 1.8.0 »" in shown and "board flux  type release  state scope" in shown
    assert "lands in the trunk  branch release/1.8.0" in shown and "Le scope." in shown
    assert "director" in shown and "opened" in shown  # the journal: who and what
    cli("lane", "open", "--board", "flux", "--id", "tableau", "--title", "T", "--type", "feature", "--destination", "1.8.0")
    assert "type feature" in cli("lane", "show", "--id", "tableau").output
    assert "lands in the lane 1.8.0  branch lane/tableau" in cli("lane", "show", "--id", "tableau").output
    listed = cli("lane", "list").output
    assert listed.index("tableau") < listed.index("1.8.0") and "release" in listed and "-- 2 lane(s)" in listed  # newest first
    assert "1.8.0" not in cli("lane", "list", "--board", "autre").output  # narrowed to a board


def test_inside_a_session_the_lane_is_refused_to_open(world, cli):
    world.add_lane_board("flux")
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    r = cli("lane", "open", "--board", "flux", "--id", "1.8.0", "--title", "T", env={"DEBUSSY_SESSION_ID": t.session})
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output  # the caller is the session that runs it: a lane is the Director's
    assert cli("lane", "show", "--id", "1.8.0").exit_code == 1  # nothing was opened


def test_json_output(world, cli):
    world.add_lane_board("flux")
    out = json.loads(cli("lane", "open", "--board", "flux", "--id", "1.8.0", "--title", "T", "--json").output)
    assert (out["id"], out["branch"], out["state"]) == ("1.8.0", "release/1.8.0", "scope")
    assert json.loads(cli("lane", "show", "--id", "1.8.0", "--json").output)["journal"][0]["kind"] == "opened"
    listing = json.loads(cli("lane", "list", "--board", "flux", "--json").output)
    assert [x["id"] for x in listing["lanes"]] == ["1.8.0"] and listing["destinations"] == ["1.8.0"]
    assert [t["id"] for t in listing["types"]] == ["release", "feature"]


def test_refusals_are_exit_codes(world, cli):
    world.add_lane_board("flux")
    world.add_board("sans", "todo")
    assert cli("lane", "open").exit_code == 2  # nothing given: the request is invalid
    assert cli("lane", "open", "--board", "flux", "--id", "1..8", "--title", "T").exit_code == 2  # an id that cannot name a branch
    assert cli("lane", "open", "--board", "inconnu", "--id", "x", "--title", "T").exit_code == 1  # a board must exist
    refused = cli("lane", "open", "--board", "sans", "--id", "x", "--title", "T")
    assert refused.exit_code == 3 and "NO_TYPE" in refused.output  # a board without a lane type opens none
    cli("lane", "open", "--board", "flux", "--id", "1.8.0", "--title", "T")
    assert cli("lane", "open", "--board", "flux", "--id", "1.8.0", "--title", "T").exit_code == 3  # it exists
    assert cli("lane", "show").exit_code == 2  # no --id
    assert cli("lane", "show", "--id", "7.7.7").exit_code == 1

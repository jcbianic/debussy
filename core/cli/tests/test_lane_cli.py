"""`debussy lane …` through typer, on the in-memory bricks: each verb parses, calls `Lanes`, prints; refusals become exit codes."""

import json

from debussy.card import NewCard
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


def open_lane(cli, id="1.8.0", *more):
    return cli("lane", "open", "--board", "flux", "--id", id, "--title", f"La {id}", *more)


def test_state_moves_a_lane_the_board_admits_and_show_says_where_it_may_go(world, cli):
    world.add_lane_board("flux")
    open_lane(cli)
    before = cli("lane", "show", "--id", "1.8.0").output
    assert "may move to building" in before and "may not move to ready: " in before
    r = cli("lane", "state", "--id", "1.8.0", "--to", "building")
    assert r.exit_code == 0 and r.output.strip() == "state 1.8.0 building"
    shown = cli("lane", "show", "--id", "1.8.0").output
    assert "state building" in shown and "may move to scope" in shown and "may move to ready" in shown
    assert "director             state    building" in shown  # the journal's line, who wrote it
    assert json.loads(cli("lane", "state", "--id", "1.8.0", "--to", "scope", "--json").output)["state"] == "scope"


def test_state_the_board_refuses_is_exit_3_with_its_reason(world, cli):
    world.add_lane_board("flux")
    open_lane(cli)
    refused = cli("lane", "state", "--id", "1.8.0", "--to", "ready")
    assert refused.exit_code == 3 and "FROM" in refused.output and "building" in refused.output
    assert "state ready" not in cli("lane", "show", "--id", "1.8.0").output  # nothing was written
    assert cli("lane", "state", "--id", "1.8.0", "--to", "no-such-state").exit_code == 2
    assert cli("lane", "state", "--id", "7.7.7", "--to", "building").exit_code == 1
    assert cli("lane", "state", "--to", "building").exit_code == 2  # no --id


def test_a_session_moves_a_lane_but_archiving_is_the_directors(world, cli):
    world.add_lane_board("flux")
    open_lane(cli)
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    env = {"DEBUSSY_SESSION_ID": t.session}
    assert cli("lane", "state", "--id", "1.8.0", "--to", "building", env=env).exit_code == 0
    assert "orch" in cli("lane", "show", "--id", "1.8.0").output  # the journal signs it with the session's name
    r = cli("lane", "archive", "--id", "1.8.0", env=env)
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output
    assert "archived" not in cli("lane", "show", "--id", "1.8.0").output


def test_archive_leaves_the_default_list_and_freezes_the_state(world, cli):
    world.add_lane_board("flux")
    open_lane(cli)
    open_lane(cli, "1.9.0")
    r = cli("lane", "archive", "--id", "1.8.0", "--reason", "abandonnée")
    assert r.exit_code == 0 and r.output.strip() == "archived 1.8.0 « La 1.8.0 »"
    listed = cli("lane", "list").output
    assert "1.8.0" not in listed and "1.9.0" in listed and "-- 1 lane(s)" in listed
    every = cli("lane", "list", "--all").output
    assert "1.8.0" in every and "archived" in every and "-- 2 lane(s)" in every
    shown = cli("lane", "show", "--id", "1.8.0").output
    assert "archived 2026-" in shown and "abandonnée" in shown and "may move" not in shown  # when, then why in the journal; it goes nowhere
    assert cli("lane", "state", "--id", "1.8.0", "--to", "building").exit_code == 3  # ARCHIVED
    assert json.loads(cli("lane", "archive", "--id", "1.8.0", "--json").output)["archived_at"]  # idempotent
    assert cli("lane", "archive").exit_code == 2  # no --id
    assert cli("lane", "archive", "--id", "7.7.7").exit_code == 1


def test_an_archived_lane_is_no_destination(world, cli):
    world.add_lane_board("flux")
    open_lane(cli)
    cli("lane", "archive", "--id", "1.8.0")
    r = open_lane(cli, "tableau", "--type", "feature", "--destination", "1.8.0")
    assert r.exit_code == 3 and "DESTINATION" in r.output and "archivée" in r.output


def test_join_and_leave_move_cards_of_the_board_and_say_who_was_not_told(world, cli):
    world.add_lane_board("flux")
    cli("lane", "open", "--board", "flux", "--id", "1.8.0", "--title", "T")
    cli("lane", "open", "--board", "flux", "--id", "1.9.0", "--title", "U")
    a, b = (world.cards.create(NewCard(title=t, board="flux")).id for t in ("A", "B"))
    r = cli("lane", "join", "--id", "1.8.0", "--card", str(a), "--card", str(b))
    assert r.exit_code == 0 and r.output.splitlines()[0] == f"joined 1.8.0: {a} {b}"
    assert "not told" in r.output and "orchestrateur" in r.output  # the board gives its cards none: the Director reads why
    assert f"cards {a} {b}" in cli("lane", "show", "--id", "1.8.0").output
    elsewhere = cli("lane", "join", "--id", "1.9.0", "--card", str(a))
    assert elsewhere.exit_code == 3 and "IN_LANE" in elsewhere.output  # in another lane: moved or refused
    assert cli("lane", "join", "--id", "1.9.0", "--card", str(a), "--move").output.splitlines()[0] == f"joined 1.9.0: {a}"
    left = cli("lane", "leave", "--id", "1.8.0", "--card", str(b))
    assert left.exit_code == 0 and left.output.splitlines()[0] == "left 1.8.0: " + str(b)
    assert cli("lane", "leave", "--id", "1.8.0", "--card", str(b)).exit_code == 1  # it is not there any more
    assert cli("lane", "join", "--id", "1.8.0").exit_code == 2  # no card named
    shown = json.loads(cli("lane", "join", "--id", "1.8.0", "--card", str(b), "--json").output)
    assert shown["cards"] == [b] and shown["told"][0]["card"] == b


def test_inside_a_session_cards_neither_join_nor_leave(world, cli):
    world.add_lane_board("flux")
    cli("lane", "open", "--board", "flux", "--id", "1.8.0", "--title", "T")
    a = world.cards.create(NewCard(title="A", board="flux")).id
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    env = {"DEBUSSY_SESSION_ID": t.session}
    assert cli("lane", "join", "--id", "1.8.0", "--card", str(a), env=env).exit_code == 3
    cli("lane", "join", "--id", "1.8.0", "--card", str(a))
    assert cli("lane", "leave", "--id", "1.8.0", "--card", str(a), env=env).exit_code == 3


def test_tell_starts_the_orchestrator_and_open_takes_a_first_message(world, cli, tmp_path):
    from conftest import LANE_BOARD

    board = LANE_BOARD.format(name="flux").replace('id = "release"\n', 'id = "release"\norchestrator = "chef"\n', 1)
    world.define("flux", board + '[agents.chef]\nfunction = "lane-master"\ninstructions = "Tu fais avancer ta lane."\n')
    r = cli("lane", "open", "--board", "flux", "--id", "1.8.0", "--title", "T", "--message", "Prépare le scope")
    assert r.exit_code == 0 and world.sessions.get("lane-1.8.0").messages[-1].body.endswith("Prépare le scope")
    told = cli("lane", "tell", "Et", "ensuite", "?", "--id", "1.8.0")
    assert told.exit_code == 0 and told.output.split()[1] == "lane-1.8.0"
    file = tmp_path / "m.txt"
    file.write_text("Depuis un fichier")
    assert cli("lane", "tell", "--id", "1.8.0", "--prompt-file", str(file)).exit_code == 0
    assert world.sessions.get("lane-1.8.0").messages[-1].body == "Depuis un fichier"
    assert json.loads(cli("lane", "tell", "x", "--id", "1.8.0", "--json").output)["name"] == "lane-1.8.0"
    assert cli("lane", "tell", "x").exit_code == 2  # no --id
    assert cli("lane", "tell", "x", "--id", "nulle").exit_code == 1  # no such lane
    cli("lane", "open", "--board", "flux", "--id", "tableau", "--title", "T", "--type", "feature")
    assert cli("lane", "tell", "x", "--id", "tableau").exit_code == 1  # its type declares no orchestrator


def test_progress_is_said_and_shown(world, cli):
    world.add_lane_board("flux")
    cli("lane", "open", "--board", "flux", "--id", "1.8.0", "--title", "T")
    assert cli("lane", "progress", "Le", "scope", "est", "posé", "--id", "1.8.0").output.strip() == "progress 1.8.0: Le scope est posé"
    shown = cli("lane", "show", "--id", "1.8.0").output
    assert "progress Le scope est posé" in shown and "doing manual" in shown
    assert cli("lane", "progress", "--id", "1.8.0").exit_code == 2  # nothing to say
    assert cli("lane", "progress", "x", "--id", "nulle").exit_code == 1

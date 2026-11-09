"""`debussy card …` through typer, on the in-memory bricks: each verb parses, calls `Cards`, prints; refusals become exit codes."""

import json

from typer.testing import CliRunner

from debussy.session import Start, Tell
from debussy_cli import app as debussy
from debussy_cli import wiring

run = CliRunner()


def card(world, monkeypatch, *args, env=None):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
    for k, v in (env or {}).items():
        monkeypatch.setenv(k, v)
    return run.invoke(debussy.app, ["card", *args])


def test_create_show_list_state_archive(world, monkeypatch):
    world.add_board("self", "cadrage", "en-revue")
    r = card(world, monkeypatch, "create", "--title", "Le tableau", "--brief", "Une page.", "--board", "self", "--state", "cadrage")
    assert r.exit_code == 0 and r.output.strip() == "créée 1 « Le tableau »"
    shown = card(world, monkeypatch, "show", "--id", "1").output
    assert "board self  type carte  état cadrage  par director" in shown and "Une page." in shown and "created" in shown
    assert "peut aller à en-revue" in shown
    assert card(world, monkeypatch, "state", "--id", "1", "--to", "en-revue").output.strip() == "état 1 en-revue"
    listed = card(world, monkeypatch, "list").output
    assert "en-revue" in listed and "Le tableau" in listed and "-- 1 sur 1 carte(s)" in listed
    assert card(world, monkeypatch, "archive", "--id", "1", "--reason", "en double").output.strip() == "archivée 1 « Le tableau »"
    shown = card(world, monkeypatch, "show", "--id", "1").output
    assert "archivée 2026-" in shown and "archived en double" in shown  # when, then who and why in the journal
    assert "-- 0 sur 0 carte(s)" in card(world, monkeypatch, "list").output
    listed = card(world, monkeypatch, "list", "--all").output
    assert "Le tableau  archivée" in listed and "-- 1 sur 1 carte(s)" in listed
    assert card(world, monkeypatch, "state", "--id", "1", "--to", "cadrage").exit_code == 3  # an archived card no longer moves


def test_list_narrows_and_pages(world, monkeypatch):
    world.add_board("self", "cadrage")
    world.add_board("inklyne", "cadrage")
    for title, board in (("Un", "self"), ("Deux", "inklyne"), ("Trois", "self")):
        card(world, monkeypatch, "create", "--title", title, "--board", board)
    out = card(world, monkeypatch, "list", "--board", "self", "--limit", "1").output
    assert "Trois" in out and "Un" not in out and "-- 1 sur 2 carte(s)" in out
    assert "Deux" in card(world, monkeypatch, "list", "-q", "deu").output


def test_show_says_why_the_board_refuses_a_move(world, monkeypatch):
    world.define(
        "flux",
        '[board]\nname = "F"\n[[states]]\nid = "todo"\n[[states]]\nid = "doing"\nfrom = ["todo"]\n[[states]]\nid = "done"\n'
        'from = ["doing"]\noutcome = "success"\n[[types]]\nid = "a"\nstates = ["todo", "doing", "done"]\n'
        '[[types]]\nid = "b"\nstates = ["doing", "done"]\n',
    )
    card(world, monkeypatch, "create", "--title", "T", "--board", "flux")
    shown = card(world, monkeypatch, "show", "--id", "1").output
    assert "ne peut pas aller à done : on n'entre dans done que depuis doing, pas depuis todo" in shown
    assert "ne peut pas devenir b : une carte b ne passe pas par todo" in shown
    card(world, monkeypatch, "state", "--id", "1", "--to", "doing")
    assert card(world, monkeypatch, "type", "--id", "1", "--to", "b").output.strip() == "type 1 b"
    assert card(world, monkeypatch, "type", "--id", "1", "--to", "zz").exit_code == 2  # not a type of the board
    card(world, monkeypatch, "state", "--id", "1", "--to", "done")
    assert "finie : réussie" in card(world, monkeypatch, "show", "--id", "1").output
    assert card(world, monkeypatch, "create", "--title", "U", "--board", "flux", "--type", "b").exit_code == 0
    assert "  1  done           flux         b            T" in card(world, monkeypatch, "list").output


def test_show_lists_the_sessions_a_card_owns(world, monkeypatch):
    card(world, monkeypatch, "create", "--title", "Le tableau")
    world.sessions.tell(Tell(name="orch", text="x", start=Start(owner="card:1")))
    assert "session orch starting" in card(world, monkeypatch, "show", "--id", "1").output


def test_the_brief_may_come_from_a_file(world, monkeypatch, tmp_path):
    f = tmp_path / "brief.md"
    f.write_text("depuis un fichier")
    assert card(world, monkeypatch, "create", "--title", "T", "--brief-file", str(f)).exit_code == 0
    assert world.cards.get("1").card.brief == "depuis un fichier"
    assert card(world, monkeypatch, "create", "--title", "T", "--brief-file", str(tmp_path / "none")).exit_code == 1


def test_inside_a_session_the_caller_is_that_session(world, monkeypatch):
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    card(world, monkeypatch, "create", "--title", "T", env={"DEBUSSY_SESSION_ID": t.session})
    assert world.cards.get("1").card.requester == t.session  # a party by its key (kernel.caller.key)


def test_json_output(world, monkeypatch):
    out = json.loads(card(world, monkeypatch, "create", "--title", "T", "--json").output)
    assert out["id"] == 1 and out["title"] == "T"
    assert json.loads(card(world, monkeypatch, "list", "--json").output)["total"] == 1
    assert json.loads(card(world, monkeypatch, "show", "--id", "1", "--json").output)["journal"][0]["kind"] == "created"


def test_refusals_are_exit_codes(world, monkeypatch):
    assert card(world, monkeypatch, "create").exit_code == 2  # no title: the request is rejected
    assert card(world, monkeypatch, "create", "--title", "T", "--board", "Pas Un Nom").exit_code == 2
    assert card(world, monkeypatch, "create", "--title", "T", "--board", "inconnu").exit_code == 1  # a board must exist
    assert card(world, monkeypatch, "show").exit_code == 2  # no --id
    assert card(world, monkeypatch, "show", "--id", "7").exit_code == 1
    assert card(world, monkeypatch, "state", "--id", "7", "--to", "x").exit_code == 1
    card(world, monkeypatch, "create", "--title", "T")
    assert card(world, monkeypatch, "state", "--id", "1", "--to", "deux mots").exit_code == 2
    assert card(world, monkeypatch, "archive").exit_code == 2  # no --id
    assert card(world, monkeypatch, "archive", "--id", "7").exit_code == 1


def test_types_counts_each_boards_cards_by_type_and_outcome(world, monkeypatch):
    world.add_board("self", "todo", "done")
    card(world, monkeypatch, "create", "--title", "Un", "--board", "self")
    card(world, monkeypatch, "create", "--title", "Deux", "--board", "self")
    card(world, monkeypatch, "state", "--id", "2", "--to", "done")
    card(world, monkeypatch, "create", "--title", "Sans board")
    out = card(world, monkeypatch, "types").output
    assert "self  « self »" in out and "  carte               1 en cours    1 réussie(s)    0 échouée(s)  todo → done" in out
    assert out.strip().endswith("sans board : 1 carte(s)")
    assert "Deux" in card(world, monkeypatch, "list", "--board", "self", "--type", "carte").output
    world.define("nu", '[board]\nname = "Nu"\n[[states]]\nid = "todo"\n')
    assert "nu  « Nu »  pas encore de type de carte" in card(world, monkeypatch, "types").output

"""`debussy board …` through typer, on the in-memory bricks: each verb parses, calls `Boards`, prints; refusals become exit codes."""

import json

from typer.testing import CliRunner

from debussy.board.model import starter
from debussy_cli import app as debussy
from debussy_cli import wiring

run = CliRunner()

FLOW = """
[board]
name = "Flux"
description = "Un flux court."
[[artifacts]]
id = "diff"
[[states]]
id = "todo"
[[states]]
id = "doing"
from = ["todo"]
[[columns]]
id = "all"
label = "Tout"
states = ["todo", "doing"]
"""


def board(world, monkeypatch, *args):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
    return run.invoke(debussy.app, ["board", *args])


def test_create_starts_the_author_session_and_check_reads_a_file(world, monkeypatch, tmp_path):
    r = board(world, monkeypatch, "create", "--id", "flux", "--name", "Le flux", "--brief", "Deux états.")
    assert r.exit_code == 0 and r.output.strip() == "création de flux : started author-flux run 1"
    assert "Deux états." in world.sessions.get("author-flux").messages[0].body
    f = tmp_path / "brief.md"
    f.write_text("depuis un fichier")
    assert board(world, monkeypatch, "create", "--id", "autre", "--brief-file", str(f)).exit_code == 0
    assert "depuis un fichier" in world.sessions.get("author-autre").messages[0].body
    assert board(world, monkeypatch, "create", "--id", "flux").exit_code == 3  # being created
    d = tmp_path / "flux.toml"
    d.write_text(FLOW)
    assert board(world, monkeypatch, "check", "--file", str(d)).output.strip() == "ok « Flux » : todo → doing (une carte naît à todo)"
    d.write_text("[board]\n")
    r = board(world, monkeypatch, "check", "--file", str(d))
    assert r.exit_code == 2 and "board.name" in r.output
    assert board(world, monkeypatch, "check").exit_code == 2


def test_show_list_edit(world, monkeypatch, tmp_path):
    world.define("livraison", starter("Livraison"))
    shown = board(world, monkeypatch, "show", "--id", "livraison").output
    assert "livraison  « Livraison »  par engine:sweep" in shown and "  * todo" in shown and "← doing" in shown
    assert "fichier " in shown and ": same" in shown and "master : pas encore" in shown
    assert board(world, monkeypatch, "show", "--id", "livraison", "--definition").output.startswith("# Un board de Debussy")
    f = tmp_path / "flux.toml"
    f.write_text(FLOW)
    assert board(world, monkeypatch, "edit", "--id", "livraison", "--file", str(f)).output.strip() == "modifié livraison « Flux »"
    shown = board(world, monkeypatch, "show", "--id", "livraison").output
    assert "Un flux court." in shown and "doing            doing  ← todo" in shown and "colonne all « Tout » : todo, doing" in shown
    assert "artefacts : diff" in shown
    listed = board(world, monkeypatch, "list").output
    assert "livraison" in listed and "2 état(s)  Flux" in listed and "-- 1 sur 1 board(s)" in listed
    assert json.loads(board(world, monkeypatch, "list", "-q", "zzz", "--json").output)["total"] == 0


def test_a_mistaken_edit_is_exit_2_and_refusals_have_their_codes(world, monkeypatch, tmp_path):
    world.define("flux", FLOW)
    f = tmp_path / "flux.toml"
    f.write_text(FLOW.replace('from = ["todo"]', 'from = ["nowhere"]'))
    r = board(world, monkeypatch, "edit", "--id", "flux", "--file", str(f))
    assert r.exit_code == 2 and "states[1].from" in r.output
    assert board(world, monkeypatch, "create", "--id", "Pas Un Id").exit_code == 2
    assert board(world, monkeypatch, "check", "--file", str(tmp_path / "absent.toml")).exit_code == 1
    assert board(world, monkeypatch, "edit", "--id", "flux").exit_code == 2  # no --file
    assert board(world, monkeypatch, "show").exit_code == 2  # no --id
    assert board(world, monkeypatch, "show", "--id", "absent").exit_code == 1


def test_the_list_says_which_files_are_no_board_and_sync_registers_the_valid_ones(world, monkeypatch):
    world.folder.mkdir(parents=True)
    (world.folder / "flux.toml").write_text(FLOW)
    (world.folder / "casse.toml").write_text("[board]\n")
    out = board(world, monkeypatch, "list").output
    assert "-- 0 sur 0 board(s)" in out and "pas un board :" in out and "casse.toml" in out
    assert board(world, monkeypatch, "sync").output.strip() == "enregistrés flux ; adoptés -"
    assert board(world, monkeypatch, "sync").output.strip() == "enregistrés - ; adoptés -"
    (world.folder / "flux.toml").write_text(FLOW + "\n# édité\n")
    assert "edited" not in (out := board(world, monkeypatch, "show", "--id", "flux").output) and ": changed" in out
    assert board(world, monkeypatch, "sync").output.strip() == "enregistrés - ; adoptés flux"


def test_tell_starts_then_resumes_the_master(world, monkeypatch, tmp_path):
    world.define("b", FLOW)
    r = board(world, monkeypatch, "tell", "--id", "b", "où", "en", "est-on")
    assert r.exit_code == 0 and r.output.strip() == "started master-b run 1"
    assert "master master-b starting" in board(world, monkeypatch, "show", "--id", "b").output
    p = tmp_path / "msg.md"
    p.write_text("encore")
    assert board(world, monkeypatch, "tell", "--id", "b", "--prompt-file", str(p)).output.startswith("queued master-b")
    assert board(world, monkeypatch, "tell", "--id", "b").exit_code == 2  # nothing to say

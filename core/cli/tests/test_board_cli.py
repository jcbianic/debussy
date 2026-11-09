"""`debussy board …` through typer, on the in-memory bricks: each verb parses, calls `Boards`, prints; refusals become exit codes."""

import json

from typer.testing import CliRunner

from debussy.board import CloneView
from debussy.board.model import starter
from debussy_cli import app as debussy
from debussy_cli import wiring
from debussy_cli.board import clone_text

run = CliRunner()

FLOW = """
[board]
name = "Flux"
description = "Un flux court."
[[types]]
id = "work"
[[types.artifacts]]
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
    assert r.exit_code == 0 and r.output.strip() == "creating flux: started author-flux run 1"
    assert "Deux états." in world.sessions.get("author-flux").messages[0].body
    f = tmp_path / "brief.md"
    f.write_text("depuis un fichier")
    assert board(world, monkeypatch, "create", "--id", "autre", "--brief-file", str(f)).exit_code == 0
    assert "depuis un fichier" in world.sessions.get("author-autre").messages[0].body
    assert board(world, monkeypatch, "create", "--id", "flux").exit_code == 3  # being created
    d = tmp_path / "flux.toml"
    d.write_text(FLOW)
    assert board(world, monkeypatch, "check", "--file", str(d)).output.strip() == "ok « Flux »: todo → doing (born in todo)"
    d.write_text("[board]\n")
    r = board(world, monkeypatch, "check", "--file", str(d))
    assert r.exit_code == 2 and "board.name" in r.output
    assert board(world, monkeypatch, "check").exit_code == 2


def test_show_list_edit(world, monkeypatch, tmp_path):
    world.define("livraison", starter("Livraison"))
    shown = board(world, monkeypatch, "show", "--id", "livraison").output
    assert "livraison  « Livraison »  by engine:sweep" in shown and "  * todo" in shown and "← doing" in shown
    assert "master: none yet" in shown and ": same" not in shown  # its file is a verb of its own
    assert "icon kanban, color blue" in shown  # its look, as its file declares it
    assert "    done             Fait  ← doing  (end)" in shown and "activity:" not in shown
    assert board(world, monkeypatch, "file", "--id", "livraison").output.strip() == f"file {world.folder / 'livraison.toml'}: same"
    assert json.loads(board(world, monkeypatch, "file", "--id", "livraison", "--json").output)["status"] == "same"
    assert board(world, monkeypatch, "show", "--id", "livraison", "--definition").output.startswith("# Un board de Debussy")
    f = tmp_path / "flux.toml"
    f.write_text(FLOW)
    assert board(world, monkeypatch, "edit", "--id", "livraison", "--file", str(f)).output.strip() == "edited livraison « Flux »"
    shown = board(world, monkeypatch, "show", "--id", "livraison").output
    assert "Un flux court." in shown and "doing            doing  ← todo" in shown and "column all « Tout »: todo, doing" in shown
    assert "artifacts: diff" in shown and "icon kanban, no color" in shown  # none declared: the default icon, no colour
    f.write_text(FLOW + '[activity]\nfirst = "failed"\nlate = 45\n')
    board(world, monkeypatch, "edit", "--id", "livraison", "--file", str(f))
    assert (
        "activity: failed first, late after 45 min awaiting the Director" in board(world, monkeypatch, "show", "--id", "livraison").output
    )
    listed = board(world, monkeypatch, "list").output
    assert "livraison" in listed and "2 state(s)  Flux" in listed and "-- 1 of 1 board(s)" in listed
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
    assert board(world, monkeypatch, "file", "--id", "absent").exit_code == 1


def test_the_list_says_which_files_are_no_board_and_sync_registers_the_valid_ones(world, monkeypatch):
    world.folder.mkdir(parents=True)
    (world.folder / "flux.toml").write_text(FLOW)
    (world.folder / "casse.toml").write_text("[board]\n")
    out = board(world, monkeypatch, "list").output
    assert "-- 0 of 0 board(s)" in out and "not a board:" in out and "casse.toml" in out
    assert board(world, monkeypatch, "sync").output.strip() == "registered flux; adopted -"
    assert board(world, monkeypatch, "sync").output.strip() == "registered -; adopted -"
    (world.folder / "flux.toml").write_text(FLOW + "\n# édité\n")
    assert "edited" not in board(world, monkeypatch, "show", "--id", "flux").output
    assert board(world, monkeypatch, "file", "--id", "flux").output.strip().endswith(": changed")
    (world.folder / "flux.toml").write_text("[board]\n")
    assert "invalid (" in board(world, monkeypatch, "file", "--id", "flux").output
    (world.folder / "flux.toml").write_text(FLOW + "\n# édité\n")
    assert board(world, monkeypatch, "sync").output.strip() == "registered -; adopted flux"


def test_tell_starts_then_resumes_the_master(world, monkeypatch, tmp_path):
    world.define("b", FLOW)
    r = board(world, monkeypatch, "tell", "--id", "b", "où", "en", "est-on")
    assert r.exit_code == 0 and r.output.strip() == "started master-b run 1"
    assert "master master-b starting" in board(world, monkeypatch, "show", "--id", "b").output
    p = tmp_path / "msg.md"
    p.write_text("encore")
    assert board(world, monkeypatch, "tell", "--id", "b", "--prompt-file", str(p)).output.startswith("queued master-b")
    assert board(world, monkeypatch, "tell", "--id", "b").exit_code == 2  # nothing to say: the brick refuses
    assert board(world, monkeypatch, "tell", "--id", "b", "   ").exit_code == 2  # a blank one too


def test_a_file_that_is_not_utf8_text_is_invalid_with_its_path(world, monkeypatch, tmp_path):
    world.define("b", FLOW)
    f = tmp_path / "latin.toml"
    f.write_bytes(b'[board]\nname = "Fl\xe9"\n')
    for args in (("check", "--file", str(f)), ("tell", "--id", "b", "--prompt-file", str(f))):
        r = board(world, monkeypatch, *args)
        assert r.exit_code == 2 and str(f) in r.output and "UTF-8" in r.output


def test_a_board_whose_definition_no_longer_reads_says_why_and_its_cards_are_refused(world, monkeypatch):
    world.define("flux", FLOW)
    world.outdate("flux", FLOW + "[orchestrator]\n")  # ADR 0021's board-wide orchestrator, a card type's since
    shown = board(world, monkeypatch, "show", "--id", "flux").output
    assert "unreadable: its active definition no longer reads (orchestrator : se déclare dans un type de carte" in shown
    assert "states" not in shown and "master: none yet" in shown
    assert "flux                  unreadable  Flux" in board(world, monkeypatch, "list").output
    r = run.invoke(debussy.app, ["card", "create", "--title", "T", "--board", "flux"])
    assert r.exit_code == 3 and "UNREADABLE" in r.output
    assert board(world, monkeypatch, "tell", "--id", "flux", "répare-le").output.strip() == "started master-flux run 1"


def test_a_boards_repository_and_its_clone(world, monkeypatch, tmp_path):
    r = board(world, monkeypatch, "create", "--id", "site", "--repository", "acme/site", "--clone", str(tmp_path / "site"))
    assert r.exit_code == 0 and 'repository = "acme/site"' in world.sessions.get("author-site").messages[0].body
    assert board(world, monkeypatch, "create", "--id", "x", "--repository", "acme").exit_code == 2
    world.remote("acme/produit")
    world.define("b", starter("B"))
    shown = board(world, monkeypatch, "show", "--id", "b").output
    assert "repository acme/produit (the instance's Product)" in shown and "(Debussy's): not cloned yet" in shown
    r = board(world, monkeypatch, "designate", "--id", "b", "--path", str(tmp_path / "b"))
    assert r.exit_code == 0 and r.output.strip() == f"clone {tmp_path / 'b'} (designated): not cloned yet"
    assert board(world, monkeypatch, "designate", "--id", "b", "--path", "relatif").exit_code == 2
    r = board(world, monkeypatch, "clone", "--id", "b")
    assert r.exit_code == 0 and r.output.strip().endswith("(designated): cloned") and (tmp_path / "b" / ".git").is_dir()
    assert json.loads(board(world, monkeypatch, "designate", "--id", "b", "--json").output)["designated"] is False
    world.define("c", starter("C").replace('name = "C"', 'name = "C"\nrepository = "acme/absent"'))
    assert board(world, monkeypatch, "clone", "--id", "c").exit_code == 3  # git fails: refused
    assert board(world, monkeypatch, "clone", "--id", "z").exit_code == 1


def test_a_clone_nowhere_says_so():
    assert clone_text(CloneView(path="")) == "clone: nowhere (no instance, no path designated)"


def test_show_says_the_conditions_the_decisions_and_the_orchestrator(world, monkeypatch):
    world.define(
        "auto",
        '[board]\nname = "Auto"\n[[types]]\nid = "work"\n[[types.artifacts]]\nid = "demo"\n[[types.decisions]]\nid = "validation"\nlabel = "Validation"\non = ["demo"]\n'
        'by = "director"\noptions = [{ id = "ok", green = true }, { id = "fix", note = true }]\n[[states]]\nid = "review"\n'
        '[[states]]\nid = "done"\nwhen = { decision = "validation" }\n[types.orchestrator]\nmodel = "sonnet"\n',
    )
    shown = board(world, monkeypatch, "show", "--id", "auto").output
    assert "done             done  if une décision verte « Validation »" in shown
    assert "type work « work »" in shown
    assert "  decision validation « Validation » on demo (the Director only): ok (green), fix (note)" in shown
    assert "  orchestrator: each card is given one (sonnet)" in shown

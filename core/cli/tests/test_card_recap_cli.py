"""`debussy card recap`: a finished card's recap written from a file (Debussy adds its figures) or read back; refusals become exit codes."""

import json

from debussy.session import Start, Tell

BOARD = '[board]\nname = "R"\n[[states]]\nid = "build"\n[[states]]\nid = "done"\nend = "success"\n[[types]]\nid = "work"\n'


def finished(world, cli):
    world.define("recaps", BOARD)
    cli("card", "create", "--title", "Le tableau", "--board", "recaps")
    cli("card", "state", "--id", "1", "--to", "done")


def test_a_recap_is_written_from_a_file_and_read_back_with_the_figures_debussy_added(world, cli, tmp_path):
    finished(world, cli)
    f = tmp_path / "recap.md"
    f.write_text("Ce qui a été fait.\n", encoding="utf-8")
    r = cli("card", "recap", "--id", "1", "--file", str(f))
    assert r.exit_code == 0 and r.output.strip() == "recapped 1 « Ce qui a été fait. »"
    shown = cli("card", "recap", "--id", "1", "--show").output
    assert shown.startswith("Ce qui a été fait.") and "## Chiffres" in shown and "- runs : " in shown
    assert json.loads(cli("card", "recap", "--id", "1", "--show", "--json").output)["by"] == "director"
    assert " recap " in cli("card", "show", "--id", "1").output  # the journal says so


def test_a_card_without_a_recap_is_not_found_and_one_at_work_is_refused(world, cli, tmp_path):
    finished(world, cli)
    assert cli("card", "recap", "--id", "1", "--show").exit_code == 1
    cli("card", "create", "--title", "En cours", "--board", "recaps")
    f = tmp_path / "recap.md"
    f.write_text("Trop tôt.", encoding="utf-8")
    assert cli("card", "recap", "--id", "2", "--file", str(f)).exit_code == 3


def test_a_recap_asks_for_a_card_and_either_a_file_or_show_and_a_file_that_is_there(world, cli, tmp_path):
    finished(world, cli)
    f = tmp_path / "recap.md"
    f.write_text("x", encoding="utf-8")
    assert cli("card", "recap", "--file", str(f)).exit_code == 2  # no --id
    assert cli("card", "recap", "--id", "1").exit_code == 2  # neither
    assert cli("card", "recap", "--id", "1", "--file", str(f), "--show").exit_code == 2  # both
    assert cli("card", "recap", "--id", "1", "--file", str(tmp_path / "absent.md")).exit_code == 1
    f.write_text("  \n", encoding="utf-8")
    assert cli("card", "recap", "--id", "1", "--file", str(f)).exit_code == 2  # blank


def test_a_session_signs_the_recap_it_writes(world, cli, tmp_path):
    finished(world, cli)
    f = tmp_path / "recap.md"
    f.write_text("Par moi.", encoding="utf-8")
    me = world.sessions.tell(Tell(name="archiviste", text="x", start=Start())).session  # held to no card: it may write on this one
    cli("card", "recap", "--id", "1", "--file", str(f), env={"DEBUSSY_SESSION_ID": me})
    assert json.loads(cli("card", "recap", "--id", "1", "--show", "--json").output)["by"] == me


def test_prune_drops_the_files_of_earlier_versions_once_there_is_a_recap(world, cli, tmp_path):
    finished(world, cli)
    for name in ("a.md", "b.md"):  # no artifact type on this board: the verb still speaks, with nothing to drop
        (tmp_path / name).write_text("x", encoding="utf-8")
    assert cli("card", "prune", "--id", "1").exit_code == 3  # no recap yet
    f = tmp_path / "recap.md"
    f.write_text("Fait.", encoding="utf-8")
    cli("card", "recap", "--id", "1", "--file", str(f))
    r = cli("card", "prune", "--id", "1")
    assert r.exit_code == 0 and r.output.strip() == "pruned 1: 0 file(s) dropped, 0 kept"
    assert json.loads(cli("card", "prune", "--id", "1", "--json").output) == {"card": 1, "dropped": [], "kept": []}
    assert cli("card", "prune").exit_code == 2 and cli("card", "prune", "--id", "9").exit_code == 1

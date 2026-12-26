"""`debussy board …` through typer, on the in-memory bricks: each verb parses, calls `Boards`, prints; refusals become exit codes."""

import json
import re
from pathlib import Path

import pytest

from conftest import write_agent
from debussy.board import CloneView, GroupIssues
from debussy.card import NewCard
from debussy.ids import is_issued
from debussy_cli.board import clone_text

LIVRAISON = """# Un board de la livraison
[board]
name = "Livraison"
icon = "kanban"
color = "blue"
[[states]]
id = "todo"
label = "À faire"
from = ["doing"]
[[states]]
id = "doing"
label = "En cours"
from = ["todo", "done"]
[[states]]
id = "done"
label = "Fait"
from = ["doing"]
end = "success"
"""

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


def test_create_starts_the_board_steward_and_check_reads_a_file(world, tmp_path, cli):
    r = cli("board", "create", "--name", "Le flux", "--brief", "Deux états.")
    [id] = re.findall(r"creating (\S+) « Le flux »: started steward-\1 run 1", r.output)
    assert r.exit_code == 0 and is_issued(id) and world.registry.known(id, "board")
    assert "Deux états." in world.sessions.get(f"steward-{id}").messages[0].body
    f = tmp_path / "brief.md"
    f.write_text("depuis un fichier")
    other = cli("board", "create", "--name", "Autre", "--brief-file", str(f), "--json")
    assert other.exit_code == 0 and json.loads(other.output)["board"] != id
    assert "depuis un fichier" in world.sessions.get(f"steward-{json.loads(other.output)['board']}").messages[0].body
    assert cli("board", "create", "--name", "Le flux").exit_code == 0
    assert cli("board", "create", "--brief", "sans nom").exit_code == 2
    assert cli("board", "create", "--id", "flux", "--name", "X").exit_code == 2
    d = tmp_path / "flux.toml"
    d.write_text(FLOW)
    assert cli("board", "check", "--file", str(d)).output.strip() == "ok « Flux »: todo → doing (born in todo)"
    d.write_text("[board]\n")
    r = cli("board", "check", "--file", str(d))
    assert r.exit_code == 2 and "DEFINITION" in r.output
    assert cli("board", "check").exit_code == 2


def test_show_says_the_recruits_of_a_board_and_the_posts_each_holds(world, cli):
    world.define("livraison", LIVRAISON)
    shown = cli("board", "show", "--id", "livraison").output
    assert "recruits:\n  board-steward (board-steward): Board Steward\n" in shown
    assert "recruits:" not in cli("board", "show", "--id", "livraison", "--definition").output


@pytest.mark.proves("393:C9")
def test_show_says_the_title_of_a_recruit_beside_its_name(world, cli):
    agents = world.folder.parent / "agents"
    agents.mkdir()
    write_agent(agents, "ravel", 'title = "Product Owner"\n', persona='name = "Ravel"\n')
    write_agent(agents, "satie", "", persona='name = "Satie"\n')
    world.define("livraison", LIVRAISON.replace('icon = "kanban"', 'icon = "kanban"\nsteward = "ravel"\nrecruits = ["satie"]'))
    shown = cli("board", "show", "--id", "livraison").output
    assert "recruits:\n  Ravel — Product Owner (ravel): Board Steward\n  Satie (satie)\n" in shown


def test_show_lists_the_whole_team_with_the_posts_of_the_holders_and_the_department_of_the_others_and_check_names_the_unknown(
    world, tmp_path, cli
):
    agents = world.folder.parent / "agents"
    agents.mkdir()
    for id, name, department in [("ravel", "Ravel", ""), ("farrenc", "Farrenc", "Tech"), ("chopin", "Chopin", "")]:
        write_agent(agents, id, f'department = "{department}"\n' if department else "", persona=f'name = "{name}"\n')
    world.define("livraison", LIVRAISON.replace('icon = "kanban"', 'icon = "kanban"\nsteward = "ravel"\nrecruits = ["farrenc", "chopin"]'))
    shown = cli("board", "show", "--id", "livraison").output
    assert "recruits:\n  Ravel (ravel): Board Steward\n  Farrenc (farrenc): Tech\n  Chopin (chopin)\n" in shown
    f = tmp_path / "b.toml"
    f.write_text(LIVRAISON.replace('icon = "kanban"', 'icon = "kanban"\nrecruits = ["ghost"]'))
    r = cli("board", "check", "--file", str(f))
    assert r.exit_code == 2 and "ghost" in r.output and "board.recruits" in r.output


def test_check_refuses_a_state_recruit_unknown_to_the_instance_naming_the_state_and_the_agent(world, tmp_path, cli):
    f = tmp_path / "b.toml"
    f.write_text(
        LIVRAISON.replace('icon = "kanban"', 'icon = "kanban"\nrecruits = ["inconnu"]', 1).replace(
            "[[states]]\n", '[[states]]\nrecruits = ["inconnu"]\n', 1
        )
    )
    r = cli("board", "check", "--file", str(f))
    assert r.exit_code == 2 and "inconnu" in r.output and "states[0].recruits" in r.output and "état" in r.output


def test_show_says_the_cards_in_progress_of_a_recruit_and_when_it_is_at_work(world, cli):
    agents = world.folder.parent / "agents"
    agents.mkdir()
    for id, name in [("ravel", "Ravel"), ("farrenc", "Farrenc"), ("chopin", "Chopin")]:
        write_agent(agents, id, persona=f'name = "{name}"\n')
    world.define("livraison", LIVRAISON.replace('icon = "kanban"', 'icon = "kanban"\nsteward = "ravel"\nrecruits = ["farrenc", "chopin"]'))
    world.cards.reads.served = lambda id: {"farrenc": ([3, 7], True), "chopin": ([4], False)}
    shown = cli("board", "show", "--id", "livraison").output
    assert "  Ravel (ravel): Board Steward\n" in shown
    assert "  Farrenc (farrenc), at work, 2 cards in progress\n" in shown
    assert "  Chopin (chopin), 1 card in progress\n" in shown


def test_show_list_edit(world, tmp_path, cli, verb):
    world.define("livraison", LIVRAISON)
    shown = cli("board", "show", "--id", "livraison").output
    assert "livraison  « Livraison »  by engine:sweep" in shown and "  * todo" in shown and "← doing" in shown
    assert "steward: none yet" in shown and ": same" not in shown
    assert "icon kanban, color blue" in shown
    assert "    done             Fait  ← doing  (end: success)" in shown and "activity:" not in shown
    assert cli("board", "file", "--id", "livraison").output.strip() == f"file {world.folder / 'livraison.toml'}: same"
    assert json.loads(cli("board", "file", "--id", "livraison", "--json").output)["status"] == "same"
    assert cli("board", "show", "--id", "livraison", "--definition").output.startswith("# Un board de la livraison")
    f = tmp_path / "flux.toml"
    f.write_text(FLOW)
    assert cli("board", "edit", "--id", "livraison", "--file", str(f)).output.strip() == "edited livraison « Flux »"
    shown = cli("board", "show", "--id", "livraison").output
    assert "Un flux court." in shown and "doing            doing  ← todo" in shown and "column all « Tout »: todo, doing" in shown
    assert "artifacts: diff" in shown and "icon kanban, no color" in shown
    f.write_text(FLOW + '[activity]\nfirst = "failed"\nlate = 45\n')
    cli("board", "edit", "--id", "livraison", "--file", str(f))
    assert "activity: failed first, late after 45 min awaiting the Director" in cli("board", "show", "--id", "livraison").output
    listed = cli("board", "list").output
    assert "livraison" in listed and "2 state(s)  Flux" in listed and "-- 3 of 3 board(s)" in listed
    assert world.post_of("livraison") in listed and "[model poste]" in listed
    assert json.loads(cli("board", "list", "-q", "zzz", "--json").output)["total"] == 0


def test_a_mistaken_edit_is_exit_2_and_refusals_have_their_codes(world, tmp_path, cli):
    world.define("flux", FLOW)
    f = tmp_path / "flux.toml"
    f.write_text(FLOW.replace('from = ["todo"]', 'from = ["nowhere"]'))
    r = cli("board", "edit", "--id", "flux", "--file", str(f))
    assert r.exit_code == 2 and "DEFINITION" in r.output
    assert cli("board", "create", "--name", "  ").exit_code == 2
    assert cli("board", "check", "--file", str(tmp_path / "absent.toml")).exit_code == 1
    assert cli("board", "edit", "--id", "flux").exit_code == 2
    assert cli("board", "show").exit_code == 2


def test_the_list_says_which_files_are_no_board_and_sync_registers_the_valid_ones(world, cli):
    world.folder.mkdir(parents=True)
    (world.folder / "flux.toml").write_text(FLOW)
    (world.folder / "casse.toml").write_text("[board]\n")
    out = cli("board", "list").output
    assert "-- 0 of 0 board(s)" in out and "not a board:" in out and "casse.toml" in out
    synced = cli("board", "sync").output.strip()
    assert re.fullmatch(r"registered flux, \w{6}, \w{6}; adopted -", synced)
    assert cli("board", "sync").output.strip() == "registered -; adopted -"
    (world.folder / "flux.toml").write_text(FLOW + "\n# édité\n")
    assert "edited" not in cli("board", "show", "--id", "flux").output
    assert cli("board", "file", "--id", "flux").output.strip().endswith(": changed")
    (world.folder / "flux.toml").write_text("[board]\n")
    assert "invalid (" in cli("board", "file", "--id", "flux").output
    (world.folder / "flux.toml").write_text(FLOW + "\n# édité\n")
    assert cli("board", "sync").output.strip() == "registered -; adopted flux"


def test_tell_speaks_in_a_new_or_a_named_conversation_and_show_lists_them(world, cli):
    world.define("b", FLOW)
    cli("board", "tell", "--id", "b", "un")
    assert "conversations:" not in cli("board", "show", "--id", "b").output
    assert cli("board", "tell", "--id", "b", "--new", "deux").output.strip() == "started steward-b.2 run 1"
    assert cli("board", "tell", "--id", "b", "--conversation", "steward-b", "trois").output.startswith("queued steward-b")
    world.sessions.archive("steward-b")
    assert "  steward-b (archived)" in cli("board", "show", "--id", "b").output


def test_tell_starts_then_resumes_the_steward(world, tmp_path, cli):
    world.define("b", FLOW)
    r = cli("board", "tell", "--id", "b", "où", "en", "est-on")
    assert r.exit_code == 0 and r.output.strip() == "started steward-b run 1"
    assert "steward steward-b starting" in cli("board", "show", "--id", "b").output
    p = tmp_path / "msg.md"
    p.write_text("encore")
    assert cli("board", "tell", "--id", "b", "--prompt-file", str(p)).output.startswith("queued steward-b")


def test_sync_says_the_steward_it_relieved_and_show_prints_its_handover(world, cli):
    world.define("b", FLOW)
    first = world.boards.tell("b", "Bonjour.")
    world.boards.tell("b", "Et ensuite ?")
    world.agent.usage(first.run, used=160_000, window=200_000)
    world.agent.finish(first.run, result="Deux cartes attendent.")
    world.sessions.sweep()
    cli("board", "sync")  # asked to leave
    world.sessions.sweep()
    world.agent.finish(world.agent.launches[-1][0].run, result="")
    world.sessions.sweep()
    assert cli("board", "sync").output.strip() == "registered -; adopted -; relieved steward-b"
    out = cli("board", "show", "--id", "b").output
    assert "handover steward-b, fin de son dernier run : Deux cartes attendent." in out


def test_note_writes_the_journal_and_show_prints_it_each_line_on_one_line(world, tmp_path, cli):
    world.define("b", FLOW)
    cli("board", "tell", "--id", "b", "où en est-on ?")
    steward = {"DEBUSSY_SESSION_ID": world.sessions.get("steward-b").session.id}
    r = cli("board", "note", "--id", "b", "deux", "cartes", "attendent", env=steward)
    assert (
        r.exit_code == 0
        and r.output.startswith("noted ")
        and r.output.rstrip().endswith("board-steward · steward · Flux note     deux cartes attendent")
    )
    p = tmp_path / "note.md"
    p.write_text("sur\ndeux lignes\n")
    assert cli("board", "note", "--id", "b", "--file", str(p), env=steward).exit_code == 0
    out = cli("board", "show", "--id", "b").output
    journal = out[out.index("journal:") :].splitlines()[1:]
    assert [line.split()[1:] for line in journal] == [
        ["engine:sweep", "created", "Flux"],
        ["director", "told", "où", "en", "est-on", "?"],
        ["board-steward", "·", "steward", "·", "Flux", "note", "deux", "cartes", "attendent"],
        ["board-steward", "·", "steward", "·", "Flux", "note", "sur", "deux", "lignes"],
    ]
    noted = json.loads(cli("board", "note", "--id", "b", "vu", "--json", env=steward).output)
    assert (noted["kind"], noted["actor_name"], noted["text"]) == ("note", "board-steward · steward · Flux", "vu")


def test_incident_writes_a_line_with_its_cause_and_card_and_both_journals_print_them(world, tmp_path, cli):
    world.define("b", FLOW)
    cli("board", "tell", "--id", "b", "veille")
    s = {"DEBUSSY_SESSION_ID": world.sessions.get("steward-b").session.id}
    r = cli("board", "incident", "--id", "b", "--cause", "env", "--card", "12", "la", "CI", "tombe", env=s)
    assert r.exit_code == 0 and r.output.startswith("flagged ") and r.output.rstrip().endswith("incident la CI tombe (cause env, card 12)")
    got = json.loads(cli("board", "incident", "--id", "b", "--cause", "env", "--card", "12", "encore", "--json", env=s).output)
    assert (got["kind"], got["cause"], got["card"], got["text"]) == ("incident", "env", "12", "encore")
    bare = json.loads(cli("board", "incident", "--id", "b", "seul", "--json", env=s).output)
    assert (bare["cause"], bare["card"]) == ("", "")
    p = tmp_path / "i.md"
    p.write_text("lu\ndans un fichier\n")
    assert cli("board", "incident", "--id", "b", "--file", str(p), env=s).exit_code == 0
    shown = cli("board", "show", "--id", "b").output
    assert "incident la CI tombe: env (card:12)" in shown
    assert "incident lu dans un fichier" in shown
    assert "la CI tombe: env (card:12)" in cli("journal", "--scope", "board:b").output
    assert cli("board", "incident", "--id", "b", env=s).exit_code == 2
    assert cli("board", "incident", "--id", "b", "--cause", "deux mots", "x", env=s).exit_code == 2
    assert cli("board", "incident", "--id", "b", "--card", "0", "x", env=s).exit_code == 2
    assert cli("board", "incident", "--id", "z", "x", env=s).exit_code == 1


def test_a_file_that_is_not_utf8_text_is_invalid_with_its_path(world, tmp_path, cli):
    world.define("b", FLOW)
    f = tmp_path / "latin.toml"
    f.write_bytes(b'[board]\nname = "Fl\xe9"\n')
    for args in (("check", "--file", str(f)), ("tell", "--id", "b", "--prompt-file", str(f))):
        r = cli("board", *args)
        assert r.exit_code == 2 and str(f) in r.output and "UTF-8" in r.output


def test_a_board_whose_definition_no_longer_reads_says_why_and_its_cards_are_refused(world, cli):
    world.define("flux", FLOW)
    world.outdate("flux", FLOW + "[decisions]\n")
    shown = cli("board", "show", "--id", "flux").output
    assert "unreadable: its active definition no longer reads (" in shown
    assert "states" not in shown and "steward: none yet" in shown
    assert "flux                  unreadable  Flux" in cli("board", "list").output
    r = cli("card", "create", "--title", "T", "--board", "flux")
    assert r.exit_code == 3 and "UNREADABLE" in r.output
    assert cli("board", "tell", "--id", "flux", "répare-le").output.strip() == "started steward-flux run 1"


def test_a_boards_repository_and_its_clone(world, tmp_path, cli):
    r = cli("board", "create", "--name", "Site", "--repository", "acme/site", "--clone", str(tmp_path / "site"), "--json")
    steward = world.sessions.get(f"steward-{json.loads(r.output)['board']}").messages[0].body
    assert r.exit_code == 0 and 'repository = "acme/site"' in steward and "[[repositories]]" in steward
    assert cli("board", "create", "--name", "X", "--repository", "acme").exit_code == 2
    world.define("b", LIVRAISON)
    shown = cli("board", "show", "--id", "b").output
    assert "repository acme/produit (the instance's Product)" in shown and "(in the runtime): not there yet" in shown
    r = cli("board", "designate", "--id", "b", "--path", str(tmp_path / "b"))
    assert r.exit_code == 0 and r.output.strip() == f"clone {tmp_path / 'b'} (designated): not there yet"
    assert cli("board", "designate", "--id", "b", "--path", "relatif").exit_code == 2
    (tmp_path / "b").mkdir()
    assert cli("board", "show", "--id", "b").output.count("(designated): there") == 1
    assert json.loads(cli("board", "designate", "--id", "b", "--json").output)["designated"] is False


TWO_REPOSITORIES = """
[[repositories]]
id = "app"
repository = "acme/app"
role = "l'app mobile"
default = true
[[repositories]]
id = "api"
repository = "acme/api"
"""


def test_board_show_lists_the_repositories(world, cli):
    world.define("b", LIVRAISON + TWO_REPOSITORIES)
    shown = cli("board", "show", "--id", "b").output
    assert "repository app acme/app (default): l'app mobile" in shown and "repository api acme/api\n" in shown
    assert "to migrate" not in shown
    assert [r["id"] for r in json.loads(cli("board", "show", "--id", "b", "--json").output)["board"]["repositories"]] == ["app", "api"]


def test_board_create_repository_asks_for_a_default_repository(world, cli):
    made = cli("board", "create", "--name", "Site", "--repository", "acme/site", "--json")
    assert "`default = true`" in world.sessions.get(f"steward-{json.loads(made.output)['board']}").messages[0].body


def test_board_check_of_a_former_repository_key_is_invalid_and_a_current_board_says_nothing_to_migrate(world, tmp_path, cli):
    f = tmp_path / "b.toml"
    f.write_text(LIVRAISON.replace('name = "Livraison"', 'name = "Livraison"\nrepository = "acme/site"'))
    out = cli("board", "check", "--file", str(f))
    assert out.exit_code == 2 and "board.repository : clé inconnue" in out.output
    f.write_text(LIVRAISON)
    out = cli("board", "check", "--file", str(f)).output
    assert out.startswith("ok « Livraison »") and not any(w in out for w in ("to migrate", "is now", "remove"))
    world.define("b", LIVRAISON)
    assert "to migrate" not in cli("board", "show", "--id", "b").output


def test_board_designate_for_a_repository(world, cli, tmp_path):
    world.define("b", LIVRAISON + TWO_REPOSITORIES)
    r = cli("board", "designate", "--id", "b", "--repository", "api", "--path", str(tmp_path / "api"))
    assert r.exit_code == 0 and r.output.strip() == f"clone api {tmp_path / 'api'} (designated): not there yet"
    shown = cli("board", "show", "--id", "b").output
    assert f"clone api {tmp_path / 'api'} (designated)" in shown and "clone app" in shown
    assert cli("board", "designate", "--id", "b", "--repository", "web", "--path", str(tmp_path / "x")).exit_code == 2
    assert cli("board", "designate", "--id", "b", "--repository", "api").output.strip().startswith("clone api ")


def test_a_clone_nowhere_says_so():
    assert clone_text(CloneView(path="")) == "clone: nowhere (no instance, no path designated)"


def test_show_says_the_conditions_the_decisions_and_the_handler(world, cli):
    world.define(
        "auto",
        '[board]\nname = "Auto"\n[[types]]\nid = "work"\nhandler = "card-handler"\n[[types.artifacts]]\nid = "demo"\n[[types.decisions]]\nid = "validation"\nlabel = "Validation"\non = ["demo"]\n'
        'options = [{ id = "ok", green = true }, { id = "fix", note = true }]\n[[states]]\nid = "review"\n'
        '[[states]]\nid = "done"\nwhen = { decision = "validation" }\n',
    )
    shown = cli("board", "show", "--id", "auto").output
    assert "done             done  if une décision verte « Validation »" in shown
    assert "type work « work »" in shown
    assert "  decision validation « Validation » on demo: ok (green), fix (note)" in shown
    assert "  handler: each card is given one, its agent card-handler" in shown


def test_group_sets_an_issue_group_show_lists_it_and_ungroup_removes_it(world, cli):
    world.add_board("p", "todo")
    r = cli("board", "group", "--id", "p", "--group", "backlog", "--label", "À cadrer", "--milestone", "v5")
    assert r.exit_code == 0 and r.output.strip() == "backlog « À cadrer »: ouvertes · assignées à vous (@me) · milestone « v5 »"
    out = cli("board", "group", "--id", "p", "--group", "bugs", "--state", "all", "--assignee", "", "--status", "Todo").output
    assert out.splitlines()[-1] == "bugs « bugs »: ouvertes ou fermées · statut « Todo »"
    assert "issue group backlog « À cadrer »: ouvertes" in cli("board", "show", "--id", "p").output
    assert cli("board", "group", "--id", "p", "--group", "x", "--state", "opened").exit_code == 2
    assert cli("board", "ungroup", "--id", "p", "--group", "backlog").output.strip().startswith("bugs")
    assert cli("board", "ungroup", "--id", "p", "--group", "bugs").output.strip() == "p: no issue group"
    assert cli("board", "ungroup", "--id", "p", "--group", "bugs").exit_code == 1
    assert cli("board", "ungroup", "--id", "p").exit_code == 2


def test_board_group_for_a_repository(world, cli):
    world.define("b", LIVRAISON + TWO_REPOSITORIES)
    plain = cli("board", "group", "--id", "b", "--group", "front")
    assert plain.exit_code == 0 and plain.output.strip() == "front « front »: ouvertes · assignées à vous (@me)"
    r = cli("board", "group", "--id", "b", "--group", "back", "--repository", "api", "--assignee", "")
    assert r.exit_code == 0 and r.output.strip().splitlines()[-1] == "back « back »: ouvertes (repository api)"
    assert "issue group back « back »: ouvertes (repository api)" in cli("board", "show", "--id", "b").output
    assert "issue group front « front »: ouvertes · assignées à vous (@me)\n" in cli("board", "show", "--id", "b").output
    assert cli("board", "group", "--id", "b", "--group", "x", "--repository", "web").exit_code == 2
    assert [g["repository"] for g in json.loads(cli("board", "group", "--id", "b", "--group", "back", "--json").output)["groups"]] == [
        "app",
        "app",
    ]


def test_a_boards_capacity_is_set_said_and_shown_with_who_works_and_who_waits(world, cli):
    world.define("b", LIVRAISON + '[[types]]\nid = "w"\nhandler = "card-handler"\n')
    assert cli("board", "capacity", "--id", "b").output.strip() == "capacity b: no limit; at work: none; none in line"
    assert "card(s) at work at once" not in cli("board", "show", "--id", "b").output
    r = cli("board", "capacity", "--id", "b", "--value", "1")
    assert r.exit_code == 0 and r.output.strip() == "capacity b: 1 card(s) at work at once; at work: none; none in line"
    for title in ("un", "deux", "trois"):
        assert cli("card", "create", "--title", title, "--board", "b").exit_code == 0
    assert cli("board", "capacity", "--id", "b").output.strip() == "capacity b: 1 card(s) at work at once; at work: 1; in line: 2, 3"
    assert "capacity 1 card(s) at work at once" in cli("board", "show", "--id", "b").output
    assert "in line, n° 1" in cli("card", "show", "--id", "2").output
    assert json.loads(cli("board", "capacity", "--id", "b", "--json").output) == {
        "capacity": 1,
        "active": [1],
        "queue": [2, 3],
        "paused": False,
    }
    assert cli("board", "capacity", "--id", "b", "--value", "0").output.strip() == "capacity b: no limit; at work: 1; none in line"
    assert cli("board", "capacity", "--id", "b", "--value", "-1").exit_code == 2
    assert cli("board", "capacity").exit_code == 2


def test_type_asks_the_boards_steward_for_a_card_type_and_show_says_when_there_is_none(world, cli, tmp_path):
    world.define("nu", '[board]\nname = "Nu"\n[[states]]\nid = "todo"\n')
    assert "no card type yet: the board takes no card" in cli("board", "show", "--id", "nu").output
    r = cli("board", "type", "--id", "nu", "--type", "analyse", "--label", "Analyse", "--brief", "Une question.")
    assert r.exit_code == 0 and r.output.strip() == "type analyse: started steward-nu run 1"
    assert "Une question." in world.sessions.get("steward-nu").messages[0].body
    f = tmp_path / "brief.md"
    f.write_text("depuis un fichier")
    assert cli("board", "type", "--id", "nu", "--type", "bug", "--brief-file", str(f)).exit_code == 0
    assert cli("board", "type", "--id", "nu", "--type", "Deux mots").exit_code == 2


def test_a_board_is_paused_and_resumed_with_its_capacity_as_it_was(world, cli):
    world.define("b", LIVRAISON)
    cli("board", "capacity", "--id", "b", "--value", "3")
    r = cli("board", "capacity", "--id", "b", "--pause")
    assert r.exit_code == 0 and r.output.strip() == "capacity b: 3 card(s) at work at once, paused; at work: none; none in line"
    assert json.loads(cli("board", "capacity", "--id", "b", "--json").output)["paused"] is True
    assert "paused: it starts no card in line" in cli("board", "show", "--id", "b").output
    r = cli("board", "capacity", "--id", "b", "--resume")
    assert r.output.strip() == "capacity b: 3 card(s) at work at once; at work: none; none in line"
    assert "paused: it starts" not in cli("board", "show", "--id", "b").output
    cli("board", "capacity", "--id", "b", "--value", "0", "--pause")
    assert cli("board", "capacity", "--id", "b").output.strip() == "capacity b: no limit, paused; at work: none; none in line"


def test_a_states_capacity_is_set_and_said_with_who_has_a_place_and_who_waits(world, cli):
    world.define("b", LIVRAISON + '[[types]]\nid = "w"\nhandler = "card-handler"\n')
    assert (
        cli("board", "capacity", "--id", "b", "--state", "doing").output.strip() == "capacity b doing: no limit; placed: none; none in line"
    )
    r = cli("board", "capacity", "--id", "b", "--state", "doing", "--value", "1")
    assert r.exit_code == 0 and r.output.strip() == "capacity b doing: 1 card(s) at it at once; placed: none; none in line"
    for title in ("un", "deux"):
        assert cli("card", "create", "--title", title, "--board", "b").exit_code == 0
        assert cli("card", "state", "--id", str(1 + (title == "deux")), "--to", "doing").exit_code == 0
    assert cli("board", "capacity", "--id", "b", "--state", "doing").output.strip() == (
        "capacity b doing: 1 card(s) at it at once; placed: 1; in line: 2"
    )
    assert json.loads(cli("board", "capacity", "--id", "b", "--state", "doing", "--json").output) == {
        "capacity": 1,
        "placed": [1],
        "queue": [2],
        "paused": False,
    }
    assert cli("board", "capacity", "--id", "b", "--state", "nowhere", "--value", "1").exit_code == 2


def test_a_state_is_paused_and_resumed_and_its_line_says_so(world, cli):
    world.define("b", LIVRAISON + '[[types]]\nid = "w"\nhandler = "card-handler"\n')
    r = cli("board", "capacity", "--id", "b", "--state", "doing", "--pause")
    assert r.exit_code == 0 and r.output.strip() == "capacity b doing: no limit, paused; placed: none; none in line"
    assert cli("card", "create", "--title", "un", "--board", "b").exit_code == 0
    assert cli("card", "state", "--id", "1", "--to", "doing").exit_code == 0
    assert cli("board", "capacity", "--id", "b", "--state", "doing").output.strip() == (
        "capacity b doing: no limit, paused; placed: none; in line: 1"
    )
    assert json.loads(cli("board", "capacity", "--id", "b", "--state", "doing", "--json").output)["paused"] is True
    r = cli("board", "capacity", "--id", "b", "--state", "doing", "--resume")
    assert r.output.strip() == "capacity b doing: no limit; placed: none; none in line"


ROUTINES = (
    LIVRAISON
    + '[[types]]\nid = "w"\nhandler = "card-handler"\n'
    + '[[routines]]\nid = "hygiene"\nlabel = "Hygiène"\nevery = "2h"\ntitle = "Hygiène"\n[routines.when]\nquota = "warn"\nplaces = 2\n'
    + '[[routines]]\nid = "vite"\nevery = "45m"\ntitle = "Vite"\n'
)


def test_a_boards_watch_is_said_by_board_show(world, cli):
    world.define("b", LIVRAISON + '[watch]\nsteward = "gardien"\nstalled = "90m"\n')
    assert "watch: gardien keep 5 card(s) each, told of one stalled for 90m" in cli("board", "show", "--id", "b").output
    world.define("plain", LIVRAISON)
    assert "watch:" not in cli("board", "show", "--id", "plain").output


def test_a_boards_routines_are_said_run_and_switched(world, cli):
    world.define("b", ROUTINES)
    world.at = "2026-11-10T10:00:00Z"
    assert "routine hygiene « Hygiène »: a card every 2h" in cli("board", "show", "--id", "b").output
    r = cli("board", "routines", "--id", "b")
    assert r.exit_code == 0 and r.output.splitlines() == [
        "hygiene « Hygiène »: every 2h, on, asks quota warn, 2 place(s); never opened a card; nothing holds it",
        "vite « vite »: every 45m, on; never opened a card; nothing holds it",
    ]
    r = cli("board", "routine", "run", "--id", "b", "--routine", "hygiene")
    assert r.exit_code == 0 and r.output.strip() == "opened card 1 « Hygiène » of the routine hygiene"
    assert world.cards.get("1").card.requester == "director"
    assert (
        cli("board", "routines", "--id", "b")
        .output.splitlines()[0]
        .endswith(
            "last card 1 at 2026-11-10T10:00:00Z, next 2026-11-10T12:00:00Z; held: running (la carte 1 de cette routine travaille encore)"
        )
    )
    r = cli("board", "routine", "off", "--id", "b", "--routine", "vite")
    assert r.exit_code == 0 and "off" in r.output and "held: off (coupée par director)" in r.output
    assert cli("board", "routine", "on", "--id", "b", "--routine", "vite").output.strip().endswith("nothing holds it")
    assert json.loads(cli("board", "routine", "run", "--id", "b", "--routine", "vite", "--json").output)["routine"] == "vite"
    assert json.loads(cli("board", "routines", "--id", "b", "--json").output)["routines"][0]["routine"]["id"] == "hygiene"


def test_a_routine_switched_off_says_who_and_why(world, cli):
    world.define("b", ROUTINES)
    r = cli("board", "routine", "off", "--id", "b", "--routine", "vite", "--why", "rien à prendre")
    assert r.exit_code == 0 and r.output.strip().endswith("held: off (coupée par director : rien à prendre)")
    assert "coupée par director : rien à prendre" in cli("board", "routines", "--id", "b").output
    assert cli("board", "routine", "off", "--id", "b", "--routine", "vite", "--why", "deux\nlignes").exit_code == 2


def test_a_routine_that_asks_an_empty_board_says_it_and_what_holds_it(world, cli):
    world.define(
        "b",
        LIVRAISON
        + '[[types]]\nid = "w"\nhandler = "card-handler"\n[[routines]]\nid = "arm"\nevery = "1h"\ntitle = "Armer"\n[routines.when]\nempty = true\n',
    )
    world.at = "2026-11-10T10:00:00Z"
    world.cards.create(NewCard(title="Une carte", board="b"))
    out = cli("board", "routines", "--id", "b").output
    assert "asks empty board" in out and out.strip().endswith("held: nonempty (le board compte 1 carte ni finie ni archivée)")
    assert json.loads(cli("board", "routines", "--id", "b", "--json").output)["routines"][0]["routine"]["empty"] is True


def test_a_routine_that_arms_says_what_and_the_live_cards_that_hold_it(world, cli):
    world.define(
        "b",
        LIVRAISON
        + '[[types]]\nid = "w"\n[[routines]]\nid = "arm"\nevery = "1h"\ntitle = "Armer"\narms = { group = "framed", type = "w" }\n',
    )
    world.boards.issue_groups.set("b", GroupIssues(id="framed"))
    world.boards.routines.switch("b", "arm", True)
    (world.folder.parent / "debussy.toml").write_text("[routines]\nlive = 1\n")
    world.cards.create(NewCard(title="Une carte", board="b"))
    out = cli("board", "routines", "--id", "b").output
    assert "arms an issue of group framed as w" in out and out.strip().endswith("held: live (1 / 1 cartes vivantes)")


def test_a_routine_that_does_not_exist_or_is_not_named_is_refused(world, cli):
    world.define("b", ROUTINES)
    world.define("nu", LIVRAISON)
    assert cli("board", "routine", "off", "--id", "b").exit_code == 2
    assert cli("board", "routines", "--id", "zz").exit_code == 1
    assert cli("board", "routines").exit_code == 2
    assert cli("board", "routines", "--id", "nu").output.strip() == "nu: no routine"


def test_show_workflow_and_card_type_print_what_an_handler_reads(world, cli):
    world.define("flux", FLOW)
    w = cli("board", "show", "--id", "flux", "--workflow")
    assert w.exit_code == 0 and w.output.startswith("## Le board « Flux » (`flux`)") and "- `doing` doing" in w.output
    t = cli("board", "show", "--id", "flux", "--card-type", "work")
    assert t.exit_code == 0 and "## Le type de carte" in t.output and "`diff`" in t.output
    assert "`diff`" in cli("board", "show", "--id", "flux", "--card-type", "").output
    assert json.loads(cli("board", "show", "--id", "flux", "--workflow", "--json").output)["board"] == "flux"
    assert json.loads(cli("board", "show", "--id", "flux", "--card-type", "work", "--json").output)["type"] == "work"
    assert cli("board", "show", "--id", "flux", "--card-type", "nope").exit_code == 1
    assert cli("board", "show", "--id", "flux", "--workflow", "--definition").exit_code == 2


def test_a_board_without_steward_says_so_and_refuses_what_is_told_to_it(world, cli):
    world.define("seul", '[board]\nname = "Seul"\nsteward = false\n[[states]]\nid = "todo"\n')
    assert "steward: no steward" in cli("board", "show", "--id", "seul").output
    r = cli("board", "tell", "--id", "seul", "bonjour")
    assert r.exit_code == 3 and "NO_STEWARD" in r.output
    assert cli("board", "type", "--id", "seul", "--type", "analyse").exit_code == 3


def test_set_changes_a_board_s_name_description_icon_and_colour_alone(world, cli):
    world.define("livraison", LIVRAISON)
    r = cli("board", "set", "--id", "livraison", "--name", "Livrer", "--description", "Ce qui part.", "--icon", "rocket", "--color", "")
    assert r.exit_code == 0 and r.output.strip() == "set livraison « Livrer »"
    shown = cli("board", "show", "--id", "livraison").output
    assert "Ce qui part." in shown and "icon rocket, no color" in shown and "doing" in shown
    assert json.loads(cli("board", "set", "--id", "livraison", "--name", "Encore", "--json").output)["name"] == "Encore"
    assert cli("board", "set", "--id", "livraison").exit_code == 2
    assert cli("board", "set", "--id", "livraison", "--icon", "nope").exit_code == 2
    assert cli("board", "set", "--id", "absent", "--name", "x").exit_code == 1


PACE = (
    LIVRAISON
    + '[[presets]]\nid = "framing"\nlabel = "Cadrage"\n[presets.states]\ndoing = 1\n'
    + '[[presets]]\nid = "building"\n[presets.states]\ndoing = 0\n'
)


def test_a_boards_presets_are_listed_and_one_is_applied_with_the_turns_said(world, cli):
    world.define("b", PACE)
    listed = cli("board", "preset", "--id", "b")
    assert listed.exit_code == 0 and listed.output.splitlines() == ["framing  « Cadrage »", "building  « building »"]
    assert json.loads(cli("board", "preset", "--id", "b", "--json").output)["presets"] == [
        {"id": "framing", "label": "Cadrage"},
        {"id": "building", "label": "building"},
    ]
    r = cli("board", "preset", "--id", "b", "--name", "framing")
    assert r.exit_code == 0 and r.output.strip() == "capacity b: no limit; at work: none; none in line"
    assert json.loads(cli("board", "preset", "--id", "b", "--name", "building", "--json").output)["capacity"] == 0
    assert cli("board", "preset", "--id", "b").output.splitlines()[1] == "building  « building »  (applied)"
    cli("board", "capacity", "--id", "b", "--state", "doing", "--value", "2")
    assert cli("board", "preset", "--id", "b").output.splitlines()[1].endswith("(applied, then changed)")


def test_a_preset_that_is_unknown_or_missing_its_board_is_refused(world, cli):
    world.define("b", PACE)
    assert cli("board", "preset").exit_code == 2
    world.define("c", LIVRAISON)
    assert cli("board", "preset", "--id", "c").output.strip() == "c: no preset"


def test_list_and_show_say_the_group_and_the_self_board_in_the_instances_order(world, cli):
    for id in ("a", "b", "c"):
        world.define(id, LIVRAISON.replace('name = "Livraison"', f'name = "Board {id}"' + ("\nself = true" if id == "b" else "")))
    world.groups = (("Famille", ("c", "a")),)
    rows = [
        r for r in cli("board", "list").output.splitlines() if "[model poste]" not in r
    ]  # the post boards the pass makes are unnamed, by their emitted ids
    assert [r.split()[0] for r in rows[:3]] == ["c", "a", "b"]
    assert "[Famille]" in rows[0] and "[Famille]" in rows[1] and "[" not in rows[2] and "(self)" in rows[2] and "(self)" not in rows[0]
    listed = [b for b in json.loads(cli("board", "list", "--json").output)["boards"] if not b["post"]][:3]
    assert [(b["id"], b["group"], b["group_rank"], b["is_self"]) for b in listed] == [
        ("c", "Famille", 0, False),
        ("a", "Famille", 0, False),
        ("b", "", 1, True),
    ]
    assert "group Famille" in cli("board", "show", "--id", "a").output
    shown = cli("board", "show", "--id", "b").output
    assert "the instance's own board (self)" in shown and "group" not in shown


@pytest.mark.proves("393:C9", "393:C10")
def test_recruit_lists_what_a_board_could_recruit_by_name_and_title_then_adds_one_to_its_team(world, cli):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    write_agent(agents, "ravel", 'title = "Product Owner"\ndescription = "Tient le cap."\n', persona='name = "Ravel"\n')
    write_agent(agents, "satie", "", persona='name = "Satie"\n')
    write_agent(agents, "chopin", "", persona='name = "Chopin"\n')
    world.define("livraison", LIVRAISON + '[[types]]\nid = "carte"\n')
    assert cli("board", "recruit", "--id", "livraison").output.splitlines() == [
        "Chopin (chopin)",
        "Ravel — Product Owner (ravel)",
        "Satie (satie)",
    ]
    listed = json.loads(cli("board", "recruit", "--id", "livraison", "--json").output)
    assert [(r["agent"], r["title"], r["description"]) for r in listed] == [
        ("chopin", "", ""),
        ("ravel", "Product Owner", "Tient le cap."),
        ("satie", "", ""),
    ]
    write_agent(agents, "bach")
    assert "bach" in cli("board", "recruit", "--id", "livraison").output.splitlines()
    (agents / "bach.toml").unlink()
    r = cli("board", "recruit", "--id", "livraison", "--agent", "ravel")
    assert r.exit_code == 0 and r.output.strip() == "recruited ravel into livraison"
    assert 'recruits = ["ravel"]' in (world.folder / "livraison.toml").read_text()
    assert cli("board", "recruit", "--id", "livraison").output.splitlines() == ["Chopin (chopin)", "Satie (satie)"]
    assert [r["agent"] for r in json.loads(cli("board", "recruit", "--id", "livraison", "--json").output)] == ["chopin", "satie"]


def test_dismiss_removes_a_recruit_from_the_team_and_refuses_a_holder(world, cli):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    for id in ("debussy", "chopin"):
        (world.folder.parent / "agents" / f"{id}.toml").write_text("")
    world.define("livraison", LIVRAISON.replace('icon = "kanban"', 'icon = "kanban"\nsteward = "debussy"\nrecruits = ["chopin"]'))
    r = cli("board", "dismiss", "--id", "livraison", "--agent", "chopin")
    assert r.exit_code == 0 and r.output.strip() == "dismissed chopin from livraison"
    assert "recruits = []" in (world.folder / "livraison.toml").read_text()
    assert cli("board", "dismiss", "--id", "livraison", "--agent", "chopin").exit_code == 1
    r = cli("board", "dismiss", "--id", "livraison", "--agent", "debussy")
    assert r.exit_code == 3 and "Board Steward" in r.output and "Configurer" in r.output


def test_talk_says_something_to_a_recruit_in_a_conversation_of_the_board_and_refuses_one_that_is_none(world, cli):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    for id in ("debussy", "chopin"):
        (world.folder.parent / "agents" / f"{id}.toml").write_text("")
    world.define("livraison", LIVRAISON.replace('icon = "kanban"', 'icon = "kanban"\nrecruits = ["chopin"]'))
    r = cli("board", "talk", "--id", "livraison", "--agent", "chopin", "Où", "en", "est-on", "?")
    assert r.exit_code == 0 and r.output.startswith("started talk-livraison-chopin")
    assert cli("board", "talk", "--id", "livraison", "--agent", "chopin", "--new", "Autre").output.startswith(
        "started talk-livraison-chopin.2"
    )
    assert cli("board", "talk", "--id", "livraison", "--agent", "chopin", "--conversation", "talk-livraison-chopin.9", "x").exit_code == 1
    assert cli("board", "talk", "--id", "livraison", "--agent", "debussy", "x").exit_code == 3
    assert cli("board", "talk", "--id", "livraison", "x").exit_code == 2
    assert cli("agent", "talk", "--id", "debussy", "x").exit_code == 0


def test_the_help_of_the_instance_steward_says_steward_never_master(cli):
    shown = [
        cli("agent", "--help").output,
        cli("agent", "talk", "--help").output,
        cli("instance", "--help").output,
        cli("instance", "reload", "--help").output,
    ]
    assert all(h.strip() and "master" not in h.lower() for h in shown)
    assert "instance's steward" in shown[1]


def test_the_help_of_board_and_card_says_steward_never_master(cli):
    shown = [cli("board", "--help").output, cli("card", "--help").output, cli("board", "tell", "--help").output]
    assert all(h.strip() and "master" not in h.lower() for h in shown)
    assert "steward" in shown[0].lower()


def test_a_boards_stewards_are_said(world, cli):
    world.define(
        "b",
        LIVRAISON
        + '[[types]]\nid = "w"\nhandler = "card-handler"\n[watch]\nsteward = "gardien"\nstalled = "15m"\npool = 5\n'
        + '[[states]]\nid = "landing"\nsteward = "lander"\nsteward_after = "4h"\n',
    )
    world.define("plain", LIVRAISON)
    r = cli("board", "stewards", "--id", "b")
    assert r.exit_code == 0 and r.output.splitlines() == [
        "watch: task steward, post gardien, stalled 15m, pool 5: unborn",
        "stage:landing: stage steward of landing, post lander, after 4h: unborn",
    ]
    data = json.loads(cli("board", "stewards", "--id", "b", "--json").output)
    assert [m["id"] for m in data["stewards"]] == ["watch", "stage:landing"]
    assert data["at_work"] == []
    assert cli("board", "stewards", "--id", "plain").output.strip() == "plain: no steward (no [watch], no stage steward)"
    assert cli("card", "create", "--title", "T", "--board", "b").exit_code == 0
    assert cli("board", "stewards", "--id", "b").output.splitlines()[-1] == "at work: card-handler"
    assert json.loads(cli("board", "stewards", "--id", "b", "--json").output)["at_work"] == ["card-handler"]
    assert cli("board", "stewards", "--id", "zz").exit_code == 1
    assert cli("board", "stewards").exit_code == 2


def test_the_stewards_of_a_board_say_their_agents_and_their_cards(world, cli):
    world.define("b", LIVRAISON + '[[types]]\nid = "w"\nhandler = "card-handler"\n[watch]\nsteward = "gardien"\nstalled = "1m"\n')
    world.at = "2026-11-10T10:00:00Z"
    card = world.cards.create(NewCard(title="Une", board="b")).id
    world.agent.finish(world.sessions.get(world.cards.get(str(card)).handler.name).runs[-1].id)
    world.sessions.sweep()
    out = cli("board", "stewards", "--id", "b").output.splitlines()
    assert f"  card {card} « Une » due at 2026-11-10T10:01:00Z, not told" in out and f"  next: card {card} at 2026-11-10T10:01:00Z" in out
    world.at = "2026-11-10T10:02:00Z"
    world.sweep()
    out = cli("board", "stewards", "--id", "b").output.splitlines()
    assert out[0].endswith(": running") and out[1].startswith("  agents: task-b-1 (session id-")
    assert f"  card {card} « Une » stalled since 2026-11-10T10:00:00Z, told, kept by task-b-1" in out


def test_a_steward_is_switched_off_and_on_and_the_file_stays_the_same(world, cli):
    world.define(
        "b",
        LIVRAISON
        + '[[types]]\nid = "w"\nhandler = "card-handler"\n[watch]\nsteward = "gardien"\nstalled = "15m"\npool = 5\n'
        + '[[states]]\nid = "landing"\nsteward = "lander"\n',
    )
    r = cli("board", "steward", "off", "--id", "b", "--post", "watch")
    assert r.exit_code == 0 and r.output.splitlines()[0].startswith("watch: task steward, post gardien, stalled 15m, pool 5: off since ")
    assert cli("board", "steward", "off", "--id", "b", "--post", "stage:landing", "--json").exit_code == 0
    assert [m["status"] for m in json.loads(cli("board", "stewards", "--id", "b", "--json").output)["stewards"]] == ["off", "off"]
    assert cli("board", "file", "--id", "b").output.strip().endswith(": same")
    on = json.loads(cli("board", "steward", "on", "--id", "b", "--post", "watch", "--json").output)
    assert [m["status"] for m in on["stewards"]] == ["unborn", "off"]
    assert cli("board", "steward", "on", "--id", "b", "--post", "stage:nowhere").exit_code == 1
    assert cli("board", "steward", "on", "--id", "b").exit_code == 2


def test_a_steward_is_relieved_with_a_reason_and_refused_without_one(world, cli):
    world.define("b", LIVRAISON + '[[types]]\nid = "w"\nhandler = "card-handler"\n[watch]\nsteward = "gardien"\nstalled = "1m"\n')
    assert cli("board", "steward", "relieve", "--id", "b", "--post", "watch", "--reason", "x").exit_code == 1
    assert cli("board", "steward", "relieve", "--id", "b", "--post", "watch").exit_code == 2
    assert cli("board", "steward", "relieve", "--id", "b", "--reason", "x").exit_code == 2


WATCHING = LIVRAISON + '[[types]]\nid = "w"\nhandler = "card-handler"\n[watch]\nsteward = "gardien"\nstalled = "1m"\n'


def test_a_steward_at_rest_is_relieved_and_one_at_work_is_refused(world, cli):
    world.define("b", WATCHING)
    stall_one(world)
    world.sweep()
    assert cli("board", "steward", "relieve", "--id", "b", "--post", "watch", "--reason", "x").exit_code == 3
    world.agent.finish(world.sessions.get(world.assignments.get("task-b-1").assignment.current.id).runs[-1].id)
    world.sessions.sweep()
    r = cli("board", "steward", "relieve", "--id", "b", "--post", "watch", "--reason", "elle tourne en rond", "--json")
    assert r.exit_code == 0 and json.loads(r.output)["name"] == "task-b-1"


def stall_one(world, title="Une carte"):
    """A card whose handler rested a minute ago: stalled."""
    c = world.cards.create(NewCard(title=title, board="b"))
    world.agent.finish(world.sessions.get(world.cards.get(str(c.id)).handler.name).runs[-1].id)
    world.sessions.sweep()
    for _ in range(60):
        world.clock()
    return c.id


def test_the_stewards_say_who_keeps_which_card_and_at_which_try(world, cli):
    world.define("b", WATCHING)
    c = stall_one(world)
    assert f"card {c} « Une carte » due at" in cli("board", "stewards", "--id", "b").output
    world.sweep()
    r = cli("board", "stewards", "--id", "b")
    assert r.exit_code == 0 and "  steward task-b-1 (" in r.output
    assert f"    card {c} « Une carte » at todo: try 1/2, told " in r.output and "stopped since" in r.output
    assert "asks the Director" not in r.output
    got = json.loads(cli("board", "stewards", "--id", "b", "--json").output)
    (k,) = got["stewards"][0]["keepers"]
    assert (k["name"], k["cards"][0]["n"], k["cards"][0]["tries"]) == ("task-b-1", 1, 2)
    assert cli("board", "watch", "--id", "b").exit_code == 2


def test_show_lists_each_recipe_with_who_cites_it(world, cli):
    world.define(
        "recettes",
        FLOW
        + '[[recipes]]\nid = "apercu"\nlabel = "Aperçu"\nrun = "node preview.mjs --port {port}"\ncwd = "core/console"\nready = "3m"\n'
        + '[[recipes]]\nid = "plain"\nrun = "make serve"\n'
        + '[[types.artifacts]]\nid = "apercu"\nform = "server"\nrecipe = "apercu"\n'
        + '[[types.artifacts]]\nid = "site"\nform = "server"\nrecipe = "plain"\n',
    )
    shown = cli("board", "show", "--id", "recettes").output
    assert "recipe apercu « Aperçu »: node preview.mjs --port {port} (core/console), ready 3m; cited by work/apercu" in shown
    assert "recipe plain « plain »: make serve; cited by work/site" in shown


def test_show_card_type_says_the_recipe_of_an_artifact(world, cli):
    world.define(
        "rec",
        '[board]\nname = "R"\n[[states]]\nid = "todo"\n[[recipes]]\nid = "parcours"\nlabel = "Parcours"\n'
        'run = "env E2E_SHOTS={out} pnpm e2e"\ncwd = "core/console"\nskill = "demo"\n'
        '[[types]]\nid = "work"\n[[types.artifacts]]\nid = "demo"\nform = "captures"\nrecipe = "parcours"\n',
    )
    out = cli("board", "show", "--id", "rec", "--card-type", "work").output
    assert "Recette `parcours` « Parcours » : `env E2E_SHOTS={out} pnpm e2e`, dans `core/console`" in out
    assert "charge le skill `demo`" in out


def test_board_check_accepts_tracked_figures_and_refuses_an_unknown_name(tmp_path, cli):
    f = tmp_path / "suivi.toml"
    f.write_text(FLOW + '\n[targets.usual]\ncoverage = { side = "low", low = 80 }\n')
    assert cli("board", "check", "--file", str(f)).output.startswith("ok")
    f.write_text(FLOW + '\n[targets.usual]\nfoo = { side = "low" }\n')
    r = cli("board", "check", "--file", str(f))
    assert r.exit_code == 2 and "targets.usual.foo" in r.output and "coverage" in r.output and "structure" in r.output


@pytest.mark.proves("444:C1")
@pytest.mark.proves("444:C2")
def test_check_accepts_a_project_and_show_json_gives_it_with_its_statuses(world, tmp_path, cli):
    named = LIVRAISON.replace('icon = "kanban"', 'icon = "kanban"\nproject = "acme/3"').replace(
        'id = "doing"', 'id = "doing"\nproject_status = "In progress"'
    )
    f = tmp_path / "b.toml"
    f.write_text(named)
    assert cli("board", "check", "--file", str(f)).output.startswith("ok « Livraison »")
    world.define("b", named)
    shown = json.loads(cli("board", "show", "--id", "b", "--json").output)["board"]
    assert shown["project"] == "acme/3" and shown["statuses"] == {"doing": "In progress"}
    f.write_text(named.replace('project = "acme/3"\n', ""))
    out = cli("board", "check", "--file", str(f))
    assert out.exit_code == 2 and "states[1].project_status" in out.output


@pytest.mark.proves("442:C7")
def test_board_group_pulls_with_labels(world, cli):
    world.add_board("p", "todo")
    r = cli("board", "group", "--id", "p", "--group", "remises", "--pulls", "--labels", "remise:backend", "--labels", "equipe")
    assert r.exit_code == 0 and r.output.strip() == "remises « remises »: PR ouvertes avec remise:backend, equipe"
    assert "pull group remises « remises »: PR ouvertes avec remise:backend, equipe" in cli("board", "show", "--id", "p").output
    assert "issue group remises" not in cli("board", "show", "--id", "p").output
    assert cli("board", "group", "--id", "p", "--group", "bugs").exit_code == 0  # an issue group keeps its @me default beside it
    assert "bugs « bugs »: ouvertes · assignées à vous (@me)" in cli("board", "ungroup", "--id", "p", "--group", "remises").output


@pytest.mark.proves("442:C7")
def test_board_group_pulls_with_a_milestone_exits_2(world, cli):
    world.add_board("p", "todo")
    assert cli("board", "group", "--id", "p", "--group", "r", "--pulls", "--labels", "a", "--milestone", "v5").exit_code == 2
    assert json.loads(cli("board", "group", "--id", "p", "--group", "f", "--labels", "a", "--json").stdout)["groups"][0]["labels"] == ["a"]


@pytest.mark.proves("473:C7")
def test_board_group_pulls_without_labels_exits_0(world, cli):
    world.add_board("p", "todo")
    r = cli("board", "group", "--id", "p", "--group", "ouvertes", "--pulls")
    assert r.exit_code == 0 and r.output.strip() == "ouvertes « ouvertes »: toutes les PR ouvertes (100 au plus)"


@pytest.mark.proves("442:C4")
def test_the_resume_example_passes_board_check(cli):
    example = Path(__file__).resolve().parents[3] / "docs" / "examples" / "reprise.toml"
    r = cli("board", "check", "--file", str(example))
    assert r.exit_code == 0 and r.output.startswith("ok "), r.output


@pytest.mark.proves("568:C1")
def test_lot_sets_a_lot_show_lists_it_and_unlot_removes_it(world, cli):
    world.add_board("p", "todo")
    assert "(open)" not in cli("board", "show", "--id", "p").output
    r = cli("board", "lot", "--id", "p", "--name", "1.9.0", "--goal", "Met en avant les exercices quotidiens")
    assert r.exit_code == 0 and r.output.strip() == "lot 1.9.0 (open): Met en avant les exercices quotidiens"
    assert cli("board", "lot", "--id", "p", "--name", "2.0.0").output.splitlines()[-1] == "lot 2.0.0 (open)"
    assert "lot 1.9.0 (open): Met en avant les exercices quotidiens" in cli("board", "show", "--id", "p").output
    assert json.loads(cli("board", "lot", "--id", "p", "--name", "1.9.0", "--json").output)["lots"][0]["name"] == "1.9.0"
    assert cli("board", "unlot", "--id", "p", "--name", "1.9.0").output.strip() == "lot 2.0.0 (open)"
    assert cli("board", "unlot", "--id", "p", "--name", "2.0.0").output.strip() == "p: no lot"
    assert "(open)" not in cli("board", "show", "--id", "p").output
    assert cli("board", "unlot", "--id", "p", "--name", "2.0.0").exit_code == 1
    assert cli("board", "unlot", "--id", "p").exit_code == 2


@pytest.mark.proves("568:C2")
def test_a_lot_name_too_long_or_missing_and_both_states_are_exit_2(world, cli):
    world.add_board("p", "todo")
    assert cli("board", "lot", "--id", "p", "--name", "x" * 41).exit_code == 2
    assert cli("board", "lot", "--id", "p").exit_code == 2
    for two in (["--landed", "--open"], ["--abandoned", "--open"], ["--landed", "--abandoned"]):
        assert cli("board", "lot", "--id", "p", "--name", "a", *two).exit_code == 2


@pytest.mark.proves("568:C3", "647:C8")
def test_the_director_lands_and_reopens_a_lot_a_session_is_refused(world, cli):
    from debussy.agent import AssignmentTell, Birth

    world.add_board("p", "todo")
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "ravel.toml").write_text("")
    inside = {
        "DEBUSSY_SESSION_ID": world.assignments.tell(
            AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7"))
        ).session
    }
    assert cli("board", "lot", "--id", "p", "--name", "1.9.0", env=inside).exit_code == 0
    refused = cli("board", "lot", "--id", "p", "--name", "1.9.0", "--landed", env=inside)
    assert refused.exit_code == 3 and "DIRECTOR" in refused.output
    assert cli("board", "lot", "--id", "p", "--name", "1.9.0", "--open", env=inside).exit_code == 3
    assert cli("board", "lot", "--id", "p", "--name", "1.9.0", "--landed").output.strip() == "lot 1.9.0 (landed)"
    assert cli("board", "lot", "--id", "p", "--name", "1.9.0", "--open").output.strip() == "lot 1.9.0 (open)"
    refused = cli("board", "lot", "--id", "p", "--name", "1.9.0", "--abandoned", env=inside)
    assert refused.exit_code == 3 and "DIRECTOR" in refused.output
    assert cli("board", "lot", "--id", "p", "--name", "1.9.0", "--abandoned").output.strip() == "lot 1.9.0 (abandoned)"
    renaming = ("board", "rename-lot", "--id", "p", "--name", "1.9.0", "--to", "1.10.0")
    refused = cli(*renaming, env=inside)
    assert refused.exit_code == 3 and "DIRECTOR" in refused.output
    assert cli(*renaming).output.strip() == "lot 1.10.0 (abandoned)"


LOTS = FLOW + '\n[lots]\nsteward = "gestionnaire"\n'


@pytest.mark.proves("598:C5")
def test_tell_to_a_lot_of_a_board_without_the_post_is_exit_3(world, cli):
    world.define("b", FLOW)
    cli("board", "lot", "--id", "b", "--name", "1.9.0")
    assert cli("board", "tell", "--id", "b", "--lot", "1.9.0", "où en est-on ?").exit_code == 3
    assert cli("board", "tell", "--id", "b", "--lot", "9.9.9", "?").exit_code == 1  # not found


@pytest.mark.proves("665:C13")
def test_rename_lot_says_when_the_lots_steward_was_not_told(world, cli):
    world.define("b", LOTS)
    cli("board", "lot", "--id", "b", "--name", "1.9.0")
    world.paused = True
    r = cli("board", "rename-lot", "--id", "b", "--name", "1.9.0", "--to", "1.10.0")
    assert r.exit_code == 0 and r.output.startswith("lot 1.10.0 (open)\nthe lot's steward was not told: ")


@pytest.mark.proves("664:C2")
def test_show_says_what_a_lot_means(world, cli):
    world.define("b", FLOW + '\n[lots]\nmeaning = "Une version."\n')
    assert "what a lot means: Une version." in cli("board", "show", "--id", "b").output
    world.define("c", FLOW + '\n[lots]\nmeaning = "Une version.\\n- une branche"\n')
    assert "what a lot means: Une version.\n  - une branche" in cli("board", "show", "--id", "c").output


@pytest.mark.proves("598:C6", "635:C2")
def test_tell_to_a_lot_opens_resumes_and_with_new_opens_another_conversation(world, cli):
    world.define("b", LOTS)
    cli("board", "lot", "--id", "b", "--name", "1.9.0")
    assert cli("board", "tell", "--id", "b", "--lot", "1.9.0", "un").output.startswith("started lot-b run 1")
    assert cli("board", "tell", "--id", "b", "--lot", "1.9.0", "deux").output.startswith("queued lot-b")
    assert cli("board", "tell", "--id", "b", "--lot", "1.9.0", "--new", "trois").output.startswith("started lot-b.2 run 1")


@pytest.mark.proves("635:C11")
def test_the_steward_of_a_lot_runs_the_commands_its_brief_points_to_and_the_card_is_in_the_lot(world, cli):
    world.define("b", LOTS.replace('id = "work"\n', 'id = "work"\nhandler = "card-handler"\n', 1))
    cli("board", "lot", "--id", "b", "--name", "1.9.0")
    cli("board", "tell", "--id", "b", "--lot", "1.9.0", "bonjour")
    me = {"DEBUSSY_SESSION_ID": world.sessions.get("lot-b").session.id}
    assert cli("board", "lot", "--id", "b", "--name", "1.9.0", "--goal", "Livrer", env=me).exit_code == 0
    assert cli("card", "create", "--board", "b", "--title", "Neuve", "--brief", "à faire", env=me).exit_code == 0
    assert cli("card", "lot", "--id", "1", "--to", "1.9.0", env=me).exit_code == 0
    listed = cli("card", "list", "--board", "b", "--lot", "1.9.0", "--json", env=me).output
    assert [c["title"] for c in json.loads(listed)["cards"]] == ["Neuve"]


@pytest.mark.proves("598:C7")
def test_the_steward_of_a_lot_lists_attaches_tells_and_notes_but_moves_nothing_and_lands_nothing(world, cli):
    world.define("b", LOTS.replace('id = "work"\n', 'id = "work"\nhandler = "card-handler"\n', 1))
    world.cards.create(NewCard(title="Une", board="b"))
    cli("board", "lot", "--id", "b", "--name", "1.9.0")
    cli("board", "tell", "--id", "b", "--lot", "1.9.0", "bonjour")
    me = {"DEBUSSY_SESSION_ID": world.sessions.get("lot-b").session.id}
    assert cli("card", "lot", "--id", "1", "--to", "1.9.0", env=me).exit_code == 0
    assert [c["title"] for c in json.loads(cli("card", "list", "--board", "b", "--lot", "1.9.0", "--json", env=me).output)["cards"]] == [
        "Une"
    ]
    assert json.loads(cli("card", "list", "--board", "b", "--lot", "autre", "--json", env=me).output)["cards"] == []
    assert cli("card", "tell", "--id", "1", "Où en es-tu ?", env=me).exit_code == 0
    assert cli("board", "note", "--id", "b", "à suivre", env=me).exit_code == 0
    assert cli("card", "state", "--id", "1", "--to", "doing", env=me).exit_code == 3  # NOT_YOURS is a refusal
    assert cli("board", "lot", "--id", "b", "--name", "1.9.0", "--landed", env=me).exit_code == 3
    assert cli("board", "unlot", "--id", "b", "--name", "1.9.0", env=me).exit_code == 3

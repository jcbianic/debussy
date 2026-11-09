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
    world.add_board("self", "draft", "on-hold")
    r = card(world, monkeypatch, "create", "--title", "Le tableau", "--brief", "Une page.", "--board", "self", "--state", "draft")
    assert r.exit_code == 0 and r.output.strip() == "created 1 « Le tableau »"
    shown = card(world, monkeypatch, "show", "--id", "1").output
    assert "board self  type card  state draft  by director" in shown and "Une page." in shown and "created" in shown
    assert "may move to on-hold" in shown
    assert card(world, monkeypatch, "state", "--id", "1", "--to", "on-hold").output.strip() == "state 1 on-hold"
    listed = card(world, monkeypatch, "list").output
    assert "on-hold" in listed and "Le tableau" in listed and "-- 1 of 1 card(s)" in listed
    assert card(world, monkeypatch, "archive", "--id", "1", "--reason", "en double").output.strip() == "archived 1 « Le tableau »"
    shown = card(world, monkeypatch, "show", "--id", "1").output
    assert "archived 2026-" in shown and "archived en double" in shown  # when, then who and why in the journal
    assert "-- 0 of 0 card(s)" in card(world, monkeypatch, "list").output
    listed = card(world, monkeypatch, "list", "--all").output
    assert "Le tableau  archived" in listed and "-- 1 of 1 card(s)" in listed
    assert card(world, monkeypatch, "state", "--id", "1", "--to", "draft").exit_code == 3  # an archived card no longer moves


def test_unarchive_brings_a_card_back(world, monkeypatch):
    card(world, monkeypatch, "create", "--title", "Le tableau", "--state", "cadrage")
    card(world, monkeypatch, "archive", "--id", "1")
    r = card(world, monkeypatch, "unarchive", "--id", "1", "--reason", "not a duplicate")
    assert r.exit_code == 0 and r.output.strip() == "unarchived 1 « Le tableau »"
    assert "unarchived not a duplicate" in card(world, monkeypatch, "show", "--id", "1").output  # who and why in the journal
    assert "Le tableau" in card(world, monkeypatch, "list").output
    assert json.loads(card(world, monkeypatch, "unarchive", "--id", "1", "--json").output)["archived_at"] is None  # once is enough
    assert card(world, monkeypatch, "unarchive").exit_code == 2  # no --id
    assert card(world, monkeypatch, "unarchive", "--id", "7").exit_code == 1


def test_list_narrows_and_pages(world, monkeypatch):
    world.add_board("self", "draft")
    world.add_board("garden", "draft")
    for title, board in (("Un", "self"), ("Deux", "garden"), ("Trois", "self")):
        card(world, monkeypatch, "create", "--title", title, "--board", board)
    out = card(world, monkeypatch, "list", "--board", "self", "--limit", "1").output
    assert "Trois" in out and "Un" not in out and "-- 1 of 2 card(s)" in out
    assert "Deux" in card(world, monkeypatch, "list", "-q", "deu").output


def test_show_says_why_the_board_refuses_a_move(world, monkeypatch):
    world.define("flux", '[board]\nname = "F"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = []\n')
    card(world, monkeypatch, "create", "--title", "T", "--board", "flux")
    assert "may not move to done: on n'entre dans done que depuis aucun état" in card(world, monkeypatch, "show", "--id", "1").output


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
    shown = card(world, monkeypatch, "show", "--id", "1").output  # and read by its name, never its id
    assert "by orch  created" in shown and f"orch{' ' * 16} created" in shown and t.session not in shown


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


AUTO = """
[board]
name = "Auto"
[[types]]
id = "work"
[[types.artifacts]]
id = "demo"
label = "La démo"
[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
by = "director"
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]
[[states]]
id = "review"
[[states]]
id = "delivered"
when = { decision = "validation" }
[types.orchestrator]
instructions = "Fais avancer la carte."
[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"
[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"
[[types]]
id = "fix"
label = "Correction"
"""


def test_an_artifact_a_decision_and_the_orchestrator(world, monkeypatch, tmp_path):
    world.define("auto", AUTO)
    card(world, monkeypatch, "create", "--title", "T", "--board", "auto")
    f = tmp_path / "demo.gif"
    f.write_text("gif")
    orchestrator = {"DEBUSSY_SESSION_ID": world.cards.get("1").orchestrator.id}
    r = card(world, monkeypatch, "artifact", "--id", "1", "--type", "demo", "--file", str(f), env=orchestrator)
    assert r.exit_code == 0 and r.output.strip() == "deposited 3 demo « demo.gif »"
    shown = card(world, monkeypatch, "show", "--id", "1").output
    assert "awaits the decision validation « Validation » of the Director: ok (Validé), fix (Corriger) with a note" in shown
    assert "artifact 3  La démo: demo.gif  by card-1" in shown and "orchestrator card-1 " in shown
    assert "course review* 1x  delivered 0x" in shown
    assert card(world, monkeypatch, "decide", "--id", "1", "--decision", "validation", "--option", "ok", env=orchestrator).exit_code == 3
    r = card(world, monkeypatch, "decide", "--id", "1", "--decision", "validation", "--option", "fix", "--note", "Trop lent.")
    assert r.output.strip() == "decided Validation : Corriger  told to the orchestrator (queued)"
    assert "decision Validation : Corriger: Trop lent." in card(world, monkeypatch, "show", "--id", "1").output
    r = card(world, monkeypatch, "decide", "--id", "1", "--decision", "validation", "--option", "ok")
    assert r.output.strip().startswith("decided Validation : Validé (green)")
    assert card(world, monkeypatch, "state", "--id", "1", "--to", "delivered", env=orchestrator).exit_code == 0
    assert card(world, monkeypatch, "tell", "--id", "1", "Merci.").output.strip() == "queued card-1 run 1"
    prompt = tmp_path / "p.md"
    prompt.write_text("Encore.")
    assert card(world, monkeypatch, "tell", "--id", "1", "--prompt-file", str(prompt)).exit_code == 0
    assert world.sessions.get("card-1").messages[-1].body == "Encore."


def test_progress_and_relaunch(world, monkeypatch):
    world.define("auto", AUTO)
    card(world, monkeypatch, "create", "--title", "T", "--board", "auto")
    orchestrator = {"DEBUSSY_SESSION_ID": world.cards.get("1").orchestrator.id}
    r = card(world, monkeypatch, "progress", "--id", "1", "Plan", "validé.", env=orchestrator)
    assert r.exit_code == 0 and r.output.strip() == "progress 1: Plan validé."
    shown = card(world, monkeypatch, "show", "--id", "1").output
    assert "activity running since " in shown and "1 session(s) at work  0.00 $" in shown
    assert "progress " in shown and "  Plan validé." in shown
    assert card(world, monkeypatch, "progress", "--id", "1").exit_code == 2  # nothing said
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    assert card(world, monkeypatch, "relaunch", "--id", "1").output.strip() == "resumed card-1 run 2"
    assert world.sessions.get("card-1").messages[-1].body.startswith("Où en est ta carte 1 « T » ?")
    assert card(world, monkeypatch, "relaunch").exit_code == 2  # no --id


def test_an_artifact_a_decision_or_a_message_refused_is_an_exit_code(world, monkeypatch, tmp_path):
    world.define("auto", AUTO)
    world.paused = True
    card(world, monkeypatch, "create", "--title", "T", "--board", "auto")  # the pause: no orchestrator
    world.paused = False
    assert card(world, monkeypatch, "artifact", "--id", "1", "--type", "demo").exit_code == 2  # no --file
    assert card(world, monkeypatch, "artifact", "--id", "1", "--type", "demo", "--file", str(tmp_path / "x")).exit_code == 1
    assert card(world, monkeypatch, "decide", "--id", "1", "--decision", "validation").exit_code == 2  # no --option
    assert card(world, monkeypatch, "decide", "--id", "1", "--decision", "validation", "--option", "ok").exit_code == 3  # no demo
    assert card(world, monkeypatch, "tell", "--id", "1").exit_code == 2  # nothing to say
    assert card(world, monkeypatch, "tell", "--id", "1", "--prompt-file", str(tmp_path / "x")).exit_code == 1
    f = tmp_path / "demo.gif"
    f.write_text("gif")
    card(world, monkeypatch, "artifact", "--id", "1", "--type", "demo", "--file", str(f))
    r = card(world, monkeypatch, "decide", "--id", "1", "--decision", "validation", "--option", "ok")
    assert r.output.strip() == "decided Validation : Validé (green)"  # no orchestrator: told to no one
    world.paused = True
    assert card(world, monkeypatch, "tell", "--id", "1", "Commence.").exit_code == 3


def test_a_card_of_a_type_and_a_line_written_to_its_journal(world, monkeypatch, tmp_path):
    world.define("auto", AUTO)
    assert card(world, monkeypatch, "create", "--title", "Un bug", "--board", "auto", "--type", "fix").exit_code == 0
    assert card(world, monkeypatch, "create", "--title", "T", "--board", "auto", "--type", "bug").exit_code == 2
    card(world, monkeypatch, "create", "--title", "Une idée", "--board", "auto")
    shown = card(world, monkeypatch, "show", "--id", "1").output
    assert "board auto  type fix  state review" in shown and "its journal takes" not in shown
    orchestrator = {"DEBUSSY_SESSION_ID": world.cards.get("2").orchestrator.id}
    r = card(world, monkeypatch, "write", "--id", "2", "--kind", "question", "Une", "page", "?", env=orchestrator)
    assert r.exit_code == 0 and r.output.strip() == "written 5 question"
    f = tmp_path / "answer.md"
    f.write_text("Une seule.")
    r = card(world, monkeypatch, "write", "--id", "2", "--kind", "answer", "--file", str(f))
    assert r.output.strip() == "written 6 answer  told to the orchestrator (queued)"
    shown = card(world, monkeypatch, "show", "--id", "2").output
    assert "its journal takes (card write): question (by session), answer (by director)" in shown
    assert "question Question au Directeur: Une page ?" in shown and "answer   Réponse: Une seule." in shown
    assert card(world, monkeypatch, "write", "--id", "2", "Sans genre").exit_code == 2
    assert card(world, monkeypatch, "write", "--id", "2", "--kind", "answer").exit_code == 2  # nothing to write
    assert card(world, monkeypatch, "write", "--id", "2", "--kind", "question", "Moi ?").exit_code == 3  # a session's kind


def test_journal_reads_a_card_a_board_a_state_or_every_card(world, monkeypatch):
    world.add_board("self", "draft", "on-hold")
    card(world, monkeypatch, "create", "--title", "Le tableau", "--board", "self")
    card(world, monkeypatch, "create", "--title", "Sans board")
    card(world, monkeypatch, "state", "--id", "1", "--to", "on-hold")
    out = card(world, monkeypatch, "journal", "--id", "1").output
    assert "card 1    -            director             created    Le tableau" in out and out.rstrip().endswith("-- 3 line(s)")
    at = card(world, monkeypatch, "journal", "--board", "self", "--state", "on-hold").output
    assert "state      on-hold" in at and "draft" not in at
    assert "card 2" in card(world, monkeypatch, "journal").output
    paged = card(world, monkeypatch, "journal", "--limit", "1").output
    assert "-- older lines: --before" in paged
    lines = json.loads(card(world, monkeypatch, "journal", "--actor", "director", "--json").output)["lines"]
    assert {x["actor"] for x in lines} == {"director"} and len(lines) == 4
    assert card(world, monkeypatch, "journal", "--id", "9").exit_code == 1
    assert card(world, monkeypatch, "journal", "--limit", "0").exit_code == 2


ASK = """
[board]
name = "Ask"
[[states]]
id = "todo"
[[types]]
id = "idea"
[[types.artifacts]]
id = "questions"
form = "questionnaire"
[types.orchestrator]
instructions = "Pose tes questions."
"""


def test_a_question_of_a_questionnaire_is_answered(world, monkeypatch, tmp_path):
    world.define("ask", ASK)
    card(world, monkeypatch, "create", "--title", "T", "--board", "ask")
    f = tmp_path / "q.toml"
    f.write_text("[[questions]]\nid = 'tri'\ntext = 'Quel tri ?'\noptions = [{id='a', label='Activité'}, {id='c', label='Création'}]\n")
    orchestrator = {"DEBUSSY_SESSION_ID": world.cards.get("1").orchestrator.id}
    assert card(world, monkeypatch, "artifact", "--id", "1", "--type", "questions", "--file", str(f), env=orchestrator).exit_code == 0
    assert "  question tri  Quel tri ?  [a, c]  open" in card(world, monkeypatch, "show", "--id", "1").output
    r = card(world, monkeypatch, "answer", "--id", "1", "--artifact", "3", "--question", "tri", "--option", "a", "--note", "Comme partout.")
    assert r.exit_code == 0 and r.output.strip() == "answered Quel tri ? : Activité  told to the orchestrator (queued)"
    assert "  question tri  Quel tri ?  [a, c]  answered Activité: Comme partout." in card(world, monkeypatch, "show", "--id", "1").output
    assert card(world, monkeypatch, "answer", "--id", "1", "--artifact", "3", "--question", "tri", "--option", "z").exit_code == 2
    assert card(world, monkeypatch, "answer", "--id", "1", "--artifact", "9", "--question", "tri", "--option", "a").exit_code == 1

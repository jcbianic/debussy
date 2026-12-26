"""`debussy card …` through typer, on the in-memory bricks: each verb parses, calls `Cards`, prints; refusals become exit codes."""

import json
from types import SimpleNamespace

import pytest

from conftest import card_branch, card_to_merge, git, seen_of, tree_of
from debussy.agent import AssignmentTell, Birth
from debussy.board import GroupIssues, SetPause
from debussy.card import Arm, Change, Decide, Measure, NewCard, RoutineRun, TimelineRow, TimeSplit
from debussy.git import Issue, Pull
from debussy.journal import Entry, Journal
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.director import Directors
from debussy.kernel.text import duration
from debussy.queue import SetQueueCeilings
from debussy.session import LaunchTerms, Start, Tell
from debussy_cli.card import contract_line, measure_lines, party_cost, party_post, row_text, split_text


def first(world, card="1"):
    """The place of a card's first line, from which its next lines follow while nothing else writes."""
    return world.cards.get(card).journal[0].id


def seen_in(cli, id="1") -> str:
    """What a Director reads at the head of `card show` (`seen N`), to pass to `card decide --seen`."""
    return str(next(x.split()[1] for x in cli("card", "show", "--id", id).output.splitlines() if x.startswith("seen ")))


def test_create_show_list_state_archive(world, cli):
    world.add_board("self", "draft", "on-hold")
    r = cli("card", "create", "--title", "Le tableau", "--brief", "Une page.", "--board", "self", "--state", "draft")
    assert r.exit_code == 0 and r.output.strip() == "created 1 « Le tableau »"
    shown = cli("card", "show", "--id", "1").output
    assert "board self  type card  state draft  by director" in shown and "Une page." in shown and "created" in shown
    assert "gate on-hold" in shown and "open" in shown and "may move to" not in shown
    assert cli("card", "state", "--id", "1", "--to", "on-hold").output.strip() == "state 1 on-hold"
    listed = cli("card", "list").output
    assert "on-hold" in listed and "Le tableau" in listed and "-- 1 of 1 card(s)" in listed
    assert cli("card", "archive", "--id", "1", "--reason", "en double").output.strip() == "archived 1 « Le tableau »"
    shown = cli("card", "show", "--id", "1").output
    assert "archived 2026-" in shown and "archived en double" in shown
    assert "-- 0 of 0 card(s)" in cli("card", "list").output
    listed = cli("card", "list", "--all").output
    assert "Le tableau  archived" in listed and "-- 1 of 1 card(s)" in listed
    assert cli("card", "state", "--id", "1", "--to", "draft").exit_code == 3


def test_create_help_says_the_board_is_given_by_id(cli):
    """The domain takes the board's id and refuses a name (the site's Get started says so too): the help must not say "by name"."""
    help_ = " ".join(cli("card", "create", "--help").output.replace("│", " ").split())
    assert "by id" in help_
    assert "by name" not in help_


def test_a_card_is_created_from_a_brief_alone_and_refused_with_neither_title_nor_brief(cli):
    r = cli("card", "create", "--brief", "Une page qui liste\nles sessions.")
    assert r.exit_code == 0 and r.output.strip() == "created 1 « Une page qui liste »"
    assert cli("card", "create").exit_code == 2


def test_list_narrows_and_pages(world, cli):
    world.add_board("self", "draft")
    world.add_board("garden", "draft")
    for title, board in (("Un", "self"), ("Deux", "garden"), ("Trois", "self")):
        cli("card", "create", "--title", title, "--board", board)
    out = cli("card", "list", "--board", "self", "--limit", "1").output
    assert "Trois" in out and "Un" not in out and "-- 1 of 2 card(s)" in out
    assert "Deux" in cli("card", "list", "-q", "deu").output


def test_show_opens_on_the_gates_and_says_who_holds_each(world, cli):
    world.define(
        "flux",
        '[board]\nname = "F"\n[[types]]\nid = "c"\n[[types.artifacts]]\nid = "plan"\nlabel = "Le plan"\ndescription = "Les étapes."\n'
        '[[states]]\nid = "todo"\n[[states]]\nid = "done"\nlabel = "Fini"\nwhen = { artifact = "plan" }\n',
    )
    cli("card", "create", "--title", "T", "--board", "flux")
    shown = cli("card", "show", "--id", "1")
    assert shown.exit_code == 0 and "may not move to" not in shown.output
    assert "gate done « Fini »: held by the handler: un artefact « Le plan »" in shown.output
    assert "  « Le plan » : Les étapes." in shown.output
    assert [x["state"] for x in json.loads(cli("card", "show", "--id", "1", "--json").output)["gates"]] == ["done"]


def test_show_lists_the_sessions_a_card_owns(world, cli):
    cli("card", "create", "--title", "Le tableau")
    world.sessions.tell(Tell(name="orch", text="x", start=Start(owner="card:1")))
    assert "session orch starting" in cli("card", "show", "--id", "1").output


def test_the_brief_may_come_from_a_file(world, tmp_path, cli):
    f = tmp_path / "brief.md"
    f.write_text("depuis un fichier")
    assert cli("card", "create", "--title", "T", "--brief-file", str(f)).exit_code == 0
    assert world.cards.get("1").card.brief == "depuis un fichier"
    assert cli("card", "create", "--title", "T", "--brief-file", str(tmp_path / "none")).exit_code == 1


def test_inside_a_session_the_caller_is_that_session(world, cli):
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    cli("card", "create", "--title", "T", env={"DEBUSSY_SESSION_ID": t.session})
    assert world.cards.get("1").card.requester == t.session
    shown = cli("card", "show", "--id", "1").output
    assert "by orch  created" in shown and f"orch{' ' * 16} created" in shown and t.session not in shown


def test_outside_a_session_the_caller_is_the_director_the_login_signs(world, cli, tmp_path):
    cli("card", "create", "--title", "Anonyme")
    assert world.cards.get("1").card.requester == "director"
    Directors(tmp_path / "runtime").found("alice", "Alice", "un mot de passe")
    cli("card", "create", "--title", "Signée")
    assert world.cards.get("2").card.requester == "director:alice"
    assert cli("card", "state", "--id", "2", "--to", "draft").exit_code == 0
    assert world.cards.get("2").journal[-1].actor == "director:alice"
    t = world.sessions.tell(Tell(name="orch", text="x", start=Start()))
    cli("card", "create", "--title", "De session", env={"DEBUSSY_SESSION_ID": t.session})
    assert world.cards.get("3").card.requester == t.session


def test_show_says_the_director_of_the_card_or_that_it_is_shared(world, cli, tmp_path):
    cli("card", "create", "--title", "Partagée")
    Directors(tmp_path / "runtime").found("alice", "Alice", "un mot de passe")
    cli("card", "create", "--title", "D'alice")
    assert "director - (shared)" in cli("card", "show", "--id", "1").output
    assert "director alice" in cli("card", "show", "--id", "2").output


def test_awaiting_is_read_for_the_login_the_credentials_hold(world, cli, tmp_path):
    world.add_board("self", "draft")
    cli("card", "create", "--title", "Une", "--board", "self")
    Directors(tmp_path / "runtime").found("alice", "Alice", "un mot de passe")
    assert "-- 0 card(s) await the Director" in cli("card", "awaiting").output


def test_a_session_of_a_card_is_refused_with_exit_3_on_another_card(world, cli):
    cli("card", "create", "--title", "Une")
    cli("card", "create", "--title", "Deux")
    mine = {"DEBUSSY_SESSION_ID": world.sessions.tell(Tell(name="orch", text="x", start=Start(owner="card:1"))).session}
    assert cli("card", "state", "--id", "1", "--to", "draft", env=mine).exit_code == 0
    r = cli("card", "state", "--id", "2", "--to", "draft", env=mine)
    assert r.exit_code == 3 and "NOT_YOURS" in r.output and "carte 1" in r.output and "carte 2" in r.output
    assert cli("card", "state", "--id", "2", "--to", "draft").exit_code == 0


def test_the_handler_of_a_card_is_refused_a_free_session_with_exit_3(world, cli):
    cli("card", "create", "--title", "Une")
    mine = {"DEBUSSY_SESSION_ID": world.sessions.tell(Tell(name="orch", text="x", start=Start(owner="card:1"))).session}
    r = cli("session", "tell", "--name", "aide", "--create", "x", env=mine)
    assert r.exit_code == 3 and "FREE_SESSION" in r.output


def test_json_output(cli):
    out = json.loads(cli("card", "create", "--title", "T", "--json").output)
    assert out["id"] == 1 and out["title"] == "T"
    assert json.loads(cli("card", "list", "--json").output)["total"] == 1
    assert json.loads(cli("card", "show", "--id", "1", "--json").output)["journal"][0]["kind"] == "created"


def test_refusals_are_exit_codes(cli):
    assert cli("card", "create").exit_code == 2
    assert cli("card", "create", "--title", "T", "--board", "Pas Un Nom").exit_code == 2
    assert cli("card", "create", "--title", "T", "--board", "inconnu").exit_code == 1
    assert cli("card", "show").exit_code == 2
    assert cli("card", "show", "--id", "7").exit_code == 1
    assert cli("card", "state", "--id", "7", "--to", "x").exit_code == 1
    cli("card", "create", "--title", "T")
    assert cli("card", "state", "--id", "1", "--to", "deux mots").exit_code == 2
    assert cli("card", "archive").exit_code == 2
    assert cli("card", "archive", "--id", "7").exit_code == 1


AUTO = """
[board]
name = "Auto"
[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "demo"
label = "La démo"
[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"
[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]
[[states]]
id = "review"
[[states]]
id = "delivered"
when = [{ decision = "validation" }, { demanded = true }]
demandable = ["demo", "pr"]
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


def test_an_artifact_a_decision_and_the_handler(world, tmp_path, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    base = first(world)
    f = tmp_path / "demo.gif"
    f.write_text("gif")
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    r = cli("card", "artifact", "--id", "1", "--type", "demo", "--file", str(f), env=handler)
    assert r.exit_code == 0 and r.output.strip() == f"deposited {base + 2} demo « demo.gif »"
    g = tmp_path / "capture.png"
    g.write_text("png")
    r = cli("card", "artifact", "--id", "1", "--type", "demo", "--file", str(f), "--file", str(g), env=handler)
    assert r.exit_code == 0 and r.output.splitlines() == [
        f"deposited {base + 3} demo « demo.gif »",
        f"deposited {base + 4} demo « capture.png »",
    ]
    assert [v.n for v in next(t for g in world.cards.get("1").groups for t in g.types if t.type == "demo").versions] == [1, 2]
    shown = cli("card", "show", "--id", "1").output
    assert "awaits the decision validation « Validation » of the Director: ok (Validé), fix (Corriger) with a note" in shown
    assert f"artifact {base + 2}  La démo: demo.gif  by card-handler · T" in shown and "handler card-1 " in shown
    assert "course review*: review* 1x" in shown and "course delivered [result]: delivered 0x" in shown
    assert "  decision validation « Validation » before delivered: awaited" in shown
    assert (
        cli("card", "decide", "--id", "1", "--seen", seen_in(cli), "--decision", "validation", "--option", "ok", env=handler).exit_code == 3
    )
    read = seen_in(cli)
    assert cli("card", "decide", "--id", "1", "--decision", "validation", "--option", "ok").exit_code == 2
    r = cli("card", "decide", "--id", "1", "--seen", read, "--decision", "validation", "--option", "fix", "--note", "Trop lent.")
    assert r.output.strip() == "decided Validation : Corriger  told to the handler (queued)"
    shown = cli("card", "show", "--id", "1").output
    assert "decision Validation : Corriger: Trop lent." in shown
    assert "  decision validation « Validation » before delivered: taken fix" in shown
    late = cli("card", "decide", "--id", "1", "--seen", read, "--decision", "validation", "--option", "ok")
    assert late.exit_code == 3 and "STALE" in late.output and f"depuis votre lecture (ligne {read})" in late.output
    refused = cli("card", "decide", "--id", "1", "--seen", seen_in(cli), "--decision", "validation", "--option", "ok")
    assert refused.exit_code == 3 and "NOT_RECEIVABLE" in refused.output
    cli("card", "artifact", "--id", "1", "--type", "demo", "--file", str(f), env=handler)
    r = cli("card", "decide", "--id", "1", "--seen", seen_in(cli), "--decision", "validation", "--option", "ok")
    assert r.output.strip().startswith("decided Validation : Validé (green)")
    assert cli("card", "state", "--id", "1", "--to", "delivered", env=handler).exit_code == 0
    assert cli("card", "tell", "--id", "1", "Merci.").output.strip() == "queued card-1 run 1"
    prompt = tmp_path / "p.md"
    prompt.write_text("Encore.")
    assert cli("card", "tell", "--id", "1", "--prompt-file", str(prompt)).exit_code == 0
    assert world.sessions.get("card-1").messages[-1].body == "Encore."


def test_progress_and_relaunch(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    r = cli("card", "progress", "--id", "1", "Plan", "validé.", env=handler)
    assert r.exit_code == 0 and r.output.strip() == "progress 1: Plan validé."
    shown = cli("card", "show", "--id", "1").output
    assert "activity running since " in shown and "1 session(s) at work  0.00 $" in shown
    assert "progress " in shown and "  Plan validé." in shown
    assert cli("card", "progress", "--id", "1").exit_code == 2
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    assert cli("card", "relaunch", "--id", "1").output.strip() == "resumed card-1 run 2"
    assert cli("card", "relaunch").exit_code == 2


def test_a_card_stalled_says_so(world, cli):
    watch = '[watch]\nsteward = "gardien"\nstalled = "10m"\n'
    world.define("auto", AUTO + watch)
    cli("card", "create", "--title", "T", "--board", "auto")
    world.at = "2026-11-08T10:00:00Z"
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    assert "waiting for handler : déposer « La démo »   since 2026-11-08T10:00:00Z  0.00 $" in cli("card", "show", "--id", "1").output
    world.at = "2026-11-08T10:10:00Z"
    assert (
        "waiting for handler : déposer « La démo »   since 2026-11-08T10:00:00Z  stalled  0.00 $" in cli("card", "show", "--id", "1").output
    )


def test_a_card_whose_job_waits_in_line_says_so(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    world.executor.stay = True
    world.queue.set_ceilings(SetQueueCeilings(cap=1))
    world.queue.submit(["sleep"], "/w", DIRECTOR)
    asked = world.queue.submit(["debussy", "test"], "/w", Caller("session", world.cards.get("1").handler.id))
    shown = cli("card", "show", "--id", "1").output
    assert f"waiting for job : {asked.id} « debussy test », en file n° 1   since " in shown


def test_a_link_is_deposited_shown_and_read_for_its_state(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    base = first(world)
    url = "https://github.com/acme/produit/pull/12"
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    r = cli("card", "artifact", "--id", "1", "--type", "pr", "--url", url, "--title", "Le tableau", env=handler)
    assert r.exit_code == 0 and r.output.strip() == f"deposited {base + 2} pr « Le tableau »"
    assert f"artifact {base + 2}  La PR: Le tableau  {url}  by card-handler · T" in cli("card", "show", "--id", "1").output
    assert cli("card", "links", "--id", "1").output.strip() == f"link {base + 2}  -"
    r = cli("card", "comment", "--id", "1", "--artifact", str(base + 2), "--line", "0", "Bonne piste.")
    assert r.exit_code == 0 and url in r.output
    assert cli("card", "comment", "--id", "1", "--artifact", str(base + 2), "--mark", "conform").exit_code == 2
    world.on_pulls[url] = Pull("merged", "Le tableau, enfin")
    assert cli("card", "links", "--id", "1").output.strip() == f"link {base + 2}  merged  Le tableau, enfin"
    assert json.loads(cli("card", "links", "--id", "1", "--json").output)["links"] == [
        {"id": base + 2, "kind": "pull", "state": "merged", "title": "Le tableau, enfin", "merge": None}
    ]
    cli("card", "create", "--title", "U", "--board", "auto")
    assert cli("card", "links", "--id", "2").output.strip() == "no link"
    assert cli("card", "links", "--id", "9").exit_code == 1


def test_an_artifact_a_decision_or_a_message_refused_is_an_exit_code(world, tmp_path, cli):
    world.define("auto", AUTO)
    world.paused = True
    cli("card", "create", "--title", "T", "--board", "auto")  # the pause: its handler is born with no session
    world.paused = False
    assert cli("card", "artifact", "--id", "1", "--type", "demo").exit_code == 2
    assert cli("card", "artifact", "--id", "1").exit_code == 2
    assert cli("card", "artifact", "--id", "1", "--type", "pr", "--url", "http://x.org").exit_code == 2
    assert cli("card", "artifact", "--id", "1", "--type", "demo", "--url", "https://x.org").exit_code == 2
    assert cli("card", "artifact", "--id", "1", "--type", "demo", "--file", str(tmp_path / "x")).exit_code == 1
    assert cli("card", "decide", "--id", "1", "--decision", "validation").exit_code == 2
    assert cli("card", "decide", "--id", "1", "--seen", seen_in(cli), "--decision", "validation", "--option", "ok").exit_code == 3
    assert cli("card", "tell", "--id", "1").exit_code == 2
    assert cli("card", "tell", "--id", "1", "--prompt-file", str(tmp_path / "x")).exit_code == 1
    f = tmp_path / "demo.gif"
    f.write_text("gif")
    cli("card", "artifact", "--id", "1", "--type", "demo", "--file", str(f))
    r = cli("card", "decide", "--id", "1", "--seen", seen_in(cli), "--decision", "validation", "--option", "ok")
    assert r.output.strip() == "decided Validation : Validé (green)  told to the handler (started)"
    world.paused = True
    assert cli("card", "tell", "--id", "1", "Commence.").exit_code == 3


@pytest.mark.proves("340:C1", "340:C2")
def test_an_undeclared_type_is_exit_2_and_a_free_one_is_deposited(world, tmp_path, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    assert cli("card", "artifact", "--id", "1", "--type", "note-de-route", "--file", str(tmp_path / "x")).exit_code == 2
    free = tmp_path / "x.md"
    free.write_text("une note")
    r = cli("card", "artifact", "--id", "1", "--type", "free:note-de-route", "--file", str(free))
    assert r.exit_code == 0 and "free:note-de-route" in r.output


def test_a_card_of_a_type_and_a_line_written_to_its_journal(world, tmp_path, cli):
    world.define("auto", AUTO)
    assert cli("card", "create", "--title", "Un bug", "--board", "auto", "--type", "fix").exit_code == 0
    base = first(world)
    assert cli("card", "create", "--title", "T", "--board", "auto", "--type", "bug").exit_code == 2
    cli("card", "create", "--title", "Une idée", "--board", "auto")
    shown = cli("card", "show", "--id", "1").output
    assert "board auto « Auto »  type fix  state review" in shown and "its journal takes" not in shown
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("2").handler.id}
    r = cli("card", "write", "--id", "2", "--kind", "question", "Une", "page", "?", env=handler)
    assert r.exit_code == 0 and r.output.strip() == f"written {base + 4} question"
    f = tmp_path / "answer.md"
    f.write_text("Une seule.")
    r = cli("card", "write", "--id", "2", "--kind", "answer", "--file", str(f))
    assert r.output.strip() == f"written {base + 5} answer  told to the handler (queued)"
    shown = cli("card", "show", "--id", "2").output
    assert "its journal takes (card write): question (by session), answer (by director)" in shown
    assert "question Question au Directeur: Une page ?" in shown and "answer   Réponse: Une seule." in shown
    assert cli("card", "write", "--id", "2", "Sans genre").exit_code == 2
    assert cli("card", "write", "--id", "2", "--kind", "answer").exit_code == 2
    assert cli("card", "write", "--id", "2", "--kind", "question", "Moi ?").exit_code == 3


QA = """
[board]
name = "QA"
[[states]]
id = "todo"
[[types]]
id = "idea"
handler = "card-handler"
[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"
[[types.journal]]
id = "answer"
label = "Réponse du Directeur"
by = "director"
answers = "question"
"""


def test_a_line_answers_the_line_it_names_and_show_says_what_waits(world, cli):
    world.define("qa", QA)
    cli("card", "create", "--title", "T", "--board", "qa")
    base = first(world)
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    assert (
        cli("card", "write", "--id", "1", "--kind", "question", "Une", "page", "?", env=handler).output.strip()
        == f"written {base + 2} question"
    )
    shown = cli("card", "show", "--id", "1").output
    assert "waiting for director : réponse à la question " in shown
    assert f"waits for an answer to the line {base + 2} « Question au Directeur » from the Director: Une page ?" in shown
    assert "its journal takes (card write): question (by session), answer (by director, answers question)" in shown
    r = cli("card", "write", "--id", "1", "--kind", "answer", "--to", str(base + 2), "Une seule.")
    assert r.exit_code == 0 and r.output.strip() == f"written {base + 3} answer  told to the handler (queued)"
    shown = cli("card", "show", "--id", "1").output
    assert "waits for an answer" not in shown and "activity running since" in shown
    assert f"answer   Réponse du Directeur: Une seule.  (answers line {base + 2})" in shown
    assert f"Une seule.  (answers line {base + 2})" in cli("journal", "--scope", "card:1").output


def test_an_answer_that_names_no_waiting_line_is_an_exit_code(world, cli):
    world.define("qa", QA)
    cli("card", "create", "--title", "T", "--board", "qa")
    base = first(world)
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    cli("card", "write", "--id", "1", "--kind", "question", "Une page ?", env=handler)
    answer = ("card", "write", "--id", "1", "--kind", "answer", "Une seule.")
    assert cli(*answer).exit_code == 2
    assert cli("card", "write", "--id", "1", "--kind", "question", "--to", str(base + 2), "Et ?", env=handler).exit_code == 2
    assert cli(*answer, "--to", "99").exit_code == 1
    assert cli(*answer, "--to", str(base)).exit_code == 2
    assert cli(*answer, "--to", "-1").exit_code == 2
    assert cli(*answer, "--to", str(base + 2)).exit_code == 0
    assert cli(*answer, "--to", str(base + 2)).exit_code == 3


def test_waiting_lists_what_waits_for_the_director_first_and_says_when_it_is_late_or_the_board_is_paused(world, tmp_path, cli):
    world.define("auto", AUTO.replace('by = "director"', 'by = "director"\nanswers = "question"') + "\n[activity]\nlate = 1\n")
    cli("card", "create", "--title", "Le verdict", "--board", "auto")
    cli("card", "create", "--title", "La question", "--board", "auto")
    f = tmp_path / "demo.gif"
    f.write_bytes(b"GIF89a")
    handler = lambda c: {"DEBUSSY_SESSION_ID": world.cards.get(c).handler.id}  # noqa: E731
    cli("card", "artifact", "--id", "1", "--type", "demo", "--file", str(f), env=handler("1"))
    cli("card", "write", "--id", "2", "--kind", "question", "Une", "page", "?", env=handler("2"))
    assert "late" not in cli("card", "waiting", "--board", "auto").output
    for _ in range(61):
        world.clock()
    out = cli("card", "waiting", "--board", "auto").output
    rows = out.splitlines()
    assert "asks" in rows[0] and "La question" in rows[0] and rows[0].endswith("  late")
    assert "awaits" in rows[1] and "late" in rows[1] and "Le verdict" in rows[1]
    assert out.rstrip().endswith("-- 2 card(s) wait on auto, 2 for the Director")
    waits = json.loads(cli("card", "waiting", "--board", "auto", "--json").output)
    assert [(w["card"], w["reason"], w["late"]) for w in waits["cards"]] == [(2, "asks", True), (1, "awaits", True)] and not waits["paused"]
    world.boards.pace.set_pause("auto", SetPause(paused=True))
    paused = cli("card", "waiting", "--board", "auto").output
    assert paused.splitlines() == ["board paused: what waits for the Director is not listed", "-- 0 card(s) wait on auto"]
    assert json.loads(cli("card", "waiting", "--board", "auto", "--json").output)["paused"] is True


ASK = """
[board]
name = "Ask"
[[states]]
id = "todo"
[[types]]
id = "idea"
handler = "card-handler"
[[types.artifacts]]
id = "questions"
form = "questionnaire"
"""


def test_a_question_of_a_questionnaire_is_answered(world, tmp_path, cli):
    world.define("ask", ASK)
    cli("card", "create", "--title", "T", "--board", "ask")
    a = first(world) + 2
    f = tmp_path / "q.toml"
    f.write_text(
        "[[questions]]\nid = 'tri'\ntext = 'Quel tri ?'\ncontext = 'Ce qui est demandé, et ce qui change selon l option.'\noptions = [{id='a', label='Activité'}, {id='c', label='Création'}]\n"
    )
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    assert cli("card", "artifact", "--id", "1", "--type", "questions", "--file", str(f), env=handler).exit_code == 0
    assert "  question tri  Quel tri ?  [a, c]  open" in cli("card", "show", "--id", "1").output
    assert "waiting for director : réponse au questionnaire" in cli("card", "show", "--id", "1").output
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    assert "waiting for director : réponse au questionnaire" in cli("card", "show", "--id", "1").output
    assert [(a["card"]["id"], a["word"]) for a in json.loads(cli("card", "awaiting", "--json").output)["cards"]] == [(1, "asks")]
    r = cli("card", "answer", "--id", "1", "--artifact", str(a), "--question", "tri", "--option", "a", "--note", "Comme partout.")
    assert r.exit_code == 0 and r.output.strip() == "answered Quel tri ? : Activité  told to the handler (resumed)"
    assert "  question tri  Quel tri ?  [a, c]  answered Activité: Comme partout." in cli("card", "show", "--id", "1").output
    assert cli("card", "answer", "--id", "1", "--artifact", str(a), "--question", "tri", "--option", "z").exit_code == 2
    assert cli("card", "answer", "--id", "1", "--artifact", "9", "--question", "tri", "--option", "a").exit_code == 1


def test_answers_go_in_a_batch_or_free_and_the_handler_is_told_once(world, tmp_path, cli):
    world.define("ask", ASK)
    cli("card", "create", "--title", "T", "--board", "ask")
    a = first(world) + 2
    f = tmp_path / "q.toml"
    f.write_text(
        "[[questions]]\nid = 'tri'\ntext = 'Quel tri ?'\ncontext = 'Ce qui est demandé, et ce qui change selon l option.'\noptions = [{id='a', label='Activité'}, {id='c', label='Création'}]\n"
        "[[questions]]\nid = 'col'\ntext = 'Quelles colonnes ?'\ncontext = 'Ce qui est demandé, et ce qui change selon l option.'\noptions = [{id='x', label='Toutes'}, {id='y', label='Peu'}]\n"
    )
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    assert cli("card", "artifact", "--id", "1", "--type", "questions", "--file", str(f), env=handler).exit_code == 0
    free = cli("card", "answer", "--id", "1", "--artifact", str(a), "--question", "tri", "--note", "Un tri à moi.")
    assert free.exit_code == 0 and free.output.startswith("answered Quel tri ? : Un tri à moi.")
    before = len(world.sessions.get("card-1").messages)
    batch = tmp_path / "a.json"
    batch.write_text(
        json.dumps([{"artifact": a, "question": "tri", "option": "a"}, {"artifact": a, "question": "col", "note": "Les miennes."}])
    )
    r = cli("card", "answer", "--id", "1", "--batch", str(batch))
    assert r.exit_code == 0 and r.output.splitlines()[:3] == [
        "answered 2:",
        "  Quel tri ? : Activité",
        "  Quelles colonnes ? : Les miennes.",
    ]
    assert len(world.sessions.get("card-1").messages) == before + 1
    assert json.loads(cli("card", "answer", "--id", "1", "--batch", str(batch), "--json").output)["count"] == 2
    closing = lambda: [e.text for e in world.cards.get("1").journal if e.kind == "closing"]  # noqa: E731
    assert (
        cli("card", "answer", "--id", "1", "--artifact", str(a), "--question", "tri", "--option", "a", "--closing", "Merci.").exit_code == 0
    )
    batch.write_text(json.dumps({"answers": [{"artifact": a, "question": "tri", "option": "c"}], "closing": "Dans le fichier."}))
    assert cli("card", "answer", "--id", "1", "--batch", str(batch)).exit_code == 0
    assert cli("card", "answer", "--id", "1", "--batch", str(batch), "--closing", "En option.").exit_code == 0
    assert closing() == ["Merci.", "Dans le fichier.", "En option."]
    batch.write_text(json.dumps([{"artifact": a, "question": "tri", "option": "z"}]))
    assert cli("card", "answer", "--id", "1", "--batch", str(batch)).exit_code == 2
    batch.write_text("{pas une liste")
    assert cli("card", "answer", "--id", "1", "--batch", str(batch)).exit_code == 2
    assert cli("card", "answer", "--id", "1", "--batch", str(tmp_path / "absent.json")).exit_code == 1


ISSUES = '[board]\nname = "P"\n[[types]]\nid = "idea"\n[[types]]\nid = "fix"\n[[states]]\nid = "todo"\n'


def test_a_group_whose_repository_left_the_file_is_refused_when_read(world, cli):
    world.define(
        "p",
        ISSUES
        + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n[[repositories]]\nid = "api"\nrepository = "acme/api"\n',
    )
    assert cli("board", "group", "--id", "p", "--group", "back", "--repository", "api", "--assignee", "").exit_code == 0
    world.define("p", ISSUES + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n')
    r = cli("card", "issues", "--board", "p", "--group", "back")
    assert r.exit_code == 3 and "REPOSITORY" in r.output and "n'est plus dans le board" in r.output
    assert cli("board", "group", "--id", "p", "--group", "x", "--repository", "web").exit_code == 2


def test_issues_lists_a_groups_issues_and_arm_makes_a_card_of_one(world, cli):
    world.define("p", ISSUES)
    world.boards.issue_groups.set("p", GroupIssues(id="backlog", label="À cadrer", assignee="", milestone="v5"))
    world.on_github["acme/produit"] = [Issue(12, "Le tableau", labels=("ui", "v5")), Issue(7, "Une autre")]
    out = cli("card", "issues", "--board", "p").output
    assert out.splitlines()[0] == "group backlog « À cadrer » of acme/produit: ouvertes · milestone « v5 »"
    assert "#12    -          Le tableau  [ui, v5]" in out and "-- 2 issue(s)" in out
    r = cli("card", "arm", "--board", "p", "--issue", "12", "--type", "fix")
    assert r.exit_code == 0 and r.output.strip() == "armed 1 « Le tableau » from acme/produit#12"
    assert "#12    card 1     Le tableau" in cli("card", "issues", "--board", "p", "--group", "backlog").output
    shown = cli("card", "show", "--id", "1").output
    assert "type fix" in shown and "armed from acme/produit#12  https://github.com/acme/produit/issues/12" in shown
    assert json.loads(cli("card", "issues", "--board", "p", "--json").output)["issues"][0]["card"] == 1
    assert cli("card", "arm", "--board", "p", "--issue", "12").exit_code == 3
    assert cli("card", "arm", "--board", "p").exit_code == 2
    assert cli("card", "issues").exit_code == 2
    assert cli("card", "issues", "--board", "zz").exit_code == 1


def test_type_changes_a_cards_type_and_show_says_its_outcome_and_the_types_it_may_take(world, cli):
    world.define(
        "flux",
        '[board]\nname = "F"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n'
        '[[types]]\nid = "a"\n[[types]]\nid = "b"\nstates = ["done"]\n',
    )
    cli("card", "create", "--title", "T", "--board", "flux")
    shown = cli("card", "show", "--id", "1").output
    assert "may not become b: une carte « b » ne passe pas par todo" in shown
    assert cli("card", "type", "--id", "1", "--to", "b").exit_code == 3
    cli("card", "state", "--id", "1", "--to", "done")
    assert cli("card", "type", "--id", "1", "--to", "b").output.strip() == "type 1 b"
    assert cli("card", "type", "--id", "1", "--to", "zz").exit_code == 2
    assert "finished: success" in cli("card", "show", "--id", "1").output


def test_captures_are_deposited_as_one_version_and_commented(world, tmp_path, cli):
    world.define(
        "auto",
        AUTO.replace(
            '[[types.artifacts]]\nid = "demo"', '[[types.artifacts]]\nid = "screens"\nform = "captures"\n[[types.artifacts]]\nid = "demo"'
        ),
    )
    cli("card", "create", "--title", "T", "--board", "auto")
    a = first(world) + 2
    plan, png = tmp_path / "plan.toml", tmp_path / "a.png"
    plan.write_text(
        "commit = 'abc1234'\n[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'after'\nref = 'card-16'\n"
    )
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    deposit = lambda: cli("card", "artifact", "--id", "1", "--type", "screens", "--file", str(plan), "--file", str(png))  # noqa: E731
    r = deposit()
    assert r.exit_code == 0 and r.output.split("\n")[:1] == [f"deposited {a} screens « a.png »"]
    assert deposit().exit_code == 0
    assert [v["n"] for v in json.loads(cli("card", "show", "--id", "1", "--json").output)["groups"][-1]["types"][0]["versions"]] == [1]
    assert cli("card", "artifact", "--id", "1", "--type", "screens", "--file", str(png)).exit_code == 2
    r = cli("card", "comment", "--id", "1", "--artifact", str(a), "Le bandeau", "déborde.")
    assert r.exit_code == 0 and r.output.strip() == "commented home (abc1234) : « Le bandeau déborde. »  told to the handler (queued)"
    assert cli("card", "comment", "--id", "1", "--artifact", "99", "x").exit_code == 1
    assert cli("card", "comment", "--id", "1", "--artifact", str(a)).exit_code == 2
    r = cli("card", "comment", "--id", "1", "--artifact", str(a), "--mark", "conform")
    assert r.exit_code == 0 and ": conforme" in r.output
    assert cli("card", "comment", "--id", "1", "--artifact", str(a), "--mark", "foo").exit_code == 2
    assert cli("card", "comment", "--id", "1", "--artifact", str(a), "--validate").exit_code == 2
    assert "--validate" not in cli("card", "comment", "--help").output and "--mark" in cli("card", "comment", "--help").output
    batch = tmp_path / "batch.json"
    batch.write_text(f'[{{"artifact": {a}, "mark": "adjust"}}, {{"artifact": {a}, "text": "Encore"}}]')
    r = cli("card", "comment", "--id", "1", "--batch", str(batch))
    assert r.exit_code == 0 and r.output.startswith("commented 2:")
    batch.write_text(f'[{{"artifact": {a}}}]')
    assert cli("card", "comment", "--id", "1", "--batch", str(batch)).exit_code == 2
    batch.write_text(f'[{{"artifact": {a}, "validated": true}}]')
    r = cli("card", "comment", "--id", "1", "--batch", str(batch))
    assert r.exit_code == 2 and "mark" in r.output
    batch.write_text("nope")
    assert cli("card", "comment", "--id", "1", "--batch", str(batch)).exit_code == 2
    shown = json.loads(cli("card", "show", "--id", "1", "--json").output)["groups"][-1]["types"][0]["versions"][0]
    assert (shown["conform"], shown["adjust"]) == (0, 1) and shown["proofs"][0]["mark"] == "adjust"


def test_a_line_of_a_file_is_commented(world, tmp_path, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    f = tmp_path / "notes.md"
    f.write_text("un\ndeux\n")
    n = str(world.cards.deposits.deposit("1", "demo", [f])[0].id)
    r = cli("card", "comment", "--id", "1", "--artifact", n, "--line", "2", "Pourquoi", "?")
    assert r.exit_code == 0 and r.output.startswith("commented notes.md ligne 2 (« deux ») : « Pourquoi ? »")
    assert cli("card", "comment", "--id", "1", "--artifact", n, "--line", "3", "x").exit_code == 2
    batch = tmp_path / "batch.json"
    batch.write_text(f'[{{"artifact": {n}, "line": 1, "text": "a"}}, {{"artifact": {n}, "line": 2, "text": "b"}}]')
    assert cli("card", "comment", "--id", "1", "--batch", str(batch)).output.startswith("commented 2:")
    r = cli("card", "comment", "--id", "1", "--artifact", n, "--line", "1", "--end-line", "2", "Tout", "ça")
    assert r.exit_code == 0 and "lignes 1-2" in r.output
    assert cli("card", "comment", "--id", "1", "--artifact", n, "--line", "2", "--end-line", "1", "x").exit_code == 2
    assert cli("card", "comment", "--id", "1", "--artifact", n, "--line", "1", "--end-line", "3", "x").exit_code == 2
    batch.write_text(f'[{{"artifact": {n}, "line": 1, "end_line": 2, "text": "a"}}]')
    assert "lignes 1-2" in cli("card", "comment", "--id", "1", "--batch", str(batch)).output


def test_a_line_of_a_file_is_marked_alone_or_in_a_batch(world, tmp_path, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    f = tmp_path / "notes.md"
    f.write_text("un\ndeux\ntrois\nquatre\n")
    n = str(world.cards.deposits.deposit("1", "demo", [f])[0].id)
    r = cli("card", "comment", "--id", "1", "--artifact", n, "--line", "1", "--mark", "conform")
    assert r.exit_code == 0 and ": validée" in r.output
    batch = tmp_path / "marks.json"
    batch.write_text(f'[{{"artifact": {n}, "line": 2, "mark": "adjust"}}, {{"artifact": {n}, "line": 4, "mark": "conform", "text": "ok"}}]')
    assert cli("card", "comment", "--id", "1", "--batch", str(batch)).output.startswith("commented 2:")
    shown = json.loads(cli("card", "show", "--id", "1", "--json").output)
    [art] = [a for a in shown["artifacts"] if a["id"] == int(n)]
    assert [(c["line"], c["mark"]) for c in art["comments"]] == [(1, "conform"), (2, "adjust"), (4, "conform")]


def test_timeline_tells_the_journal_as_time_state_by_state(world, cli):
    world.add_board("self", "draft", "on-hold")
    cli("card", "create", "--title", "Le tableau", "--board", "self")
    world.sessions.tell(Tell(name="aide", text="Lis.", start=Start(owner="card:1")))
    world.agent.finish(world.sessions.get("aide").runs[0].id, cost=0.25, rc=1, error=True)
    world.sessions.sweep()
    cli("card", "state", "--id", "1", "--to", "on-hold")
    out = cli("card", "timeline", "--id", "1").output.splitlines()
    assert out[0].startswith("card 1  live  ") and "work " in out[0] and "$0.25" in out[0]
    assert out[1] == "friction: failed 1"
    assert out[2].startswith("draft  2026-") and "by director" in out[2]
    assert any("created  director  Le tableau" in x for x in out) and any("run aide #1 failed" in x and x.endswith("$0.25  !") for x in out)
    assert next(x for x in out if x.startswith("on-hold  ")).split("  ")[1].endswith("→ now")
    timeline = json.loads(cli("card", "timeline", "--id", "1", "--json").output)
    assert [p["state"] for p in timeline["phases"]] == ["draft", "on-hold"]
    assert cli("card", "timeline", "--id", "9").exit_code == 1


def test_timeline_head_tells_the_time_after_the_end(world, cli):
    world.define(
        "fin", '[board]\nname = "Fin"\n[[types]]\nid = "work"\n[[states]]\nid = "draft"\n[[states]]\nid = "done"\nend = "success"\n'
    )
    world.at = "2026-11-20T10:00:00Z"
    cli("card", "create", "--title", "Le tableau", "--board", "fin")
    world.at = "2026-11-20T10:40:00Z"
    cli("card", "state", "--id", "1", "--to", "done")
    world.at = "2026-11-20T11:40:00Z"
    head = cli("card", "timeline", "--id", "1").output.splitlines()[0]
    assert "after its end 1h" in head


def test_timeline_tells_a_job_of_the_card_and_its_failure(world, cli):
    world.add_board("self", "draft", "on-hold")
    cli("card", "create", "--title", "Le tableau", "--board", "self")
    world.sessions.tell(Tell(name="aide", text="Lis.", start=Start(owner="card:1")))
    world.agent.finish(world.sessions.get("aide").runs[0].id, cost=0.25)
    world.sessions.sweep()
    world.executor.stay = True
    job = world.queue.submit(["pytest", "-q"], "/w", Caller("session", world.sessions.get("aide").session.id))
    world.executor.finish(job.id, 1)
    world.queue.sweep()
    out = cli("card", "timeline", "--id", "1").output.splitlines()
    assert out[1] == "friction: job_failed 1"
    assert any(f"job {job.id} pytest -q failed (1)  queued " in x and x.endswith("  !") for x in out)


def test_cost_tells_what_a_card_cost_by_who_worked_by_model_and_by_phase(world, cli):
    world.add_board("self", "draft", "on-hold")
    cli("card", "create", "--title", "Le tableau", "--board", "self")
    world.sessions.tell(Tell(name="aide", text="Lis.", start=Start(owner="card:1")))
    world.agent.finish(world.sessions.get("aide").runs[0].id, cost=0.25)
    world.sessions.sweep()
    out = cli("card", "cost", "--id", "1").output.splitlines()
    assert out[0] == "card 1  $0.25" and "by who worked:" in out and "  direct  $0.25" in out
    assert any(x.startswith("  ") and x.endswith("$0.25  (estimated)") for x in out)
    assert out[out.index("by phase:") + 1].startswith("  draft  $")
    got = json.loads(cli("card", "cost", "--id", "1", "--json").output)
    assert (got["card"], got["total_usd"], [p["part"] for p in got["parts"]]) == (1, 0.25, ["direct"])
    assert cli("card", "cost", "--id", "9").exit_code == 1


def test_the_split_of_a_timeline_is_told_in_five_parts():
    split = TimeSplit(work_s=3600, job_run_s=300, job_queued_s=120, wait_s=1200, system_s=45)
    assert split_text(split) == "work 1h00 · job run 5m · job queue 2m · wait 20m · system 45s"


def test_a_duration_reads_in_seconds_minutes_hours_or_days_and_a_wait_says_whether_it_is_open():
    assert [duration(s) for s in (45, 720, 3900, 183600)] == ["45s", "12m", "1h05", "2d03h"]
    wait = TimelineRow(at="2026-11-09T10:00:00Z", kind="wait", text="Validation", seconds=1500, open=True, friction=True)
    assert row_text(wait) == "2026-11-09T10:00:00Z  wait Validation  25m  (open)  !"


def test_a_job_is_a_line_with_its_ending_its_wait_and_its_run_and_a_bang_for_friction():
    at = "2026-11-09T10:00:00Z"
    failed = TimelineRow(at=at, kind="job", job=12, text="pytest…", status="failed", code=1, queued_s=180, seconds=240, friction=True)
    assert row_text(failed) == f"{at}  job 12 pytest… failed (1)  queued 3m  ran 4m  !"
    live = TimelineRow(at=at, kind="job", job=13, text="make", status="queued", queued_s=45, open=True, long_queue=True)
    assert row_text(live) == f"{at}  job 13 make queued  queued 45s  !"
    ok = TimelineRow(at=at, kind="job", job=14, text="make", status="ok", code=0, queued_s=0, seconds=30)
    assert row_text(ok) == f"{at}  job 14 make ok  queued 0s  ran 30s"


def test_a_demand_is_asked_at_creation_alone_or_with_a_decision(world, tmp_path, cli):
    world.define("auto", AUTO)
    r = cli("card", "create", "--title", "T", "--board", "auto", "--ask", "demo", "--ask", "pr:optional")
    assert r.exit_code == 0 and r.output.strip() == "created 1 « T »"
    assert "demand delivered: La démo required, missing" in cli("card", "show", "--id", "1").output
    assert "demand   pour « delivered » : « La démo » (obligatoire), « La PR » (facultatif)" in cli("card", "show", "--id", "1").output
    assert "demand delivered: La PR optional, missing" in cli("card", "show", "--id", "1").output
    r = cli("card", "demand", "--id", "1", "--ask", "pr", "--for", "delivered")
    assert r.exit_code == 0 and r.output.startswith("demanded ") and "pour « delivered » : « La PR » (obligatoire)" in r.output
    shown = cli("card", "show", "--id", "1").output
    assert "demand delivered: La PR required, missing" in shown and "La démo required" not in shown
    f = tmp_path / "demo.gif"
    f.write_text("gif")
    cli("card", "artifact", "--id", "1", "--type", "demo", "--file", str(f))
    cli("card", "artifact", "--id", "1", "--type", "pr", "--url", "https://github.com/o/r/pull/1", "--title", "PR")
    r = cli("card", "decide", "--id", "1", "--seen", seen_in(cli), "--decision", "validation", "--option", "ok", "--ask", "demo:optional")
    assert r.exit_code == 0 and r.output.startswith("decided Validation : Validé (green)")
    assert "demand delivered: La démo optional, missing" in cli("card", "show", "--id", "1").output
    assert json.loads(cli("card", "demand", "--id", "1", "--ask", "demo", "--json").output)["entry"]["kind"] == "demand"


def test_a_described_artifact_type_is_read_on_the_card_and_in_the_board_s_card_type(world, cli):
    world.define(
        "auto", AUTO.replace('id = "demo"\nlabel = "La démo"', 'id = "demo"\nlabel = "La démo"\ndescription = "Un GIF de dix secondes."')
    )
    cli("card", "create", "--title", "T", "--board", "auto", "--ask", "demo", "--ask", "pr:optional")
    shown = cli("card", "show", "--id", "1").output
    assert "shelf demo  La démo: Un GIF de dix secondes." in shown and "shelf pr" not in shown
    assert "demand delivered: La démo required, missing\n  Un GIF de dix secondes.\n" in shown
    assert "« La démo » : Un GIF de dix secondes." in shown
    typed = cli("board", "show", "--id", "auto", "--card-type", "").output
    assert "`demo` La démo\n  Un GIF de dix secondes.\n- `pr` La PR" in typed


def test_a_demand_refused_is_an_exit_code(world, tmp_path, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    assert cli("card", "demand", "--id", "1").exit_code == 2
    assert cli("card", "demand", "--id", "1", "--ask", "plan").exit_code == 2
    assert cli("card", "demand", "--id", "1", "--ask", "demo:required").exit_code == 2
    assert cli("card", "demand", "--id", "1", "--ask", "demo", "--for", "review").exit_code == 2
    assert cli("card", "demand", "--id", "1", "--for", "delivered").exit_code == 2
    assert cli("card", "demand", "--id", "1", "--ask", "demo", env=handler).exit_code == 3
    assert cli("card", "demand", "--id", "9", "--ask", "demo").exit_code == 1
    assert cli("card", "create", "--title", "U", "--board", "auto", "--ask", "plan").exit_code == 2
    assert "U" not in cli("card", "list").output


def test_interactive_flags_a_deposit_the_board_allows_to_be_interactive(world, tmp_path, cli):
    world.define(
        "flux",
        '[board]\nname = "F"\n[[states]]\nid = "todo"\n[[types]]\nid = "c"\n'
        '[[types.artifacts]]\nid = "notes"\nlabel = "Notes"\n'
        '[[types.artifacts]]\nid = "maquette"\nlabel = "Maquette"\nform = "prototype"\ninteractive = "optional"\n',
    )
    cli("card", "create", "--title", "T", "--board", "flux")
    page = tmp_path / "m.html"
    page.write_text("<!doctype html><title>x</title>")
    note = tmp_path / "n.md"
    note.write_text("x")
    assert cli("card", "artifact", "--id", "1", "--type", "notes", "--file", str(note), "--interactive").exit_code == 2
    assert cli("card", "artifact", "--id", "1", "--type", "maquette", "--file", str(page), "--interactive").exit_code == 0
    shown = cli("board", "show", "--id", "flux", "--card-type", "c").output
    assert "`maquette` Maquette (un prototype) (interactif si tu le déposes avec l'indicateur « interactive » du dépôt" in shown


def test_a_review_comments_lines_of_the_diff_alone_or_in_a_batch_and_the_handler_is_told_once(world, tmp_path, cli):
    world.define("ask", ASK)
    cli("card", "create", "--title", "T", "--board", "ask")
    card_branch(world, "1")
    before = len(world.sessions.get("card-1").messages)
    one = cli("card", "review", "--id", "1", "--path", "a.py", "--line", "2", "Pourquoi", "deux", "?")
    assert one.exit_code == 0 and one.output.startswith("reviewed 1  told to the handler (")
    batch = tmp_path / "r.json"
    batch.write_text(json.dumps([{"path": "a.py", "line": 2, "text": "Ici"}, {"path": "a.py", "line": 2, "side": "old", "text": "Là"}]))
    assert json.loads(cli("card", "review", "--id", "1", "--batch", str(batch), "--json").output)["count"] == 2
    assert len(world.sessions.get("card-1").messages) == before + 2
    assert "a.py:2 : Pourquoi deux ?" in cli("card", "show", "--id", "1").output
    batch.write_text(json.dumps([{"path": "a.py", "line": 2, "text": "Ici"}, {"path": "a.py", "line": 9, "text": "Hors diff"}]))
    assert cli("card", "review", "--id", "1", "--batch", str(batch)).exit_code == 2
    batch.write_text("{pas une liste")
    assert cli("card", "review", "--id", "1", "--batch", str(batch)).exit_code == 2
    assert cli("card", "review", "--id", "1", "--batch", str(batch), "--path", "a.py").exit_code == 2
    assert cli("card", "review", "--id", "1", "--batch", str(tmp_path / "absent.json")).exit_code == 1
    assert cli("card", "review", "--id", "1", "--path", "a.py", "--line", "2").exit_code == 2
    assert cli("card", "review", "--id", "7", "--path", "a.py", "--line", "2", "x").exit_code == 1


def test_a_review_comments_a_range_with_end_line_and_a_batch_may_carry_it_but_not_the_option(world, tmp_path, cli):
    world.define("ask", ASK)
    cli("card", "create", "--title", "T", "--board", "ask")
    repo = card_branch(world, "1")
    (repo / "a.py").write_text("one\ndeux\ntrois\nquatre\n")
    git(repo, "commit", "-qam", "more")
    r = cli("card", "review", "--id", "1", "--path", "a.py", "--line", "2", "--end-line", "4", "Ces", "trois")
    assert r.exit_code == 0 and r.output.startswith("reviewed 1")
    assert "a.py:2-4 : Ces trois" in cli("card", "show", "--id", "1").output
    batch = tmp_path / "r.json"
    batch.write_text(json.dumps([{"path": "a.py", "line": 2, "end_line": 3, "text": "Deux"}]))
    assert cli("card", "review", "--id", "1", "--batch", str(batch)).exit_code == 0
    assert cli("card", "review", "--id", "1", "--batch", str(batch), "--end-line", "3").exit_code == 2
    assert cli("card", "review", "--id", "1", "--path", "a.py", "--line", "2", "--end-line", "9", "x").exit_code == 2
    assert cli("card", "review", "--id", "1", "--path", "a.py", "--line", "3", "--end-line", "2", "x").exit_code == 2


@pytest.mark.proves("332:C3")
def test_a_review_comments_a_whole_file_without_a_line_alone_or_in_a_batch(world, tmp_path, cli):
    world.define("ask", ASK)
    cli("card", "create", "--title", "T", "--board", "ask")
    card_branch(world, "1")
    r = cli("card", "review", "--id", "1", "--path", "a.py", "Tout", "le", "fichier")
    assert r.exit_code == 0 and r.output.startswith("reviewed 1")
    assert "a.py : Tout le fichier" in cli("journal", "--scope", "card:1").output
    batch = tmp_path / "r.json"
    batch.write_text(json.dumps([{"path": "a.py", "text": "Le fichier"}, {"path": "b.py", "line": 2, "text": "Une ligne"}]))
    assert cli("card", "review", "--id", "1", "--batch", str(batch)).exit_code == 0
    assert cli("card", "review", "--id", "1", "--path", "a.py", "--line", "0", "--side", "old", "x").exit_code == 2


def test_the_handler_of_another_card_cannot_review(world, cli):
    world.define("ask", ASK)
    cli("card", "create", "--title", "T", "--board", "ask")
    cli("card", "create", "--title", "U", "--board", "ask")
    card_branch(world, "2")
    mine = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    assert cli("card", "review", "--id", "2", "--path", "a.py", "--line", "2", "x", env=mine).exit_code == 3


def test_pause_puts_a_card_aside_and_resume_takes_it_back(cli):
    cli("card", "create", "--title", "Le tableau", "--state", "cadrage")
    r = cli("card", "pause", "--id", "1", "--reason", "to think")
    assert r.exit_code == 0 and r.output.strip() == "paused 1 « Le tableau »"
    shown = cli("card", "show", "--id", "1").output
    assert "activity paused since 2026-" in shown and "to think" in shown
    assert json.loads(cli("card", "show", "--id", "1", "--json").output)["activity"]["paused_reason"] == "to think"
    r = cli("card", "resume", "--id", "1")
    assert r.exit_code == 0 and r.output.strip() == "resumed 1 « Le tableau »"
    assert "paused 2026-" not in cli("card", "show", "--id", "1").output
    assert json.loads(cli("card", "pause", "--id", "1", "--json").output)["id"] == 1


def test_stats_and_trend_tell_a_board_in_words(world, cli):
    world.define("auto", AUTO)
    out = cli("card", "stats", "--board", "auto").output
    assert "per card   -" in out and "delivery   -" in out and "0 delivered, 0 failed, 0 under way" in out
    out = cli("card", "trend", "--board", "auto").output
    assert "-- 0 point(s) on auto" in out and "debussy test   - (median, 7 d)" in out and "hot spots" not in out
    assert cli("card", "trend", "--board", "ghost").exit_code == 1


def test_talk_to_an_agent_about_a_card(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "reviewer.toml").write_text('instructions = "Tu relis."\n')
    r = cli("card", "talk", "--id", "1", "--with", "reviewer", "Alors", "?")
    assert r.exit_code == 0 and r.output.startswith("started talk-reviewer")
    [talk] = world.assignments.agent("reviewer").conversations
    body = world.sessions.get(talk.current.id).messages[0].body
    assert "debussy card show --id 1" in body and body.endswith("Alors ?")
    assert cli("card", "talk", "--id", "1", "x").exit_code == 2


def test_a_card_shows_the_sessions_at_work_below_its_handler_s_assignments(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    key = world.assignments.owned_by(["card:1"])["card:1"].assignments[0].key
    world.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    shown = cli("card", "show", "--id", "1").output
    assert "waiting for delegation : rapport de reviewer (session " in shown and "1 session(s) at work" in shown


def test_a_declared_session_the_ledger_does_not_know_is_refused(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    r = cli("card", "tell", "--id", "1", "Encore.", env={"DEBUSSY_SESSION_ID": "inconnue"})
    assert r.exit_code == 1 and "UNKNOWN_SESSION" in r.output and "inconnue" in r.output
    assert [m.sender for m in world.sessions.get("card-1").messages if m.body == "Encore."] == []
    assert "warning" not in cli("card", "tell", "--id", "1", "Et là.").output


def test_list_by_agent_shows_the_cards_it_serves_and_asks_for_a_board(world, cli):
    world.define("self", '[board]\nname = "self"\n[[types]]\nid = "work"\nhandler = "bach"\n[[states]]\nid = "draft"\n')
    for t in ("Une", "Deux", "Trois"):
        cli("card", "create", "--title", t, "--board", "self")
    served = "bach"
    r = cli("card", "list", "--board", "self", "--agent", served, "--limit", "2")
    assert r.exit_code == 0 and r.output.splitlines()[-1] == "-- 2 of 3 card(s)"
    assert cli("card", "list", "--board", "self", "--agent", "nobody").output.strip().endswith("-- 0 of 0 card(s)")
    assert cli("card", "list", "--agent", served).exit_code == 2


def test_relations_lists_the_director_the_handler_and_each_delegation_with_what_they_said(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    me = world.sessions.get("card-1").session.id
    key = world.assignments.owned_by(["card:1"])["card:1"].assignments[0].key
    for name, role in (("archi-1", "architect"), ("dev-1", "developer")):
        told = world.assignments.tell(AssignmentTell(name=name, text="Fais-le.", birth=Birth(role=role, owner=key)), Caller("session", me))
        world.sessions.tell(Tell(name="card-1", text="Fait."), Caller("session", told.session))
    out = cli("card", "relations", "--id", "1").output.splitlines()
    assert out[0].startswith("card 1  live  ") and "root card-handler" in out[0]
    assert [x.split()[1] for x in out[1:]] == ["Directeur", "card-handler", "architect", "developer"]
    assert "↓1 ↑1" in out[3] and out[3].split()[0] == "1" and out[4].split()[0] == "2"
    got = json.loads(cli("card", "relations", "--id", "1", "--json").output)
    assert (got["card"], got["root_name"], [p["name"] for p in got["parties"]]) == (
        1,
        "card-handler · T",
        ["Directeur", "card-handler · T", "architect · #1 T", "developer · #1 T"],
    )
    assert len(got["exchanges"]) == 3
    assert cli("card", "relations", "--id", "9").exit_code == 1


def test_instruments_tell_a_partys_tools_with_bash_by_command_its_skills_and_that_a_party_is_unknown(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    me = world.sessions.get("card-1").session.id
    key = world.assignments.owned_by(["card:1"])["card:1"].assignments[0].key
    told = world.assignments.tell(
        AssignmentTell(name="dev-1", text="Fais-le.", birth=Birth(role="reviewer", owner=key)), Caller("session", me)
    )
    for line in ("git fetch", "git log", "sed -n 1p f", "cd /w && grep x f", "ls"):
        world.agent.call(told.run, "Bash", line)
    world.agent.call(told.run, "Monitor", "")
    out = cli("card", "instruments", "--id", "1", "--party", "dev-1").output.splitlines()
    assert out == ["card 1  dev-1", "Bash 5 : git 2, grep 1, ls 1, sed 1", "Monitor 1", "no skill"]
    got = json.loads(cli("card", "instruments", "--id", "1", "--party", "dev-1", "--json").output)
    assert (got["party_name"], got["readable"], [t["name"] for t in got["tools"]]) == ("dev-1", True, ["Bash", "Monitor"])
    assert cli("card", "instruments", "--id", "1").output.splitlines()[0] == "card 1  card-1"
    assert (got["mcp"], got["mcp_timed"], got["connectors"]) == ("unreadable", True, [])
    assert cli("card", "instruments", "--id", "1", "--party", "nobody").exit_code == 1
    assert cli("card", "instruments", "--id", "9").exit_code == 1


def test_instruments_tell_the_servers_then_their_tools_indented_and_no_mcp_line_among_the_tools(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    me = world.sessions.get("card-1").session.id
    key = world.assignments.owned_by(["card:1"])["card:1"].assignments[0].key
    told = world.assignments.tell(
        AssignmentTell(name="dev-1", text="Fais-le.", birth=Birth(role="reviewer", owner=key)), Caller("session", me)
    )
    world.agent.init(told.run, servers=(("gmail", "connected"), ("github", "failed")))
    world.agent.call(told.run, "Read", "/w/a")
    for tool in ("get_issue", "get_issue", "list_prs"):
        world.agent.call(told.run, f"mcp__github__{tool}", "")
    out = cli("card", "instruments", "--id", "1", "--party", "dev-1").output.splitlines()
    assert out == [
        "card 1  dev-1",
        "Read 1",
        "no skill",
        "connector github failed 3",
        "  get_issue 2",
        "  list_prs 1",
        "connector gmail connected 0",
    ]
    got = json.loads(cli("card", "instruments", "--id", "1", "--party", "dev-1", "--json").output)
    assert (got["mcp"], got["mcp_timed"], got["connectors"][0]["failing"]) == ("used", False, True)
    assert [t["name"] for t in got["connectors"][0]["tools"]] == ["get_issue", "list_prs"]


FRAMED = """
[board]
name = "Framed"
[[states]]
id = "framing"
[[states]]
id = "build"
when = { decision = "framing" }
[[types]]
id = "idea"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.artifacts]]
id = "questions"
form = "questionnaire"
[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]
"""


def test_card_show_says_that_the_handler_is_to_deposit_the_framing_again_once_the_answers_are_in(world, tmp_path, cli):
    world.define("framed", FRAMED)
    cli("card", "create", "--title", "T", "--board", "framed")
    base = first(world)
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    cadrage, q = tmp_path / "cadrage.md", tmp_path / "q.toml"
    cadrage.write_text("Le cadrage")
    q.write_text(
        "[[questions]]\nid = 'tri'\ntext = 'Quel tri ?'\ncontext = 'Ce qui est demandé, et ce qui change selon l option.'\n"
        "options = [{id='a', label='Activité'}, {id='c', label='Création'}]\n"
    )
    assert cli("card", "artifact", "--id", "1", "--type", "framing", "--file", str(cadrage), env=handler).exit_code == 0
    r = cli("card", "artifact", "--id", "1", "--type", "questions", "--file", str(q), env=handler)
    assert r.exit_code == 0, r.output
    assert cli("card", "answer", "--id", "1", "--artifact", str(base + 3), "--question", "tri", "--option", "a").exit_code == 0
    while (run := world.sessions.get("card-1").runs[-1]).status != "done":
        world.agent.finish(run.id)
        world.sessions.sweep()
    assert "waiting for handler : redéposer « Le cadrage » (antérieur aux réponses)" in cli("card", "show", "--id", "1").output
    assert json.loads(cli("card", "awaiting", "--json").output)["cards"] == []
    assert cli("card", "artifact", "--id", "1", "--type", "framing", "--file", str(cadrage), env=handler).exit_code == 0
    assert "waiting for director : Verdict de cadrage" in cli("card", "show", "--id", "1").output


RELIRE = """
[board]
name = "Relire"
[[states]]
id = "todo"
[[types]]
id = "idea"
handler = "card-handler"
[[types.artifacts]]
id = "plan"
label = "Le plan"
[[types.artifacts]]
id = "notes"
label = "Notes"
[[types.artifacts]]
id = "screens"
label = "Captures"
form = "captures"
[[types.artifacts]]
id = "pr"
form = "link"
"""


def test_a_card_artifact_show_reads_what_was_deposited_for_every_form(world, tmp_path, cli):
    world.define("relire", RELIRE)
    cli("card", "create", "--title", "T", "--board", "relire")
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    deposit = lambda *a: cli("card", "artifact", "--id", "1", *a, env=handler)  # noqa: E731
    plan = tmp_path / "plan.md"
    plan.write_text("# Le plan\n\nDeux étapes.\n")
    deposit("--type", "plan", "--file", str(plan))
    shown = cli("card", "artifact", "--id", "1", "--type", "plan", "--show")
    assert shown.exit_code == 0 and shown.output == "# Le plan\n\nDeux étapes.\n"
    one, two = tmp_path / "a.md", tmp_path / "b.md"
    one.write_text("un\n")
    two.write_text("deux\n")
    deposit("--type", "notes", "--file", str(one), "--file", str(two))
    assert cli("card", "artifact", "--id", "1", "--type", "notes", "--show").output == "== a.md ==\nun\n== b.md ==\ndeux\n"
    deposit("--type", "pr", "--url", "https://github.com/acme/p/pull/3")
    assert cli("card", "artifact", "--id", "1", "--type", "pr", "--show").output.strip() == "https://github.com/acme/p/pull/3"
    manifest, png = tmp_path / "m.toml", tmp_path / "a.png"
    manifest.write_text("commit = 'abc1234'\n[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'after'\n")
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    deposit("--type", "screens", "--file", str(manifest), "--file", str(png))
    kept = cli("card", "artifact", "--id", "1", "--type", "screens", "--show").output.strip()
    assert kept.endswith("a.png") and "/" in kept
    assert json.loads(cli("card", "artifact", "--id", "1", "--type", "plan", "--show", "--json").output)["files"][0]["name"] == "plan.md"


def test_a_card_artifact_show_reads_a_version_by_its_number(world, tmp_path, cli):
    world.define(
        "relire",
        RELIRE.replace('[[states]]\nid = "todo"\n', '[[states]]\nid = "todo"\n[[states]]\nid = "done"\nwhen = { decision = "plan" }\n')
        + '[[types.decisions]]\nid = "plan"\non = ["plan"]\noptions = [{ id = "go", label = "Go", green = true }]\n',
    )
    cli("card", "create", "--title", "T", "--board", "relire")
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    plan = tmp_path / "plan.md"
    plan.write_text("premier\n")
    cli("card", "artifact", "--id", "1", "--type", "plan", "--file", str(plan), env=handler)
    world.cards.write("1", Decide(seen=seen_of(world.cards, "1"), decision="plan", option="go"), DIRECTOR)
    plan.write_text("second\n")
    cli("card", "artifact", "--id", "1", "--type", "plan", "--file", str(plan), env=handler)
    show = lambda *a: cli("card", "artifact", "--id", "1", "--type", "plan", *a)  # noqa: E731
    assert show("--show", "--version", "1").output == "premier\n"
    assert show("--show").output == "second\n"
    assert show("--show", "--version", "9").exit_code == 1
    assert show("--version", "1").exit_code == 2


def test_a_card_artifact_show_is_refused_with_a_file_a_link_or_nothing_to_read(world, tmp_path, cli):
    world.define("relire", RELIRE)
    cli("card", "create", "--title", "T", "--board", "relire")
    f = tmp_path / "n.md"
    f.write_text("x")
    assert cli("card", "artifact", "--id", "1", "--type", "notes", "--show", "--file", str(f)).exit_code == 2
    assert cli("card", "artifact", "--id", "1", "--type", "pr", "--show", "--url", "https://github.com/acme/p/pull/3").exit_code == 2
    assert cli("card", "artifact", "--id", "1", "--type", "notes", "--show").exit_code == 1
    assert cli("card", "artifact", "--id", "1", "--show").exit_code == 2


DAG = """
[board]
name = "Dag"
[[states]]
id = "todo"
[[types]]
id = "idea"
handler = "card-handler"
[[types.artifacts]]
id = "plan"
label = "Le DAG"
form = "dag"
[[types.artifacts]]
id = "notes"
label = "Notes"
[[types.artifacts]]
id = "screens"
label = "Captures"
form = "captures"
[[types.artifacts]]
id = "pr"
form = "link"
"""
BOX = "[[nodes.questions]]\nid = '{}'\ntext = '{}'\ncontext = 'Ce qui est demandé.'\noptions = [{{id='x', label='X'}}, {{id='y', label='Y'}}]\n"
PLAN = (
    "[[nodes]]\nid = 'a'\nlabel = 'Périmètre'\nneeds = []\n"
    + BOX.format("q1", "Quelle cible ?")
    + "[[nodes]]\nid = 'b'\nlabel = 'Données'\nneeds = ['a']\n"
    + BOX.format("q2", "Quel stockage ?")
    + "[[nodes]]\nid = 'c'\nlabel = 'API'\nneeds = ['a', 'b']\n"
)


def test_show_gives_a_dag_box_by_box_with_its_state_its_needs_and_its_questions(world, tmp_path, cli):
    world.define("dag", DAG)
    cli("card", "create", "--title", "T", "--board", "dag")
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    f = tmp_path / "plan.toml"
    f.write_text(PLAN)
    assert cli("card", "artifact", "--id", "1", "--type", "plan", "--file", str(f), env=handler).exit_code == 0
    f.write_text(PLAN.replace("Périmètre", "Cadre"))
    assert cli("card", "artifact", "--id", "1", "--type", "plan", "--file", str(f), env=handler).exit_code == 0
    out = cli("card", "show", "--id", "1").output.splitlines()
    first, second = [i for i, line in enumerate(out) if line.startswith("artifact ")]
    assert out[second + 1 : second + 7] == [
        "  boxes 3: dashed 1, blocked 1, ready 1, done 0, reopened 0",
        "  box a « Cadre »  ready  needs -",
        "    question q1  Quelle cible ?  [x, y]  open",
        "  box b « Données »  blocked  needs a",
        "    question q2  Quel stockage ?  [x, y]  open",
        "  box c « API »  dashed  needs a, b",
    ]
    assert not any(line.startswith("  box") for line in out[first:second])
    shown = cli("card", "artifact", "--id", "1", "--type", "plan", "--show")
    assert shown.exit_code == 0 and shown.output.rstrip("\n") == PLAN.replace("Périmètre", "Cadre").rstrip("\n")


def test_a_box_of_a_dag_is_commented_with_box(world, tmp_path, cli):
    world.define("dag", DAG)
    cli("card", "create", "--title", "T", "--board", "dag")
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    f = tmp_path / "plan.toml"
    f.write_text(PLAN)
    n = str(world.cards.deposits.deposit("1", "plan", [f], Caller("session", handler["DEBUSSY_SESSION_ID"]))[0].id)
    r = cli("card", "comment", "--id", "1", "--artifact", n, "--box", "b", "Pense", "au", "cache.")
    assert r.exit_code == 0 and "boîte `b` « Données »" in r.output and "Pense au cache." in r.output
    assert cli("card", "comment", "--id", "1", "--artifact", n, "--box", "zz", "x").exit_code == 2
    batch = tmp_path / "batch.json"
    batch.write_text(f'[{{"artifact": {n}, "box": "a", "text": "un"}}, {{"artifact": {n}, "box": "b", "text": "deux"}}]')
    assert cli("card", "comment", "--id", "1", "--batch", str(batch)).output.startswith("commented 2:")


def measure_block(output: str) -> tuple[str, list[str]]:
    """What `card show` says of the measure: its header (the rest of the `measure:` line) and the lines under it."""
    lines = output.splitlines()
    i = next(n for n, line in enumerate(lines) if line.startswith("measure:"))
    rest = [] if lines[i].endswith("not measured yet") else lines[i + 1 :]
    return lines[i], [line for line in rest if line.startswith("  ")]


def test_show_says_a_card_never_measured_is_not_measured_yet_and_no_metric_absent(world, cli):
    cli("card", "create", "--title", "Une")
    out = cli("card", "show", "--id", "1").output
    assert "measure: not measured yet" in out.splitlines() and "absent" not in out


def test_show_tells_a_structure_that_did_not_move_unchanged(world, cli):
    cli("card", "create", "--title", "Une")
    world.cards.write("1", Measure(tree_of(card_branch(world, 1)), report='{"structure.deps": 0, "structure.edges": 0}'))
    _, block = measure_block(cli("card", "show", "--id", "1").output)
    assert block[-1].split() == ["structure", "unchanged", "card:", "unchanged", "repo:", "absent"]


def test_show_tells_what_the_measure_gives_and_absent_for_the_rest(world, cli):
    cli("card", "create", "--title", "Une")
    world.cards.write("1", Measure(tree_of(card_branch(world, 1))))
    _, block = measure_block(cli("card", "show", "--id", "1").output)
    assert block[0].split() == [
        "lines",
        "2",
        "card:",
        "source_added",
        "3",
        "source_removed",
        "1",
        "test_added",
        "0",
        "test_removed",
        "0",
        "repo:",
        "source",
        "5",
        "test",
        "0",
        "ratio",
        "0.0",
    ]
    assert block[1].split() == ["concentration", "0", "card:", "source_grown", "0", "repo:", "source_p95", "3", "source_top5", "0.6"]
    assert block[2].endswith("card: absent  repo: absent")


def test_show_heads_each_metric_with_its_figure_or_absent_unchanged_or_zero(world, cli):
    cli("card", "create", "--title", "Une")
    tree = tree_of(card_branch(world, 1))
    report = '{"coverage.patch_covered": 0, "coverage.patch_total": 0, "complexity.python": 4}'
    world.cards.write("1", Measure(tree, report=report, suite="fast"))
    _, block = measure_block(cli("card", "show", "--id", "1").output)
    head = {line.split()[0]: line.split(" card:")[0].split(None, 1)[1].strip() for line in block}
    assert head == {
        "lines": "2",
        "concentration": "0",
        "hotspots": "absent (no reference)",
        "coverage": "absent (no patch line)",
        "tests": "absent (no reference)",
        "complexity": "absent (no reference)",
        "debts": "absent (no reference)",
        "structure": "absent",
    }
    fast = '{"complexity.python": 4}'
    world.cards.write("1", Measure(tree, report=fast, suite="fast"))
    _, block = measure_block(cli("card", "show", "--id", "1").output)
    assert next(x for x in block if x.split()[0] == "coverage").split(" card:")[0].split(None, 1)[1].strip() == "absent (fast suite)"
    world.cards.write("1", Measure(tree, report="nope"))
    _, block = measure_block(cli("card", "show", "--id", "1").output)
    assert next(x for x in block if x.split()[0] == "coverage").split(" card:")[0].split(None, 1)[1].strip() == "absent (unreadable report)"


def test_show_and_awaiting_say_why_an_handler_was_stopped_for_a_missing_tool(world, cli):
    world.define(
        "act",
        '[board]\nname = "Act"\n[[types]]\nid = "idea"\nhandler = "card-handler"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n',
    )
    world.terms_of = lambda owner, role: LaunchTerms(at=0.7, expects=("Bash",))
    cli("card", "create", "--title", "Sans Bash", "--board", "act")
    world.agent.init(world.sessions.get("card-1").runs[-1].id, model="opus", tools=("Read",))
    world.sessions.sweep()

    assert "failure outils manquants : Bash" in cli("card", "show", "--id", "1").output
    out = cli("card", "awaiting").output
    assert "failed since" in out and "outils manquants : Bash" in out and out.splitlines()[-1] == "-- 1 card(s) await the Director"


def test_relieve_hands_a_card_to_a_new_handler_and_says_so_in_the_journal(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    assert cli("card", "relieve", "--id", "1", "--reason", "new agent").exit_code == 3
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    r = cli("card", "relieve", "--id", "1", "--reason", "new agent")
    assert r.exit_code == 0 and r.output.strip().startswith("relieved card-1")
    assert "relieved" in cli("card", "show", "--id", "1").output and "new agent" in cli("card", "show", "--id", "1").output
    assert cli("card", "relieve").exit_code == 2 and cli("card", "relieve", "--id", "9").exit_code == 1


def test_merge_runs_the_recipe_of_the_pull_request_and_says_what_the_forge_says(world, cli, tmp_path):
    c, a = card_to_merge(world, tmp_path, "touch MARK; echo done")
    r = cli("card", "merge", "--id", c, "--pull", str(a))
    assert r.exit_code == 0 and r.output.strip() == "merged #18 (exit 0)"
    assert "fusionnée" in cli("card", "show", "--id", c).output
    assert cli("card", "merge", "--id", c, "--pull", str(a)).exit_code == 3


def test_merge_that_leaves_the_pull_request_open_says_why_on_stderr_and_exits_1(world, cli, tmp_path):
    c, a = card_to_merge(world, tmp_path, "echo conflict >&2; exit 3")
    r = cli("card", "merge", "--id", c, "--pull", str(a))
    assert r.exit_code == 1 and "MERGE: #18 not merged (failed, exit 3, forge: open)" in r.output and "conflict" in r.output
    assert cli("card", "merge", "--id", c).exit_code == 2


TARGETED = """
[board]
name = "Cibles"
[[types]]
id = "work"
label = "Travail"
handler = "card-handler"
[[states]]
id = "build"
label = "Construction"
[[states]]
id = "done"
end = "success"
[targets]
cost = { work = 2.0 }
lead = { work = "1h" }
stay = { build = "15m" }
"""


def test_show_says_each_target_that_applies_beside_its_value_and_whether_it_is_over(world, cli):
    world.define("cibles", TARGETED)
    world.at = "2026-11-20T10:00:00Z"
    cli("card", "create", "--title", "Le tableau", "--board", "cibles")
    world.agent.finish(world.sessions.get("card-1").runs[0].id, cost=1.0)
    world.sessions.sweep()
    world.at = "2026-11-20T11:30:00Z"
    line = next(x for x in cli("card", "show", "--id", "1").output.splitlines() if x.startswith("targets"))
    assert line == "targets  cost $1.00 / $2.00  lead 1h30 / 1h00 over  stay Construction 1h30 / 15m over"
    got = json.loads(cli("card", "show", "--id", "1", "--json").output)["targets"]
    assert [(g["measure"], g["value"], g["over"]) for g in got] == [("cost", 1.0, False), ("lead", 5400, True), ("stay", 5400, True)]


def test_show_says_nothing_of_targets_on_a_board_that_sets_none(world, cli):
    world.add_board("self", "draft")
    cli("card", "create", "--title", "Le tableau", "--board", "self")
    assert "targets" not in cli("card", "show", "--id", "1").output


def test_stats_tells_each_type_with_a_target_its_medians_beside_them(world, cli):
    world.define("cibles", TARGETED)
    world.at = "2026-11-20T10:00:00Z"
    cli("card", "create", "--title", "Le tableau", "--board", "cibles")
    assert "type work" in cli("card", "stats", "--board", "cibles").output
    world.agent.finish(world.sessions.get("card-1").runs[0].id, cost=3.0)
    world.sessions.sweep()
    world.at = "2026-11-20T10:30:00Z"
    cli("card", "state", "--id", "1", "--to", "done")
    out = cli("card", "stats", "--board", "cibles").output
    assert "type work  1 card(s)  cost $3.00 (target $2.00)  lead 30m (target 1h00)" in out
    stats = json.loads(cli("card", "stats", "--board", "cibles", "--json").output)
    assert [(t["type"], t["cost"]["median"], t["lead"]["median"]) for t in stats["by_type"]] == [("work", 3.0, 1800)]


def test_stats_of_a_board_without_targets_has_no_type_line(world, cli):
    world.define("auto", AUTO)
    assert "type " not in cli("card", "stats", "--board", "auto").output


def test_relations_adds_the_artifacts_a_party_deposited_with_their_version_to_its_line(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    handler = {"DEBUSSY_SESSION_ID": world.cards.get("1").handler.id}
    cli("card", "artifact", "--id", "1", "--type", "pr", "--url", "https://github.com/acme/produit/pull/12", "--title", "PR", env=handler)
    cli(
        "card",
        "artifact",
        "--id",
        "1",
        "--type",
        "pr",
        "--url",
        "https://github.com/acme/produit/pull/13",
        "--title",
        "PR bis",
        env=handler,
    )
    line = next(x for x in cli("card", "relations", "--id", "1").output.splitlines() if x.split()[1:2] == ["card-handler"])
    assert "La PR v2" in line  # two links, two versions: the rule the tab counts by
    director = next(x for x in cli("card", "relations", "--id", "1").output.splitlines() if x.split()[1:2] == ["Directeur"])
    assert "La PR" not in director


def test_relations_counts_the_missions_of_a_party_and_instruments_accepts_the_key_of_any_of_them(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    me = world.sessions.get("card-1").session.id
    key = world.assignments.owned_by(["card:1"])["card:1"].assignments[0].key
    for name in ("dev-1", "dev-2"):
        world.assignments.tell(AssignmentTell(name=name, text="Fais-le.", birth=Birth(role="developer", owner=key)), Caller("session", me))
    out = cli("card", "relations", "--id", "1").output.splitlines()
    assert [x.split()[1] for x in out[1:]] == ["Directeur", "card-handler", "developer"]
    assert "2 missions" in out[3] and "missions" not in out[2]
    newer = world.assignments.get("dev-2").assignment.key
    got = json.loads(cli("card", "instruments", "--id", "1", "--party", newer, "--json").output)
    assert got["party_name"] == "dev-1"


def test_relations_says_off_handler_on_the_line_of_a_party_that_wrote_outside_only_when_it_did(world, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    handler = world.cards.get("1").handler.id
    before = cli("card", "relations", "--id", "1").output
    assert "off-handler" not in before
    world.sessions.tell(Tell(name="steward-x", text="Un steward.", start=Start(cwd="/w")), Caller("director", ""))
    world.sessions.tell(Tell(name="steward-x", text="Une question."), Caller("session", handler))
    world.sessions.tell(Tell(name="steward-x", text="Une autre."), Caller("session", handler))
    out = cli("card", "relations", "--id", "1").output.splitlines()
    assert "2 off-handler" in next(x for x in out if x.split()[1:2] == ["card-handler"])
    assert not any("off-handler" in x for x in out if x.split()[1:2] != ["card-handler"])
    assert [m["lateral"] for m in json.loads(cli("card", "relations", "--id", "1", "--json").output)["messages"] if m["kind"] == "message"][
        -2:
    ] == [True, True]


STEWARDED = """
[board]
name = "Steward"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "landing"
steward = "lander"
"""


def test_relations_shows_a_steward_with_its_post_state_runs_and_cost_and_no_off_handler(world, cli):
    world.define("steward", STEWARDED)
    world.at = "2026-11-08T10:00:00Z"
    cli("card", "create", "--title", "T", "--board", "steward")
    world.cards.set("1", Change.to_state("landing"))
    world.cards.sweep()
    handler = world.cards.get("1").handler.id
    post = world.assignments.get("stage-steward-landing").assignment
    steward = post.current.id
    world.sessions.tell(Tell(name="card-1", text="Prêt ?"), Caller("session", steward))
    world.sessions.tell(Tell(name=post.name, text="Oui."), Caller("session", handler))
    world.at = "2026-11-08T10:05:00Z"
    world.agent.finish(world.sessions.get(steward).runs[-1].id, cost=0.41)
    world.sessions.sweep()
    out = cli("card", "relations", "--id", "1").output.splitlines()
    [line] = [x for x in out if "steward ·" in x]
    assert "lander · lander  steward · landing  running  2 run(s)  $0.41 + board" in line  # its second run is on, unpriced: counted apart
    assert not any("off-handler" in x for x in out)
    got = json.loads(cli("card", "relations", "--id", "1", "--json").output)
    assert [p["kind"] for p in got["parties"]] == ["director", "assignment", "steward"]


def test_instruments_tell_a_stewards_tools_and_its_shared_runs_on_the_board(world, cli):
    world.define("steward", STEWARDED)
    world.at = "2026-11-08T10:00:00Z"
    cli("card", "create", "--title", "T", "--board", "steward")
    world.cards.set("1", Change.to_state("landing"))
    world.cards.sweep()
    handler = world.cards.get("1").handler.id
    post = world.assignments.get("stage-steward-landing").assignment
    steward = post.current.id
    first = world.sessions.get(steward).runs[-1].id
    world.at = "2026-11-08T10:01:00Z"
    world.sessions.tell(Tell(name="card-1", text="Prêt ?"), Caller("session", steward))
    world.agent.call(first, "Bash", "git status")
    world.at = "2026-11-08T10:02:00Z"
    world.agent.finish(first)
    world.sessions.sweep()
    world.at = "2026-11-08T10:03:00Z"
    world.sessions.tell(Tell(name=post.name, text="Oui."), Caller("session", handler))
    world.agent.call(world.sessions.get(steward).runs[-1].id, "Bash", "ls")
    world.at = "2026-11-08T10:04:00Z"
    other = world.sessions.tell(Tell(name="ailleurs", text="x", start=Start(cwd="/w")), Caller("director", "")).session
    world.sessions.tell(Tell(name=other, text="Salut."), Caller("session", steward))
    out = cli("card", "instruments", "--id", "1", "--party", "lander").output.splitlines()
    assert out == ["card 1  lander", "Bash 1 : git 1", "no skill", "(+ 1 run(s) on the board)"]
    got = json.loads(cli("card", "instruments", "--id", "1", "--party", "lander", "--json").output)
    assert (got["board_runs"], got["servers_of_board"]) == (1, True)


SERVED = """
[board]
name = "Serveur"

[[states]]
id = "draft"

[[types]]
id = "card"

[[types.artifacts]]
id = "app"
label = "L'application"
form = "server"
recipe = "serve"

[[recipes]]
id = "serve"
run = "python3 -m http.server {port} --bind 127.0.0.1"

[[types.artifacts]]
id = "notes"
label = "Les notes"
"""


def test_a_server_is_deposited_with_a_commit_and_a_path_and_no_file_or_address(world, tmp_path, cli):
    """ADR 0097: the agent says "ready to look at, at this commit"; there is no command that launches a server."""
    world.define("served", SERVED)
    cli("card", "create", "--title", "T", "--board", "served")
    deposit = lambda *a: cli("card", "artifact", "--id", "1", "--type", "app", *a)  # noqa: E731
    r = deposit("--commit", "0123abc", "--path", "/panier")
    assert r.exit_code == 0 and "deposited" in r.output and "app" in r.output
    assert world.cards.servers.read("1", "app").commit == "0123abc" and world.cards.servers.read("1", "app").path == "/panier"
    assert json.loads(deposit("--commit", "0123abd", "--json").output)["path"] == ""
    f = tmp_path / "x.html"
    f.write_text("x")
    assert deposit("--commit", "0123abc", "--file", str(f)).exit_code == 2
    assert deposit("--commit", "0123abc", "--url", "https://x.org").exit_code == 2
    assert deposit("--file", str(f)).exit_code == 2
    assert deposit("--path", "/x").exit_code == 2
    assert deposit("--commit", "a b").exit_code == 2
    assert cli("card", "artifact", "--id", "1", "--type", "notes", "--file", str(f), "--commit", "abc1234").exit_code == 2
    assert cli("card", "artifact", "--id", "1", "--type", "app", "--show", "--commit", "abc1234").exit_code == 2
    assert cli("card", "serve", "--id", "1", "--type", "app").exit_code == 2  # no such command: only the Director launches, in the console


def test_card_comment_takes_a_zone_and_refuses_a_malformed_one(world, tmp_path, cli):
    world.define(
        "auto",
        AUTO.replace(
            '[[types.artifacts]]\nid = "demo"', '[[types.artifacts]]\nid = "screens"\nform = "captures"\n[[types.artifacts]]\nid = "demo"'
        ),
    )
    cli("card", "create", "--title", "T", "--board", "auto")
    a = first(world) + 2
    plan, png = tmp_path / "plan.toml", tmp_path / "a.png"
    plan.write_text("commit = 'abc1234'\n[[shots]]\nfile = 'a.png'\nkey = 'home'\ndescription = 'Accueil'\nside = 'after'\n")
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    cli("card", "artifact", "--id", "1", "--type", "screens", "--file", str(plan), "--file", str(png))
    r = cli("card", "comment", "--id", "1", "--artifact", str(a), "--zone", "0.34,0.12,0.24,0.08", "Le", "bouton", "déborde.")
    assert r.exit_code == 0 and "zone 34–58 % × 12–20 %" in r.output  # noqa: RUF001
    assert cli("card", "comment", "--id", "1", "--artifact", str(a), "--zone", "0.5,0.5,0.6,0.1", "x").exit_code == 2
    assert cli("card", "comment", "--id", "1", "--artifact", str(a), "--zone", "a,b", "x").exit_code == 2
    assert cli("card", "comment", "--id", "1", "--artifact", str(a), "--zone", "0.1,0.1,0,0", "--mark", "conform", "x").exit_code == 2
    batch = tmp_path / "batch.json"
    batch.write_text(
        f'[{{"artifact": {a}, "zone": {{"x": 0.1, "y": 0.2, "w": 0, "h": 0}}, "text": "Ici"}}, {{"artifact": {a}, "zone": "0.5,0.5,0.1,0.1", "text": "Là"}}]'
    )
    r = cli("card", "comment", "--id", "1", "--batch", str(batch))
    assert r.exit_code == 0 and "point 10 % × 20 %" in r.output and "zone 50–60 % × 50–60 %" in r.output  # noqa: RUF001
    batch.write_text(f'[{{"artifact": {a}, "zone": "2,2,2,2", "text": "x"}}]')
    assert cli("card", "comment", "--id", "1", "--batch", str(batch)).exit_code == 2
    assert "--zone" in cli("card", "comment", "--help").output


@pytest.mark.proves("460:C5")
def test_card_comment_takes_a_zone_on_a_prototype_and_refuses_one_on_a_text(world, tmp_path, cli):
    world.define(
        "auto",
        AUTO.replace(
            '[[types.artifacts]]\nid = "demo"', '[[types.artifacts]]\nid = "proto"\nform = "prototype"\n[[types.artifacts]]\nid = "demo"'
        ),
    )
    cli("card", "create", "--title", "T", "--board", "auto")
    page, text = tmp_path / "maquette.html", tmp_path / "n.md"
    page.write_text("<html><body>x</body></html>")
    text.write_text("a\n")
    cli("card", "artifact", "--id", "1", "--type", "proto", "--file", str(page))
    cli("card", "artifact", "--id", "1", "--type", "demo", "--file", str(text))
    a = first(world) + 2
    r = cli("card", "comment", "--id", "1", "--artifact", str(a), "--zone", "0.34,0.12,0.24,0.08", "Le", "bouton", "déborde.")
    assert r.exit_code == 0 and "(v1), zone 34–58 %" in r.output  # noqa: RUF001
    assert cli("card", "comment", "--id", "1", "--artifact", str(a + 1), "--zone", "0.1,0.1,0.1,0.1", "x").exit_code == 2


def test_card_branch_writes_the_line_and_prints_the_pair_its_source_and_what_is_missing(world, cli):
    world.define("ask", ASK)
    cli("card", "create", "--title", "T", "--board", "ask")
    card_branch(world, "1")
    r = cli("card", "branch", "--id", "1", "--head", "card-1-sujet", "--base", "main")
    assert r.exit_code == 0 and r.output.strip() == "branch 1 product: origin/main ← card-1-sujet (declared)"
    assert "main ← card-1-sujet" in cli("card", "show", "--id", "1").output
    r = cli("card", "branch", "--id", "1", "--head", "fix/later", "--base", "nope")
    first_line, second = r.output.splitlines()
    assert r.exit_code == 0 and first_line == "branch 1 product: nope ← fix/later (declared)"
    assert second.startswith("  base missing: nope (looked: refs/remotes/origin/nope, refs/heads/nope")
    shown = json.loads(cli("card", "branch", "--id", "1", "--head", "card-1-sujet", "--json").output)
    assert (shown["line"]["kind"], shown["source"]["head"], shown["source"]["source"]) == ("branch", "card-1-sujet", "declared")


def test_card_branch_refuses_an_unknown_repository_a_bad_name_or_no_id(world, cli):
    world.define("ask", ASK)
    cli("card", "create", "--title", "T", "--board", "ask")
    assert cli("card", "branch", "--id", "1", "--repository", "nope", "--head", "x").exit_code == 2
    assert cli("card", "branch", "--id", "1", "--head", "a b").exit_code == 2
    assert cli("card", "branch", "--head", "x").exit_code == 2


OWN = '[board]\nname = "Auto-amélioration"\nself = true\n[[types]]\nid = "work"\nhandler = "card-handler"\n[[states]]\nid = "framing"\n[[states]]\nid = "done"\nend = "success"\n'


def test_a_request_prints_its_number_and_refuses_without_an_own_board_or_with_a_bad_origin(world, cli):
    world.add_board("garden", "todo")
    r = cli("card", "request", "Un filtre sur la liste", "--from", "board:garden")
    assert r.exit_code == 3 and "NO_SELF_BOARD" in r.output + (r.stderr or "")
    world.define("own", OWN)
    r = cli("card", "request", "Un filtre sur la liste", "--from", "board:garden")
    assert r.exit_code == 0 and r.output.strip() == "requested 1 « Un filtre sur la liste » on own"
    card = world.cards.get("1").card
    assert (card.board, card.asked_from, card.brief) == ("own", "board:garden", "Un filtre sur la liste")
    assert cli("card", "request", "Sans origine").exit_code == 0 and world.cards.get("2").card.asked_from == "instance"
    assert "asked from board:garden" in cli("card", "show", "--id", "1").output
    assert cli("card", "request", "Mal placée", "--from", "nowhere").exit_code == 2
    assert cli("card", "request", "Inconnue", "--from", "board:ghost").exit_code == 1
    assert cli("card", "request").exit_code == 2
    assert json.loads(cli("card", "request", "En json", "--from", "instance", "--json").output)["card"]["id"] == 3


def test_the_cards_are_listed_by_origin_and_openness(world, cli):
    world.add_board("garden", "todo")
    world.define("own", OWN)
    cli("card", "request", "Un", "--from", "board:garden")
    cli("card", "request", "Deux", "--from", "board:garden")
    cli("card", "request", "Trois", "--from", "instance")
    world.cards.set("2", Change.to_state("done"))
    listed = lambda *a: [x["id"] for x in json.loads(cli("card", "list", *a, "--json").output)["cards"]]  # noqa: E731
    assert listed("--from", "board:garden") == [2, 1] and listed("--from", "board:garden", "--open") == [1]
    assert listed("--from", "instance") == [3] and listed("--open") == [3, 1]
    assert cli("card", "list", "--from", "nowhere").exit_code == 2


def steward_party(**kw):
    return SimpleNamespace(
        **{"kind": "steward", "cost_usd": 0.0, "board_runs": 0, "runs": [1, 2], "post": "stage:landing", "post_name": "Atterrissage", **kw}
    )


def test_a_steward_s_cost_follows_the_console_s_rule_whatever_its_amount():
    assert party_cost(steward_party(cost_usd=0.0, board_runs=1)) == "$0.00 + board"
    assert party_cost(steward_party(cost_usd=0.0, board_runs=2)) == "board"
    assert party_cost(steward_party(cost_usd=0.41, board_runs=1)) == "$0.41 + board"
    assert party_cost(steward_party(cost_usd=0.41)) == "$0.41"
    assert party_cost(steward_party(kind="assignment", cost_usd=0.0, board_runs=1)) == "$0.00"


def test_a_steward_s_post_is_named_by_its_state_s_label_as_the_console_does():
    assert party_post(steward_party()) == "steward · Atterrissage"
    assert party_post(steward_party(post_name="")) == "steward · landing"
    assert party_post(steward_party(post="watch", post_name="")) == "steward · task"
    assert party_post(steward_party(kind="assignment")) == ""


def test_with_several_logins_the_terminal_signs_no_one_of_them(world, cli, tmp_path):
    directors = Directors(tmp_path / "runtime")
    directors.found("alice", "Alice", "un mot de passe")
    directors.invite("bob")
    cli("card", "create", "--title", "Une")
    directors.welcome(directors.invite("bob"), "un autre mot de passe")
    cli("card", "create", "--title", "Deux")
    assert [world.cards.get(n).card.requester for n in ("1", "2")] == ["director:alice", "director"]


def test_show_heads_the_measure_with_when_the_commit_the_suite_and_the_reference(world, cli):
    cli("card", "create", "--title", "Une")
    repo = card_branch(world, 1)
    tree = tree_of(repo)
    world.at = "2026-11-30T13:06:12Z"
    world.cards.write("1", Measure(tree, suite="fast"))
    head, block = measure_block(cli("card", "show", "--id", "1").output)
    assert head == f"measure: measured 2026-11-30T13:06:12Z \u00b7 {tree.commit[:7]} \u00b7 fast suite \u00b7 no reference"
    assert len(block) == 8
    (repo / "a.py").write_text("one\n")
    world.cards.write("1", Measure(tree_of(repo), suite="fast"))
    assert f"{tree.commit[:7]}, uncommitted \u00b7 fast suite" in measure_block(cli("card", "show", "--id", "1").output)[0]


def test_show_says_reference_and_suite_not_recorded_for_an_older_measure(world, cli):
    cli("card", "create", "--title", "Une")
    tree = tree_of(card_branch(world, 1))
    world.cards.write("1", Measure(tree))
    [e] = [x for x in Journal(world.ledger).of("card:1") if x.kind == "measured"]
    old = {k: v for k, v in e.data.items() if k not in ("suite", "reference")}
    with world.ledger.lock, world.ledger.transaction():
        Journal(world.ledger).write(Entry("card:1", "2026-11-30T13:06:12Z", DIRECTOR, "measured", e.text, data=old, state=e.state))
    head, block = measure_block(cli("card", "show", "--id", "1").output)
    assert head.endswith("\u00b7 reference and suite not recorded") and len(block) == 8


def test_show_names_the_card_a_measure_was_compared_with():
    shown = SimpleNamespace(at="2026-11-30T13:06:12Z", commit="3f2a1c4", dirty=False, suite="full", reference=238, rows=[])
    assert measure_lines(SimpleNamespace(measure=shown))[0] == (  # type: ignore[arg-type]
        "measure: measured 2026-11-30T13:06:12Z \u00b7 3f2a1c4 \u00b7 full suite \u00b7 against card 238"
    )


USUAL_BOARD = '[board]\nname = "P"\n[[types]]\nid = "c"\n[[states]]\nid = "todo"\n[targets.usual]\nlines = { side = "high" }\ncoverage = { side = "low" }\n'


def measured_with(world, usual):
    """Card 1, measured, then the same line rewritten as a new one carrying `usual` (a line is never rewritten)."""
    world.cards.write("1", Measure(tree_of(card_branch(world, 1)), suite="fast"))
    [e] = [x for x in Journal(world.ledger).of("card:1") if x.kind == "measured"]
    data = {k: v for k, v in e.data.items() if k != "usual"}
    if usual is not None:
        data["usual"] = json.dumps(usual)
    with world.ledger.lock, world.ledger.transaction():
        Journal(world.ledger).write(Entry(e.owner, e.at, e.actor, "measured", e.text, data=data))


def test_show_says_the_usual_range_frozen_in_the_measure_and_how_much_history_is_missing(world, cli):
    world.define("plage", USUAL_BOARD)
    cli("card", "create", "--title", "Une", "--board", "plage")
    measured_with(world, {"coverage": [78.2, 91.0, 14], "lines": [None, None, 5]})
    _, block = measure_block(cli("card", "show", "--id", "1").output)
    [line] = [b for b in block if b.startswith("  usual range")]
    assert line == "  usual range   lines: insufficient history (5/8) \u00b7 coverage 78.2\u201391.0 (n 14)"


def test_show_says_no_usual_range_for_a_measure_written_before_them_or_a_board_tracking_nothing(world, cli):
    world.define("plage", USUAL_BOARD)
    cli("card", "create", "--title", "Une", "--board", "plage")
    measured_with(world, None)
    assert not [b for b in measure_block(cli("card", "show", "--id", "1").output)[1] if "usual range" in b]
    cli("card", "create", "--title", "Deux")
    world.cards.write("2", Measure(tree_of(world.folder.parent)))
    assert "usual range" not in cli("card", "show", "--id", "2").output


def finished_measured(world, n):
    """`n` cards of the board `plage`, each measured by the fast suite on a branch of its own and ended in success."""
    for i in range(n):
        made = str(world.cards.create(NewCard(title=f"C{i}", board="plage")).id)
        world.cards.write(made, Measure(tree_of(card_branch(world, made) if made == "1" else world.folder.parent), suite="fast"))
        world.cards.set(made, Change.to_state("done"))


def test_trend_says_each_tracked_figure_with_its_suite_its_band_and_its_points(world, cli):
    world.define("plage", USUAL_BOARD.replace('id = "todo"\n', 'id = "todo"\n[[states]]\nid = "done"\nend = "success"\n', 1))
    out = cli("card", "trend", "--board", "plage").output
    assert "lines (high) \u00b7 insufficient history (0/8) \u00b7 0 points, 0 counted" in out
    finished_measured(world, 5)
    out = cli("card", "trend", "--board", "plage").output
    assert "lines (high) \u00b7 fast suite \u00b7 insufficient history (5/8) \u00b7 5 points, 5 counted" in out
    finished_measured(world, 4)  # nine cards of the fast suite, `coverage` is not read in a fast measure: it has no point
    shown = json.loads(cli("card", "trend", "--board", "plage", "--json").output)["usual"]
    lines = next(u for u in shown if u["name"] == "lines")
    assert lines["suite"] == "fast" and lines["range"]["n"] == 9 and len(lines["points"]) == 9
    assert lines["points"][0].keys() == {"card", "at", "value", "counted"}
    assert next(u for u in shown if u["name"] == "coverage")["points"] == []
    assert (
        f"lines (high) \u00b7 fast suite \u00b7 {lines['range']['low']:.1f}\u2013{lines['range']['high']:.1f} (n 9) \u00b7 9 points, 9 counted"
        in (cli("card", "trend", "--board", "plage").output)
    )


def test_theme_sets_a_cards_theme_and_show_and_list_say_it(world, cli):
    world.add_board("self", "todo", "draft")
    cli("card", "create", "--title", "Idée", "--board", "self")
    assert "  theme -\n" in cli("card", "show", "--id", "1").output
    assert cli("card", "theme", "--id", "1", "--to", "La conversation").output.strip() == "theme 1 La conversation"
    assert "  theme La conversation\n" in cli("card", "show", "--id", "1").output
    assert json.loads(cli("card", "show", "--id", "1", "--json").output)["card"]["theme"] == "La conversation"
    assert [c["theme"] for c in json.loads(cli("card", "list", "--board", "self", "--json").output)["cards"]] == ["La conversation"]
    assert cli("card", "theme", "--id", "1", "--to", "x" * 41).exit_code == 2
    assert cli("card", "theme", "--id", "1", "--to", "").output.strip() == "theme 1 -"
    assert json.loads(cli("card", "list", "--board", "self", "--json").output)["cards"][0]["theme"] == ""


CONTRACT_BOARD = """
[board]
name = "Auto"
[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Cadrage"
contract = "Critères d'acceptation"
[[states]]
id = "framing"
[[states]]
id = "building"
[[states]]
id = "done"
end = "success"
"""
PROMISE = "## Critères d'acceptation\n\n- [C1: test] un\n- [C2: test, capture, structure] deux\n"


def framed(world, cli, tmp_path):
    world.define("auto", CONTRACT_BOARD)
    cli("card", "create", "--title", "T", "--board", "auto")
    f = tmp_path / "cadrage.md"
    f.write_text(PROMISE)
    assert cli("card", "artifact", "--id", "1", "--type", "framing", "--file", str(f)).exit_code == 0


def test_card_show_prints_the_contract_count_at_each_state(world, tmp_path, cli):
    framed(world, cli, tmp_path)
    line = "contract: 2 criteria · 4 proofs promised"
    for state in ("framing", "building", "done"):
        if state != "framing":
            assert cli("card", "state", "--id", "1", "--to", state).exit_code == 0
        assert any(x.startswith(line) for x in cli("card", "show", "--id", "1").output.splitlines())


@pytest.mark.proves("309:C5")
def test_card_show_prints_the_contract_tally(world, tmp_path, cli):
    framed(world, cli, tmp_path)
    assert "contract: 2 criteria · 4 proofs promised" in cli("card", "show", "--id", "1").output.splitlines()
    assert cli("card", "state", "--id", "1", "--to", "done").exit_code == 0
    assert "contract: 2 criteria · 4 proofs promised · rows: 2 without proof" in cli("card", "show", "--id", "1").output.splitlines()


@pytest.mark.proves("309:C5")
def test_the_tally_line_says_each_state_and_the_findings_off_contract():
    tally = {"verified": 5, "to_see": 1, "contested": 1, "unproven": 1, "unmeasured": 2, "promised": 3, "off": 2}
    detail = SimpleNamespace(
        contract=SimpleNamespace(criteria=1, promised=1, promise=None, tickets=0, structure={}, tally=tally, judged=True)
    )
    line = contract_line(detail)  # type: ignore[arg-type]
    assert line[0].endswith(" · rows: 5 verified, 1 to see, 1 contested, 1 without proof, 2 not measured, 3 promised · 2 off contract")
    detail.contract.judged = False  # before the validation the console hides the banner, and so does the CLI
    assert "rows:" not in contract_line(detail)[0]  # type: ignore[arg-type]


def test_card_show_says_one_criterion_and_one_proof_in_the_singular(world, tmp_path, cli):
    framed(world, cli, tmp_path)
    (tmp_path / "cadrage.md").write_text("## Critères d'acceptation\n\n- [C1: test] un\n")
    cli("card", "artifact", "--id", "1", "--type", "framing", "--file", str(tmp_path / "cadrage.md"))
    assert "contract: 1 criterion · 1 proof promised" in cli("card", "show", "--id", "1").output


def test_card_show_has_no_contract_line_before_the_framing(world, cli):
    world.define("auto", CONTRACT_BOARD)
    cli("card", "create", "--title", "T", "--board", "auto")
    assert "contract" not in cli("card", "show", "--id", "1").output
    assert json.loads(cli("card", "show", "--id", "1", "--json").output)["contract"] is None


def test_card_show_json_carries_the_grid_get_computes(world, tmp_path, cli):
    framed(world, cli, tmp_path)
    shown = json.loads(cli("card", "show", "--id", "1", "--json").output)["contract"]
    assert shown == world.cards.get("1").contract.model_dump(mode="json")
    assert shown["promised"] == 4 and [r["id"] for r in shown["rows"]] == ["C1", "C2"]


def test_a_plan_that_leaves_a_criterion_with_no_ticket_exits_2_and_names_it(world, tmp_path, cli):
    world.define(
        "auto",
        CONTRACT_BOARD.replace(
            'contract = "Critères d\'acceptation"',
            'contract = "Critères d\'acceptation"\n[[types.artifacts]]\nid = "build-plan"\nplan = true',
        ),
    )
    cli("card", "create", "--title", "T", "--board", "auto")
    f = tmp_path / "cadrage.md"
    f.write_text(PROMISE)
    assert cli("card", "artifact", "--id", "1", "--type", "framing", "--file", str(f)).exit_code == 0
    p = tmp_path / "plan.md"
    p.write_text('```toml contract\n[[tickets]]\nid = "T1"\ncriteria = ["C1"]\n```\n')
    r = cli("card", "artifact", "--id", "1", "--type", "build-plan", "--file", str(p))
    assert r.exit_code == 2
    assert "CONTRACT" in r.output and "C2 n'est porté par aucun ticket" in r.output


def test_card_show_counts_the_tickets_and_the_promise(world, tmp_path, cli):
    world.define(
        "auto",
        CONTRACT_BOARD.replace(
            'contract = "Critères d\'acceptation"',
            'contract = "Critères d\'acceptation"\n[[types.artifacts]]\nid = "build-plan"\nplan = true',
        ),
    )
    cli("card", "create", "--title", "T", "--board", "auto")
    (tmp_path / "cadrage.md").write_text(PROMISE)
    assert cli("card", "artifact", "--id", "1", "--type", "framing", "--file", str(tmp_path / "cadrage.md")).exit_code == 0
    plan = tmp_path / "plan.md"
    plan.write_text(
        '```toml contract\n[[tickets]]\nid = "T1"\ncriteria = ["C1", "C2"]\nbricks = ["card", "cli"]\n\n'
        '[[tickets]]\nid = "T2"\ncriteria = ["C2"]\nedges = ["+cli→card"]\n```\n'
    )
    assert cli("card", "artifact", "--id", "1", "--type", "build-plan", "--file", str(plan)).exit_code == 0
    line = "contract: 2 criteria · 5 proofs promised · 2 tickets · promise: 2 bricks, 1 edge, 0 interfaces"
    assert line in cli("card", "show", "--id", "1").output.splitlines()
    shown = json.loads(cli("card", "show", "--id", "1", "--json").output)["contract"]
    assert shown["tickets"] == 2 and shown["promise"] == {"bricks": 2, "edges": 1, "interfaces": 0}
    assert [r["tickets"] for r in shown["rows"]] == [["T1"], ["T1", "T2"]]


def test_card_show_counts_the_structure_cells_by_state_once_measured(world, tmp_path, cli):
    from debussy.card import journal as j
    from debussy.card import measure as ms
    from debussy.journal import Journal
    from debussy.kernel.caller import Caller

    world.define(
        "auto",
        CONTRACT_BOARD.replace(
            'contract = "Critères d\'acceptation"',
            'contract = "Critères d\'acceptation"\n[[types.artifacts]]\nid = "build-plan"\nplan = true',
        ),
    )
    cli("card", "create", "--title", "T", "--board", "auto")
    (tmp_path / "cadrage.md").write_text(PROMISE)
    cli("card", "artifact", "--id", "1", "--type", "framing", "--file", str(tmp_path / "cadrage.md"))
    (tmp_path / "plan.md").write_text('```toml contract\n[[tickets]]\nid = "T1"\ncriteria = ["C1", "C2"]\nbricks = ["card"]\n```\n')
    cli("card", "artifact", "--id", "1", "--type", "build-plan", "--file", str(tmp_path / "plan.md"))
    assert "structure:" not in cli("card", "show", "--id", "1").output
    zeros = dict.fromkeys(ms.KINDS, 0)
    structure = ms.Structure(unmeasured={}, bricks={"card": ("a.py",)}, edges=ms.Moved(), names=ms.Moved())
    m = ms.Measure(commit="abc", dirty=False, base="main", files=(), lines=zeros, added=zeros, removed=zeros, structure=structure)
    with world.ledger.lock, world.ledger.transaction():
        Journal(world.ledger).write(j.measured(1, "2026-12-02T10:00:00Z", Caller("director", "x"), m, "framing"))
    assert "· structure: 2 verified" in cli("card", "show", "--id", "1").output


TUNABLE = """
[board]
name = "Missions"

[[types]]
id = "work"
handler = { agents = "lead", tunable = true }

[[types]]
id = "plain"
handler = "lead"

[[states]]
id = "build"
"""


def test_the_flags_of_a_tuning_make_a_card_that_says_it_and_a_type_that_does_not_expose_it_is_refused_with_exit_2(world, cli):
    world.define("ms", TUNABLE)
    made = cli("card", "create", "--title", "Légère", "--board", "ms", "--model", "sonnet", "--effort", "low")
    assert made.exit_code == 0
    assert "tuning model sonnet  effort low" in cli("card", "show", "--id", "1").output
    assert cli("card", "create", "--title", "Libre", "--board", "ms").exit_code == 0
    assert "tuning agent defaults" in cli("card", "show", "--id", "2").output
    assert "tuning" not in cli("card", "show", "--id", "1").output.replace("tuning model sonnet  effort low", "")
    refused = cli("card", "create", "--title", "Non", "--board", "ms", "--type", "plain", "--model", "opus")
    assert refused.exit_code == 2 and "NOT_TUNABLE" in refused.output + str(refused.stderr)
    assert world.cards.list(board="ms").total == 2
    assert cli("card", "create", "--title", "Fort", "--board", "ms", "--effort", "enorme").exit_code == 2


def test_the_help_of_the_tuning_flags_names_no_harness(cli):
    text = cli("card", "create", "--help").output
    assert "--harness" in text and "--model" in text and "--effort" in text
    assert "claude" not in text.lower() and "vibe" not in text.lower()


PULL = "https://github.com/acme/produit/pull/42"


def pull(**kw):
    return Pull(
        **{"state": "open", "title": "Reprendre le tableau", "head": "equipe/tableau", "base": "main", "body": "Le contexte.", **kw}
    )


@pytest.mark.proves("442:C1")
def test_card_arm_pull_prints_the_card_armed(world, cli):
    world.define("p", ISSUES)
    world.on_pulls[PULL] = pull()
    r = cli("card", "arm", "--board", "p", "--pull", "#42", "--brief", "Reprends-la.")
    assert r.exit_code == 0 and r.output.strip() == "armed 1 « Reprendre le tableau » from acme/produit#42"
    assert json.loads(cli("card", "show", "--id", "1", "--json").output)["card"]["brief"] == "Le contexte.\n\nReprends-la."


@pytest.mark.proves("442:C2")
def test_card_show_says_the_pull_request_and_its_address(world, cli):
    world.define("p", ISSUES)
    world.on_pulls[PULL] = pull()
    cli("card", "arm", "--board", "p", "--pull", PULL)
    assert f"resumes acme/produit#42  {PULL}" in cli("card", "show", "--id", "1").output


def test_card_arm_with_a_pull_refuses_a_group_and_with_an_issue_keeps_its_brief(world, cli):
    world.define("p", ISSUES)
    world.boards.issue_groups.set("p", GroupIssues(id="backlog", label="À cadrer", assignee=""))
    world.on_github["acme/produit"] = [Issue(12, "Le tableau", body="Une page.")]
    r = cli("card", "arm", "--board", "p", "--pull", "42", "--group", "backlog")
    assert r.exit_code == 2 and "ARM" in r.output
    assert cli("card", "arm", "--board", "p", "--issue", "12", "--brief", "Vite.").exit_code == 0
    assert json.loads(cli("card", "show", "--id", "1", "--json").output)["card"]["brief"] == "Une page.\n\nVite."


@pytest.mark.proves("442:C5")
def test_card_arm_with_pull_and_issue_is_invalid(world, cli):
    world.define("p", ISSUES)
    r = cli("card", "arm", "--board", "p", "--pull", "42", "--issue", "12")
    assert r.exit_code == 2 and "ARM" in r.output


@pytest.mark.proves("442:C6")
@pytest.mark.parametrize(
    ("typed", "state", "exit_code", "code"),
    [("acme/autre#42", {}, 2, "REPOSITORY"), ("quarante", {}, 2, "PULL"), ("43", {}, 1, "PULL"), ("42", {"cross": True}, 3, "FORK"),
     ("42", {"state": "closed"}, 3, "CLOSED"), ("42", {"state": "merged"}, 3, "MERGED")],
)  # fmt: skip
def test_card_arm_pull_refusals_exit_with_their_kind(world, cli, typed, state, exit_code, code):
    world.define("p", ISSUES)
    world.on_pulls[PULL] = pull(**state)
    r = cli("card", "arm", "--board", "p", "--pull", typed)
    assert r.exit_code == exit_code and code in r.output
    if code == "FORK":
        assert cli("card", "show", "--id", "1").exit_code == 1


@pytest.mark.proves("442:C8")
def test_card_pulls_lists_a_pull_group_with_its_cards(world, cli):
    world.define("p", ISSUES)
    world.boards.issue_groups.set("p", GroupIssues(id="remises", label="Remises", kind="pulls", labels=["remise"]))
    for n, cross in ((7, False), (8, True)):
        url = f"https://github.com/acme/produit/pull/{n}"
        world.on_pulls[url] = Pull("open", f"PR {n}", "equipe/x", "main", n, url, cross=cross)
        world.pull_labels[url] = ("remise",)
    assert cli("card", "arm", "--board", "p", "--pull", "7").exit_code == 0
    out = cli("card", "pulls", "--board", "p").output
    assert out.splitlines()[0] == "group remises « Remises » of acme/produit: PR ouvertes avec remise"
    assert "#7     card 1     ARMED  PR 7" in out and "#8     -          FORK   PR 8" in out and "-- 2 pull request(s)" in out
    assert json.loads(cli("card", "pulls", "--board", "p", "--json").output)["pulls"][1]["refusal"] == "FORK"
    assert cli("card", "pulls", "--board", "p", "--group", "nope").exit_code == 2
    assert cli("card", "pulls").exit_code == 2


ENTERED = '[board]\nname = "P"\n[[types]]\nid = "work"\n[[states]]\nid = "framing"\n[[states]]\nid = "review"\n[[states]]\nid = "delivered"\nend = "success"\n'


@pytest.mark.proves("473:C9")
def test_card_arm_pull_state_creates_the_card_at_that_state_and_show_says_it_was_chosen(world, cli):
    world.define("p", ENTERED)
    world.on_pulls[PULL] = pull()
    r = cli("card", "arm", "--board", "p", "--pull", "42", "--type", "work", "--state", "review")
    assert r.exit_code == 0
    shown = json.loads(cli("card", "show", "--id", "1", "--json").output)
    assert shown["card"]["state"] == "review"


@pytest.mark.proves("473:C10")
@pytest.mark.parametrize("args", [["--pull", "42", "--state", "delivered"], ["--pull", "42", "--state", "nowhere"]])
def test_card_arm_state_of_an_end_or_off_the_path_is_refused_and_lists_the_states_allowed(world, cli, args):
    world.define("p", ENTERED)
    world.on_pulls[PULL] = pull()
    r = cli("card", "arm", "--board", "p", *args)
    assert r.exit_code == 2 and "STATE" in r.output and "framing, review" in r.output


@pytest.mark.proves("473:C10")
def test_card_arm_state_goes_with_a_pull_only(world, cli):
    world.define("p", ENTERED)
    r = cli("card", "arm", "--board", "p", "--issue", "12", "--state", "review")
    assert r.exit_code == 2 and "STATE" in r.output and "--pull" in r.output


WALK = """
[board]
name = "Visite"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "visite"
label = "La visite"
walkthrough = true

[[states]]
id = "implement"
"""


@pytest.mark.proves("457:C1")
@pytest.mark.proves("457:C2")
def test_a_walkthrough_is_deposited_with_a_file_and_a_commit_and_an_anchor_outside_the_diff_is_refused(world, tmp_path, cli):
    world.define("walk", WALK)
    cli("card", "create", "--title", "T", "--board", "walk")
    head = git(card_branch(world, "1"), "rev-parse", "HEAD").strip()
    f = tmp_path / "v.md"
    f.write_text("## Étape\n\nPourquoi.\n\n```diff a.py:2\n```\n")
    deposit = lambda *a: cli("card", "artifact", "--id", "1", "--type", "visite", "--file", str(f), *a)  # noqa: E731
    assert deposit("--commit", head).exit_code == 0
    assert deposit("--commit", "0" * 40).exit_code == 3 and deposit().exit_code == 2
    f.write_text("## Étape\n\nPourquoi.\n\n```diff a.py:9\n```\n")
    assert deposit("--commit", head).exit_code == 2


@pytest.mark.proves("524:C5")
def test_524_a_batch_takes_an_excerpt_and_its_help_and_error_name_it(world, tmp_path, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "T", "--board", "auto")
    f = tmp_path / "notes.md"
    f.write_text("un très bien\n")
    n = str(world.cards.deposits.deposit("1", "demo", [f])[0].id)
    batch = tmp_path / "words.json"
    batch.write_text(f'[{{"artifact": {n}, "line": 1, "text": "trop long", "excerpt": "très", "nth": 2}}]')
    assert "sur « très » (2e occurrence)" in cli("card", "comment", "--id", "1", "--batch", str(batch)).output
    assert "excerpt, nth" in cli("card", "comment", "--help").output
    batch.write_text("{}")
    assert "excerpt, nth" in cli("card", "comment", "--id", "1", "--batch", str(batch)).output


def test_follow_off_and_show_say_both_ends(world, cli):
    world.add_board("self", "draft")
    for title in ("Sept", "Douze"):
        cli("card", "create", "--title", title, "--board", "self", "--state", "draft")
    r = cli("card", "follow", "--id", "2", "--on", "1")
    assert r.exit_code == 0 and r.output.strip() == "2 follows 1"
    assert "follows 1" in cli("card", "show", "--id", "2").output
    assert "followed by 2" in cli("card", "show", "--id", "1").output
    assert json.loads(cli("card", "show", "--id", "1", "--json").output)["followed_by"] == [2]
    assert json.loads(cli("card", "follow", "--id", "2", "--on", "1", "--json").output)["id"] == 2
    assert cli("card", "follow", "--id", "2", "--on", "2").exit_code == 2
    r = cli("card", "follow", "--id", "2", "--on", "1", "--off")
    assert r.exit_code == 0 and r.output.strip() == "2 no longer follows 1"
    assert "follows" not in cli("card", "show", "--id", "2").output


def test_block_and_off_say_who_waits_for_whom(world, cli):
    world.add_board("self", "draft")
    for title in ("Sept", "Douze"):
        cli("card", "create", "--title", title, "--board", "self", "--state", "draft")
    r = cli("card", "block", "--id", "2", "--by", "1")
    assert r.exit_code == 0 and r.output.strip() == "2 waits for 1"
    assert json.loads(cli("card", "block", "--id", "2", "--by", "1", "--json").output)["id"] == 2
    assert cli("card", "block", "--id", "1", "--by", "2").exit_code == 3
    r = cli("card", "block", "--id", "2", "--by", "1", "--off")
    assert r.exit_code == 0 and r.output.strip() == "2 no longer waits for 1"
    assert cli("card", "block", "--id", "2").exit_code == 2


@pytest.mark.proves("641:C1")
def test_create_blocked_by_and_show_list_both_ends_of_the_links(world, cli):
    world.add_board("self", "draft")
    for title in ("Sept", "Douze"):
        cli("card", "create", "--title", title, "--board", "self")
    r = cli("card", "create", "--title", "Aval", "--board", "self", "--blocked-by", "1", "--blocked-by", "2")
    assert r.exit_code == 0, r.output
    shown = cli("card", "show", "--id", "3").output.splitlines()
    assert "blocked by 1 « Sept » (draft), posed by the Director" in shown
    assert "blocked by 2 « Douze » (draft), posed by the Director" in shown
    assert "blocks 3 « Aval » (draft), posed by the Director" in cli("card", "show", "--id", "1").output.splitlines()


def test_536_card_demand_anytime_reads_each_ask_optional_and_writes_the_note(world, tmp_path, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "Un souhait", "--board", "auto")
    r = cli("card", "demand", "--id", "1", "--anytime", "--ask", "demo", "--ask", "pr:optional", "--note", "  côte à côte\n svp ")
    assert r.exit_code == 0 and r.output.startswith("demanded ")
    assert "sans étape : « La démo » (facultatif), « La PR » (facultatif)\nNote : côte à côte svp" in r.output
    assert cli("card", "demand", "--id", "1", "--note", "x", "--ask", "demo").exit_code == 0
    assert cli("card", "demand", "--id", "1", "--anytime", "--note", "seule").exit_code == 2


@pytest.mark.proves("536:C7")
def test_536_c7_card_demand_anytime_for_a_step_is_refused(world, tmp_path, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "Un souhait", "--board", "auto")
    assert cli("card", "demand", "--id", "1", "--anytime", "--ask", "demo", "--for", "delivered").exit_code == 2
    assert cli("card", "demand", "--id", "1", "--anytime", "--ask", "demo:required").exit_code == 2
    assert "demand" not in cli("card", "show", "--id", "1").output


@pytest.mark.proves("536:C2")
def test_536_c2_card_show_writes_a_wish_as_demand_anytime(world, tmp_path, cli):
    world.define("auto", AUTO)
    cli("card", "create", "--title", "Un souhait", "--board", "auto")
    cli("card", "demand", "--id", "1", "--anytime", "--ask", "demo")
    assert "demand anytime: La démo optional, missing" in cli("card", "show", "--id", "1").output


@pytest.mark.proves("568:C7")
def test_lot_carries_a_card_and_show_list_and_the_board_say_it(world, cli):
    world.board("build", "self")
    world.cards.create(NewCard(title="Une", board="self"))
    cli("board", "lot", "--id", "self", "--name", "1.9.0", "--goal", "Met en avant les exercices")
    assert "lot " not in cli("card", "show", "--id", "1").output
    assert cli("card", "lot", "--id", "1", "--to", "1.9.0").output.strip() == "lot 1 1.9.0"
    assert "lot 1.9.0 (open): Met en avant les exercices\n" in cli("card", "show", "--id", "1").output
    assert json.loads(cli("card", "show", "--id", "1", "--json").output)["lot"]["name"] == "1.9.0"
    assert [c["lot"] for c in json.loads(cli("card", "list", "--board", "self", "--json").output)["cards"]] == ["1.9.0"]
    assert "lot 1.9.0 (open): Met en avant les exercices, 1 card" in cli("board", "show", "--id", "self").output
    assert cli("board", "unlot", "--id", "self", "--name", "1.9.0").exit_code == 3
    assert cli("card", "lot", "--id", "1", "--to", "").output.strip() == "lot 1 -"


@pytest.mark.proves("568:C8")
def test_lot_unknown_is_exit_2_and_landed_is_exit_3(world, cli):
    world.board("build", "self")
    world.cards.create(NewCard(title="Une", board="self"))
    cli("board", "lot", "--id", "self", "--name", "1.8.0", "--abandoned")
    assert cli("card", "lot", "--id", "1", "--to", "9.9.9").exit_code == 2
    assert cli("card", "lot", "--id", "1", "--to", "1.8.0").exit_code == 3


@pytest.mark.proves("641:C4")
def test_show_names_the_card_that_holds_a_gate(world, cli):
    world.define(
        "attente",
        '[board]\nname = "A"\n[[types]]\nid = "c"\n[[states]]\nid = "todo"\n'
        '[[states]]\nid = "plan"\nwhen = { blockers = "done" }\n[[states]]\nid = "done"\nend = "success"\n',
    )
    cli("card", "create", "--title", "Amont", "--board", "attente")
    cli("card", "create", "--title", "Aval", "--board", "attente", "--blocked-by", "1")
    assert "gate plan « plan »: held by other cards: attend 1 (todo)" in cli("card", "show", "--id", "2").output


@pytest.mark.proves("642:C3")
def test_parent_attaches_and_detaches_and_show_says_it(world, cli):
    world.add_board("self", "draft")
    for title in ("Sept", "Douze"):
        cli("card", "create", "--title", title, "--board", "self", "--state", "draft")
    r = cli("card", "parent", "--id", "2", "--to", "1")
    assert r.exit_code == 0 and r.output.strip() == "2 is a sub-card of 1"
    assert "Parent: 1 « Sept »" in cli("card", "show", "--id", "2").output
    r = cli("card", "parent", "--id", "2", "--off")
    assert r.exit_code == 0 and r.output.strip() == "2 has no parent card"
    assert "Parent:" not in cli("card", "show", "--id", "2").output
    assert cli("card", "parent", "--id", "2").exit_code == 2
    assert cli("card", "parent", "--id", "2", "--to", "1", "--off").exit_code == 2


@pytest.mark.proves("642:C3")
def test_create_parent_gives_birth_to_a_sub_card_and_show_says_whose_the_link_is(world, cli):
    world.add_board("self", "draft")
    cli("card", "create", "--title", "Sept", "--board", "self")
    r = cli("card", "create", "--title", "Douze", "--board", "self", "--parent", "1")
    assert r.exit_code == 0 and r.output.strip() == "created 2 « Douze »"
    assert "Parent: 1 « Sept », posed by the Director" in cli("card", "show", "--id", "2").output.splitlines()
    assert cli("card", "create", "--title", "Vingt", "--board", "self", "--parent", "99").exit_code == 1


def test_a_routines_card_arms_with_why_and_issues_and_show_say_what_was_taken(world, cli):
    world.define(
        "p",
        ISSUES + '[[types]]\nid = "pick"\nhandler = "arming-agent"\n'
        '[[routines]]\nid = "relance"\nlabel = "Relance"\nevery = "1h"\ntype = "pick"\ntitle = "Armer"\n'
        'arms = { group = "backlog", type = "fix" }\n',
    )
    world.boards.issue_groups.set("p", GroupIssues(id="backlog", assignee=""))
    world.on_github["acme/produit"] = [Issue(12, "Le tableau"), Issue(7, "Une autre")]
    chooser = world.cards.create(RoutineRun("p", "relance")).id
    session = Caller("session", world.cards.get(str(chooser)).handler.id)
    world.cards.create(Arm(board="p", issue=12, why="La plus ancienne."), session)
    shown = cli("card", "show", "--id", "2").output
    assert f"picked by card {chooser} (routine « Relance »): La plus ancienne." in shown
    cli("card", "archive", "--id", "2", "--reason", "Abandonnée")
    out = cli("card", "issues", "--board", "p").output
    assert "#12    had card 2 Le tableau" in out and "-- 2 issue(s), 1 never had a card" in out
    assert cli("card", "arm", "--board", "p", "--issue", "12", "--why", "Encore.").exit_code == 0

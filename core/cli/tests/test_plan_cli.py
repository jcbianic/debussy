"""`debussy plan …` through typer, on the in-memory bricks: an idea typed in, sorted, dropped or merged, and each refusal's exit code."""

import json


def idea(cli, title="Un tri des idées", *more):
    r = cli("plan", "idea", "--title", title, "--brief", "Pour ne pas les perdre", *more)
    assert r.exit_code == 0, r.output
    return r


def test_an_idea_is_typed_in_raw_and_shown_in_the_list_to_triage(world, cli):
    r = idea(cli)
    assert r.output.strip() == "idea 1 « Un tri des idées »"
    shown = cli("plan", "show")
    assert shown.exit_code == 0
    assert shown.output.splitlines() == ["to triage (1)", "  1  raw  Un tri des idées"]
    assert json.loads(cli("plan", "idea", "--title", "Autre", "--json").output)["key"] == "intake:2"
    assert world.cards.list().cards == []  # no card is born


def test_an_idea_without_a_title_is_invalid(world, cli):
    assert cli("plan", "idea", "--title", " ").exit_code == 2


def test_triage_puts_an_idea_ready_or_unclear_and_ready_needs_a_board_a_type_and_a_brief(world, cli):
    idea(cli)
    assert cli("plan", "triage", "--id", "1", "--to", "ready", "--board", "self").exit_code == 2  # no type
    ok = cli("plan", "triage", "--id", "1", "--to", "ready", "--board", "self", "--type", "feature")
    assert ok.exit_code == 0 and ok.output.strip() == "1 is ready"
    assert cli("plan", "show").output.splitlines() == ["to triage (0)"]
    assert cli("plan", "triage", "--id", "1", "--to", "unclear").exit_code == 0
    assert cli("plan", "triage", "--id", "1", "--to", "dropped").exit_code == 2  # a word of triage, not a decision


def test_drop_needs_a_reason_and_merge_is_refused_into_itself_or_a_dropped_idea(world, cli):
    idea(cli), idea(cli, "B"), idea(cli, "C")
    assert cli("plan", "drop", "--id", "1", "--reason", " ").exit_code == 2
    assert cli("plan", "drop", "--id", "2", "--reason", "en double").output.strip() == "2 dropped"
    assert cli("plan", "merge", "--id", "1", "--into", "1").exit_code == 2
    assert cli("plan", "merge", "--id", "1", "--into", "2").exit_code == 3
    assert cli("plan", "merge", "--id", "1", "--into", "3").output.strip() == "1 merged into 3"
    assert cli("plan", "drop", "--id", "9", "--reason", "x").exit_code == 1


def test_a_session_signs_what_it_types_in(world, cli):
    idea(cli)
    assert json.loads(cli("plan", "show", "--json").output)["triage"][0]["created_by"] == "director"

"""`debussy journal` (ADR 0070): the lines at a scope, one per line, a UTC day a page; `debussy card journal`, which it replaces, is gone."""

import json


def test_journal_reads_a_card_a_board_a_state_or_the_instance(world, cli):
    world.add_board("self", "draft", "on-hold")
    cli("card", "create", "--title", "Le tableau", "--board", "self")
    cli("card", "create", "--title", "Sans board")
    cli("card", "state", "--id", "1", "--to", "on-hold")
    out = cli("journal", "--scope", "card:1").output
    assert "card:1" in out and "director" in out and "created" in out and "Le tableau" in out
    assert out.rstrip().endswith("-- 3 line(s)")
    at = cli("journal", "--scope", "board:self", "--state", "on-hold").output
    assert "state" in at and "on-hold" in at and "draft" not in at
    assert "card:2" in cli("journal", "--scope", "*").output
    assert "board:self" in cli("journal", "--scope", "*").output  # the boards' own lines too
    assert "board:self" in cli("journal", "--scope", "board:self").output
    lines = json.loads(cli("journal", "--scope", "board:self", "--actor", "director", "--json").output)["lines"]
    assert {x["actor"] for x in lines} == {"director"} and {x["owner"] for x in lines} >= {"card:1"}


def test_journal_says_where_older_lines_are_and_reads_them(world, cli):
    world.add_board("self", "draft", "done")
    world.at = "2026-11-07T10:00:00Z"
    cli("card", "create", "--title", "B", "--board", "self")
    world.at = "2026-11-08T10:00:00Z"
    cli("card", "state", "--id", "1", "--to", "done")
    first = cli("journal", "--scope", "card:1").output
    assert " state " in first and " created " not in first  # the last day
    assert "-- older lines: --before" in first
    place = first.rstrip().rsplit("--before ", 1)[1]
    older = cli("journal", "--scope", "card:1", "--before", place).output
    assert " created " in older and older.rstrip().endswith("-- 2 line(s)")
    day = cli("journal", "--scope", "card:1", "--day", "2026-11-07").output
    assert " created " in day and "done" not in day


def test_journal_prints_the_line_a_line_answers_and_a_note(world, cli):
    world.add_board("self", "draft")
    cli("card", "create", "--title", "A", "--board", "self")
    with world.ledger.lock, world.ledger.transaction():
        from debussy.journal import Entry, Journal
        from debussy.kernel.caller import DIRECTOR

        Journal(world.ledger).write(
            Entry(
                "card:1",
                "2026-11-08T11:00:00Z",
                DIRECTOR,
                "decision",
                "Validation : Corriger",
                data={"decision": "v", "option": "fix", "note": "Le bouton.", "green": ""},
                state="draft",
            )
        )
    assert "Validation : Corriger: Le bouton." in cli("journal", "--scope", "card:1").output


def test_journal_refuses_what_does_not_exist_or_a_malformed_page(world, cli):
    world.add_board("self", "draft")
    assert cli("journal", "--scope", "card:9").exit_code == 1
    assert cli("journal", "--scope", "board:nope").exit_code == 1
    assert cli("journal", "--scope", "nothing:1").exit_code == 2
    assert cli("journal").exit_code == 2  # a scope is asked
    assert cli("journal", "--scope", "*", "--day", "2026-11-08", "--after", "1").exit_code == 2


def test_card_journal_is_gone(world, cli):
    assert cli("card", "journal", "--id", "1").exit_code == 2  # no such command


def test_digest_prints_a_block_a_day_then_who_awaits_the_director_now(world, cli):
    world.add_board("self", "draft", "done")
    world.at = "2026-11-07T10:00:00Z"
    cli("card", "create", "--title", "B", "--board", "self")
    world.at = "2026-11-08T10:00:00Z"
    cli("card", "state", "--id", "1", "--to", "done")
    out = cli("journal", "--scope", "board:self", "--digest", "--days", "2").output
    assert out.index("2026-11-08") < out.index("2026-11-07")
    today, before = out.split("2026-11-07")[0], out.split("2026-11-07")[1]
    assert "ont bougé : card:1" in today and "ont bougé : card:1" in before  # born at a state, then moved
    assert "verts : -" in today and "renvoyés : -" in today and "attentes : 0" in today
    assert "vous attend maintenant : -" in out
    data = json.loads(cli("journal", "--scope", "card:1", "--digest", "--days", "1", "--json").output)
    assert [x["day"] for x in data["days"]] == ["2026-11-08"] and data["days"][0]["moved"] == ["card:1"]


def test_digest_refuses_what_does_not_exist_or_too_many_days(world, cli):
    world.add_board("self", "draft")
    assert cli("journal", "--scope", "card:9", "--digest").exit_code == 1
    assert cli("journal", "--scope", "*", "--digest", "--days", "32").exit_code == 2
    assert cli("journal", "--scope", "*", "--days", "3").exit_code == 2  # days belong to the digest


def test_journal_reads_only_the_kinds_it_is_asked_for_each_flag_one_more(world, cli):
    world.add_board("self", "draft", "on-hold")
    cli("card", "create", "--title", "Le tableau", "--board", "self")
    cli("card", "state", "--id", "1", "--to", "on-hold")
    only = json.loads(cli("journal", "--scope", "board:self", "--kind", "state", "--json").output)["lines"]
    assert {x["kind"] for x in only} == {"state"}
    both = json.loads(cli("journal", "--scope", "board:self", "--kind", "state", "--kind", "created", "--json").output)["lines"]
    assert {x["kind"] for x in both} >= {"state", "created"} and len(both) > len(only)
    out = cli("journal", "--scope", "board:self", "--kind", "nothing").output
    assert out.rstrip().endswith("-- 0 line(s)")


def test_journal_refuses_a_kind_that_is_not_one_word(world, cli):
    world.add_board("self", "draft")
    assert cli("journal", "--scope", "*", "--kind", "Two Words").exit_code == 2

"""A board's routines (ADR 0041): `[[routines]]` in its file, checked whole when it is read, shown by its view and its rules. Pure
grammar, then through the interface."""

import pytest

from debussy.board import grammar
from debussy.board import model as m
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Hygiène"

[[types]]
id = "work"

[[types]]
id = "idea"

[[states]]
id = "todo"
"""

ROUTINE = """
[[routines]]
id = "architecture"
label = "Hygiène d'architecture"
every = "30m"
type = "idea"
title = "Hygiène d'architecture"
brief = "Cherche la dette."
[routines.when]
quota = "ok"
places = 1
"""


def parse(routines=ROUTINE, board=BOARD):
    return grammar.parse(board + routines)


def refusal(routines, board=BOARD):
    with pytest.raises(DomainError) as e:
        parse(routines, board)
    assert e.value.kind is Kind.INVALID and e.value.code == "DEFINITION"
    return e.value.why


def test_a_board_declares_routines_and_a_board_without_declares_none():
    (r,) = parse().routines
    assert (r.id, r.label, r.every, r.type, r.title, r.brief, r.quota, r.places) == (
        "architecture",
        "Hygiène d'architecture",
        30,
        "idea",
        "Hygiène d'architecture",
        "Cherche la dette.",
        "ok",
        1,
    )
    assert grammar.parse(BOARD).routines == ()


def test_a_routine_needs_only_an_id_an_interval_and_a_title_and_asks_nothing_by_default():
    (r,) = parse('[[routines]]\nid = "r"\nevery = "1h"\ntitle = "T"\n').routines
    assert (r.label, r.every, r.type, r.brief, r.quota, r.places) == ("r", 60, "", "", "", 0)
    assert r.empty is False


def test_a_routine_may_ask_for_an_empty_board(world):
    text = '[[routines]]\nid = "r"\nevery = "1h"\ntitle = "T"\n[routines.when]\nempty = true\n'
    assert parse(text).routines[0].empty is True
    world.define("hyg", BOARD + text)
    assert world.boards.get("hyg").board.routines[0].empty is True


@pytest.mark.parametrize(("text", "minutes"), [("1m", 1), ("45m", 45), ("2h", 120), ("7d", 7 * 24 * 60)])
def test_an_interval_is_minutes_hours_or_days_from_one_minute_to_a_week(text, minutes):
    assert parse(f'[[routines]]\nid = "r"\nevery = "{text}"\ntitle = "T"\n').routines[0].every == minutes


@pytest.mark.parametrize("every", ["0m", "8d", "169h", "10080m1", "30", "30s", "1.5h", "", "h"])
def test_an_interval_out_of_bounds_or_out_of_form_is_refused_with_its_place(every):
    assert "routines[0].every" in refusal(f'[[routines]]\nid = "r"\nevery = "{every}"\ntitle = "T"\n')


def test_an_interval_that_is_no_text_is_refused():
    assert "routines[0].every" in refusal('[[routines]]\nid = "r"\nevery = 30\ntitle = "T"\n')


@pytest.mark.parametrize(
    ("routine", "place"),
    [
        ('every = "1h"\ntitle = "T"', "routines[0].id"),  # no id
        ('id = "Bad Id"\nevery = "1h"\ntitle = "T"', "routines[0].id"),
        ('id = "r"\ntitle = "T"', "routines[0].every"),
        ('id = "r"\nevery = "1h"', "routines[0].title"),
        ('id = "r"\nevery = "1h"\ntitle = "a\\nb"', "routines[0].title"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\ntype = "nowhere"', "routines[0].type"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\ncron = "* * * * *"', "routines[0].cron"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\n[routines.when]\nhours = "9-17"', "routines[0].when.hours"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\n[routines.when]\nquota = "bad"', "routines[0].when.quota"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\n[routines.when]\nquota = "calm"', "routines[0].when.quota"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\n[routines.when]\nplaces = 0', "routines[0].when.places"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\n[routines.when]\nplaces = 100', "routines[0].when.places"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\n[routines.when]\nplaces = true', "routines[0].when.places"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\n[routines.when]\nempty = "yes"', "routines[0].when.empty"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\n[routines.when]\nempty = 1', "routines[0].when.empty"),
        ('id = "r"\nevery = "1h"\ntitle = "T"\nwhen = "always"', "routines[0].when"),
    ],
)
def test_a_routine_out_of_the_grammar_is_refused_with_its_place(routine, place):
    assert place in refusal(f"[[routines]]\n{routine}\n")


def test_two_routines_with_the_same_id_are_refused():
    twice = ROUTINE + ROUTINE
    assert "architecture est déclaré deux fois" in refusal(twice)


def test_a_board_that_declares_routines_declares_a_card_type_to_open():
    only_states = '[board]\nname = "X"\n[[states]]\nid = "todo"\n'
    assert "type de carte" in refusal('[[routines]]\nid = "r"\nevery = "1h"\ntitle = "T"\n', only_states)


def test_the_quota_a_routine_asks_is_a_level_of_the_account_that_is_not_the_worst():
    assert m.ROUTINE_QUOTAS == ("ok", "warn")


def test_a_boards_view_and_its_rules_carry_its_routines(world):
    world.define("hyg", BOARD + ROUTINE)
    (r,) = world.boards.get("hyg").board.routines
    assert (r.id, r.every, r.type, r.quota, r.places) == ("architecture", 30, "idea", "ok", 1)
    assert [x.id for x in world.boards.rules("hyg").routines] == ["architecture"]
    world.define("plain", BOARD)
    assert world.boards.get("plain").board.routines == [] and world.boards.rules("plain").routines == []


def test_the_pass_opens_the_routines_of_the_boards_that_read_and_passes_over_the_others(world):
    world.define("hyg", BOARD + ROUTINE)
    world.define("plain", BOARD)
    world.define("old", BOARD + ROUTINE)
    world.outdate("old", "not a board")  # adopted under a grammar no longer read: left out
    world.boards.sweep()
    assert {c.board for c in world.cards.list().cards} == {"hyg"}  # `plain` declares none, `old` no longer reads

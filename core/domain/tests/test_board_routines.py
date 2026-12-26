"""A board's routines (ADR 0041): `[[routines]]` in its file, checked whole when it is read, shown by its view and its rules. Pure
grammar, then through the interface."""

import pytest

from debussy.board import GroupIssues, grammar
from debussy.board import model as m
from debussy.board.store import SCHEMA_V25
from debussy.kernel.caller import Caller, director
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger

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
        ('every = "1h"\ntitle = "T"', "routines[0].id"),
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


def test_a_routine_may_say_what_it_arms_and_the_view_carries_it(world):
    (r,) = parse('[[routines]]\nid = "r"\nevery = "1h"\ntitle = "T"\narms = { group = "framed", type = "idea" }\n').routines
    assert r.arms is not None and (r.arms.group, r.arms.type) == ("framed", "idea")
    assert parse().routines[0].arms is None
    world.define("hyg", BOARD + '[[routines]]\nid = "r"\nevery = "1h"\ntitle = "T"\narms = { group = "framed", type = "idea" }\n')
    (view,) = world.boards.get("hyg").board.routines
    assert view.arms is not None and (view.arms.group, view.arms.type) == ("framed", "idea")


@pytest.mark.parametrize(
    ("arms", "place"),
    [
        ('"framed"', "routines[0].arms"),
        ('{ type = "idea" }', "routines[0].arms.group"),
        ('{ group = "framed" }', "routines[0].arms.type"),
        ('{ group = "Framed!", type = "idea" }', "routines[0].arms.group"),
        ('{ group = "framed", type = "nowhere" }', "routines[0].arms.type"),
        ('{ group = "framed", type = "idea", max = 2 }', "routines[0].arms.max"),
    ],
)
def test_what_a_routine_arms_is_a_group_and_a_type_of_the_board(arms, place):
    assert place in refusal(f'[[routines]]\nid = "r"\nevery = "1h"\ntitle = "T"\narms = {arms}\n')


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
    assert {c.board for c in world.cards.list().cards} == {"hyg"}


OFF = BOARD + '[[routines]]\nid = "relance"\nevery = "1h"\ntitle = "Relance"\non = false\n'


def one_state(world):
    (s,) = world.boards.routines.on_board("hyg").routines
    return s


def test_a_routine_declared_off_opens_nothing_until_it_is_switched_on(world):
    world.define("hyg", OFF)
    assert world.boards.get("hyg").board.routines[0].on is False
    assert world.boards.sweep().opened == []
    s = one_state(world)
    assert (s.on, s.held, s.why, s.off_by, s.off_at) == (False, "off", "jamais allumée : son fichier la déclare coupée", "", "")
    assert world.boards.routines.switch("hyg", "relance", True).on is True
    world.at = "2026-11-10T12:00:00Z"  # the pass comes back to it by its age (ADR 0087, D7)
    assert len(world.boards.sweep().opened) == 1


def test_a_switch_off_says_who_and_why_and_switching_on_erases_it(world):
    world.define("hyg", OFF.replace("on = false\n", ""))
    world.at = "2026-11-10T10:00:00Z"
    s = world.boards.routines.switch("hyg", "relance", False, director("alice"), why="  plus rien à prendre  ")
    assert (s.off_by, s.off_by_name, s.off_why, s.off_at) == ("director:alice", "alice", "plus rien à prendre", world.at)
    assert s.why == "coupée par alice : plus rien à prendre"
    assert world.boards.routines.switch("hyg", "relance", False).off_by == "director:alice"  # off again, no reason: the first stands
    s = world.boards.routines.switch("hyg", "relance", True)
    assert (s.on, s.off_by, s.off_by_name, s.off_why, s.off_at) == (True, "", "", "", "")
    assert world.boards.routines.switch("hyg", "relance", False).why == "coupée par director"


@pytest.mark.parametrize("why", ["deux\nlignes", "x" * 4001])
def test_a_reason_that_is_not_one_line_is_refused(world, why):
    world.define("hyg", OFF)
    with pytest.raises(DomainError) as e:
        world.boards.routines.switch("hyg", "relance", False, why=why)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "WHY")


def test_a_switch_recorded_before_it_was_signed_is_still_off(tmp_path):
    path = tmp_path / "old.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(SCHEMA_V25)], migrate=True)
    with old.lock, old.transaction():
        old.db.execute("INSERT INTO board_routine_off (board, routine, since) VALUES ('hyg', 'relance', 't')")
    old.db.close()
    ledger = open_ledger(path, migrate=True)
    assert [tuple(r) for r in ledger.db.execute('SELECT board, routine, since, ison, "by", why FROM board_routine_switch')] == [
        ("hyg", "relance", "t", 0, "", "")
    ]


ARMING = BOARD + '[[routines]]\nid = "relance"\nevery = "1h"\ntitle = "Relance"\narms = { group = "framed", type = "idea" }\n'


@pytest.mark.parametrize("said", ["", "on = true\n", "on = false\n"])
def test_a_routine_that_arms_is_born_off_whatever_its_file_says_until_the_director_switches_it_on(world, said):
    world.define("hyg", ARMING + said)
    s = one_state(world)
    assert (s.routine.on, s.on, s.held, s.why) == (False, False, "off", "jamais allumée : une routine qui arme naît coupée")
    assert world.boards.sweep().opened == []
    s = world.boards.routines.switch("hyg", "relance", True, director("alice"))
    assert s.on is True


def test_a_switch_a_session_posed_before_a_routine_armed_does_not_switch_it_on(world):
    world.define("hyg", OFF)
    world.boards.routines.switch("hyg", "relance", True, Caller("session", "s-1"))
    world.define("hyg", ARMING)
    s = one_state(world)
    assert (s.on, s.held, s.why) == (False, "off", "jamais allumée : une routine qui arme naît coupée")


def test_a_group_a_routine_arms_from_is_the_director_s_alone_to_change_or_remove(world):
    world.define("hyg", ARMING)
    session = Caller("session", "s-1")
    world.boards.issue_groups.set("hyg", GroupIssues(id="framed", labels=["framed"], assignee=""))
    for gesture in (
        lambda: world.boards.issue_groups.set("hyg", GroupIssues(id="framed", assignee=""), session),
        lambda: world.boards.issue_groups.set("hyg", GroupIssues(id=" framed ", assignee=""), session),
        lambda: world.boards.issue_groups.remove("hyg", "framed", session),
    ):
        with pytest.raises(DomainError) as e:
            gesture()
        assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR")
    assert world.boards.get("hyg").board.issues[0].labels == ["framed"]
    world.boards.issue_groups.set("hyg", GroupIssues(id="other", assignee=""), session)  # a group no routine arms from stays anyone's
    world.boards.issue_groups.remove("hyg", "other", session)
    world.boards.issue_groups.remove("hyg", "framed", director("alice"))

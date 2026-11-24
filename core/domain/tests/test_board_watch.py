"""A board's watch (ADR 0046): `[watch]` in its file, the post of its task stewards, checked whole when it is read, shown by its view and
its rules. Pure grammar, then through the interface."""

import pytest

from debussy.board import grammar, prompts
from debussy.board import model as m
from debussy.cycle import model as c
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Veille"

[[types]]
id = "work"

[[states]]
id = "todo"

"""

WATCH = """
[watch]
steward = "gardien"
pool = 3
stalled = "30m"
"""


def parse(watch=WATCH, board=BOARD):
    return grammar.parse(board + watch)  # unchecked: it names agents the instance does not declare


def refusal(watch, board=BOARD):
    with pytest.raises(DomainError) as e:
        grammar.parse(board + watch, agents=["board-steward"])
    assert e.value.kind is Kind.INVALID and e.value.code == "DEFINITION"
    return e.value.why


def test_a_board_declares_its_watch_and_a_board_without_watches_nothing():
    w = parse().watch
    assert w == c.Watch(c.Post(m.TASK_STEWARD, (("gardien", 1),)), stalled=30, pool=3)
    assert parse("").watch is None


def test_the_pool_is_five_cards_by_default_and_the_post_may_say_its_threshold():
    w = parse('[watch]\nsteward = { agents = "gardien", threshold = 60 }\nstalled = "2h"\n').watch
    assert w is not None and (w.pool, w.stalled, w.steward.threshold) == (c.WATCH_POOL, 120, 60)


@pytest.mark.parametrize(
    ("watch", "place"),
    [
        ('[watch]\nstalled = "30m"\n', "watch.steward"),  # the role is required
        ('[watch]\nsteward = "inconnu"\nstalled = "30m"\n', "watch.steward : l'agent 'inconnu' n'est déclaré"),
        ('[watch]\nsteward = "gardien"\n', "watch.stalled"),  # no default: the board says its threshold
        ('[watch]\nsteward = "gardien"\nstalled = "0m"\n', "watch.stalled"),
        ('[watch]\nsteward = "gardien"\nstalled = "8d"\n', "watch.stalled"),
        ('[watch]\nsteward = "gardien"\nstalled = 30\n', "watch.stalled"),
        ('[watch]\nsteward = "gardien"\nstalled = "30m"\npool = 0\n', "watch.pool"),
        ('[watch]\nsteward = "gardien"\nstalled = "30m"\npool = 21\n', "watch.pool"),
        ('[watch]\nsteward = "gardien"\nstalled = "30m"\npool = "5"\n', "watch.pool"),
        ('[watch]\nsteward = "gardien"\nstalled = "30m"\npool = true\n', "watch.pool"),
        ('[watch]\nsteward = "gardien"\nstalled = "30m"\ntries = 0\n', "watch.tries"),
        ('[watch]\nsteward = "gardien"\nstalled = "30m"\ntries = 6\n', "watch.tries"),
        ('[watch]\nsteward = "gardien"\nstalled = "30m"\ntries = "2"\n', "watch.tries"),
        ('[watch]\nsteward = "gardien"\nstalled = "30m"\ntries = true\n', "watch.tries"),
        ('[watch]\nsteward = "gardien"\nstalled = "30m"\nafter = 1\n', "watch.after : clé inconnue"),
    ],
)
def test_a_watch_out_of_the_grammar_is_refused_with_its_place(watch, place):
    assert place in refusal(watch)


def test_a_task_steward_is_an_agent_the_instance_declares():
    assert "watch.steward : l'agent 'gardien' n'est déclaré ni par l'instance" in refusal(WATCH)
    assert m.TASK_STEWARD in m.FUNCTIONS


def test_a_board_lists_the_post_of_its_task_stewards():
    assert [(label, p.function, [a for a, _ in p.agents]) for label, p in parse().posts()][-1] == (
        "Task Steward",
        "task-steward",
        ["gardien"],
    )
    assert "Task Steward" not in [label for label, _ in parse("").posts()]


def test_a_task_steward_is_told_first_what_it_watches_and_how_to_reach_an_handler():
    said = prompts.task_steward("veille", parse(), pool=3)
    assert (
        "Veille" in said and "3 cartes" in said and "dire pourquoi" not in said and "debussy card" not in said
    )  # data: its role is its agent's


def test_a_boards_view_and_its_rules_carry_its_watch(world):
    world.define("veille", BOARD + WATCH)
    v = world.boards.get("veille").board.watch
    assert v is not None and (v.pool, v.stalled, v.steward.function) == (3, 30, "task-steward")
    o = world.boards.rules("veille").cards.watch()
    assert o is not None and (o.role, o.pool, o.stalled, o.threshold) == ("gardien", 3, 30, 0)
    assert "Veille" in o.brief
    world.define("plain", BOARD)
    assert world.boards.get("plain").board.watch is None and world.boards.rules("plain").cards.watch() is None


def test_a_watch_says_the_instant_a_card_will_be_stalled_and_stalls_on_it():
    w = c.Watch(steward=c.Post("task-steward", (("gardien", 1),)), stalled=15)
    since = "2026-11-19T10:00:00Z"
    assert w.stalls_at("idle", since, "") == "2026-11-19T10:15:00Z"
    assert w.stalls_at("failed", since, "2026-11-19T09:00:00Z") == "2026-11-19T10:15:00Z"  # a line from before the stop explains nothing
    assert w.stalls_at("working", since, "") == "" and w.stalls_at("done", since, "") == ""  # not a stop
    assert w.stalls_at("idle", since, "2026-11-19T10:05:00Z") == ""  # a line since the stop explains it
    assert w.stalls_at("handed", since, "") == ""  # a stage steward has it: not a stop
    for now, at in (("2026-11-19T10:14:59Z", False), ("2026-11-19T10:15:00Z", True), ("2026-11-19T10:16:00Z", True)):
        assert w.stalls("idle", since, "", now) is at


def test_silent_is_a_second_threshold_off_unless_the_board_says_it():
    assert parse().watch.silent == 0
    w = parse(WATCH + 'silent = "45m"\n').watch
    assert w is not None and (w.stalled, w.silent) == (30, 45)
    assert parse(WATCH + 'silent = "2h"\n').watch.silent == 120


@pytest.mark.parametrize("value", ['"0m"', '"8d"', "45", '""', "0", '"45"'])
def test_a_silent_out_of_the_grammar_is_refused_with_an_example(value):
    why = refusal(f'[watch]\nsteward = "gardien"\nstalled = "30m"\nsilent = {value}\n')
    assert "watch.silent" in why and '"45m"' in why  # no 0: leave the key out to switch it off


def test_a_card_is_silent_silent_minutes_after_its_last_line_when_it_runs():
    w = c.Watch(c.Post(m.TASK_STEWARD, (("gardien", 1),)), stalled=30, silent=45)
    assert w.silences_at("running", "2026-11-19T10:00:00Z") == "2026-11-19T10:45:00Z"  # a later line moves it
    assert w.silences_at("running", "2026-11-19T10:30:00Z") == "2026-11-19T11:15:00Z"
    assert w.silences_at("running", "") == ""
    for word in ("idle", "failed", "unstarted", "awaits", "asks", "queued", "paused", "done", "manual", "handed"):
        assert w.silences_at(word, "2026-11-19T10:00:00Z") == ""  # only a card at work, and no state's name


def test_a_watch_without_silent_never_silences():
    w = c.Watch(c.Post(m.TASK_STEWARD, (("gardien", 1),)), stalled=30)
    assert w.silences_at("running", "2026-11-19T10:00:00Z") == ""


def test_tries_default_to_two_and_are_read_from_one_to_five():
    assert parse().watch.tries == 2
    for n in (1, 5):
        assert parse(WATCH + f"tries = {n}\n").watch.tries == n


def test_a_boards_view_and_its_rules_carry_its_tries(world):
    world.define("veille", BOARD + WATCH + "tries = 3\n")
    assert world.boards.get("veille").board.watch.tries == 3
    assert world.boards.rules("veille").cards.watch().tries == 3
    world.define("autre", BOARD + WATCH)
    assert world.boards.get("autre").board.watch.tries == 2


def test_a_card_with_a_sub_card_at_work_is_not_stalled_and_one_whose_sub_cards_ended_is(world):
    from debussy.cycle import Facts, Works

    world.define("veille", BOARD + WATCH)
    cards = world.boards.cycles("veille").cards
    since, now = "2026-11-19T10:00:00Z", "2026-11-19T12:00:00Z"
    resting = Works(handled=True, handler_status="idle", started_at=since)

    def seen(*children):
        f = Facts(state="todo", type="work", children=children)
        return f, cards.doing(f, [], [], resting, at={}, entered=since, now=now), cards.stalls_at(f, "idle", since, "")

    f, doing, at = seen((2, "success"), (3, ""))
    assert f.children_at_work == (3,) and at == "" and not doing.stalled
    f, doing, at = seen((2, "success"), (3, "failure"))
    assert f.children_at_work == () and at == "2026-11-19T10:30:00Z" and doing.stalled
    assert seen()[2] == "2026-11-19T10:30:00Z"  # a card with no sub-card is a candidate as before

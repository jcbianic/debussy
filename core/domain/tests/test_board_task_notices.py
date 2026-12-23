"""What Board tells its task stewards, as data (card 410, T3): which stalled cards are told to which steward, once per stop, and the first of its pool
with a place. The producer is pure and decides on what it is given: no ledger, no agent. Moved from `test_card_summons.py` with the rule."""

from dataclasses import dataclass

from debussy.board.notices import watched
from debussy.board.reliefs import relief_text
from debussy.card import model as d
from debussy.kernel.caller import DIRECTOR, Party


@dataclass(frozen=True)
class Posting:
    """What a board gives a task steward as its post, as a notice reads it."""

    role: str
    brief: str
    after: int = 0
    pruning: bool = False
    archiving: bool = False
    threshold: int = 0
    pool: int = 0
    stalled: int = 0
    tries: int = 2
    relieve_after: int = 0


def card(id, state="staging", at="2026-11-10T10:00:00Z", title="T"):
    return d.CardEntry(title, "", id=id, board="b", state=state, state_at=at)


def test_what_a_task_steward_reads_of_its_board_is_the_name_never_the_id():
    a = card(1, "staging", at="2026-11-10T09:00:00Z")
    o = Posting(role="watcher", brief="", pool=2)
    (task,) = watched("ebkzx9", [(a, "2026-11-10T09:01:00Z", False, "", "")], {}, {}, o, "2026-11-10T10:00:00Z", {}, "Debussy")
    assert task.steward is not None and task.steward.title == "Task Steward 1 du board Debussy"
    assert "ebkzx9" not in relief_text("ebkzx9", "task-1", [(1, "T", "staging", "", 0, 0)], "Debussy")


def test_a_stalled_card_goes_to_its_keeper_else_the_first_task_steward_with_a_place_else_a_new_one():
    o = Posting(role="watcher", brief="", pool=2)
    cards = [(card(i), f"2026-11-10T09:0{i}:00Z", False, "", "") for i in (1, 2, 3, 4, 5)]
    kept = {4: "task-b-1", 5: "task-b-2"}
    out = watched("b", cards, {3: ("2026-11-10T09:03:00Z",)}, kept, o, "2026-11-10T10:00:00Z")
    assert [(s.card.id, s.steward.name) for s in out if s.steward] == [(1, "task-b-1"), (2, "task-b-2"), (4, "task-b-1"), (5, "task-b-2")]
    assert [s.card.id for s in out] == [1, 2, 4, 5]
    assert (out[0].kind, out[0].key, out[0].keeper) == ("watch", (card(1).state_at, "1", "2026-11-10T09:01:00Z"), "task-b-1")
    assert "il y a 59 min" in out[0].text and "Essai 1/2" in out[0].text
    assert out[0].steward is not None and out[0].steward.title == "Task Steward 1 du board b"
    assert [(s.steward.name, s.steward.thread) for s in out if s.steward] == [
        ("task-b-1", "task:1"),
        ("task-b-2", "task:2"),
        ("task-b-1", "task:1"),
        ("task-b-2", "task:2"),
    ]


def test_a_stalled_card_with_every_pool_full_gets_a_new_task_steward():
    o = Posting(role="watcher", brief="", pool=1)
    out = watched(
        "b",
        [(card(1), "2026-11-10T09:01:00Z", False, "", ""), (card(2), "2026-11-10T09:02:00Z", False, "", "")],
        {},
        {},
        o,
        "2026-11-10T10:00:00Z",
    )
    assert [s.steward.name for s in out if s.steward] == ["task-b-1", "task-b-2"]


def test_a_key_counted_past_the_tries_with_the_directors_answer_is_told_again_at_the_last_try():
    @dataclass(frozen=True)
    class Line:
        actor: Party = DIRECTOR
        at: str = "2026-11-10T09:00:00Z"

    o = Posting(role="watcher", brief="", pool=2, stalled=15)
    c = card(1)
    told = {1: (c.state_at, "3", "2026-11-10T08:00:00Z")}
    since = "2026-11-10T09:01:00Z"
    (task,) = watched("b", [(c, since, False, "", "")], told, {}, o, "2026-11-10T10:00:00Z", {1: "question"}, last={1: Line()})
    assert task.steward is not None and task.ask is None
    assert task.key == (c.state_at, "2", since)

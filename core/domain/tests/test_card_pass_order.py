"""The order of the engine's pass, pinned: on each board, in the order of the boards' names, the cards that wait are started (the capacity tests
show it), then the line announced, the posts woken, the parent cards reunited and the cards at rest that owe a piece told, which is Card's; then Board's, the stage stewards told (the
archivist at most `ARCHIVED_PER_PASS` cards, the budget flowing from one board's stage to the next's), the stalled watched and the figures over
their targets told, board by board, then the routines' cards opened (card 410: the stewards passed to Board, after Card's steps)."""

from itertools import pairwise
from typing import Any

import pytest

from debussy.card import Change, NewCard

HYGIENE = '[board]\nname = "B"\n[[types]]\nid = "work"\n[[states]]\nid = "todo"\n'


@pytest.mark.proves("410:C6")
def test_the_pass_goes_card_then_board_in_the_same_steps_and_the_archivist_budget_flows(world, monkeypatch):
    for board in ("zeta", "alpha"):
        world.define(board, HYGIENE)
    world.cards.create(NewCard(title="z", board="zeta"))
    world.cards.create(NewCard(title="a", board="alpha"))
    seen: list[tuple[str, ...]] = []
    budgets: list[Any] = []

    def spy(owner, step, result=None):
        def run(self, board, *args, **kw):
            seen.append((owner, board, step))
            if step == "stage":
                budgets.append((board, args[1] if len(args) > 1 else kw.get("archivable")))
            return result

        return run

    for step in ("announce", "wakes", "reunions", "owings"):
        monkeypatch.setattr(type(world.cards._pass), step, spy("card", step))
    monkeypatch.setattr(type(world.boards._stewards), "stage", spy("board", "stage", 2))
    for step in ("watch", "targets"):
        monkeypatch.setattr(type(world.boards._tasks), step, spy("board", step))

    world.debussy.sweep()
    ours = [(o, b, s) for o, b, s in seen if b in ("alpha", "zeta")]
    card_steps = ["announce", "wakes", "reunions", "owings"]
    assert ours == (
        [("card", b, s) for b in ("alpha", "zeta") for s in card_steps]
        + [("board", b, "stage") for b in ("alpha", "zeta")]
        + [("board", b, s) for b in ("alpha", "zeta") for s in ("watch", "targets")]
    )
    left = [n for _, n in budgets]  # every board's stage is asked what is left, in the order of the names
    assert left[0] == 3 and all(
        b == a - 2 for a, b in pairwise(left)
    )  # the budget flows: 3 for the first board, minus the 2 each stage told


RONDE = """
[board]
name = "Ronde"

[[types]]
id = "work"
handler = "card-handler"

[watch]
steward = "gardien"
stalled = "1m"

[[states]]
id = "build"

[[states]]
id = "staging"
steward = "promoter"

[[states]]
id = "done"
end = "success"
"""


@pytest.mark.proves("410:C6")
def test_a_card_stopped_is_watched_then_told_to_its_stage_steward_and_its_task_steward_is_relieved_when_it_ends(world):
    world.define("ronde", RONDE)
    c = world.cards.create(NewCard(title="a", board="ronde")).id
    world.agent.finish(world.sessions.get(f"card-{c}").runs[-1].id)
    world.sessions.sweep()
    for _ in range(120):  # two minutes: past `stalled = "1m"`
        world.clock()
    world.debussy.sweep()
    assert world.boards.holding("ronde").kept == {c: "task-ronde-1"}  # told to a task steward by Board's pass
    world.cards.set(str(c), Change.to_state("staging"))
    assert [e.kind for e in world.journal.of(f"card:{c}") if e.kind in ("staged", "watch")] == [
        "watch",
        "staged",
    ]  # then to the stage steward
    keeper = world.assignments.get("task-ronde-1").assignment.current.id
    world.agent.finish(world.sessions.get(keeper).runs[-1].id, result="Gardée.")  # a keeper that works is not archived
    world.sessions.sweep()
    world.cards.set(str(c), Change.to_state("done"))
    world.debussy.sweep()
    assert world.boards.holding("ronde").kept == {}  # the card ended: its place is free
    assert [e.text for e in world.journal.of("board:ronde") if e.kind == "rotation"] == ["task-ronde-1 : rotation finie"]

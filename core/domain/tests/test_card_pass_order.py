"""The order of the engine's pass, pinned: on each board, in the order of the boards' names, the cards that wait are started (the capacity tests
show it), then the line announced, the posts woken, the parent cards reunited and the stalled watched, which is Card's; then Board's, the stage
stewards told (the archivist at most `ARCHIVED_PER_PASS` cards, the budget flowing from one board's stage to the next's), then the routines' cards
opened (card 410: stage passed to Board, after Card's steps)."""

from itertools import pairwise
from typing import Any

import pytest

from debussy.card import NewCard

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

    for step, result in (("announce", None), ("wakes", None), ("reunions", None), ("watch", None)):
        monkeypatch.setattr(type(world.cards._pass), step, spy("card", step, result))
    monkeypatch.setattr(type(world.boards._stewards), "stage", spy("board", "stage", 2))

    world.sweep()
    ours = [(o, b, s) for o, b, s in seen if b in ("alpha", "zeta")]
    card_steps = ["announce", "wakes", "reunions", "watch"]
    assert ours == [("card", b, s) for b in ("alpha", "zeta") for s in card_steps] + [("board", b, "stage") for b in ("alpha", "zeta")]
    left = [n for _, n in budgets]  # every board's stage is asked what is left, in the order of the names
    assert left[0] == 3 and all(
        b == a - 2 for a, b in pairwise(left)
    )  # the budget flows: 3 for the first board, minus the 2 each stage told

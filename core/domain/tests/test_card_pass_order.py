"""The order of the engine's pass, pinned before it moves: on each board, in the order of the boards' names, the cards that wait are
started (the capacity tests show it), then the routines' cards opened, then the line announced, the stage masters told, the posts woken and the stalled watched; what
the archivist may still be told of this pass flows from one board's stage to the next's."""

from typing import Any

from debussy.card import Cards, NewCard

HYGIENE = '[board]\nname = "B"\n[[types]]\nid = "work"\n[[states]]\nid = "todo"\n'


def test_the_pass_goes_board_by_board_in_the_same_steps_and_the_archivist_budget_flows(world, monkeypatch):
    for board in ("zeta", "alpha"):
        world.define(board, HYGIENE)
    world.cards.create(NewCard(title="z", board="zeta"))
    world.cards.create(NewCard(title="a", board="alpha"))
    seen: list[tuple[str, ...]] = []
    budgets: list[Any] = []

    def spy(step, result=None):
        def run(self, board, *args, **kw):
            seen.append((board, step))
            if step == "stage":
                budgets.append(args[1] if len(args) > 1 else kw.get("archivable"))
            return result

        return run

    for step, result in (("wakes", None), ("watch", None)):
        monkeypatch.setattr(Cards, f"_{step}", spy(step, result))
    for step, result in (("announce", None), ("stage", 2)):
        monkeypatch.setattr(type(world.cards._pass), step, spy(step, result))

    def opened(self, board, rules, cycles):
        seen.append((board, "opened"))
        return []

    monkeypatch.setattr(type(world.cards._pass), "open_due", opened)
    world.cards.sweep()
    steps = ["opened", "announce", "stage", "wakes", "watch"]
    ours = [(b, s) for b, s in seen if b in ("alpha", "zeta")]
    assert ours == [(b, s) for b in ("alpha", "zeta") for s in steps]
    assert budgets[-2] == 3 and budgets[-1] == 1  # 3 for the first board, minus the 2 its stage told

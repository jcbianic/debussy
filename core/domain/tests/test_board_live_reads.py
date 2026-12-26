"""Opening a board and running the pass load the agents still on duty, never its history (card 638): what `owned_by` and the
sessions' `find` hand back is the same with 1 archived assignment as with 150."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.card import Change, NewCard
from debussy.kernel.caller import DIRECTOR

BOARD = (
    '[board]\nname = "Deux"\nsteward = "messiaen"\n[watch]\nsteward = "messiaen"\nstalled = "30m"\n'
    '[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'
)


def aged(world, archived: int):
    """A world whose board has one steward's conversation on duty and `archived` ones archived, of both posts' threads."""
    w = type(world)()
    w.define("b", BOARD)
    w.boards.tell("b", "Bonjour.")
    for n in range(archived):
        thread = "steward" if n % 2 else "stage:todo"
        told = w.assignments.tell(
            AssignmentTell(name=f"old-{n}", text="x", birth=Birth(role="messiaen", owner="board:b", thread=thread)), DIRECTOR
        )
        w.sessions.archive(told.session)
    return w


def loaded(w, monkeypatch, act) -> tuple[int, int]:
    """The assignments and the sessions that `owned_by` and `find` hand back while `act` runs."""
    seen = [0, 0]
    owned_by, find = w.assignments.owned_by, w.sessions.find

    def owned(*args, **kwargs):
        found = owned_by(*args, **kwargs)
        seen[0] += sum(len(o.assignments) for o in found.values())
        return found

    def sessions(*args, **kwargs):
        found = find(*args, **kwargs)
        seen[1] += len(found)
        return found

    with monkeypatch.context() as m:
        m.setattr(w.assignments, "owned_by", owned)
        m.setattr(w.sessions, "find", sessions)
        act(w.boards)
    return seen[0], seen[1]


def assert_flat(world, monkeypatch, act):
    one = loaded(aged(world, 1), monkeypatch, act)
    assert one[0] > 0 and loaded(aged(world, 150), monkeypatch, act) == one


@pytest.mark.proves("638:C5")
@pytest.mark.parametrize("act", [lambda b: b.get("b"), lambda b: b.recruits.on_board("b")], ids=["get", "recruits"])
def test_opening_a_board_loads_no_more_with_150_archived_assignments_than_with_1(world, monkeypatch, act):
    assert_flat(world, monkeypatch, act)


@pytest.mark.parametrize("act", [lambda b: b.posts(), lambda b: b.sync(), lambda b: b.sweep()], ids=["posts", "sync", "sweep"])
def test_the_posts_and_the_pass_load_no_archived_assignment(world, monkeypatch, act):
    assert_flat(world, monkeypatch, act)


def delivered(world, cards: int):
    """A world with `cards` delivered cards whose handler has finished, and one card whose handler works."""
    w = type(world)(cap=40)
    w.define("b", '[[types]]\nid = "idea"\nhandler = "card-handler"\n' + BOARD)
    for n in range(cards + 1):
        card = w.cards.create(NewCard(title=f"Carte {n}", board="b"))
        if n < cards:
            w.agent.finish(w.sessions.get(w.cards.get(str(card.id)).handler.name).runs[-1].id)
            w.sessions.sweep()
            w.cards.set(str(card.id), Change.to_state("done"))
    return w


@pytest.mark.proves("656:C2")
def test_who_works_loads_no_more_with_30_delivered_cards_than_with_1(world, monkeypatch):
    one = loaded(delivered(world, 1), monkeypatch, lambda b: b.stewards.on_board("b"))
    assert one[0] > 0 and loaded(delivered(world, 30), monkeypatch, lambda b: b.stewards.on_board("b")) == one

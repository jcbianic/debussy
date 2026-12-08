"""The Board Steward told of a card over a target (ADR 0078, card 83): the pure producer `targeted` (once per proof, what rearms it, nobody
told when the board has no steward) and the pass that delivers it (a message, a `told` line of the board's journal signed `engine`, nothing
for a card put aside, nothing read on a board without targets). Through the interface, on an in-memory ledger."""

import pytest

from debussy.card import Change, NewCard
from debussy.card import model as d
from debussy.cycle import Gap

TYPE, STATE = "work", "build"
AT = "2026-11-20T10:00:00Z"
COST = Gap("cost", "", 11.2, 8.0)
LEAD = Gap("lead", "", 7200, 3600)
STAY = Gap("stay", STATE, 1200, 900)


def card(id=12, type=TYPE, state=STATE, at=AT):
    return d.CardEntry("Une carte", "", id=id, board="b", type=type, state=state, state_at=at)


def tell(text, caller):
    return True


def test_a_card_over_a_target_is_told_once():
    c = card()
    out = d.targeted("b", [(c, (COST, LEAD, STAY))], {}, tell)
    assert [s.proof for s in out] == [
        d.Proof("target-cost", (TYPE,)),
        d.Proof("target-lead", (TYPE,)),
        d.Proof("target-stay", (STATE, AT)),
    ]
    assert all(s.wake is tell and s.tell and s.steward is None for s in out)
    assert out[0].text == (
        "La carte 12 « Une carte » (type work) est hors cible : coût 11,20 $ pour 8 $ visés. Relis-la : `debussy card show --id 12`."
    )
    assert "délai 2 h pour une cible de 1 h" in out[1].text and "séjour de 20 min à l'état `build` pour une cible de 15 min" in out[2].text
    told: dict[d.TargetKind, dict[int, tuple[str, ...]]] = {
        "target-cost": {12: (TYPE,)},
        "target-lead": {12: (TYPE,)},
        "target-stay": {12: (STATE, AT)},
    }
    assert d.targeted("b", [(c, (COST, LEAD, STAY))], told, tell) == []


def test_a_figure_under_its_target_is_told_to_no_one():
    assert d.targeted("b", [(card(), (Gap("cost", "", 8.0, 8.0),))], {}, tell) == []


def test_a_new_entry_in_a_state_rearms_its_stay():
    told: dict[d.TargetKind, dict[int, tuple[str, ...]]] = {"target-stay": {12: (STATE, AT)}}
    again = card(at="2026-11-20T11:00:00Z")
    (out,) = d.targeted("b", [(again, (STAY,))], told, tell)
    assert out.proof == d.Proof("target-stay", (STATE, again.state_at))


def test_a_new_type_rearms_cost_and_lead():
    told: dict[d.TargetKind, dict[int, tuple[str, ...]]] = {"target-cost": {12: (TYPE,)}, "target-lead": {12: (TYPE,)}}
    out = d.targeted("b", [(card(type="idea"), (COST, LEAD))], told, tell)
    assert [s.proof for s in out] == [d.Proof("target-cost", ("idea",)), d.Proof("target-lead", ("idea",))]


def test_with_no_steward_the_proof_is_kept_and_nobody_is_told():
    (out,) = d.targeted("b", [(card(), (COST,))], {}, None)
    assert out.tell is False and out.wake is None and out.proof == d.Proof("target-cost", (TYPE,))


# ---- through the pass

BOARD = """
[board]
name = "Cibles"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""
TARGETS = "\n[targets]\ncost = { work = 2.0 }\nstay = { build = '15m' }\n"


def at(hour, minute=0):
    return f"2026-11-20T{hour:02d}:{minute:02d}:00Z"


def born(w, cost=3.0):
    """A card of the board, its handler's run costing `cost`, in `build`."""
    w.at = at(10)
    n = w.cards.create(NewCard(title="Une carte", board="cibles", type="work")).id
    w.agent.finish(w.sessions.get(f"card-{n}").runs[0].id, cost=cost)
    w.sessions.sweep()
    w.cards.set(str(n), Change.to_state("build"))
    return n


def said(w):
    """What the Board Steward was told, in order, by the engine's pass (a message that came with the card's number)."""
    found = []
    for a in w.assignments.owned_by(["board:cibles"])["board:cibles"].assignments:
        if a.current is not None:
            found += [m.body for m in w.sessions.get(a.current.id).messages if "est hors cible" in m.body]
    return found


def told_lines(w):
    return [(x.actor, x.kind) for x in w.journal.page("board:cibles").lines if x.kind == "told"]


def test_the_pass_tells_the_board_steward_once_with_a_told_line_of_the_engine(world):
    world.define("cibles", BOARD + TARGETS)
    n = born(world)
    world.cards.sweep()
    (message,) = said(world)
    assert f"La carte {n} « Une carte » (type work) est hors cible : coût 3,00 $ pour 2 $ visés." in message
    assert f"debussy card show --id {n}" in message
    assert told_lines(world) == [("engine:sweep", "told")]
    world.cards.sweep()
    world.cards.sweep()
    assert len(said(world)) == 1 and len(told_lines(world)) == 1


def test_the_net_stay_over_its_target_tells_the_steward(world):
    world.define("cibles", BOARD + TARGETS.replace("cost = { work = 2.0 }\n", ""))
    n = born(world)
    world.at = at(10, 10)
    world.cards.sweep()
    assert said(world) == []
    world.at = at(10, 30)
    world.cards.sweep()
    (message,) = said(world)
    assert f"La carte {n}" in message and "séjour de 30 min à l'état `build` pour une cible de 15 min" in message


def test_with_no_steward_nothing_is_told_and_nothing_is_said_again(world):
    world.define("cibles", BOARD.replace('name = "Cibles"', 'name = "Cibles"\nsteward = false') + TARGETS)
    n = born(world)
    world.cards.sweep()
    world.cards.sweep()
    assert said(world) == [] and told_lines(world) == []
    assert world.cards.get(str(n)).activity.missed == ["cost"]  # the proof is kept: judged once, nobody told


def test_a_card_put_aside_is_told_nothing_and_its_gap_is_told_once_it_resumes(world):
    world.define("cibles", BOARD + TARGETS)
    n = born(world)
    world.cards.set(str(n), Change.aside())
    world.cards.sweep()
    assert said(world) == [] and world.cards.get(str(n)).activity.missed == []
    world.cards.set(str(n), Change.aside(on=False))
    world.cards.sweep()
    assert len(said(world)) == 1


def test_a_card_that_enters_another_state_rearms_its_stay(world):
    world.define(
        "cibles",
        BOARD.replace('id = "done"', 'id = "review"\n\n[[states]]\nid = "done"') + "\n[targets]\nstay = { build = '1m', review = '1m' }\n",
    )
    n = born(world)
    world.at = at(10, 5)
    world.cards.sweep()
    world.cards.set(str(n), Change.to_state("review"))
    world.at = at(10, 10)
    world.cards.sweep()
    assert [m.split("l'état `")[1].split("`")[0] for m in said(world)] == ["build", "review"]


@pytest.mark.parametrize("declared", ["", '\n[targets.usual]\ncoverage = { side = "low", low = 80 }\ncost = { side = "high" }\n'])
def test_a_board_without_targets_reads_nothing_more(world, declared):
    world.define("cibles", BOARD + declared)  # tracked figures alone ask nothing of the pass (ADR 0078, D5)
    n = born(world)
    world.cards.sweep()
    assert said(world) == [] and world.cards.get(str(n)).activity.missed == []


def test_the_activity_says_which_figures_the_pass_judged_over(world):
    world.define("cibles", BOARD + TARGETS)
    n = born(world)
    assert world.cards.get(str(n)).activity.missed == []  # nothing judged yet
    world.cards.sweep()
    assert world.cards.get(str(n)).activity.missed == ["cost"]
    world.at = at(10, 30)
    world.cards.sweep()
    assert world.cards.get(str(n)).activity.missed == ["cost", "stay"]
    world.cards.set(str(n), Change.to_state("done"))
    assert world.cards.get(str(n)).activity.missed == ["cost"]  # its stay was of a state it left; its cost still holds


def test_usual_beside_a_cost_tells_what_the_cost_alone_tells(world):
    world.define("cibles", BOARD + "\n[targets]\ncost = { work = 2.0 }\n")
    n = born(world)
    world.cards.sweep()
    alone = said(world)
    world.define("cibles", BOARD + '\n[targets]\ncost = { work = 2.0 }\n[targets.usual]\ncoverage = { side = "low", low = 80 }\n')
    assert world.cards.get(str(n)).activity.missed == ["cost"] and said(world) == alone and len(alone) == 1

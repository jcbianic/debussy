"""Dependencies of the plan: an intake blocked by others, the frontier (the ready intakes whose every blocker is finished), the refusals
(a cycle, an intake that has its card), and what a merge or a drop does to the graph. Through the interface, on an in-memory ledger."""

from __future__ import annotations

import pytest

from debussy.card import Change
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.plan import Cut, NewFeature, NewIdea, PlanChange

BOARD = """
[board]
name = "Produit"

[[types]]
id = "idea"
label = "Idée"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"

[[states]]
id = "closed"
end = "failure"
"""


@pytest.fixture
def w(world):
    world.define("p", BOARD)
    return world


def idea(w, title: str, ready: bool = True) -> str:
    key = str(w.plans.create(NewIdea(title=title, brief="b"), DIRECTOR).key)
    if ready:
        w.plans.set(key, PlanChange.triaged("ready", board="p", type="idea", brief="b"), DIRECTOR)
    return key


def block(w, key: str, *by: str):
    return w.plans.set(key, PlanChange.blocked_by(*by), DIRECTOR)


def refused(w, code: str, do, kind=Kind.REFUSED) -> DomainError:
    with pytest.raises(DomainError) as e:
        do()
    assert (e.value.kind, e.value.code) == (kind, code)
    return e.value


def seen(w, key: str):
    return next(t.intake for c in w.plans.read(Cut()).columns for t in c.tiles if t.intake.key == key)


def frontier(w, scope: str) -> list[str]:
    return list(w.plans.read(Cut(scope=scope)).feature.frontier)


def finish(w, key: str, to: str = "done") -> None:
    w.cards.set(str(w.plans.arm(key, DIRECTOR).id), Change.to_state(to))


def tables(w):
    names = ("plan_intakes", "plan_features", "plan_blocks", "plan_definition")
    return [tuple(r) for t in names for r in w.ledger.db.execute(f"SELECT * FROM {t} ORDER BY 1, 2")]


def test_an_intake_blocked_by_another_says_who_blocks_it_and_is_not_in_the_frontier(w):
    a, b = idea(w, "A"), idea(w, "B")
    block(w, a, b)
    got = seen(w, a)
    assert (got.blocked, [(x.key, x.title, x.holds) for x in got.blockers]) == (True, [(b, "B", True)])
    assert seen(w, b).blocked is False


def test_blocking_is_a_decision_that_undoes_itself(w):
    a, b, c = idea(w, "A"), idea(w, "B"), idea(w, "C")
    block(w, a, b)
    done = block(w, a, c)
    assert [x.key for x in seen(w, a).blockers] == [c]
    w.plans.set(a, done.before, DIRECTOR)
    assert [x.key for x in seen(w, a).blockers] == [b]


@pytest.mark.parametrize("mode", ["self", "armed", "dropped", "merged"])
def test_blocking_is_refused_on_oneself_or_on_an_intake_that_is_armed_dropped_or_merged(w, mode):
    a, b = idea(w, "A"), idea(w, "B")
    if mode == "armed":
        w.plans.arm(a, DIRECTOR)
    if mode == "dropped":
        w.plans.set(a, PlanChange.dropped("non"), DIRECTOR)
    if mode == "merged":
        w.plans.set(a, PlanChange.merged(b), DIRECTOR)
    before = tables(w)
    code = {"self": "BLOCK_SELF", "armed": "ARMED", "dropped": "DROPPED", "merged": "MERGED"}[mode]
    refused(w, code, lambda: block(w, a, a if mode == "self" else b), Kind.INVALID if mode == "self" else Kind.REFUSED)
    assert tables(w) == before


def test_a_blocker_that_does_not_exist_is_not_found(w):
    refused(w, "NOT_FOUND", lambda: block(w, idea(w, "A"), "intake:99"), Kind.NOT_FOUND)


def test_a_block_that_closes_a_cycle_is_refused_and_writes_nothing(w):
    a, b, c = idea(w, "A"), idea(w, "B"), idea(w, "C")
    block(w, a, b)
    block(w, b, c)
    before = tables(w)
    refused(w, "CYCLE", lambda: block(w, c, a))
    assert tables(w) == before


def test_a_merge_that_would_close_a_cycle_is_refused(w):
    a, b, c = idea(w, "A"), idea(w, "B"), idea(w, "C")
    block(w, a, c)
    block(w, c, b)  # A waits for C, which waits for B
    before = tables(w)
    refused(w, "CYCLE", lambda: w.plans.set(a, PlanChange.merged(b), DIRECTOR))
    assert tables(w) == before


def test_the_blockers_of_a_merged_intake_hold_for_the_one_that_stays(w):
    a, b, c = idea(w, "A"), idea(w, "B"), idea(w, "C")
    block(w, a, c)
    w.plans.set(a, PlanChange.merged(b), DIRECTOR)
    assert [x.key for x in seen(w, b).blockers] == [c]


def test_an_intake_blocked_by_a_merged_one_waits_for_the_one_that_stays(w):
    a, b, c = idea(w, "A"), idea(w, "B"), idea(w, "C")
    block(w, a, c)
    w.plans.set(c, PlanChange.merged(b), DIRECTOR)
    assert [x.key for x in seen(w, a).blockers] == [b]


def test_undoing_the_merge_then_the_drop_brings_back_a_graph_without_cycle(w):
    a, b, c = idea(w, "A"), idea(w, "B"), idea(w, "C")
    block(w, a, c)
    merged = w.plans.set(b, PlanChange.merged(a), DIRECTOR)  # B joins A: fine
    dropped = w.plans.set(c, PlanChange.dropped("non"), DIRECTOR)
    assert seen(w, a).blocked is False  # a dropped blocker blocks no more
    w.plans.set(c, dropped.before, DIRECTOR)
    w.plans.set(b, merged.before, DIRECTOR)
    assert [x.key for x in seen(w, a).blockers] == [c] and seen(w, b).blockers == []
    refused(w, "CYCLE", lambda: block(w, c, a))


def test_a_blocker_that_is_finished_blocks_no_more_and_one_that_failed_blocks_and_says_so(w):
    a, ok, ko = idea(w, "A"), idea(w, "Ok"), idea(w, "Ko")
    block(w, a, ok, ko)
    finish(w, ok)
    finish(w, ko, "closed")
    got = {x.key: (x.phase, x.holds) for x in seen(w, a).blockers}
    assert got == {ok: ("finished", False), ko: ("failed", True)} and seen(w, a).blocked


def test_the_frontier_is_the_ready_intakes_whose_every_blocker_is_finished(w):
    f = str(w.plans.create(NewFeature(title="F"), DIRECTOR).key)
    free, waits, raw, done = idea(w, "Libre"), idea(w, "Attend"), idea(w, "Brute", ready=False), idea(w, "Finie")
    for key in (free, waits, raw, done):
        w.plans.set(key, PlanChange.attached(f), DIRECTOR)
    block(w, waits, done)
    assert set(frontier(w, f)) == {free, done}  # `waits` waits for `done`, `raw` is not ready
    finish(w, done)
    assert set(frontier(w, f)) == {free, waits}  # the finished one is armed: no longer to arm


def test_arming_a_blocked_intake_is_refused_with_its_blockers_named(w):
    a, b = idea(w, "A"), idea(w, "Le bloqueur")
    block(w, a, b)
    e = refused(w, "BLOCKED", lambda: w.plans.arm(a, DIRECTOR))
    assert b in e.why and "Le bloqueur" in e.why
    assert w.cards.list().cards == []


def test_a_blocker_whose_card_ends_frees_the_intake_without_a_write_of_the_plan(w):
    a, b = idea(w, "A"), idea(w, "B")
    block(w, a, b)
    w.cards.set(str(w.plans.arm(b, DIRECTOR).id), Change.to_state("framing"))
    refused(w, "BLOCKED", lambda: w.plans.arm(a, DIRECTOR))
    card = w.cards.list().cards[0].id
    w.cards.set(str(card), Change.to_state("done"))
    before = tables(w)
    assert seen(w, a).blocked is False
    assert tables(w) == before
    w.plans.arm(a, DIRECTOR)


def test_a_blocker_that_failed_frees_nothing(w):
    a, b = idea(w, "A"), idea(w, "B")
    block(w, a, b)
    finish(w, b, "closed")
    refused(w, "BLOCKED", lambda: w.plans.arm(a, DIRECTOR))

"""The Plan brick through its interface: an idea is typed in raw, then sorted (ready, unclear, dropped, merged), and each decision
can be undone by the change `set` handed back."""

from __future__ import annotations

from contextlib import suppress

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.plan import Cut, NewIdea, Plan, PlanChange, wire
from debussy.schema import open_ledger

CUT = Cut(columns="horizon", rows="none", scope="all")


@pytest.fixture
def ledger() -> Ledger:
    return open_ledger(":memory:")


@pytest.fixture
def plan(ledger: Ledger) -> Plan:
    return wire(ledger)


def idea(plan: Plan, title: str = "Un tri des idées") -> str:
    return plan.create(NewIdea(title=title, brief="Pour ne pas les perdre"), DIRECTOR).key


def seen(plan: Plan, key: str):
    return next(t.intake for c in plan.read(CUT).columns for t in c.tiles if t.intake and t.intake.key == key)


def refused(kind: Kind, plan: Plan, key: str, change: PlanChange) -> str:
    with pytest.raises(DomainError) as e:
        plan.set(key, change, DIRECTOR)
    assert e.value.kind == kind
    return e.value.code


def test_an_idea_typed_in_is_raw_and_no_card_is_born(plan: Plan):
    key = idea(plan)
    got = seen(plan, key)
    assert (got.triage, got.card, got.source, got.created_by) == ("raw", None, "idea", "director")
    assert [i.key for i in plan.read(CUT).triage] == [key]


def test_an_idea_needs_a_title(plan: Plan):
    with pytest.raises(DomainError) as e:
        plan.create(NewIdea(title="  "), DIRECTOR)
    assert e.value.kind == Kind.INVALID


@pytest.mark.parametrize("missing", ["board", "type", "brief"])
def test_ready_is_refused_without_a_board_a_type_or_a_brief(plan: Plan, missing: str):
    key = idea(plan)
    whole = {"board": "self", "type": "feature", "brief": "Écrire le tri"}
    code = refused(Kind.INVALID, plan, key, PlanChange.triaged("ready", **{**whole, missing: ""}))
    assert code == "NOT_READY"
    assert seen(plan, key).triage == "raw"


def test_ready_and_unclear_leave_the_list_to_triage(plan: Plan):
    a, b = idea(plan, "A"), idea(plan, "B")
    plan.set(a, PlanChange.triaged("ready", board="self", type="feature", brief="Écrire"), DIRECTOR)
    plan.set(b, PlanChange.triaged("unclear"), DIRECTOR)
    assert plan.read(CUT).triage == []
    assert (seen(plan, a).triage, seen(plan, b).triage) == ("ready", "unclear")


def test_dropped_is_refused_without_a_reason(plan: Plan):
    key = idea(plan)
    assert refused(Kind.INVALID, plan, key, PlanChange.dropped("  ")) == "REASON"
    assert seen(plan, key).triage == "raw"


def test_a_dropped_idea_leaves_the_plan_and_says_why(plan: Plan):
    key = idea(plan)
    plan.set(key, PlanChange.dropped("en double"), DIRECTOR)
    assert [t for c in plan.read(CUT).columns for t in c.tiles] == []
    assert plan.read(CUT).triage == []


def test_merge_is_refused_into_itself_a_dropped_or_a_merged_intake(plan: Plan):
    a, b, c, d = (idea(plan, x) for x in "ABCD")
    plan.set(b, PlanChange.dropped("non"), DIRECTOR)
    plan.set(c, PlanChange.merged(a), DIRECTOR)
    assert refused(Kind.INVALID, plan, a, PlanChange.merged(a)) == "MERGE_SELF"
    assert refused(Kind.REFUSED, plan, d, PlanChange.merged(b)) == "MERGE_INTO_DROPPED"
    assert refused(Kind.REFUSED, plan, d, PlanChange.merged(c)) == "MERGE_INTO_MERGED"
    assert refused(Kind.NOT_FOUND, plan, d, PlanChange.merged("intake:99")) == "NOT_FOUND"
    assert seen(plan, d).triage == "raw"


def test_an_unknown_intake_is_not_found(plan: Plan):
    assert refused(Kind.NOT_FOUND, plan, "intake:99", PlanChange.dropped("x")) == "NOT_FOUND"


def test_a_horizon_the_file_does_not_declare_is_refused(plan: Plan):
    assert refused(Kind.INVALID, plan, idea(plan), PlanChange.placed("someday", after="")) == "HORIZON"


def variants(plan: Plan) -> list[tuple[str, PlanChange]]:
    """Every variant of `PlanChange`, with the key of an intake it applies to; a second intake gives `merged` and `placed` something to name."""
    other = idea(plan, "Autre")
    plan.set(other, PlanChange.placed("next"), DIRECTOR)  # in `next`, where `placed` follows it
    return [
        ("ready", PlanChange.triaged("ready", board="self", type="feature", brief="Écrire")),
        ("unclear", PlanChange.triaged("unclear")),
        ("dropped", PlanChange.dropped("en double", done_by=12)),
        ("merged", PlanChange.merged(other)),
        ("placed", PlanChange.placed("next", after=other)),
    ]


@pytest.mark.parametrize("name", ["ready", "unclear", "dropped", "merged", "placed"])
@pytest.mark.parametrize("first", [None, "dropped", "ready", "placed"])
def test_set_the_change_handed_back_restores_the_reading(plan: Plan, name: str, first: str | None):
    key = idea(plan)
    todo = dict(variants(plan))
    if first:
        plan.set(key, todo[first], DIRECTOR)
    before = plan.read(CUT)
    changed = plan.set(key, todo[name], DIRECTOR)
    plan.set(key, changed.before, DIRECTOR)
    assert plan.read(CUT) == before


def test_no_change_names_a_card():
    assert "card" not in PlanChange.model_fields


def test_no_change_moves_a_card(plan: Plan, ledger: Ledger):
    key = idea(plan)
    n = int(key.split(":")[1])
    ledger.db.execute("UPDATE plan_intakes SET card = 7 WHERE id = ?", (n,))  # a card is armed by a later ticket: set it as that one will
    for _, change in variants(plan):
        with suppress(DomainError):  # an armed intake is refused some decisions (ARMED): none of them, taken or refused, touches its card
            plan.set(key, PlanChange.triaged("raw"), DIRECTOR)
            plan.set(key, change, DIRECTOR)
        assert ledger.db.execute("SELECT card FROM plan_intakes WHERE id = ?", (n,)).fetchone()[0] == 7


# -- the addressee (card 424)


def test_addressing_an_intake_is_undone_by_the_change_it_hands_back():
    from debussy.kernel.director import Login

    plan = wire(open_ledger(":memory:"), directors=lambda: [Login("boris", "Boris", "active", False)])
    key = idea(plan)
    done = plan.set(key, PlanChange.addressed("boris"), DIRECTOR)
    assert seen(plan, key).addressee == "boris"
    plan.set(key, done.before, DIRECTOR)
    assert seen(plan, key).addressee == ""
    plan.set(key, PlanChange.addressed("boris"), DIRECTOR)
    plan.set(key, PlanChange.addressed(""), DIRECTOR)  # emptied: no check, and nobody
    assert seen(plan, key).addressee == ""


def test_an_unknown_or_revoked_login_is_not_an_addressee():
    from debussy.kernel.director import Login

    plan = wire(open_ledger(":memory:"), directors=lambda: [Login("carl", "Carl", "revoked", False)])
    key = idea(plan)
    for who in ("nobody", "carl"):
        with pytest.raises(DomainError) as e:
            plan.set(key, PlanChange.addressed(who), DIRECTOR)
        assert (e.value.kind, e.value.code) == ("invalid", "ADDRESSEE")
    assert seen(plan, key).addressee == ""

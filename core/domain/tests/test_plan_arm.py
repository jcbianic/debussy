"""Arming an intake through the Plan brick: a ready intake is born as a card by Card's common creation (`NewCard` for an idea, `Arm` for an
issue), once; the intake then reads the state of its card, computed and never written; and `arming` says the load of its board, from the
ledger alone. Through the interface, on an in-memory ledger."""

from __future__ import annotations

import pytest

from debussy.board import GroupIssues
from debussy.card import Arm, Change, Split, SubCard
from debussy.git import Issue
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.director import Login
from debussy.kernel.errors import DomainError, Kind
from debussy.plan import Cut, NewIdea, PlanChange, TakeIssue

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
when = { children = "ended" }

[[states]]
id = "closed"
end = "failure"
"""

TABLEAU = Issue(12, "Le tableau", "https://github.com/acme/produit/issues/12", "Une page qui liste les cartes.")


@pytest.fixture
def w(world):
    world.define("p", BOARD)
    world.boards.group("p", GroupIssues(id="backlog", label="À cadrer"))
    world.on_github["acme/produit"] = [TABLEAU]
    return world


def ready_idea(w, title="Un tri des idées", brief="Pour ne pas les perdre") -> str:
    key: str = w.plans.create(NewIdea(title=title, brief=brief), DIRECTOR).key
    w.plans.set(key, PlanChange.triaged("ready", board="p", type="idea", brief=brief), DIRECTOR)
    return key


def ready_issue(w) -> str:
    key: str = w.plans.take(TakeIssue(board="p", group="backlog", number=12), DIRECTOR).key
    w.plans.set(key, PlanChange.triaged("ready", board="p", type="idea", brief="Une page qui liste les cartes."), DIRECTOR)
    return key


def seen(w, key):
    return next(t.intake for c in w.plans.read(Cut()).columns for t in c.tiles if t.intake.key == key)


def refused(w, key, kind, code):
    with pytest.raises(DomainError) as e:
        w.plans.arm(key, DIRECTOR)
    assert (e.value.kind, e.value.code) == (kind, code)


def test_a_ready_idea_is_born_as_a_card_with_its_title_its_brief_and_its_type(w):
    key = ready_idea(w)
    card = w.plans.arm(key, DIRECTOR)
    got = w.cards.get(str(card.id)).card
    assert (got.title, got.brief, got.board, got.type) == ("Un tri des idées", "Pour ne pas les perdre", "p", "idea")
    assert seen(w, key).card == card.id


SESSION = Caller("session", "s1")


def test_346_c5_a_session_that_arms_is_refused_and_no_card_is_born(w):
    key = ready_idea(w)
    with pytest.raises(DomainError) as e:
        w.plans.arm(key, SESSION)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR")
    assert w.cards.list().cards == []
    assert seen(w, key).card is None


def test_346_c5_a_session_may_triage_but_not_arm(w):
    key = w.plans.create(NewIdea(title="À trier"), SESSION).key
    w.plans.set(key, PlanChange.triaged("ready", board="p", type="idea", brief="b"), SESSION)
    assert seen(w, key).triage == "ready"


def test_a_ready_issue_is_born_by_arm_and_keeps_its_issue(w):
    key = ready_issue(w)
    card = w.plans.arm(key, DIRECTOR)
    assert w.cards.get(str(card.id)).card.issue == "acme/produit#12"
    assert seen(w, key).card == card.id


def test_an_intake_not_ready_is_refused_and_no_card_is_born(w):
    raw = w.plans.create(NewIdea(title="Brute"), DIRECTOR).key
    unclear = w.plans.create(NewIdea(title="Floue"), DIRECTOR).key
    w.plans.set(unclear, PlanChange.triaged("unclear"), DIRECTOR)
    for key in (raw, unclear):
        refused(w, key, Kind.REFUSED, "NOT_READY")
    assert w.cards.list().cards == []


def test_an_unknown_intake_is_not_found(w):
    refused(w, "intake:99", Kind.NOT_FOUND, "NOT_FOUND")


def test_a_second_arming_is_refused_and_one_card_is_born(w):
    key = ready_idea(w)
    first = w.plans.arm(key, DIRECTOR)
    refused(w, key, Kind.REFUSED, "ARMED")
    assert [c.id for c in w.cards.list().cards] == [first.id]


def test_two_armings_at_once_make_one_card(w):
    from concurrent.futures import ThreadPoolExecutor

    key = ready_idea(w)

    def go(_):
        try:
            return w.plans.arm(key, DIRECTOR).id
        except DomainError as e:
            return e.code

    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(go, range(8)))
    assert sorted(map(str, got)).count("ARMED") == 7 and len([g for g in got if isinstance(g, int)]) == 1
    assert len(w.cards.list().cards) == 1


def test_an_issue_armed_twice_is_refused_by_card_once_armed_from_the_board(w):
    key = ready_issue(w)
    w.cards.create(Arm(board="p", issue=12))  # armed from the board, behind the plan's back
    refused(w, key, Kind.REFUSED, "ARMED")
    assert len(w.cards.list().cards) == 1


def tables(w):
    return [tuple(r) for t in ("plan_intakes", "plan_definition") for r in w.ledger.db.execute(f"SELECT * FROM {t} ORDER BY 1")]


def test_an_intake_without_a_card_has_no_progress(w):
    assert seen(w, ready_idea(w)).progress is None


def test_an_armed_intake_says_where_its_card_is_and_a_finished_card_finishes_it_without_a_write_of_the_plan(w):
    key = ready_idea(w)
    card = w.plans.arm(key, DIRECTOR)
    at = seen(w, key).progress
    assert (at.card, at.phase, at.state) == (card.id, "working", "framing") and at.word
    w.cards.set(str(card.id), Change.to_state("done"))
    before = tables(w)
    assert seen(w, key).progress.phase == "finished"
    assert tables(w) == before  # computed from the card, never kept


def test_a_card_that_ends_in_failure_makes_the_intake_failed(w):
    key = ready_idea(w)
    w.cards.set(str(w.plans.arm(key, DIRECTOR).id), Change.to_state("closed"))
    assert seen(w, key).progress.phase == "failed"


def test_an_archived_card_is_said_archived_neither_finished_nor_working(w):
    key = ready_idea(w)
    w.cards.set(str(w.plans.arm(key, DIRECTOR).id), Change.archived(reason="en double"))
    assert seen(w, key).progress.phase == "archived"


def test_an_issue_armed_from_the_board_makes_its_intake_armed_without_a_write_of_the_plan(w):
    key = ready_issue(w)
    card = w.cards.create(Arm(board="p", issue=12))
    before = tables(w)
    got = seen(w, key)
    assert (got.card, got.progress.card, got.progress.phase) == (None, card.id, "working")
    assert tables(w) == before


def test_a_parent_card_shows_its_sub_cards_in_detail(w):
    key = ready_idea(w)
    mother = w.plans.arm(key, DIRECTOR).id
    made = w.cards.split(str(mother), Split(cards=[SubCard(title=t) for t in ("a", "b", "c", "d", "e")]))
    for m in made[:2]:
        w.cards.set(str(m.id), Change.to_state("done"))
    p = seen(w, key).progress
    assert (p.sub_done, p.sub_failed, p.sub_total) == (2, 0, 5)


def test_the_armed_intakes_are_in_the_live_column_and_leave_their_horizon(w):
    key = ready_idea(w)
    w.plans.set(key, PlanChange.placed("now"), DIRECTOR)
    other = ready_idea(w, "Une autre")
    w.plans.arm(key, DIRECTOR)
    cols = {c.key: [t.intake.key for t in c.tiles] for c in w.plans.read(Cut()).columns}
    assert cols["live"] == [key] and cols["now"] == [] and cols[""] == [other]
    assert next(c for c in w.plans.read(Cut()).columns if c.key == "live").live


def test_arming_tells_the_load_of_the_board_the_intake_would_be_armed_on(w):
    from debussy.board import SetCapacity

    w.boards.set_capacity("p", SetCapacity(value=1))
    key = ready_idea(w)
    empty = w.plans.arming(key)
    assert (empty.board, empty.board_name, empty.capacity, empty.running, empty.queued, empty.full) == ("p", "Produit", 1, 0, 0, False)
    w.plans.arm(ready_idea(w, "Une première"), DIRECTOR)
    busy = w.plans.arming(key)
    assert (busy.running + busy.queued, busy.full) == (1, True)


def test_arming_of_an_intake_not_ready_or_unknown_is_refused(w):
    raw = w.plans.create(NewIdea(title="Brute"), DIRECTOR).key
    for key, code in ((raw, "NOT_READY"), ("intake:99", "NOT_FOUND")):
        with pytest.raises(DomainError) as e:
            w.plans.arming(key)
        assert e.value.code == code


def test_arming_reads_the_ledger_alone(w):
    key = ready_idea(w)
    asked, fresh = list(w.github_asked), list(w.fresh_asked)
    w.plans.arming(key)
    assert (w.github_asked, w.fresh_asked) == (asked, fresh) and w.lock_free()


# -- the addressee: an intake names the Director its card is born in the name of (card 424)

ADDRESSED = """
[board]
name = "Act"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"

[[repositories]]
id = "app"
repository = "acme/app"
default = true
"""


def login(name, state="active"):
    return Login(name, name.title(), state, False)


@pytest.fixture
def hub(tmp_path):
    from conftest import World

    world = World(folder=tmp_path / "boards", remote=True)
    world.define("p", ADDRESSED)
    world.logins = [login("alma"), login("boris")]
    yield world
    world.close()


def runner_of(w, card):
    return w.sessions.get(w.cards.get(str(card)).handler.name).session.runner


@pytest.mark.proves("424:C1")
def test_an_intake_addressed_to_boris_is_armed_by_alma_in_his_name_and_its_handler_runs_at_his_runner(hub):
    alma, boris = hub.runners.join("alma", "laptop").id, hub.runners.join("boris", "desk").id
    key = ready_idea(hub)
    hub.plans.set(key, PlanChange.addressed("boris"), director("alma"))
    assert seen(hub, key).addressee == "boris"
    card = hub.plans.arm(key, director("alma"))
    assert hub.cards.get(str(card.id)).card.director == "boris"
    assert runner_of(hub, card.id) == boris != alma


@pytest.mark.proves("424:C6")
def test_an_intake_without_an_addressee_is_born_in_the_name_of_whoever_arms_it(hub):
    key = ready_idea(hub)
    card = hub.plans.arm(key, director("alma"))
    assert hub.cards.get(str(card.id)).card.director == "alma"


def test_an_issue_addressed_to_boris_is_born_in_his_name_too(hub):
    hub.boards.group("p", GroupIssues(id="backlog"))
    hub.on_github["acme/app"] = [TABLEAU]
    key = ready_issue(hub)
    hub.plans.set(key, PlanChange.addressed("boris"), DIRECTOR)
    card = hub.plans.arm(key, director("alma"))
    assert hub.cards.get(str(card.id)).card.director == "boris"


def test_an_addressee_revoked_between_the_decision_and_the_arming_refuses_the_arming(hub):
    key = ready_idea(hub)
    hub.plans.set(key, PlanChange.addressed("boris"), DIRECTOR)
    hub.logins = [login("alma"), login("boris", "revoked")]
    with pytest.raises(DomainError) as e:
        hub.plans.arm(key, director("alma"))
    assert (e.value.kind, e.value.code) == ("invalid", "ADDRESSEE")
    assert hub.cards.list().cards == []


def test_the_addressees_are_the_active_logins_with_their_names(hub):
    hub.logins = [login("alma"), login("boris", "invited"), login("carl", "revoked")]
    assert [(a.login, a.name) for a in hub.plans.addressees()] == [("alma", "Alma")]

"""The brief of an armed card points at the handoffs it receives (card 424, T5): one line per blocking card, the version of its handoff frozen
at the arming, and the handoffs read for the frontier alone. Through the interface, on an in-memory ledger."""

from __future__ import annotations

from pathlib import Path

import pytest

from conftest import seen_of
from debussy.card import Change, Decide
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.plan import Cut, NewFeature, NewIdea, PlanChange

EXAMPLES = Path(__file__).resolve().parents[3] / "docs" / "examples"
HANDLER = Caller("session", "id-0001")
PLAIN = '[board]\nname = "P"\n\n[[types]]\nid = "work"\nhandler = "h"\n\n[[states]]\nid = "framing"\n\n[[states]]\nid = "done"\nend = "success"\n'


@pytest.fixture
def w(world):
    world.define("design", (EXAMPLES / "handoff-design.toml").read_text())
    world.define("p", PLAIN)
    return world


def ready(w, title, board, type, blocked_by=()):
    key = w.plans.create(NewIdea(title=title, brief="Le brief"), DIRECTOR).key
    w.plans.set(key, PlanChange.triaged("ready", board=board, type=type, brief="Le brief"), DIRECTOR)
    if blocked_by:
        w.plans.set(key, PlanChange.blocked_by(*blocked_by), DIRECTOR)
    return key


def handed_over(w, tmp_path, title="Maquette paiement"):
    """A design card armed from the plan, whose handoff is decided green and which ends: returns its intake key and its card."""
    key = ready(w, title, "design", "screens")
    card = str(w.plans.arm(key, DIRECTOR).id)
    w.cards.set(card, Change.to_state("design"), HANDLER)
    deposit(w, tmp_path, card, "v1")
    decide(w, card, "ok")
    w.cards.set(card, Change.to_state("delivered"), HANDLER)
    return key, card


def deposit(w, tmp_path, card, text):
    f = tmp_path / "remise.md"
    f.write_text(text)
    w.cards.deposits.deposit(card, "remise", [f], HANDLER)


def decide(w, card, option):
    w.cards.write(card, Decide(seen=seen_of(w.cards, card), decision="remise", option=option, note="n"), DIRECTOR)


def brief_of(w, card):
    return w.cards.get(str(card)).card.brief


@pytest.mark.proves("424:C3")
def test_the_brief_cites_the_handoff_version_and_a_later_deposit_does_not_change_it(w, tmp_path):
    design, card = handed_over(w, tmp_path)
    key = ready(w, "Le paiement", "p", "work", [design])
    born = w.plans.arm(key, DIRECTOR)
    before = brief_of(w, born.id)
    assert "Le brief" in before and "remise v1" in before
    assert f"debussy card show --id {card}" in before
    assert f"debussy card artifact --id {card} --type remise --show --version 1" in before
    deposit(w, tmp_path, card, "v2")
    assert brief_of(w, born.id) == before


def test_two_blockers_make_two_lines_and_one_without_a_handoff_says_so(w, tmp_path):
    design, card = handed_over(w, tmp_path)
    plain = ready(w, "Un autre", "p", "work")
    other = str(w.plans.arm(plain, DIRECTOR).id)
    w.cards.set(other, Change.to_state("done"))
    key = ready(w, "Le paiement", "p", "work", [design, plain])
    lines = [x for x in brief_of(w, w.plans.arm(key, DIRECTOR).id).splitlines() if x.startswith("- carte")]
    assert len(lines) == 2 and f"carte {card} « Maquette paiement » : remise v1" in lines[0]
    assert lines[1].startswith(f"- carte {other} « Un autre » : sans remise.")


def test_an_intake_without_blockers_keeps_its_brief_as_it_was(w):
    key = ready(w, "Seule", "p", "work")
    assert brief_of(w, w.plans.arm(key, DIRECTOR).id) == "Le brief"


def test_the_frontier_s_blockers_carry_their_handoff_and_a_blocked_intake_reads_none(w, tmp_path, monkeypatch):
    design, card = handed_over(w, tmp_path)
    open_ = ready(w, "Le paiement", "p", "work", [design])
    working = ready(w, "En cours", "design", "screens")
    w.plans.arm(working, DIRECTOR)
    waiting = ready(w, "Attend", "p", "work", [working])
    seen = {t.intake.key: t.intake for c in w.plans.read(Cut()).columns for t in c.tiles}
    [b] = seen[open_].blockers
    assert (b.card, b.handoff_type, b.handoff) == (int(card), "remise", 1)
    assert seen[waiting].blockers[0].handoff_type == ""


# « à armer pour vous »: the frontier's intakes addressed to the caller, computed by the brick

BORIS = Caller("director", "boris")
ALMA = Caller("director", "alma")


def addressed(w, key, login="boris"):
    from debussy.kernel.director import Login

    w.logins = [Login(n, n.title(), "active", False) for n in ("alma", "boris")]
    w.plans.set(key, PlanChange.addressed(login), DIRECTOR)


@pytest.mark.proves("424:C4")
def test_an_addressed_intake_is_yours_once_its_blockers_are_finished_and_only_for_its_addressee(w):
    working = ready(w, "En cours", "p", "work")
    card = str(w.plans.arm(working, DIRECTOR).id)
    key = ready(w, "Le paiement", "p", "work", [working])
    addressed(w, key)
    assert w.plans.read(Cut(), BORIS).yours == []
    w.cards.set(card, Change.to_state("done"))
    assert [v.key for v in w.plans.read(Cut(), BORIS).yours] == [key]
    assert w.plans.read(Cut(), ALMA).yours == []
    assert w.plans.read(Cut(), DIRECTOR).yours == []
    w.plans.create(NewIdea(title="Une idée"), DIRECTOR)
    assert [(n.yours, n.triage) for n in (w.plans.counts(who) for who in (BORIS, ALMA, DIRECTOR))] == [(1, 1), (0, 1), (0, 1)]


@pytest.mark.proves("424:C4")
def test_an_addressed_intake_of_a_feature_is_yours_though_the_default_view_draws_it_in_no_tile(w):
    key = ready(w, "Le paiement", "p", "work")
    feature = w.plans.create(NewFeature(title="Écran Paiement", destination="d"), DIRECTOR).key
    w.plans.set(key, PlanChange.attached(feature), DIRECTOR)
    addressed(w, key)
    view = w.plans.read(Cut(), BORIS)
    assert [t.kind for c in view.columns for t in c.tiles if t.kind == "intake"] == []
    assert [(v.key, v.feature) for v in view.yours] == [(key, feature)]


@pytest.mark.proves("424:C4")
def test_a_blocker_that_failed_still_holds_the_intake_back_from_yours(w):
    working = ready(w, "Ratée", "design", "screens")
    card = str(w.plans.arm(working, DIRECTOR).id)
    key = ready(w, "Le paiement", "p", "work", [working])
    addressed(w, key)
    w.cards.set(card, Change.to_state("closed"))
    assert w.plans.read(Cut(), BORIS).yours == []


def test_arming_tells_who_the_card_is_born_for_and_the_handoffs_its_brief_will_receive(w, tmp_path):
    design, card = handed_over(w, tmp_path)
    key = ready(w, "Le paiement", "p", "work", [design])
    addressed(w, key)
    w.runners.join("boris", "desk")
    a = w.plans.arming(key)
    assert (a.addressee, a.addressee_name, a.runner_name, a.absent) == ("boris", "Boris", "desk", "")
    assert [(b.card, b.handoff) for b in a.received] == [(int(card), 1)]


def test_arming_says_when_the_addressee_s_runner_no_longer_answers_and_nothing_without_an_addressee(w):
    key = ready(w, "Le paiement", "p", "work")
    assert (w.plans.arming(key).addressee, w.plans.arming(key).runner_name) == ("", "")
    addressed(w, key)
    w.runners.join("boris", "desk")
    w.at = "2099-01-01T00:00:00Z"
    a = w.plans.arming(key)
    assert a.runner_name == "desk" and "silencieux depuis" in a.absent

"""Releases of the plan: features gathered for a delivery, ordered, with an indicative date. The horizon follows intake, feature, release;
*ready* is computed from the intakes, *delivered* is the Director's alone and freezes the composition. Through the interface."""

from __future__ import annotations

import pytest

from debussy.card import Change
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.plan import Cut, NewFeature, NewIdea, NewRelease, PlanChange

SESSION = Caller("session", "s1")
HORIZONS = Cut(columns="horizon", rows="none", scope="all")
BY_RELEASE = Cut(columns="release", rows="none", scope="all")


@pytest.fixture
def w(world):
    world.board("idea", "p")
    return world


def intake(w, title="A", ready=True) -> str:
    key = str(w.plans.create(NewIdea(title=title, brief="b"), DIRECTOR).key)
    if ready:
        w.plans.set(key, PlanChange.triaged("ready", board="p", type="idea", brief="b"), DIRECTOR)
    return key


def feature(w, *intakes: str, title="Un tri") -> str:
    key = str(w.plans.create(NewFeature(title=title), DIRECTOR).key)
    for i in intakes:
        w.plans.set(i, PlanChange.attached(key), DIRECTOR)
    return key


def release(w, name="1.0", date="") -> str:
    return str(w.plans.create(NewRelease(name=name, date=date), DIRECTOR).key)


def file(w, f: str, r: str) -> None:
    w.plans.set(f, PlanChange.filed(r), DIRECTOR)


def arm_to(w, key: str, state: str) -> None:
    w.cards.set(str(w.plans.arm(key, DIRECTOR).id), Change.to_state(state))


def state(w, r: str) -> str:
    return str(next(x for x in w.plans.read(BY_RELEASE).releases if x.key == r).state)


def refusal(call, kind: Kind, code: str) -> None:
    with pytest.raises(DomainError) as e:
        call()
    assert (e.value.kind, e.value.code) == (kind, code)


def grid(w, cut) -> dict[str, list[str]]:
    return {c.key: [str(t.feature.key if t.kind == "feature" else t.intake.key) for t in c.tiles] for c in w.plans.read(cut).columns}


def test_a_release_is_made_with_its_name_and_an_indicative_date(w):
    r = w.plans.create(NewRelease(name="1.0", date="2027-03-01"), DIRECTOR)
    assert (r.key, r.name, r.date, r.state) == ("release:1", "1.0", "2027-03-01", "open")


def test_a_date_that_is_no_date_is_invalid(w):
    refusal(lambda: w.plans.create(NewRelease(name="1.0", date="bientôt"), DIRECTOR), Kind.INVALID, "DATE")


def test_a_feature_put_in_a_release_loses_its_horizon_and_takes_the_releases(w):
    f, r = feature(w, intake(w)), release(w)
    w.plans.set(f, PlanChange.placed("now"), DIRECTOR)
    w.plans.set(r, PlanChange.placed("next"), DIRECTOR)
    file(w, f, r)
    assert (w.plans.read(HORIZONS).columns[1].key, f in grid(w, HORIZONS)["next"], f in grid(w, HORIZONS)["now"]) == ("now", True, False)


def test_an_intake_follows_its_feature_which_follows_its_release(w):
    i = intake(w)
    f, r = feature(w, i), release(w)
    file(w, f, r)
    w.plans.set(r, PlanChange.placed("later"), DIRECTOR)
    seen = w.plans.read(Cut(columns="horizon", rows="feature")).columns
    assert [t.intake.key for c in seen if c.key == "later" for t in c.tiles] == [i]


def test_taking_a_feature_out_of_its_release_puts_it_in_the_horizon_asked_and_the_undo_gives_it_back(w):
    f, r = feature(w), release(w)
    undo = w.plans.set(f, PlanChange.filed(r), DIRECTOR).before
    w.plans.set(f, undo, DIRECTOR)
    assert grid(w, HORIZONS)[""] == [f]
    w.plans.set(f, PlanChange.filed(r), DIRECTOR)
    w.plans.set(f, PlanChange.filed("", horizon="now"), DIRECTOR)
    assert grid(w, HORIZONS)["now"] == [f]


def test_a_feature_in_a_release_is_not_placed_on_its_own(w):
    f, r = feature(w), release(w)
    file(w, f, r)
    refusal(lambda: w.plans.set(f, PlanChange.placed("now"), DIRECTOR), Kind.REFUSED, "CONTAINED")


def test_a_release_is_ready_when_every_intake_is_finished_dropped_or_merged_and_one_at_least(w):
    done, gone, kept = intake(w, "a"), intake(w, "b"), intake(w, "c")
    f, r = feature(w, done, gone, kept), release(w)
    file(w, f, r)
    arm_to(w, done, "done")
    w.plans.set(gone, PlanChange.dropped("en double"), DIRECTOR)
    w.plans.set(kept, PlanChange.merged(done), DIRECTOR)
    assert state(w, r) == "ready"


def test_an_empty_release_is_not_ready(w):
    r = release(w)
    assert state(w, r) == "open"
    file(w, feature(w), r)
    assert state(w, r) == "open"


@pytest.mark.parametrize("to", ["framing", "closed"])
def test_a_release_with_an_intake_working_or_failed_is_not_ready(w, to):
    i = intake(w)
    r = release(w)
    file(w, feature(w, i), r)
    arm_to(w, i, to)
    assert state(w, r) == "open"


def test_a_release_with_an_intake_not_armed_is_not_ready(w):
    done, waiting = intake(w, "a"), intake(w, "b")
    r = release(w)
    file(w, feature(w, done, waiting), r)
    arm_to(w, done, "done")
    assert state(w, r) == "open"


def test_a_session_may_not_deliver_a_release(w):
    r = release(w)
    refusal(lambda: w.plans.set(r, PlanChange.delivered(), SESSION), Kind.REFUSED, "DIRECTOR")
    assert state(w, r) == "open"


def test_the_director_delivers_a_release_which_leaves_the_read(w):
    i = intake(w)
    f, r = feature(w, i), release(w)
    file(w, f, r)
    arm_to(w, i, "done")
    w.plans.set(r, PlanChange.delivered(), DIRECTOR)
    seen = w.plans.read(BY_RELEASE)
    assert [x.key for x in seen.releases] == []
    assert [c.key for c in seen.columns if not c.live] == [""]
    assert all(not c.tiles for c in w.plans.read(HORIZONS).columns)


def test_a_delivered_release_refuses_to_be_composed_again(w):
    f, g, r = feature(w, intake(w)), feature(w), release(w)
    file(w, f, r)
    w.plans.set(r, PlanChange.delivered(), DIRECTOR)
    refusal(lambda: w.plans.set(g, PlanChange.filed(r), DIRECTOR), Kind.REFUSED, "DELIVERED")
    refusal(lambda: w.plans.set(f, PlanChange.filed(""), DIRECTOR), Kind.REFUSED, "DELIVERED")
    refusal(lambda: w.plans.set(intake(w, "b"), PlanChange.attached(f), DIRECTOR), Kind.REFUSED, "DELIVERED")


def test_a_release_delivered_twice_is_refused(w):
    r = release(w)
    w.plans.set(r, PlanChange.delivered(), DIRECTOR)
    refusal(lambda: w.plans.set(r, PlanChange.delivered(), DIRECTOR), Kind.REFUSED, "DELIVERED")


def test_a_card_reopened_after_the_delivery_reads_reopened_and_nothing_is_written(w):
    i = intake(w)
    r = release(w)
    file(w, feature(w, i), r)
    card = w.plans.arm(i, DIRECTOR)
    w.cards.set(str(card.id), Change.to_state("done"))
    w.plans.set(r, PlanChange.delivered(), DIRECTOR)
    before = [tuple(x) for t in ("plan_releases", "plan_features", "plan_intakes") for x in w.ledger.db.execute(f"SELECT * FROM {t}")]
    w.cards.set(str(card.id), Change.to_state("framing"))
    seen = w.plans.read(BY_RELEASE)
    assert [(x.key, x.state, x.progress.working) for x in seen.releases] == [(r, "reopened", 1)]
    assert [
        tuple(x) for t in ("plan_releases", "plan_features", "plan_intakes") for x in w.ledger.db.execute(f"SELECT * FROM {t}")
    ] == before


def test_the_cut_by_release_has_a_column_per_release_in_order_and_one_for_what_has_none(w):
    first, second = release(w, "1.0"), release(w, "2.0")
    f, g, loose = feature(w, title="F"), feature(w, title="G"), intake(w)
    file(w, f, second)
    file(w, g, first)
    assert grid(w, BY_RELEASE) == {"live": [], first: [g], second: [f], "": [loose]}


def test_the_cut_by_release_by_feature_puts_each_intake_in_its_features_release(w):
    i, loose = intake(w, "a"), intake(w, "b")
    r = release(w)
    file(w, feature(w, i), r)
    seen = w.plans.read(Cut(columns="release", rows="feature"))
    assert {c.key: [t.intake.key for t in c.tiles] for c in seen.columns} == {"live": [], r: [i], "": [loose]}


def test_the_cut_by_release_by_board_is_admitted(w):
    assert w.plans.read(Cut(columns="release", rows="board")).cut.columns == "release"


def test_a_release_whose_intakes_are_all_dropped_or_merged_is_ready_one_at_least(w):
    gone, joined, keeper = intake(w, "a"), intake(w, "b"), intake(w, "c")
    r = release(w)
    file(w, feature(w, gone, joined), r)
    w.plans.set(gone, PlanChange.dropped("en double"), DIRECTOR)
    w.plans.set(joined, PlanChange.merged(keeper), DIRECTOR)
    assert state(w, r) == "ready"


def test_a_release_with_no_intake_at_all_stays_not_ready_even_after_others_are_dropped(w):
    other = intake(w)
    r = release(w)
    file(w, feature(w), r)
    w.plans.set(other, PlanChange.dropped("en double"), DIRECTOR)
    assert state(w, r) == "open"


@pytest.mark.parametrize(
    "change",
    [PlanChange.dropped("en double"), PlanChange.merged("intake:2"), PlanChange.triaged("unclear")],
    ids=["drop", "merge", "triage"],
)
def test_an_armed_intake_is_neither_dropped_merged_nor_sorted_again(w, change):
    armed = intake(w, "a")
    assert intake(w, "b") == "intake:2"
    w.plans.arm(armed, DIRECTOR)
    refusal(lambda: w.plans.set(armed, change, DIRECTOR), Kind.REFUSED, "ARMED")
    assert [t.intake.key for c in w.plans.read(HORIZONS).columns if c.live for t in c.tiles] == [armed]


def test_a_feature_carries_the_name_of_its_release_beside_its_key_in_its_own_view_too_and_once_delivered(w):
    a = intake(w)
    f, r = feature(w, a), release(w, "2.5")
    own = Cut(scope=f)
    assert (w.plans.read(own).feature.release, w.plans.read(own).feature.release_name) == ("", "")
    file(w, f, r)
    assert (w.plans.read(own).feature.release, w.plans.read(own).feature.release_name) == (r, "2.5")
    arm_to(w, a, "done")
    w.plans.set(r, PlanChange.delivered(), DIRECTOR)
    assert w.plans.read(own).feature.release_name == "2.5"

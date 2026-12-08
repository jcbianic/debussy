"""Features of the plan: gathered intakes under a destination, their horizon the container's, their progress counted in intakes, and the
tiles each cut makes of them. Through the interface, on an in-memory ledger."""

from __future__ import annotations

import pytest

from debussy.card import Change, Split, SubCard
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
when = { children = "ended" }

[[states]]
id = "closed"
end = "failure"
"""

HORIZONS = Cut(columns="horizon", rows="none", scope="all")


@pytest.fixture
def w(world):
    world.define("p", BOARD)
    return world


def ready_idea(w, title: str) -> str:
    key = str(w.plans.create(NewIdea(title=title, brief="b"), DIRECTOR).key)
    w.plans.set(key, PlanChange.triaged("ready", board="p", type="idea", brief="b"), DIRECTOR)
    return key


def idea(w, title="A") -> str:
    return str(w.plans.create(NewIdea(title=title), DIRECTOR).key)


def feature(w, title="Un tri", destination="Les idées ne se perdent plus") -> str:
    return str(w.plans.create(NewFeature(title=title, destination=destination), DIRECTOR).key)


def tile(t) -> str:
    return str(t.feature.key if t.kind == "feature" else t.intake.key)


def grid(w, cut=HORIZONS) -> dict[str, list[str]]:
    return {c.key: [tile(t) for t in c.tiles] for c in w.plans.read(cut).columns}


def test_a_feature_is_made_with_its_destination_and_sits_in_no_horizon_until_placed(w):
    f = w.plans.create(NewFeature(title="Un tri", destination="Les idées ne se perdent plus"), DIRECTOR)
    assert (f.key, f.title, f.destination, f.horizon) == ("feature:1", "Un tri", "Les idées ne se perdent plus", "")
    assert grid(w)[""] == [f.key]


def test_a_feature_needs_a_title(w):
    with pytest.raises(DomainError) as e:
        w.plans.create(NewFeature(title="  ", destination="x"), DIRECTOR)
    assert e.value.kind == Kind.INVALID


def test_attaching_an_intake_drops_its_own_horizon_and_it_takes_its_features(w):
    a, f = idea(w), feature(w)
    w.plans.set(a, PlanChange.placed("next"), DIRECTOR)
    w.plans.set(f, PlanChange.placed("now"), DIRECTOR)
    w.plans.set(a, PlanChange.attached(f), DIRECTOR)
    assert grid(w) == {"live": [], "now": [f], "next": [], "later": [], "": []}
    seen = w.plans.read(Cut(columns="horizon", rows="none", scope=f)).feature
    assert [(i.key, i.horizon, i.feature) for i in seen.intakes] == [(a, "now", f)]


def test_detaching_leaves_the_intake_in_none_not_in_the_horizon_it_had_before(w):
    a, f = idea(w), feature(w)
    w.plans.set(a, PlanChange.placed("next"), DIRECTOR)
    w.plans.set(f, PlanChange.placed("now"), DIRECTOR)
    w.plans.set(a, PlanChange.attached(f), DIRECTOR)
    w.plans.set(a, PlanChange.attached(""), DIRECTOR)
    assert grid(w) == {"live": [], "now": [f], "next": [], "later": [], "": [a]}


def test_undoing_an_attach_gives_back_the_horizon_and_the_place_it_had(w):
    a, b, f = idea(w, "A"), idea(w, "B"), feature(w)
    w.plans.set(a, PlanChange.placed("next"), DIRECTOR)
    w.plans.set(b, PlanChange.placed("next", after=a), DIRECTOR)
    done = w.plans.set(a, PlanChange.attached(f), DIRECTOR)
    assert grid(w)["next"] == [b]
    w.plans.set(a, done.before, DIRECTOR)
    assert grid(w)["next"] == [a, b]


def test_an_attached_intake_is_not_placed_on_its_own(w):
    a, f = idea(w), feature(w)
    w.plans.set(a, PlanChange.attached(f), DIRECTOR)
    with pytest.raises(DomainError) as e:
        w.plans.set(a, PlanChange.placed("now"), DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "CONTAINED")


def test_attaching_to_an_unknown_feature_is_not_found(w):
    with pytest.raises(DomainError) as e:
        w.plans.set(idea(w), PlanChange.attached("feature:9"), DIRECTOR)
    assert e.value.kind == Kind.NOT_FOUND


def test_dragging_a_feature_moves_what_it_holds_and_a_feature_keeps_its_place_among_features(w):
    f, g, a = feature(w, "F"), feature(w, "G"), idea(w)
    w.plans.set(a, PlanChange.attached(f), DIRECTOR)
    w.plans.set(f, PlanChange.placed("later"), DIRECTOR)
    w.plans.set(g, PlanChange.placed("later", after=""), DIRECTOR)
    assert grid(w)["later"] == [g, f]
    assert [i.horizon for i in w.plans.read(Cut(scope=f)).feature.intakes] == ["later"]


def test_a_horizon_the_file_does_not_declare_drops_a_feature_into_none_without_a_rewrite(w):
    f = feature(w)
    w.plans.set(f, PlanChange.placed("now"), DIRECTOR)
    w.plans.set(f, PlanChange.placed("later"), DIRECTOR)
    assert grid(w)["later"] == [f]


def armed(w, title="B") -> str:
    key = ready_idea(w, title)
    w.plans.arm(key, DIRECTOR)
    return key


def progress(w, f):
    return next(t.feature.progress for c in w.plans.read(HORIZONS).columns for t in c.tiles if t.kind == "feature" and t.feature.key == f)


def test_progress_counts_intakes_finished_failed_working_and_still_to_arm(w):
    f = feature(w)
    keys = [ready_idea(w, t) for t in "abcd"] + [idea(w, "e")]
    for k in keys:
        w.plans.set(k, PlanChange.attached(f), DIRECTOR)
    cards = [w.plans.arm(k, DIRECTOR) for k in keys[:3]]
    w.cards.set(str(cards[0].id), Change.to_state("done"))
    w.cards.set(str(cards[1].id), Change.to_state("closed"))
    p = progress(w, f)
    assert (p.total, p.done, p.failed, p.working, p.to_arm) == (5, 1, 1, 1, 2)


def test_progress_leaves_out_dropped_and_merged_intakes(w):
    f, a, b, c = feature(w), idea(w, "a"), idea(w, "b"), idea(w, "c")
    for k in (a, b, c):
        w.plans.set(k, PlanChange.attached(f), DIRECTOR)
    w.plans.set(b, PlanChange.dropped("en double"), DIRECTOR)
    w.plans.set(c, PlanChange.merged(a), DIRECTOR)
    assert progress(w, f).total == 1


def test_splitting_a_card_on_the_board_does_not_change_the_features_total(w):
    f, key = feature(w), ready_idea(w, "mère")
    w.plans.set(key, PlanChange.attached(f), DIRECTOR)
    mother = w.plans.arm(key, DIRECTOR).id
    before = progress(w, f)
    w.cards.split(str(mother), Split(cards=[SubCard(title=t) for t in "abc"]))
    assert progress(w, f) == before and before.total == 1


def test_horizon_by_none_gives_features_and_free_intakes_as_tiles(w):
    f, a, b = feature(w), idea(w, "libre"), idea(w, "rattachée")
    w.plans.set(b, PlanChange.attached(f), DIRECTOR)
    cols = grid(w)
    assert cols[""] == [f, a]


def test_horizon_by_feature_gives_intakes_with_a_row_for_no_feature(w):
    f, a, b = feature(w), idea(w, "libre"), idea(w, "rattachée")
    w.plans.set(b, PlanChange.attached(f), DIRECTOR)
    view = w.plans.read(Cut(columns="horizon", rows="feature", scope="all"))
    assert [r.key for r in view.rows] == [f, ""]
    assert sorted((t.intake.key, t.row) for c in view.columns for t in c.tiles) == sorted([(b, f), (a, "")])


def test_horizon_by_board_gives_intakes_with_a_row_per_board_and_one_for_none(w):
    a = ready_idea(w, "prête")
    b = idea(w, "libre")
    view = w.plans.read(Cut(columns="horizon", rows="board", scope="all"))
    assert "p" in [r.key for r in view.rows] and view.rows[-1].key == ""
    assert sorted((t.intake.key, t.row) for c in view.columns for t in c.tiles) == sorted([(a, "p"), (b, "")])
    assert next(r.name for r in view.rows if r.key == "p") == "Produit"


def test_the_view_of_a_feature_holds_only_its_intakes_and_its_progress(w):
    f, a, b = feature(w), idea(w, "dedans"), idea(w, "dehors")
    w.plans.set(a, PlanChange.attached(f), DIRECTOR)
    view = w.plans.read(Cut(columns="horizon", rows="none", scope=f))
    assert view.feature.key == f and view.feature.progress.total == 1
    assert [tile(t) for c in view.columns for t in c.tiles] == [a]
    assert b not in [i.key for i in view.triage]


def test_the_view_of_an_unknown_feature_is_not_found(w):
    with pytest.raises(DomainError) as e:
        w.plans.read(Cut(scope="feature:9"))
    assert e.value.kind == Kind.NOT_FOUND

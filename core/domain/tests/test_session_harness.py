"""A session runs on one harness, fixed at its birth (ADR 0085, D5): Claude Code unless it says `vibe`. Vibe does not let a session choose
its id, so Session keeps the one the harness gives (D6), resumes by it, and counts a run's cost as the run's own (D7). Through `Sessions`,
on a FakeAgent."""

import pytest

from debussy import session
from debussy.kernel.errors import DomainError
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import LaunchTerms, Start, Tell


def tell(w, name="s", text="go", **start):
    return w.sessions.tell(Tell(name=name, text=text, start=Start(cwd="/w", **start)), DIRECTOR)


def again(w, name="s", text="encore"):
    return w.sessions.tell(Tell(name=name, text=text), DIRECTOR)


def view(w, name="s"):
    return w.sessions.get(name).session


def test_a_session_runs_on_claude_unless_it_says_otherwise(world):
    tell(world)
    assert view(world).harness == "claude" and world.agent.launches[-1][0].harness == "claude"


def test_a_session_started_on_vibe_launches_its_runs_on_vibe(world):
    first = tell(world, harness="vibe")
    assert view(world).harness == "vibe" and world.agent.launches[-1][0].harness == "vibe"
    world.agent.native(first.run, "vibe-1")
    world.agent.finish(first.run)
    world.sessions.sweep()
    again(world)
    assert world.agent.launches[-1][0].harness == "vibe"


def test_an_unknown_harness_is_refused_and_nothing_is_written(world):
    with pytest.raises(DomainError) as e:
        tell(world, harness="gemini")
    assert (e.value.kind.value, e.value.code) == ("invalid", "HARNESS")
    assert world.agent.launches == [] and world.sessions.list().sessions == []


def test_the_native_id_is_kept_at_the_first_observation_that_carries_it(world):
    first = tell(world, harness="vibe")
    world.sessions.sweep()
    assert world.store.session("s").native == ""  # not given yet
    world.agent.native(first.run, "vibe-1")
    world.sessions.sweep()
    world.agent.native(first.run, "vibe-other")
    world.sessions.sweep()
    assert world.store.session("s").native == "vibe-1"


def test_a_run_resumes_by_the_native_id(world):
    first = tell(world, harness="vibe")
    world.agent.native(first.run, "vibe-1")
    world.agent.finish(first.run)
    world.sessions.sweep()
    again(world)
    launch, resumes = world.agent.launches[-1]
    assert resumes == "vibe-1" and launch.session == view(world).id


def test_a_run_of_a_claude_session_still_resumes_by_the_ledgers_id(world):
    first = tell(world)
    world.agent.finish(first.run)
    world.sessions.sweep()
    again(world)
    assert world.agent.launches[-1][1] == view(world).id


def test_without_a_native_id_the_next_run_opens_a_new_session_of_the_harness_and_the_trail_says_why(world):
    first = tell(world, harness="vibe")
    world.agent.finish(first.run, rc=1)  # lost before it gave its id
    world.sessions.sweep()
    second = again(world)
    assert world.agent.launches[-1][1] is None  # a launch, not a resume
    line = next(t for t in world.sessions.trail("s") if t.verb == "launch" and t.run == second.run)
    assert "id natif" in line.detail


def test_the_session_that_takes_over_keeps_the_harness_not_the_native_id(world):
    world.sessions._terms = lambda owner, role: LaunchTerms(at=0.7)
    first = world.sessions.tell(
        Tell(owner="ticket:7", role="lead", name="s", text="go", start=Start(cwd="/w", harness="vibe")), DIRECTOR
    )
    world.agent.native(first.run, "vibe-1")
    world.agent.usage(first.run, used=170_000, window=200_000)
    world.agent.finish(first.run)
    world.sessions.sweep()
    again(world)
    assert view(world).harness == "vibe" and world.store.session("s").native == ""
    assert world.agent.launches[-1][1] is None


def test_a_vibe_run_costs_what_it_says_not_the_difference_of_a_cumulative(world):
    first = tell(world, harness="vibe")
    world.agent.native(first.run, "vibe-1")
    world.agent.alone(first.run)
    world.agent.finish(first.run, cost=0.5)
    world.sessions.sweep()
    second = again(world)
    world.agent.alone(second.run)
    world.agent.finish(second.run, cost=0.3)  # less than the first: not a cumulative that went down
    world.sessions.sweep()
    assert [r.cost_usd for r in world.sessions.get("s").runs] == [0.5, 0.3]
    assert view(world).cost_usd == pytest.approx(0.8)
    assert world.store.session("s").cost_base_usd == 0.0
    assert not any("cumul en baisse" in t.detail for t in world.sessions.trail("s"))


def test_a_session_of_before_the_harness_migrates_to_claude(tmp_path):
    old = Ledger(tmp_path / "old.sqlite", MIGRATIONS[: MIGRATIONS.index(session.SCHEMA_V18)], migrate=True)
    old.db.execute(
        "INSERT INTO sessions (id, name, started_at, owner_kind, requester_kind, status) VALUES ('a', 'a', '2026-11-01T00:00:00Z', 'director', 'director', 'done')"
    )
    old.db.close()
    ledger = open_ledger(tmp_path / "old.sqlite", migrate=True)
    assert tuple(ledger.db.execute("SELECT harness, native FROM sessions").fetchone()) == ("claude", "")

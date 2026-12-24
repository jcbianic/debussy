"""The follow-up of an update the Director asked, composed by the server (card 567, T5): `UpkeepState.update` says where the request
stands (asked, publishing, aligning, preparing, ready, switching, done), why it did not get through (`reason`) and whether nothing
takes it up any more (`held`). It reads the request the click wrote, how the publication went and the cycle's record."""

import dataclasses
import json

import pytest

from conftest import BOARD, PYPROJECT, git
from debussy.kernel.caller import DIRECTOR
from debussy.runtime import Cycle


def lock(folder):
    (folder / "uv.lock").write_text("locked")


def named(r, pid="4242"):
    return dataclasses.replace(r.settings, env={**r.settings.env, "DEBUSSY_START_PID": pid})


def click(r, version="0.0.2"):
    r.world.published = [version]
    keeper = r.world.keeper(named(r))
    keeper.update(DIRECTOR, version, lock=lock)
    return keeper


@pytest.mark.proves("567:C3")
def test_an_older_update_done_never_reads_done_after_the_click(drafted_repo):
    r = drafted_repo
    cycle = Cycle(r.state)
    r.world.runtime_for(r.settings).update("0.0.1", agreed=True)
    cycle.take()
    cycle.settle("0.0.1")
    assert cycle.phase().state == "done"
    keeper = click(r, "0.0.2")
    up = keeper.state().update
    assert (up.step, up.target, up.reason) == ("asked", "0.0.2", "")


def keeping(r, **outcome):
    (r.state / "PUBLISHED").write_text(json.dumps(outcome))  # the file the draft keeps how a publication went in, as the package writes it


def following(r):
    runtime = r.world.runtime_for(r.settings)

    def follow(version):
        runtime.update(version, agreed=True)
        return "asked"

    return follow


def test_a_publication_kept_after_the_click_is_publishing(drafted_repo):
    r = drafted_repo
    keeper = click(r)
    keeping(r, state="publishing")
    assert keeper.state().update.step == "publishing"


@pytest.mark.proves("567:C4")
def test_a_conflict_is_publishing_with_its_reason_and_its_pull_request(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    keeper = click(r)
    r.land({"boards/x.toml": BOARD.format(name="Distant")}, "someone else")
    keeper.publish_asked(following(r))
    up = keeper.state().update
    assert (up.step, up.reason, up.others) == ("publishing", "conflict", 1)
    assert up.url.startswith("http") and up.pr == up.url.rsplit("/", 1)[1] and up.pr


@pytest.mark.proves("567:C4")
def test_a_failed_publication_says_why_and_a_refused_alignment_is_aligning(drafted_repo):
    r = drafted_repo
    keeper = click(r)
    keeping(r, state="failed", why="github is down")
    up = keeper.state().update
    assert (up.step, up.reason, up.why) == ("publishing", "failed", "github is down")
    keeping(r, state="align_refused", why="the root is dirty", url="https://example.test/pull/7")
    up = keeper.state().update
    assert (up.step, up.reason, up.why, up.pr) == ("aligning", "align_refused", "the root is dirty", "7")


def test_a_published_update_stamps_the_cycle_and_follows_it_to_the_switch(drafted_repo):
    r = drafted_repo
    keeper = click(r)
    keeper.publish_asked(following(r))
    up = keeper.state().update
    assert (up.step, up.reason, up.held) == ("preparing", "", False)
    cycle = Cycle(r.state)
    cycle.take()
    cycle.advance("ready")
    assert keeper.state().update.step == "ready"
    cycle.advance("switching")
    assert keeper.state().update.step == "switching"
    cycle.fail("uv sync failed")
    up = keeper.state().update
    assert (up.reason, up.why) == ("cycle", "uv sync failed")


def test_a_newer_cycle_over_ours_before_the_target_is_a_cycle_failure(drafted_repo):
    r = drafted_repo
    keeper = click(r)
    keeper.publish_asked(following(r))
    cycle = Cycle(r.state)
    cycle.take()
    cycle.settle("0.0.0")
    r.world.runtime_for(r.settings).restart()
    cycle.take()
    assert keeper.state().update.reason == "cycle"


def test_reaching_the_target_is_done(drafted_repo):
    r = drafted_repo
    keeper = click(r)
    keeper.publish_asked(following(r))
    cycle = Cycle(r.state)
    cycle.take()
    cycle.settle("0.0.2")
    r.world.running = "0.0.2"
    assert r.world.keeper(named(r)).state().update.step == "done"


def test_a_dead_start_holds_an_update_under_way_but_not_a_failed_one(drafted_repo):
    r = drafted_repo
    keeper = click(r)
    keeping(r, state="publishing")
    r.world.start_alive = False
    up = keeper.state().update
    assert (up.step, up.held) == ("publishing", True)
    keeping(r, state="failed", why="no")
    assert keeper.state().update.held is False


def test_with_no_request_a_cycle_going_is_followed_and_an_old_done_stays_done(drafted_repo):
    r = drafted_repo
    keeper = r.world.keeper(named(r))
    assert keeper.state().update is None
    runtime, cycle = r.world.runtime_for(r.settings), Cycle(r.state)
    runtime.update("0.0.1", agreed=True)
    assert keeper.state().update.step == "preparing"
    cycle.take()
    cycle.advance("switching")
    assert keeper.state().update.step == "switching"
    cycle.settle("0.0.1")
    r.world.running = "0.0.1"
    assert r.world.keeper(named(r)).state().update.step == "done"


def test_without_a_draft_the_cycle_asked_at_once_is_the_one_followed(instance_repo):
    r = instance_repo
    keeper = click(r)
    assert keeper.state().update.step == "preparing"
    Cycle(r.state).take()
    assert keeper.state().update.step == "preparing"


def test_a_requested_update_whose_pin_arrives_another_way_is_followed_by_an_alignment(drafted_repo):
    r = drafted_repo
    keeper = click(r)
    r.land({"pyproject.toml": PYPROJECT.format(pin="0.0.2")}, "pin")
    git(r.root, "checkout", "--", ".")
    keeper.align(DIRECTOR, following(r))
    assert keeper.state().update.step == "preparing"


@pytest.mark.proves("567:C4")
def test_a_follow_up_that_raises_leaves_a_failure_not_a_request_under_way_for_ever(instance_repo):
    r = instance_repo
    r.world.published = ["0.0.2"]
    keeper = r.world.keeper(named(r))

    def follow(version):
        raise RuntimeError  # the CLI's `typer.Exit` after a failed `uv sync --locked`: it says nothing

    with pytest.raises(RuntimeError):
        keeper.update(DIRECTOR, "0.0.2", lock=lock, follow=follow)
    up = keeper.state().update
    assert (up.step, up.reason, up.held) == ("preparing", "cycle", False)
    assert up.why


@pytest.mark.proves("567:C4")
def test_an_alignment_after_the_merge_whose_follow_up_raises_is_a_cycle_failure_with_no_act(instance_repo):
    """`uv sync --locked` failing in the preparation, once the pull request is merged: not « publication failed », nothing to retry."""
    r = instance_repo
    keeper = r.world.keeper(named(r))
    r.world.published = ["0.0.2"]
    keeper.update(DIRECTOR, "0.0.2", lock=lock, follow=lambda version: "asked")
    git(r.root, "checkout", "--", ".")
    r.land({"pyproject.toml": PYPROJECT.format(pin="0.0.2")}, "pin")

    def follow(version):
        raise RuntimeError("uv sync --locked a échoué")

    with pytest.raises(RuntimeError):
        keeper.align(DIRECTOR, follow)
    up = keeper.state().update
    assert (up.step, up.reason, up.held) == ("preparing", "cycle", False)
    assert "uv sync --locked" in up.why


def test_the_reason_the_steward_was_not_called_reaches_the_update_s_screen(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    keeper = click(r)
    r.land({"boards/x.toml": BOARD.format(name="Distant")}, "someone else")
    r.world.paused = True
    keeper.publish_asked(following(r))
    up = keeper.state().update
    assert up.reason == "conflict" and up.why.startswith("L'Instance Steward n'a pas pu être appelé : ")

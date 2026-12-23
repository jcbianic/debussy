"""The Director's gesture published of its own accord (card 331, T5): a gesture of the Director leaves a request in the runtime, the one
publisher (the loop of `debussy start`) takes it, publishes, aligns, and keeps how it went. A session's or the engine's gesture waits."""

import json

import pytest

from conftest import BOARD, git, write_agent
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings

TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/app"\n'


def follows(version):
    raise AssertionError(f"the pin moved to {version}")


def merged_titles(repo):
    prs = json.loads((repo.remote.parent / "gh-state" / "prs.json").read_text())
    return [p["title"] for p in prs if p["state"] == "merged"]


@pytest.mark.proves("331:C10")
def test_a_board_the_director_edits_is_published_aligned_and_shown_with_no_other_gesture(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    keeper = r.world.keeper(r.settings)
    done = keeper.publish_asked(follows)
    assert done is not None and done.state == "published" and "board edit x" in done.title
    assert "board edit x" in merged_titles(r)[-1]
    assert r.head() == r.origin() and git(r.root, "status", "--porcelain") == ""
    assert r.world.boards.get("x").board.name == "Deux"
    assert keeper.draft().outcome == done
    assert done.at and done.url and (done.invalid, done.blockers, done.restart, done.following) == ([], [], [], "")
    assert keeper.publish_asked(follows) is None


def test_a_gesture_of_a_session_asks_nothing_of_the_publisher(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), Caller(kind="session", ref="s"))
    assert r.world.keeper(r.settings).publish_asked(follows) is None
    assert r.drafted() == ["board edit x"]


def test_a_root_dirtied_between_the_merge_and_the_alignment_is_said_and_the_pull_request_stays_merged(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    keeper = r.world.keeper(r.settings)
    (r.root / "pyproject.toml").write_text("# dirtied\n")
    done = keeper.publish_asked(follows)
    assert done.state == "align_refused" and "pyproject.toml" in "".join(done.blockers) and done.invalid == []
    assert done.url and done.at
    assert "board edit x" in merged_titles(r)[-1] and keeper.draft().outcome == done


def conflicting(r):
    """A draft that changes the line `main` changed meanwhile."""
    r.land({"boards/x.toml": BOARD.format(name="Distant")}, "someone else")
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    return r.world.keeper(r.settings)


def subjects(r):
    owned = r.world.assignments.list(role="instance-steward", archived=None).assignments
    return [a.name for a in owned if a.thread == "conflict"]


@pytest.mark.parametrize("way", ["asked", "by hand"])
def test_a_draft_that_conflicts_calls_the_steward_and_is_said_as_the_outcome(drafted_repo, way):
    r = drafted_repo
    keeper = conflicting(r)
    if way == "asked":
        done = keeper.publish_asked(follows)
    else:
        with pytest.raises(DomainError) as e:
            keeper.publish(DIRECTOR, follows)
        assert e.value.code == "CONFLICT" and "Instance Steward" in e.value.why
        assert "http" not in e.value.why and "git" not in e.value.why.lower()
        done = keeper.draft().outcome
    assert (done.state, done.why) == ("conflict", "") and done.url.startswith("http") and done.at
    assert keeper.draft().outcome == done and not keeper.draft().asked
    assert subjects(r) == [f"conflict-{done.url.rsplit('/', 1)[1]}"] and r.drafted() == ["board edit x"]


@pytest.mark.parametrize("why", ["unreadable", "paused"])
def test_a_conflict_whose_steward_cannot_be_called_is_kept_with_the_reason_and_the_draft_is_left_alone(drafted_repo, why):
    r = drafted_repo
    keeper = conflicting(r)
    if why == "paused":
        r.world.paused = True
    else:
        write_agent(r.root / "agents", "instance-steward", "title = ")
    done = keeper.publish_asked(follows)
    assert done.state == "conflict" and done.url.startswith("http")
    assert done.why.startswith("L'Instance Steward n'a pas pu être appelé : ")
    assert ("pause" if why == "paused" else "instance-steward") in done.why
    assert r.drafted() == ["board edit x"] and r.world.agent.launches == []


def test_an_alignment_by_hand_settles_a_refused_publication_and_no_other_outcome(drafted_repo):
    r = drafted_repo
    keeper = r.world.keeper(r.settings)
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    (r.root / "pyproject.toml").write_text("# dirtied\n")
    refused = keeper.publish_asked(follows)
    assert refused.state == "align_refused"
    git(r.root, "checkout", "--", "pyproject.toml")
    keeper.align(DIRECTOR, follows)
    done = keeper.draft().outcome
    assert (done.state, done.blockers) == ("published", []) and done.url == refused.url
    (r.root / "pyproject.toml").write_text("# dirtied again\n")
    with pytest.raises(DomainError):
        keeper.align(DIRECTOR, follows)
    assert keeper.draft().outcome == done


@pytest.mark.proves("652:C7")
def test_an_alignment_with_no_publication_leaves_the_draft_as_it_was(drafted_repo):
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), Caller(kind="session", ref="s"))
    keeper = r.world.keeper(r.settings)
    keeper.align(DIRECTOR, follows)
    assert keeper.draft().outcome is None and r.drafted() == ["board edit x"]
    (r.root / "pyproject.toml").write_text("# dirtied\n")
    with pytest.raises(DomainError):
        keeper.align(DIRECTOR, follows)
    assert keeper.draft().outcome is None and r.drafted() == ["board edit x"]


def test_a_refusal_kept_with_no_pull_request_is_settled_by_an_alignment(drafted_repo):
    """What a Debussy before card 652 left on the disk: an alignment by hand refused, named after no publication."""
    r = drafted_repo
    r.state.mkdir(parents=True, exist_ok=True)
    (r.state / "PUBLISHED").write_text(json.dumps({"state": "align_refused", "why": "the root is dirty"}))
    keeper = r.world.keeper(r.settings)
    keeper.align(DIRECTOR, follows)
    assert keeper.draft().outcome.state == "published"


def test_a_publication_made_directly_takes_the_request_a_gesture_left(drafted_repo):
    """`update apply` with no `debussy start`: the gesture asks, `instance.publish` publishes; the request must not outlive it."""
    r = drafted_repo
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    keeper = r.world.keeper(r.settings)
    assert keeper.draft().asked
    keeper.publish(DIRECTOR, follows)
    assert not keeper.draft().asked and keeper.draft().subjects == []


def test_a_request_left_over_by_a_direct_publication_changes_no_outcome(drafted_repo):
    """The next `debussy start` finds a request and nothing waiting: it is dropped, and the last outcome (here: none, then a published one) stays."""
    r = drafted_repo
    keeper = r.world.keeper(r.settings)
    r.world.boards.edit("x", BOARD.format(name="Deux"), DIRECTOR)
    done = keeper.publish_asked(follows)
    assert done.state == "published"
    keeper._draft.ask()  # a stale request: what an older version left on the disk
    assert keeper.publish_asked(follows) is None
    assert keeper.draft().outcome == done and not keeper.draft().asked


def test_a_request_an_instance_without_a_draft_cannot_take_is_removed_and_said_once(world, tmp_path):
    """A `<runtime>/PUBLISH` left where the instance keeps no draft (its folder no repository's root): nobody can publish it, and the loop of
    `debussy start`, which wakes while the file is there, would build Debussy again and again for it. It is removed, and refused once."""
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    runtime = tmp_path / "state"
    runtime.mkdir()
    (runtime / "PUBLISH").write_text("")
    keeper = world.keeper(Settings(home=None, runtime=runtime, instance=read(folder)))
    assert not keeper.draft().armed
    with pytest.raises(DomainError) as e:
        keeper.publish_asked(follows)
    assert e.value.code == "NO_DRAFT" and not (runtime / "PUBLISH").exists()
    assert keeper.publish_asked(follows) is None  # said once: nothing is asked any more

"""`debussy instance align` (card 331, T2; ADR 0064 D5): the instance's root brought up to its remote, then what the new definition says
taken up. Checked on a real repository: a bare remote, a clone that is the instance's folder."""

import pytest

from conftest import BOARD, PYPROJECT, TOML
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.runtime import Cycle


def never(version):  # the caller's `follow` of an alignment where the pin does not move
    raise AssertionError(f"the update to {version} was asked, the pin did not move")


def align(repo, follow=never):
    return repo.world.keeper(repo.settings).align(DIRECTOR, follow)


@pytest.mark.proves("331:C1")
def test_a_root_with_a_tracked_file_modified_or_a_board_untracked_is_not_aligned(instance_repo):
    r = instance_repo
    r.land({"boards/x.toml": BOARD.format(name="Deux")}, "two")
    head = r.head()
    (r.root / "boards" / "x.toml").write_text("local")
    with pytest.raises(DomainError) as e:
        align(r)
    assert e.value.kind is Kind.REFUSED and "boards/x.toml" in e.value.why and r.head() == head
    (r.root / "boards" / "x.toml").write_text(BOARD.format(name="Un"))
    (r.root / "boards" / "y.toml").write_text("new")
    with pytest.raises(DomainError) as e:
        align(r)
    assert e.value.kind is Kind.REFUSED and "boards/y.toml" in e.value.why and r.head() == head


@pytest.mark.proves("331:C1")
def test_an_untracked_file_elsewhere_than_in_the_definition_is_listed_and_does_not_stop_it(instance_repo):
    r = instance_repo
    r.land({"boards/x.toml": BOARD.format(name="Deux")}, "two")
    (r.root / "notes.txt").write_text("mine")
    done = align(r)
    assert done.left == ["notes.txt"] and r.head() == r.origin()


@pytest.mark.proves("331:C2")
def test_a_root_with_a_commit_the_remote_lacks_is_not_aligned(instance_repo):
    r = instance_repo
    (r.root / "boards" / "x.toml").write_text(BOARD.format(name="Local"))
    from conftest import git

    git(r.root, "commit", "-qam", "local")
    r.land({"debussy.toml": TOML + "# hi\n"}, "two")
    head = r.head()
    with pytest.raises(DomainError) as e:
        align(r)
    assert e.value.kind is Kind.REFUSED and "1 commit" in e.value.why and r.head() == head


def test_a_root_on_another_branch_is_not_aligned(instance_repo):
    from conftest import git

    r = instance_repo
    git(r.root, "checkout", "-q", "-b", "elsewhere")
    with pytest.raises(DomainError) as e:
        align(r)
    assert e.value.kind is Kind.REFUSED and "elsewhere" in e.value.why


@pytest.mark.proves("331:C3", "652:C3")
def test_a_board_the_remote_changed_is_the_root_and_the_boards_definition_and_is_named(instance_repo):
    r = instance_repo
    r.land({"boards/x.toml": BOARD.format(name="Deux")}, "two")
    done = align(r)
    assert r.head() == r.origin() and done.end == r.origin() and done.start != done.end
    assert r.world.boards.get("x").board.name == "Deux" and done.reloaded.synced.adopted == ["x"]


@pytest.mark.proves("331:C4")
def test_an_invalid_board_is_on_the_root_but_not_adopted_and_is_named_with_its_reason(instance_repo):
    r = instance_repo
    r.land({"boards/x.toml": "[board]\nname = \n"}, "broken")
    done = align(r)
    assert r.head() == r.origin() and r.world.boards.get("x").board.name == "Un"
    [bad] = done.reloaded.boards
    assert (bad.id, bad.state) == ("x", "invalid") and bad.why
    assert done.invalid == [f"boards/x.toml : {bad.why}"]


@pytest.mark.proves("331:C6")
def test_a_field_of_debussy_toml_that_waits_for_a_restart_is_said(instance_repo):
    r = instance_repo
    r.land({"debussy.toml": TOML.replace("acme/produit", "acme/autre")}, "two")
    done = align(r)
    assert [c.field for c in done.reloaded.restart] == ["product"]


def test_the_pin_the_remote_moved_is_followed_by_the_caller_and_the_root_is_not_reloaded(instance_repo):
    r = instance_repo
    r.land({"pyproject.toml": PYPROJECT.format(pin="0.0.2")}, "pin")
    asked = []

    def follow(version):
        asked.append(version)
        return "asked"

    done = align(r, follow)
    assert asked == ["0.0.2"] and (done.pin_before, done.pin_after, done.following) == ("0.0.1", "0.0.2", "asked")
    assert done.reloaded is None and r.head() == r.origin()


def test_a_root_already_aligned_changes_nothing_and_says_so(instance_repo):
    r = instance_repo
    done = align(r)
    assert done.start == done.end and done.changed == []


@pytest.mark.proves("331:C3")
def test_a_lock_the_remote_moved_with_the_pin_unchanged_is_followed_by_the_caller(instance_repo):
    r = instance_repo
    r.land({"uv.lock": "version = 1\n"}, "lock")
    asked = []

    def follow(version):
        asked.append(version)
        return "asked"

    done = align(r, follow)
    assert asked == ["0.0.1"] and done.following == "asked" and done.reloaded is None


def test_a_change_of_pyproject_alone_without_a_pin_move_is_followed_too(instance_repo):
    r = instance_repo
    r.land({"pyproject.toml": PYPROJECT.format(pin="0.0.1") + "# deps\n"}, "deps")
    asked = []

    def follow(version):
        asked.append(version)
        return "asked"

    done = align(r, follow)
    assert asked == ["0.0.1"] and done.following == "asked"


@pytest.mark.proves("652:C4")
@pytest.mark.parametrize(
    ("landed", "target"),
    [({"pyproject.toml": PYPROJECT.format(pin="0.0.2")}, "0.0.2"), ({"uv.lock": "version = 1\n"}, "0.0.1")],
    ids=["pin", "lock"],
)
def test_without_a_follow_the_update_is_asked_of_the_start_that_runs(instance_repo, landed, target):
    r = instance_repo
    r.land(landed, "moved")
    done = r.world.keeper(r.settings).align(DIRECTOR)
    phase = Cycle(r.state).phase()
    assert done.following == "asked" and (phase.state, phase.kind, phase.target) == ("asked", "update", target)


@pytest.mark.proves("652:C5")
def test_each_cause_of_a_blocked_alignment_has_its_own_line(instance_repo):
    r = instance_repo
    r.land({"debussy.toml": TOML + "# hi\n"}, "two")
    head = r.head()
    (r.root / "boards" / "x.toml").write_text("local")
    (r.root / "boards" / "y.toml").write_text("new")
    with pytest.raises(DomainError) as e:
        r.world.keeper(r.settings).align(DIRECTOR)
    lines = e.value.why.splitlines()[1:]
    assert e.value.code == "ALIGN_BLOCKED" and r.head() == head
    assert [line.count("boards/x.toml") for line in lines] == [1, 0] and "boards/y.toml" in lines[1]


@pytest.mark.proves("652:C6")
def test_a_remote_that_does_not_answer_refuses_and_leaves_the_root(instance_repo):
    r = instance_repo
    head = r.head()
    r.remote.rename(r.remote.with_name("moved.git"))
    with pytest.raises(DomainError) as e:
        r.world.keeper(r.settings).align(DIRECTOR)
    assert e.value.code == "ALIGN_FETCH" and r.head() == head

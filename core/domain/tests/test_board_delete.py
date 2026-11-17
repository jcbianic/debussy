"""Deleting a board of the instance: the Director's act, whole or not at all. Its lanes and cards go (their journals, deposits and files
with them, their sessions archived, never destroyed), then its file, then its own rows (its settings, its clones, its journal). A post's
board is refused, a board that is not there is not found. Board names neither Card nor Lane: the composition root hands it what they hold
and how they go. Through `Boards`, on a World wired as `build` wires it."""

import pytest

from debussy.board import SetCapacity, poste
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.errors import DomainError, Kind
from debussy.lane import NewLane
from debussy.session import Start, Tell


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def db(world, sql):
    return world.ledger.db.execute(sql).fetchall()


@pytest.fixture
def flux(world):
    world.add_lane_board("flux")
    world.add_board("other", "todo")
    world.lanes.open(NewLane(id="1.8.0", board="flux", title="Une lane"), DIRECTOR)
    for board in ("flux", "flux", "other"):
        world.cards.create(NewCard(title="Une carte", board=board))
    return world


def test_the_removal_says_what_goes_with_the_board_and_removes_nothing(flux):
    r = flux.boards.removal("flux")
    assert (r.board, r.name, r.cards, r.lanes) == ("flux", "flux", 2, 1)
    assert flux.boards.get("flux").board.id == "flux" and flux.cards.held("flux") == 2


def test_deleting_a_board_removes_its_cards_lanes_file_and_every_row_it_kept_and_no_other_board(flux, world):
    world.boards.set_capacity("flux", SetCapacity(value=2))
    world.boards.designate("flux", "/somewhere/clone")
    gone = world.boards.delete("flux", DIRECTOR)
    assert (gone.board, gone.cards, gone.lanes) == ("flux", 2, 1)
    assert refusal(lambda: world.boards.get("flux")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert not (world.folder / "flux.toml").exists() and (world.folder / "other.toml").exists()
    world.boards.sync()
    assert "flux" not in [b.id for b in world.boards.list().boards]  # the pass does not register it again
    assert world.cards.held("flux") == 0 and world.lanes.held("flux") == 0 and world.cards.held("other") == 1
    for table in (
        "boards",
        "board_capacity",
        "board_repository_clones",
        "board_state_capacity",
        "board_state_pause",
        "board_queue_share",
        "board_pause",
        "board_preset",
        "board_issue_groups",
    ):
        column = "id" if table == "boards" else "board"
        assert db(world, f"SELECT 1 FROM {table} WHERE {column} = 'flux'") == [], table
    assert (
        db(world, "SELECT 1 FROM journal WHERE owner_kind = 'board' AND owner_ref = 'flux'") == []
    )  # its journal is the module's, gone with it
    assert db(world, "SELECT 1 FROM boards WHERE id = 'other'") and db(
        world, "SELECT 1 FROM journal WHERE owner_kind = 'board' AND owner_ref = 'other'"
    )


def test_the_sessions_of_the_board_and_of_its_cards_are_archived_and_what_runs_is_stopped(flux, world):
    card = world.cards.list(board="flux").cards[0].id
    run = world.sessions.tell(Tell(name="chef", text="x", start=Start(cwd="/w", model="sonnet", owner=f"card:{card}")))
    world.sessions.tell(Tell(name="maitre", text="x", start=Start(cwd="/w", model="sonnet", owner="board:flux")))
    world.sessions.tell(Tell(name="autre", text="x", start=Start(cwd="/w", model="sonnet", owner="board:other")))
    world.boards.delete("flux", DIRECTOR)
    by = {v.name: v.archived for v in world.sessions.list(archived=None).sessions}
    assert by == {"chef": True, "maitre": True, "autre": False}
    assert run.run in [r.run for r in world.agent.stopped]


def test_a_run_that_cannot_be_stopped_refuses_before_its_cards_go_and_asking_again_completes(flux, world):
    card = world.cards.list(board="flux").cards[0].id
    world.sessions.tell(Tell(name="chef", text="x", start=Start(cwd="/w", model="sonnet", owner=f"card:{card}")))
    kill = world.agent.kill

    def stuck(ref):
        raise OSError("ne s'arrête pas")

    world.agent.kill = stuck
    with pytest.raises(OSError, match="ne s'arrête pas"):
        world.boards.delete("flux", DIRECTOR)
    assert world.boards.get("flux").board.id == "flux" and (world.folder / "flux.toml").exists()  # the board, its file and its cards stay
    assert world.cards.held("flux") == 2 and not any(v.archived for v in world.sessions.list(archived=None).sessions)
    world.agent.kill = kill
    assert world.boards.delete("flux", DIRECTOR).cards == 2  # the lanes that went are not counted twice, nothing else is left over
    assert refusal(lambda: world.boards.get("flux")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_only_the_director_deletes_a_board_a_session_is_refused(flux, world):
    assert refusal(lambda: world.boards.delete("flux", Caller("session", "ab12"))) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert world.boards.get("flux").board.id == "flux" and world.cards.held("flux") == 2
    world.boards.delete("other", engine("sweep"))  # the engine is not a session


def test_a_board_that_does_not_exist_is_not_found(world):
    for call in (lambda: world.boards.delete("nope", DIRECTOR), lambda: world.boards.removal("nope")):
        assert refusal(call) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_posts_board_is_refused_and_a_board_masters_goes_with_its_board(world):
    world.define("brd", '[board]\nname = "Brd"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\n')
    world.boards.sync()
    assert poste.master_of("brd") in [b.id for b in world.boards.list().boards] and poste.INSTANCE in [
        b.id for b in world.boards.list().boards
    ]
    for post in (poste.INSTANCE, poste.master_of("brd")):
        assert refusal(lambda post=post: world.boards.delete(post, DIRECTOR)) == (Kind.REFUSED, "POSTE")
        assert (world.folder / f"{post}.toml").exists()
    world.boards.delete("brd", DIRECTOR)
    ids = [b.id for b in world.boards.list().boards]
    assert (
        poste.master_of("brd") not in ids and not (world.folder / f"{poste.master_of('brd')}.toml").exists()
    )  # its Board Master's requests go with it
    assert poste.INSTANCE in ids
    world.boards.sync()
    assert poste.master_of("brd") not in [b.id for b in world.boards.list().boards]  # and the pass does not write them again

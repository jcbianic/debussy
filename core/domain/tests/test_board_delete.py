"""Deleting a board of the instance: the Director's act, whole or not at all. Its cards go (their journals, deposits and files
with them, their sessions archived, never destroyed), then its file, then its own rows (its settings, its clones, its journal). A post's
board is refused, a board that is not there is not found. Board names no Card: the composition root hands it what they hold
and how they go. Through `Boards`, on a World wired as `build` wires it."""

from pathlib import Path

import pytest

from conftest import git
from debussy.board import BoardFiles, Boards, SetCapacity
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR, Caller, director, engine
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def db(world, sql):
    return world.ledger.db.execute(sql).fetchall()


@pytest.fixture
def flux(world):
    world.add_board("flux", "todo")
    world.add_board("other", "todo")
    for board in ("flux", "flux", "other"):
        world.cards.create(NewCard(title="Une carte", board=board))
    return world


def test_the_removal_says_what_goes_with_the_board_and_removes_nothing(flux):
    r = flux.boards.removal("flux")
    assert (r.board, r.name, r.cards) == ("flux", "flux", 2)
    assert flux.boards.get("flux").board.id == "flux" and flux.cards.held("flux") == 2


def test_deleting_a_board_removes_its_cards_file_and_every_row_it_kept_and_no_other_board(flux, world):
    world.boards.pace.set_capacity("flux", SetCapacity(value=2))
    world.boards.designate("flux", "/somewhere/clone")
    with world.ledger.lock, world.ledger.transaction():  # a routine switched off, as `routines.switch` writes it (the board declares none)
        world.ledger.db.execute(
            "INSERT INTO board_routine_switch (board, routine, since) VALUES ('flux', 'nuit', 't'), ('other', 'nuit', 't')"
        )
        world.ledger.db.execute("INSERT INTO board_post_off (board, post, since) VALUES ('flux', 'watch', 't'), ('other', 'watch', 't')")
        world.ledger.db.execute(
            "INSERT INTO board_watch (board, card_id, watcher) VALUES ('flux', 1, 'task-flux-1'), ('other', 2, 'task-other-1')"
        )
        world.ledger.db.execute(
            "INSERT INTO board_told (board, card_id, kind, key) VALUES ('flux', 1, 'watch', '[]'), ('other', 2, 'target-cost', '[]')"
        )
    world.boards.hide("flux", True, director("alice"))
    world.boards.hide("other", True, director("alice"))
    gone = world.boards.delete("flux", DIRECTOR)
    assert (gone.board, gone.cards) == ("flux", 2)
    assert refusal(lambda: world.boards.get("flux")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert not (world.folder / "flux.toml").exists() and (world.folder / "other.toml").exists()
    world.boards.sync()
    assert "flux" not in [b.id for b in world.boards.list().boards]
    assert world.cards.held("flux") == 0 and world.cards.held("other") == 1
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
        "board_routine_switch",
        "board_post_off",
        "board_watch",
        "board_told",
        "board_hidden",
    ):
        column = "id" if table == "boards" else "board"
        assert db(world, f"SELECT 1 FROM {table} WHERE {column} = 'flux'") == [], table
    assert db(world, "SELECT 1 FROM journal WHERE owner_kind = 'board' AND owner_ref = 'flux'") == []
    assert db(world, "SELECT 1 FROM board_routine_switch WHERE board = 'other'")
    assert db(world, "SELECT 1 FROM board_watch WHERE board = 'other'") and db(world, "SELECT 1 FROM board_told WHERE board = 'other'")
    assert db(world, "SELECT 1 FROM board_hidden WHERE board = 'other'")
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
    assert world.boards.get("flux").board.id == "flux" and (world.folder / "flux.toml").exists()
    assert world.cards.held("flux") == 2 and not any(v.archived for v in world.sessions.list(archived=None).sessions)
    world.agent.kill = kill
    assert world.boards.delete("flux", DIRECTOR).cards == 2
    assert refusal(lambda: world.boards.get("flux")) == (Kind.NOT_FOUND, "UNKNOWN")


class _Raced(BoardFiles):
    """The boards' folder, where a board is deleted as soon as its file was read."""

    def __init__(self, world, doomed):
        super().__init__(world.folder)
        self.world, self.doomed = world, doomed

    def read(self, id):
        text = super().read(id)
        if id == self.doomed:
            self.doomed = ""
            self.world.boards.delete(id, DIRECTOR)
        return text


@pytest.mark.parametrize("edited", ["", "# édité\n"], ids=["as it was registered", "edited since"])
def test_a_pass_that_read_the_file_just_before_the_deletion_does_not_register_the_board_again(flux, edited):
    path = flux.folder / "flux.toml"
    path.write_text(path.read_text(encoding="utf-8") + edited, encoding="utf-8")
    passing = Boards(flux.ledger, flux.assignments, _Raced(flux, "flux"), cwd=str(flux.folder.parent), instance="Test", clock=flux.clock)
    assert passing.sync().registered == []
    assert refusal(lambda: flux.boards.get("flux")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_only_the_director_deletes_a_board_a_session_is_refused(flux, world):
    assert refusal(lambda: world.boards.delete("flux", Caller("session", "ab12"))) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert world.boards.get("flux").board.id == "flux" and world.cards.held("flux") == 2
    world.boards.delete("other", engine("sweep"))  # the engine is not a session


def test_a_board_that_does_not_exist_is_not_found(world):
    for call in (lambda: world.boards.delete("nope", DIRECTOR), lambda: world.boards.removal("nope")):
        assert refusal(call) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_posts_board_is_refused_and_a_board_stewards_goes_with_its_board(world):
    world.define("brd", '[board]\nname = "Brd"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\n')
    world.boards.sync()
    instance, requests = world.post_of(), world.post_of("brd")
    for post in (instance, requests):
        assert refusal(lambda post=post: world.boards.delete(post, DIRECTOR)) == (Kind.REFUSED, "POSTE")
        assert (world.folder / f"{post}.toml").exists()
    world.boards.delete("brd", DIRECTOR)
    ids = [b.id for b in world.boards.list().boards]
    assert requests not in ids and not (world.folder / f"{requests}.toml").exists()
    assert instance in ids
    world.boards.sync()
    assert requests not in [b.id for b in world.boards.list().boards]


class _Emptied(BoardFiles):
    """The boards' folder, where a board is deleted once a pass has read the boards and looks for the files of the posts."""

    def __init__(self, world, doomed):
        super().__init__(world.folder)
        self.world, self.doomed, self.listed = world, doomed, 0

    def ids(self):
        self.listed += 1
        if self.listed == 2:
            self.world.boards.delete(self.doomed, DIRECTOR)
        return super().ids()


def test_a_pass_that_read_the_boards_just_before_the_deletion_does_not_make_the_board_of_its_requests_again(world):
    world.define("brd", '[board]\nname = "Brd"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\n')
    world.boards.sync()
    requests, folder = world.post_of("brd"), world.folder
    passing = Boards(
        world.ledger,
        world.assignments,
        _Emptied(world, "brd"),
        cwd=str(folder.parent),
        instance="Test",
        clock=world.clock,
        ids=world.registry,
    )
    assert passing.sync().registered == []
    assert not (folder / f"{requests}.toml").exists() and [b.id for b in world.boards.list().boards] == [world.post_of()]


def test_deleting_a_board_says_the_work_folders_it_kept_for_work_not_pushed(flux, tmp_path):
    card = flux.cards.list(board="flux").cards[0].id
    place = flux.with_servers(tmp_path / "sites").open(str(card), ["api"])
    assert place is not None
    work = Path(place.works[0])
    (work / "a.py").write_text("one\n")
    git(work, "init", "-q", "-b", "main")
    git(work, "add", "."), git(work, "commit", "-qm", "work")
    gone = flux.boards.delete("flux", DIRECTOR)
    assert gone.kept == [str(work)] and (work / "a.py").is_file()
    assert flux.boards.removal("other").kept == []


@pytest.mark.proves("410:C4")
def test_board_takes_no_lambda_on_card_and_wired_without_cards_it_holds_none(tmp_path):
    import inspect

    from debussy import board as board_brick
    from debussy.board import Boards
    from debussy.kernel.sqlite import Ledger
    from debussy.schema import MIGRATIONS

    assert not {"held", "purge", "served", "entered"} & set(inspect.signature(board_brick.wire).parameters)
    assert not {"held", "purge", "served", "entered"} & set(inspect.signature(Boards.__init__).parameters)
    alone = Boards(Ledger(":memory:", MIGRATIONS), None, None)  # type: ignore[arg-type]
    assert alone.holding("b").off == {}

"""The files a card is created with (ADR 0080): kept by the card, among its media, told to its handler at their paths in its brief, and
named by the line `created` of its journal. Through the interface, on an in-memory ledger shared with `Sessions`, `Assignments` and `Boards`."""

import pytest

from debussy.board import SetCapacity
from debussy.card import NewCard
from debussy.kernel.errors import DomainError
from debussy.session import Attachment

FILES_MAX, FILE_MAX = 5, 25 * 1024 * 1024  # Session's bounds, by text

BOARD = """
[board]
name = "Fichiers"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "framing"
"""

PNG = b"\x89PNG\r\n\x1a\nfake"


@pytest.fixture
def board(world):
    world.define("f", BOARD)
    return world


def files(*names):
    return [Attachment(name=n, data=PNG + n.encode()) for n in names]


def test_a_card_created_with_two_files_tells_its_handler_their_paths_and_keeps_them(board):
    c = board.cards.create(NewCard(title="Une carte", brief="Voir la capture", board="f", files=files("a.png", "b.txt")))
    first = board.sessions.get(board.cards.get(str(c.id)).handler.name).messages[0].body
    kept = sorted((board.media / str(c.id)).iterdir())
    assert len(kept) == 2 and all(p.read_bytes().startswith(PNG) for p in kept)
    for p in kept:
        assert f"- {p} (" in first
    assert first.index("Voir la capture") < first.index("Fichiers joints")
    assert sorted(f.name for f in c.brief_files) == [p.name for p in kept]
    assert board.lock_free()


def test_the_line_created_and_the_card_name_the_files_in_order(board):
    c = board.cards.create(NewCard(title="Une carte", board="f", files=files("a.png", "b.txt")))
    [created] = [x for x in board.journal.page(f"card:{c.id}").lines if x.kind == "created"]
    assert [f.name for f in created.files] == [f.name for f in c.brief_files]
    assert [f.image for f in created.files] == [True, False]
    assert [f.name.rsplit("-", 1)[-1] for f in created.files] == ["a.png", "b.txt"]
    assert all(board.cards.attachment(str(c.id), f.name).is_file() for f in created.files)


def test_a_queued_card_tells_its_handler_the_files_when_the_pass_starts_it(board):
    board.boards.set_capacity("f", SetCapacity(value=1))
    board.cards.create(NewCard(title="Première", board="f"))
    queued = board.cards.create(NewCard(title="En file", board="f", files=files("a.png")))
    assert board.cards.get(str(queued.id)).handler is None  # it waits for a place
    board.boards.set_capacity("f", SetCapacity(value=2))
    assert board.cards.sweep().started == [queued.id]
    first = board.sessions.get(board.cards.get(str(queued.id)).handler.name).messages[0].body
    (kept,) = (board.media / str(queued.id)).iterdir()
    assert f"- {kept} (" in first


@pytest.mark.parametrize(
    "sent",
    [
        [Attachment(name=f"{i}.txt", data=b"x") for i in range(FILES_MAX + 1)],
        [Attachment(name="vide.txt", data=b"")],
        [Attachment(name="gros.bin", data=b"x" * (FILE_MAX + 1))],
    ],
    ids=["too many", "empty", "too big"],
)
def test_files_over_the_bounds_are_refused_and_nothing_is_born_or_written(board, sent):
    with pytest.raises(DomainError) as e:
        board.cards.create(NewCard(title="Une carte", board="f", files=sent))
    assert e.value.code == "FILES"
    assert board.cards.list().total == 0 and not board.media.exists()


def test_a_file_is_served_for_the_card_that_carries_it_alone(board):
    a = board.cards.create(NewCard(title="A", board="f", files=files("a.png")))
    b = board.cards.create(NewCard(title="B", board="f"))
    (name,) = [f.name for f in a.brief_files]
    assert board.cards.attachment(str(a.id), name).read_bytes().startswith(PNG)
    for key, n in ((str(b.id), name), (str(a.id), "inconnu.png"), (str(a.id), "../x"), (str(a.id), "recap.md")):
        with pytest.raises(DomainError) as e:
            board.cards.attachment(key, n)
        assert e.value.kind.name == "NOT_FOUND"


def test_a_card_deleted_with_its_board_leaves_no_file(board):
    c = board.cards.create(NewCard(title="A", board="f", files=files("a.png")))
    assert (board.media / str(c.id)).is_dir()
    board.cards.purge("f")
    assert not (board.media / str(c.id)).exists()

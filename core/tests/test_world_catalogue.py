"""The World's catalogue of boards (`BOARDS`, `world.board`): each entry defines and reads back, and what a test adds lands where TOML wants it."""

import pytest

from conftest import BOARDS


@pytest.mark.parametrize("kind", sorted(BOARDS))
def test_every_board_of_the_catalogue_is_defined_and_read_back(world, kind):
    board = world.board(kind)
    assert world.boards.get(kind).board.id == board.id == kind
    assert world.board(kind, "other").id == "other"


def test_keys_go_into_the_board_table_and_extra_at_the_end(world):
    board = world.board("idea", "x", keys='description = "Un"', extra='\n[[types]]\nid = "bug"\n')
    assert (board.description, [t.id for t in board.types]) == ("Un", ["idea", "bug"])

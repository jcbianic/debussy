"""The World's catalogue of boards (`BOARDS`, `world.board`): each entry defines and reads back, and what a test adds lands where TOML wants
it. And the word its registry inscribes for a fixture is not taken for a write of production's (`CENSUS`)."""

import pytest

from conftest import BOARDS, CENSUS


@pytest.mark.parametrize("kind", sorted(BOARDS))
def test_every_board_of_the_catalogue_is_defined_and_read_back(world, kind):
    world.board(kind)
    assert world.boards.get(kind).board.id == kind
    world.board(kind, "other")
    assert world.boards.get("other").board.id == "other"


def test_keys_go_into_the_board_table_and_extra_at_the_end(world):
    world.board("idea", "x", keys='description = "Un"', extra='\n[[types]]\nid = "bug"\n')
    board = world.boards.get("x").board
    assert (board.description, [t.id for t in board.types]) == ("Un", ["idea", "bug"])


def test_the_census_of_what_a_read_apart_writes_leaves_out_the_words_a_fixture_inscribes(file_world):
    before = len(CENSUS)
    with file_world.ledger.reading():
        assert file_world.registry.known("ravel", "board")  # nothing emitted it: inscribed now, in a transaction
        assert file_world.registry.admits("keeper", "agent")  # as this one, whose form is an id's: production's own would inscribe it
        assert CENSUS[before:] == []
        with file_world.ledger.transaction():
            pass
    written, CENSUS[before:] = CENSUS[before:], []
    assert len(written) == 1 and written[0].startswith("transaction: ")

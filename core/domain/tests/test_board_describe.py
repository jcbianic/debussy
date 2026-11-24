"""`Boards.describe`: a board's name, description, icon and colour changed alone, in the `[board]` table of its file, the rest of the file
as it was (comments and all); checked and journalled like any edit. Through the interface, on an in-memory ledger."""

import pytest

from debussy.board import Describe
from debussy.kernel.errors import DomainError, Kind

FILE = '''# Mon board
[board]
name = "Deux" # son nom
description = """Une description
sur deux lignes."""
icon = "kanban"

# Les états
[[states]]
id = "todo"
[[states]]
id = "done"
from = ["todo"]
'''


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_only_what_is_given_changes_and_the_rest_of_the_file_stays(world):
    world.define("b", FILE)
    b = world.boards.describe("b", Describe(name="Trois", description="Courte."))
    assert (b.name, b.description, b.icon) == ("Trois", "Courte.", "kanban")
    text = (world.folder / "b.toml").read_text()
    assert text == FILE.replace('"Deux" # son nom', '"Trois"').replace('"""Une description\nsur deux lignes."""', '"Courte."')
    assert world.boards.get("b").definition == text


def test_a_key_the_file_lacks_is_added_to_the_board_table(world):
    world.define("b", FILE)
    b = world.boards.describe("b", Describe(color="blue"))
    assert b.color == "blue"
    text = (world.folder / "b.toml").read_text()
    assert text.index('color = "blue"') < text.index("[[states]]") and text.count("[board]") == 1


def test_an_empty_icon_or_colour_goes_back_to_the_default(world):
    world.define("b", FILE.replace('icon = "kanban"', 'icon = "rocket"\ncolor = "blue"'))
    b = world.boards.describe("b", Describe(icon="", color=""))
    assert (b.icon, b.color) == ("kanban", "")
    assert "icon" not in (world.folder / "b.toml").read_text().split("[[states]]")[0]


def test_an_unknown_icon_or_colour_is_refused_and_changes_nothing(world):
    world.define("b", FILE)
    assert kind_of(lambda: world.boards.describe("b", Describe(icon="nope"))) == (Kind.INVALID, "DEFINITION")
    assert kind_of(lambda: world.boards.describe("b", Describe(color="nope"))) == (Kind.INVALID, "DEFINITION")
    assert (world.folder / "b.toml").read_text() == FILE


def test_a_description_with_quotes_and_lines_is_written_as_it_is_read(world):
    world.define("b", FILE)
    said = 'Il dit « ça » et "ça".\nDeux lignes.'
    assert world.boards.describe("b", Describe(description=said)).description == said


def test_it_is_journalled_and_a_board_that_is_not_there_is_not_found(world):
    world.define("b", FILE)
    world.boards.describe("b", Describe(name="Trois"))
    assert "defined" in [line.kind for line in world.journal.page("board:b").lines]
    assert kind_of(lambda: world.boards.describe("z", Describe(name="x"))) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: world.boards.describe("b", Describe())) == (Kind.INVALID, "NOTHING")

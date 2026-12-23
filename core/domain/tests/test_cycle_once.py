"""What a board's file gives of its cycles is one object for a version of the file (`Cycles.of`): its states and its types are drawn once,
and a reader that keeps what it judged knows by it that the rules are the same."""

from debussy.cycle import Cycle, Cycles, State, Targets

BOARD = """
[board]
name = "Un"

[[types]]
id = "work"
label = "Travail"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""


def test_the_cycles_of_the_same_parts_are_one_object_and_another_part_makes_another():
    cycle, targets = Cycle("a", (State("a", "A"),), "a"), Targets(stay=(("a", 60),))
    read = Cycles.of(cycle, targets=targets)
    assert Cycles.of(cycle, targets=targets) is read
    assert Cycles.of(cycle).cards.targets == Targets()  # the same cycle with no target is weighed without: not the ones kept
    assert Cycles.of(cycle, targets=targets).cards.targets == targets
    assert Cycles.none() is Cycles.none()


def test_a_board_gives_one_object_until_its_file_is_edited(world):
    world.define("one", BOARD)
    read = world.boards.cycles("one")
    assert world.boards.cycles("one") is read
    world.define("one", BOARD.replace('label = "Travail"', 'label = "Ouvrage"'))
    edited = world.boards.cycles("one")
    assert edited is not read
    assert ([t.label for t in read.cards.types], [t.label for t in edited.cards.types]) == (["Travail"], ["Ouvrage"])

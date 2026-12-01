from textutils import shout


def test_shout_uppercases_and_adds_a_mark():
    assert shout("hey") == "HEY!"

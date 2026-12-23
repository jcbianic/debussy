"""`grammar.places(text)`: the place (the grammar's own vocabulary: `states[2].steward`, `types[0].artifacts[1]`) and the line (from 1) of each
setting a board's file writes. Pure."""

import re
import tomllib
from typing import Any

import pytest

from debussy.board import grammar
from debussy.board.grammar import places, starter

TRAP = '''# a comment: [[states]]
[board]
name = "trap"   # trailing [comment]
"steward" = "ravel"
recruits = [
  "a",
  "b",
]

[[states]]
id = "todo"
brief = """
[[states]]
id = "not a state"
"""

[[states]]
'id' = "doing"
sort = { by = "age" }

[[types]]
id = "one"

[[types.artifacts]]
id = "plan"

[[types]]
id = "two"

[[types.artifacts]]
id = "a"

[[types.artifacts]]
id = "b"

[[routines]]
id = "r"
when.quota = "low"

[[routines]]
id = "s"

[routines.when]
places = 1

[[presets]]
id = "p"

[[presets]]
id = "q"

[presets.states]
doing = 2

[targets.stay]
landing = "x"

[[test]]
argv = "a"

[[test]]
argv = "b"
'''.replace("\n", "\r\n")


def example() -> str:
    lines = grammar.__doc__.split("\n")
    start = next(i for i, x in enumerate(lines) if x.strip() == "[board]")
    end = next(i for i, x in enumerate(lines) if i > start and x.startswith("Every key"))
    return re.sub(r"^ {4}", "", "\n".join(lines[start:end]), flags=re.M)


def walk(data: Any, path: str = "") -> list[str]:
    """Every place of a parsed file: tables, arrays of tables (indexed) and keys, with scalars as leaves."""
    out = []
    if isinstance(data, dict):
        for k, v in data.items():
            at = f"{path}.{k}" if path else k
            if not (isinstance(v, list) and v and all(isinstance(x, dict) for x in v)):
                out.append(at)
            out += walk(v, at)
    elif isinstance(data, list) and data and all(isinstance(x, dict) for x in data):
        for i, v in enumerate(data):
            out.append(f"{path}[{i}]")
            out += walk(v, f"{path}[{i}]")
    return out


def lines_of(text: str) -> list[str]:
    return text.replace("\r", "").split("\n")


def check_all(text: str) -> dict[str, int]:
    found = places(text)
    lines = lines_of(text)
    for p in walk(tomllib.loads(text)):
        if p.count(".") + p.count("[") > 4:  # deeper than the first level under an inline table: not a place
            continue
        assert p in found, f"{p} has no place"
        name = re.sub(r"\[\d+\]$", "", p).split(".")[-1]
        assert name in lines[found[p] - 1], f"{p}: line {found[p]} is {lines[found[p] - 1]!r}"
    return found


def test_every_setting_of_the_docstring_example_has_its_line():
    check_all(example())


def test_every_setting_of_the_starter_has_its_line():
    check_all(starter("Starter"))


def test_every_setting_of_a_tricky_file_has_its_line():
    check_all(TRAP)


def test_the_tricky_file_places_what_it_places():
    found = places(TRAP)
    assert found["board"] == 2
    assert found["board.name"] == 3
    assert found["board.steward"] == 4
    assert found["board.recruits"] == 5
    assert [found[f"states[{i}]"] for i in range(2)] == [10, 17]  # the `[[states]]` in a brief and in a comment count for nothing
    assert "states[2]" not in found
    assert found["states[1].sort"] == found["states[1].sort.by"] == 19
    assert found["types[0].artifacts[0]"] == 24
    assert found["types[1].artifacts[1]"] == 33
    assert "types[0].artifacts[1]" not in found
    assert found["routines[0].when"] == found["routines[0].when.quota"] == 38
    assert found["routines[1].when"] == 43 and found["routines[1].when.places"] == 44
    assert found["presets[1].states.doing"] == 53
    assert found["targets.stay.landing"] == 56
    assert found["test[0]"] == 58 and found["test[1]"] == 61


def test_a_board_of_a_post_has_a_place_for_its_board_keys_only():
    found = places('[board]\nname = "x"\nfor = "steward:x"\n')
    assert found == {"board": 1, "board.name": 2, "board.for": 3}


def test_an_escaped_quote_ends_no_string():
    found = places('[board]\nname = "a \\" [ b"\nfor = "steward:x"\n')
    assert found == {"board": 1, "board.name": 2, "board.for": 3}


def test_the_lines_are_those_of_the_text_whatever_its_line_ends():
    assert places("[board]\r\nname = 'x'\r\n\r\n[[states]]\r\nid = 'a'\r\n")["states[0].id"] == 5


@pytest.mark.parametrize("text", ["", "[", "[[states]\nid = ", 'a = """', "x = { y = ", "= 1\n[[]]"])
def test_a_text_that_does_not_read_gives_places_without_raising(text):
    assert isinstance(places(text), dict)


def test_a_state_s_recruits_have_the_line_of_their_key():
    text = '[board]\nname = "B"\nrecruits = ["a"]\n[[states]]\nid = "todo"\nrecruits = ["a"]\n'
    assert places(text)["states[0].recruits"] == 6

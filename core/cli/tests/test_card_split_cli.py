"""What `debussy card show` says of a parent card and its sub-cards, on the in-memory bricks."""

import pytest

from conftest import sub_cards
from debussy.card import Change

BOARD = """
[board]
name = "Découpage"
[[types]]
id = "work"
[[types]]
id = "spike"
[[states]]
id = "framing"
[[states]]
id = "build"
when = { children = "ended" }
"""


@pytest.mark.proves("642:C7")
def test_card_split_is_no_command_anymore(cli):
    assert cli("card", "split", "--id", "1", "--title", "A", "--title", "B").exit_code == 2


def test_show_tells_the_mother_her_sub_cards_and_each_sub_card_its_mother(world, cli):
    world.define("cut", BOARD)
    cli("card", "create", "--title", "Regrouper", "--board", "cut")
    sub_cards(world.cards, 1, "Lien", "Rendu", "Cycle")
    world.cards.set("2", Change.to_state("build"))
    mother = cli("card", "show", "--id", "1").output.splitlines()
    i = mother.index("Sub-cards: 0 of 3 ended")
    assert [x.split()[:3] for x in mother[i + 1 : i + 4]] == [["2", "«", "Lien"], ["3", "«", "Rendu"], ["4", "«", "Cycle"]]
    assert "build" in mother[i + 1] and "framing" in mother[i + 2]
    assert "Parent:" not in "\n".join(mother)
    sub = cli("card", "show", "--id", "3").output.splitlines()
    assert "Parent: 1 « Regrouper », posed by the Director" in sub and not any(x.startswith("Sub-cards:") for x in sub)


def test_show_says_how_many_ended_and_how_many_await_the_director():
    from debussy.card import CardSplit
    from debussy_cli.card import split_lines

    def piece(n, outcome="", word="running"):
        return {"id": n, "title": f"S{n}", "state": "s", "column": "c", "outcome": outcome, "word": word}

    s = CardSplit(
        parent=37, title="M", cards=[piece(38, "success", "done"), piece(39, "", "awaits"), piece(40)], done=1, total=3, waiting=1
    )
    assert split_lines(s, 37)[0] == "Sub-cards: 1 of 3 ended, 1 awaits the Director"
    two = s.model_copy(update={"waiting": 2})
    assert split_lines(two, 37)[0] == "Sub-cards: 1 of 3 ended, 2 await the Director"
    none = s.model_copy(update={"waiting": 0})
    assert split_lines(none, 37)[0] == "Sub-cards: 1 of 3 ended"
    assert split_lines(s, 39) == ["Parent: 37 « M »"]

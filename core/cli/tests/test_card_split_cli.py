"""`debussy card split` through typer, on the in-memory bricks: the options pair up into sub-cards, the verb's refusals are exit codes."""

import json

from debussy.card import Change
from debussy.card.store import CardStore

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


def test_a_card_is_split_into_sub_cards_that_say_their_parent(world, cli):
    world.define("cut", BOARD)
    cli("card", "create", "--title", "Regrouper", "--board", "cut")
    r = cli(
        "card", "split", "--id", "1",
        "--title", "Lien", "--brief", "Le moteur.",
        "--title", "Rendu", "--brief", "La console.",
        "--title", "Cycle", "--brief", "La mère.",
    )  # fmt: skip
    assert r.exit_code == 0
    assert r.output.splitlines() == ["split 1 into 3 sub-cards", "   2  Lien", "   3  Rendu", "   4  Cycle"]
    assert [world.cards.get(n).card.brief for n in "234"] == ["Le moteur.", "La console.", "La mère."]
    assert CardStore(world.ledger).sub_cards(1) == [2, 3, 4]
    assert "split" in cli("card", "show", "--id", "1").output


def test_options_may_be_left_out_and_a_single_type_is_for_all(world, cli):
    world.define("cut", BOARD)
    cli("card", "create", "--title", "Regrouper", "--board", "cut")
    made = json.loads(cli("card", "split", "--id", "1", "--title", "A", "--title", "B", "--type", "spike", "--json").output)
    assert [(c["id"], c["type"], c["brief"]) for c in made] == [(2, "spike", ""), (3, "spike", "")]


def test_twenty_sub_cards_are_the_most(world, cli):
    world.define("cut", BOARD)
    cli("card", "create", "--title", "Regrouper", "--board", "cut")
    assert cli("card", "split", "--id", "1", *[x for i in range(21) for x in ("--title", f"S{i}")]).exit_code == 2
    assert world.cards.list().total == 1  # none was born
    assert cli("card", "split", "--id", "1", *[x for i in range(20) for x in ("--title", f"S{i}")]).exit_code == 0
    assert world.cards.list().total == 21


def test_the_options_that_do_not_pair_are_refused_with_exit_2(world, cli):
    world.define("cut", BOARD)
    cli("card", "create", "--title", "Regrouper", "--board", "cut")
    assert cli("card", "split", "--id", "1", "--title", "A", "--title", "B", "--brief", "Un seul").exit_code == 2
    assert (
        cli("card", "split", "--id", "1", "--title", "A", "--title", "B", "--title", "C", "--type", "work", "--type", "spike").exit_code
        == 2
    )
    assert cli("card", "split", "--id", "1", "--title", "Seule").exit_code == 2  # one sub-card
    assert cli("card", "split", "--title", "A", "--title", "B").exit_code == 2  # no --id
    assert world.cards.list().total == 1


def test_a_card_that_may_not_be_split_is_exit_3(world, cli):
    world.define("cut", BOARD)
    cli("card", "create", "--title", "Regrouper", "--board", "cut")
    cli("card", "split", "--id", "1", "--title", "A", "--title", "B")
    assert cli("card", "split", "--id", "1", "--title", "C", "--title", "D").exit_code == 3  # already split
    assert cli("card", "split", "--id", "2", "--title", "C", "--title", "D").exit_code == 3  # it has a parent
    assert cli("card", "split", "--id", "9", "--title", "C", "--title", "D").exit_code == 1  # no such card


def test_show_tells_the_mother_her_sub_cards_and_each_sub_card_its_mother(world, cli):
    world.define("cut", BOARD)
    cli("card", "create", "--title", "Regrouper", "--board", "cut")
    cli("card", "split", "--id", "1", "--title", "Lien", "--title", "Rendu", "--title", "Cycle")
    world.cards.set("2", Change.to_state("build"))
    mother = cli("card", "show", "--id", "1").output.splitlines()
    i = mother.index("Sub-cards: 0 of 3 ended")
    assert [x.split()[:3] for x in mother[i + 1 : i + 4]] == [["2", "«", "Lien"], ["3", "«", "Rendu"], ["4", "«", "Cycle"]]
    assert "build" in mother[i + 1] and "framing" in mother[i + 2]
    assert "Parent:" not in "\n".join(mother)
    sub = cli("card", "show", "--id", "3").output.splitlines()
    assert "Parent: 1 « Regrouper »" in sub and not any(x.startswith("Sub-cards:") for x in sub)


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


def test_show_json_carries_the_split(world, cli):
    world.define("cut", BOARD)
    cli("card", "create", "--title", "Regrouper", "--board", "cut")
    cli("card", "split", "--id", "1", "--title", "A", "--title", "B")
    s = json.loads(cli("card", "show", "--id", "1", "--json").output)["split"]
    assert (s["parent"], s["title"], s["done"], s["total"], s["waiting"]) == (1, "Regrouper", 0, 2, 0)
    assert [c["id"] for c in s["cards"]] == [2, 3]
    assert json.loads(cli("card", "show", "--id", "2", "--json").output)["card"]["parent"] == 1

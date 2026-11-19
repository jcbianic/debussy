"""`debussy card split` through typer, on the in-memory bricks: the options pair up into sub-cards, the verb's refusals are exit codes."""

import json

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


def test_the_options_that_do_not_pair_are_refused_with_exit_2(world, cli):
    world.define("cut", BOARD)
    cli("card", "create", "--title", "Regrouper", "--board", "cut")
    assert cli("card", "split", "--id", "1", "--title", "A", "--title", "B", "--brief", "Un seul").exit_code == 2
    assert (
        cli("card", "split", "--id", "1", "--title", "A", "--title", "B", "--title", "C", "--type", "work", "--type", "spike").exit_code
        == 2
    )
    assert cli("card", "split", "--id", "1", "--title", "Seule").exit_code == 2  # one sub-card
    assert cli("card", "split", "--id", "1", *[x for i in range(6) for x in ("--title", f"S{i}")]).exit_code == 2  # six
    assert cli("card", "split", "--title", "A", "--title", "B").exit_code == 2  # no --id
    assert world.cards.list().total == 1


def test_a_card_that_may_not_be_split_is_exit_3(world, cli):
    world.define("cut", BOARD)
    cli("card", "create", "--title", "Regrouper", "--board", "cut")
    cli("card", "split", "--id", "1", "--title", "A", "--title", "B")
    assert cli("card", "split", "--id", "1", "--title", "C", "--title", "D").exit_code == 3  # already split
    assert cli("card", "split", "--id", "2", "--title", "C", "--title", "D").exit_code == 3  # it has a parent
    assert cli("card", "split", "--id", "9", "--title", "C", "--title", "D").exit_code == 1  # no such card

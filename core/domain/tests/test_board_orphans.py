"""The references of the boards' files that lead nowhere (card 322, T3): `Boards.orphans` says them, corrects none."""

from debussy.board import Orphan, poste

TWO = '[board]\nname = "Livraison"\n[[types]]\nid = "carte"\n[[states]]\nid = "todo"\n'


def test_a_board_of_post_for_a_board_that_is_gone_is_an_orphan(world):
    world.define("zz9", poste.stub("Requêtes du Board Steward de Meta", "steward:meta"))
    assert world.boards.orphans() == [Orphan(file="boards/zz9.toml", key="for", target="steward:meta")]

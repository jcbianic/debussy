"""A card's handler is told its bench, the folder of the instance that is the card's alone (card 296): its absolute path, as data, never its
working folder. Through `Cards`, the handler born with the card."""

import pytest

from debussy.card import NewCard

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"
"""


def first_message(world, card) -> str:
    [first] = world.sessions.get(world.cards.get(str(card)).handler.name).messages
    return str(first.body)


@pytest.mark.proves("333:C3")
def test_a_card_s_handler_is_told_its_bench_by_its_absolute_path(world, tmp_path):
    world.define("auto", BOARD)
    benches = tmp_path / "runtime" / "benches"
    world.with_benches(tmp_path / "sites", benches)
    card = world.cards.create(NewCard(title="Le tri", board="auto"))
    bench = benches / str(card.id)
    assert bench.is_dir() and not (benches / ".gitignore").exists()
    body = first_message(world, card.id)
    assert f"## Son établi\n`{bench}`" in body and "hors de tout dépôt" in body
    assert world.cards.get(str(card.id)).handler.cwd != str(bench)  # a pointer, never where it works


def test_a_card_with_no_repository_has_its_bench_and_works_in_its_board_s_workdir(world, tmp_path):
    world.define("auto", BOARD)
    benches = tmp_path / "runtime" / "benches"
    world.with_benches(None, benches)
    card = world.cards.create(NewCard(title="Le tri", board="auto"))
    assert (benches / str(card.id)).is_dir()
    assert world.cards.get(str(card.id)).handler.cwd == str(world.folder.parent)  # as before: the board's workdir
    assert f"`{benches / str(card.id)}`" in first_message(world, card.id)


def test_a_card_with_no_benches_is_told_none(world):
    world.define("auto", BOARD)
    card = world.cards.create(NewCard(title="Le tri", board="auto"))
    assert "établi" not in first_message(world, card.id)

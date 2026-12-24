"""Card 556: a board says which of its artifact types are read first (`[artifacts] first`). The grammar reads the list and refuses what no
type of the board declares; `Cards.get` carries it as `CardDetail.artifacts_first`; it opens no gate."""

import pytest

from debussy import ids
from debussy.board import grammar, wire
from debussy.card import NewCard
from debussy.kernel.errors import DomainError
from debussy.kernel.instance import Instance
from debussy.kernel.settings import Settings
from debussy.schema import open_ledger

BOARD = """
[board]
name = "B"

[[states]]
id = "todo"

[[types]]
id = "idea"

[[types.artifacts]]
id = "framing"

[[types.artifacts]]
id = "review"
{first}
"""


def board(first=""):
    return BOARD.format(first=first)


def test_a_board_reads_the_artifacts_it_puts_first():
    x = grammar.parse(board('[artifacts]\nfirst = ["review", "framing"]'))
    assert x.artifacts_first == ("review", "framing")


def test_a_board_without_the_table_puts_nothing_first():
    assert grammar.parse(board()).artifacts_first == ()


def test_556_C4_an_id_no_type_declares_is_refused_with_its_place():
    with pytest.raises(DomainError) as e:
        grammar.parse(board('[artifacts]\nfirst = ["review", "nowhere"]'))
    assert e.value.why.startswith("artifacts.first[1]")


def test_556_C4_an_id_named_twice_is_refused():
    with pytest.raises(DomainError) as e:
        grammar.parse(board('[artifacts]\nfirst = ["review", "review"]'))
    assert "artifacts.first" in e.value.why


def test_556_C4_a_list_of_artifacts_keeps_its_inherited_refusal():
    with pytest.raises(DomainError) as e:
        grammar.parse(board("").replace("[[types]]", '[[artifacts]]\nid = "x"\n\n[[types]]', 1))
    assert "se déclare dans un type de carte" in e.value.why


def test_an_unknown_key_of_the_table_is_refused():
    with pytest.raises(DomainError) as e:
        grammar.parse(board("[artifacts]\nlast = []"))
    assert "artifacts.last" in e.value.why


def first_of(boards, id):
    """The types the board `id` puts first, the instance's list read from its file now (`list` reads it)."""
    boards.list()
    return boards.artifacts_seen(id)


def card_on(world, id, text, key="1"):
    """The detail of a card of the board `id`, defined as `text`: the cards are numbered in the order they are made."""
    world.define(id, text)
    world.cards.create(NewCard(title="Le tri", board=id))
    return world.cards.get(key)


def test_the_list_of_the_board_reaches_the_card(world):
    detail = card_on(world, "first", board('[artifacts]\nfirst = ["review", "framing"]'))
    assert detail.artifacts_first == ["review", "framing"]
    assert first_of(world.boards, "first") == ["review", "framing"]


def test_a_card_of_a_board_without_the_table_has_an_empty_list(world):
    assert card_on(world, "none", board()).artifacts_first == []


def test_556_C5_the_list_opens_no_gate(world):
    without = card_on(world, "none", board())
    with_list = card_on(world, "first", board('[artifacts]\nfirst = ["review"]'), "2")
    assert (with_list.gates, with_list.held, with_list.awaited) == (without.gates, without.held, without.awaited)


# the instance's list, combined with the board's
TWO = board('[artifacts]\nfirst = ["review"]')


@pytest.mark.proves("556:C7")
def test_556_C7_no_list_at_all_puts_nothing_first(world):
    world.define("a", board())
    assert first_of(world.boards, "a") == []


@pytest.mark.proves("556:C7")
def test_556_C7_the_instance_alone_puts_its_list_first(world):
    world.first = ["review", "framing"]
    world.define("a", board())
    assert first_of(world.boards, "a") == ["review", "framing"]


@pytest.mark.proves("556:C7")
def test_556_C7_the_board_alone_keeps_its_list(world):
    world.define("a", TWO)
    assert first_of(world.boards, "a") == ["review"]


@pytest.mark.proves("556:C7")
@pytest.mark.proves("556:C3")
def test_556_C7_the_board_comes_first_then_the_instance_for_what_it_names_not(world):
    world.first = ["framing", "review"]
    world.define("a", TWO)
    assert first_of(world.boards, "a") == ["review", "framing"]


@pytest.mark.proves("556:C7")
def test_556_C7_an_id_of_the_instance_the_board_does_not_declare_is_ignored(world):
    world.first = ["walkthrough", "framing"]
    world.define("a", board())
    assert first_of(world.boards, "a") == ["framing"]


def test_the_combined_list_reaches_the_card(world):
    world.first = ["framing"]
    assert card_on(world, "a", TWO).artifacts_first == ["review", "framing"]


@pytest.mark.proves("556:C5")
def test_556_C5_the_two_lists_open_no_gate(world):
    without = card_on(world, "none", board())
    world.first = ["framing"]
    both = card_on(world, "a", TWO, "2")
    assert (both.gates, both.held, both.awaited) == (without.gates, without.held, without.awaited)


@pytest.mark.proves("556:C4")
def test_wire_reads_the_instances_list_at_each_ask_and_none_while_it_does_not_read(world, tmp_path):
    ledger = open_ledger(":memory:")
    ids.Ids(ledger).adopt(["a"], "board")
    inst = Instance(folder=tmp_path, id="i", name="Inst", version="0.1.0")
    boards = wire(ledger, Settings(home=None, runtime=tmp_path / "r", instance=inst), world.assignments)
    (tmp_path / "boards").mkdir()
    (tmp_path / "boards" / "a.toml").write_text(board())
    boards.sync()
    head = '[instance]\nid = "i"\nname = "Inst"\nversion = "0.1.0"\n'
    (tmp_path / "debussy.toml").write_text(head + '[artifacts]\nfirst = ["review"]\n')
    assert first_of(boards, "a") == ["review"]
    (tmp_path / "debussy.toml").write_text(head + '[artifacts]\nfirst = ["framing"]\n')
    assert first_of(boards, "a") == ["framing"]
    (tmp_path / "debussy.toml").write_text(head + "[artifacts]\nfirst = 3\n")
    assert first_of(boards, "a") == []  # an unreadable list leaves the board its own


# the view carries each ranked type with where its place comes from
@pytest.mark.proves("556:C6")
def test_556_C6_the_board_view_says_each_rank_and_its_origin(world):
    world.first = ["framing", "walkthrough"]
    world.define("a", TWO)
    assert [(r.type, r.origin) for r in world.boards.get("a").board.artifacts_first] == [("review", "board"), ("framing", "instance")]


@pytest.mark.proves("556:C6")
def test_556_C6_the_board_view_ranks_nothing_without_a_list(world):
    world.define("a", board())
    assert world.boards.get("a").board.artifacts_first == []


def test_a_polled_read_takes_the_list_the_last_read_saw_and_reads_no_file(world):
    """What the console polls touches no file (AGENTS.md): the board's page and a card's detail are given the list `list` last read, and the file is read again by it, never by the polling."""
    world.define("a", board())
    world.first = ["framing"]
    world.boards.list()  # reads the file
    world.first = ["review"]  # the file changes
    asked: list[int] = []

    def read() -> list[str]:
        asked.append(1)
        return list(world.first)

    world.boards._first = read
    assert [r.type for r in world.boards.get("a").board.artifacts_first] == ["framing"]
    assert world.boards.artifacts_seen("a") == ["framing"]
    assert asked == []  # neither read the file
    assert first_of(world.boards, "a") == ["review"]  # a read of the boards does
    assert world.boards.artifacts_seen("a") == ["review"]

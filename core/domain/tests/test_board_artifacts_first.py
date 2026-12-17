"""Card 556: a board says which of its artifact types are read first (`[artifacts] first`). The grammar reads the list and refuses what no
type of the board declares; `Cards.get` carries it as `CardDetail.artifacts_first`; it opens no gate."""

import pytest

from debussy.board import grammar
from debussy.kernel.errors import DomainError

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

"""revised: a text compared line by line with the version before it (card 415), through the module Artefact's interface."""

import pytest

from debussy.artifact import revised

BEFORE = ["# Titre", "un", "deux", "trois"]
AFTER = ["# Titre", "un", "DEUX", "trois", "quatre"]


@pytest.mark.proves("415:C4")
def test_two_identical_texts_change_nothing():
    r = revised(BEFORE, BEFORE, against=1)
    assert (r.against, r.added, r.removed) == (1, 0, 0)
    assert [x.kind for x in r.rows] == ["ctx"] * 4


@pytest.mark.proves("415:C3")
def test_the_counts_are_the_added_and_removed_rows():
    r = revised(BEFORE, AFTER, against=1)
    assert (r.added, r.removed) == (2, 1)
    assert r.added == sum(x.kind == "add" for x in r.rows) and r.removed == sum(x.kind == "del" for x in r.rows)


@pytest.mark.proves("415:C7")
def test_new_is_the_line_in_the_later_version_and_a_removed_row_has_none():
    r = revised(BEFORE, AFTER, against=1)
    assert [(x.kind, x.old, x.new, x.text) for x in r.rows] == [
        ("ctx", 1, 1, "# Titre"),
        ("ctx", 2, 2, "un"),
        ("del", 3, None, "deux"),
        ("add", None, 3, "DEUX"),
        ("ctx", 4, 4, "trois"),
        ("add", None, 5, "quatre"),
    ]


def test_an_empty_side_is_all_added_or_all_removed():
    assert [(x.kind, x.new) for x in revised([], ["a", "b"], against=1).rows] == [("add", 1), ("add", 2)]
    r = revised(["a"], [], against=2)
    assert (r.removed, r.rows[0].kind, r.rows[0].new, r.against) == (1, "del", None, 2)

"""The proposals of a markdown text on a card (ADR 0113): each shown by the mark the Director set on its line (`ArtifactView.proposals`),
and named in what its handler is told. A text with no marker shows none. Through `Cards`, on an in-memory ledger."""

import pytest

from debussy.card import Comment, Comments, NewCard
from debussy.kernel.caller import DIRECTOR, Caller

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "notes"
label = "Les notes"

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "done"
end = "success"
"""

HANDLER = Caller("session", "id-0001")
TEXT = "# Cadrage\n\n- [P1] une seule liste\n- [P2] pas de courriel\n- [P3] un export\nUn mot libre.\n"


@pytest.fixture
def card(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    return world


def deposit(card, tmp_path, text):
    f = tmp_path / "cadrage.md"
    f.write_text(text)
    return card.cards.deposit("1", "notes", [f], HANDLER)[0].id


def proposals(card):
    return card.cards.get("1").artifacts[0].proposals


def test_three_markers_deposited_are_three_open_proposals(card, tmp_path):
    deposit(card, tmp_path, TEXT)
    assert [(p.id, p.line, p.text, p.mark) for p in proposals(card)] == [
        ("P1", 3, "une seule liste", None),
        ("P2", 4, "pas de courriel", None),
        ("P3", 5, "un export", None),
    ]


def test_a_mark_on_the_line_of_a_proposal_settles_it(card, tmp_path):
    n = deposit(card, tmp_path, TEXT)
    card.cards.write("1", Comment(artifact=n, line=4, mark="conform"), DIRECTOR)
    assert [p.mark for p in proposals(card)] == [None, "conform", None]


def test_the_last_mark_of_a_proposal_holds(card, tmp_path):
    n = deposit(card, tmp_path, TEXT)
    card.cards.write("1", Comment(artifact=n, line=4, mark="conform"), DIRECTOR)
    card.cards.write("1", Comment(artifact=n, line=4, mark="adjust", text="Non."), DIRECTOR)
    assert [p.mark for p in proposals(card)] == [None, "adjust", None]


def test_a_mark_on_another_line_or_a_text_without_a_mark_settles_nothing(card, tmp_path):
    n = deposit(card, tmp_path, TEXT)
    card.cards.write("1", Comment(artifact=n, line=6, mark="adjust"), DIRECTOR)  # the free line
    card.cards.write("1", Comment(artifact=n, line=3, text="À voir."), DIRECTOR)
    card.cards.write("1", Comment(artifact=n, text="Dans l'ensemble."), DIRECTOR)
    assert [p.mark for p in proposals(card)] == [None, None, None]


def test_a_range_settles_the_proposal_it_starts_on_only(card, tmp_path):
    n = deposit(card, tmp_path, TEXT)
    card.cards.write("1", Comment(artifact=n, line=3, end_line=4, mark="adjust"), DIRECTOR)
    assert [p.mark for p in proposals(card)] == ["adjust", None, None]


def test_a_text_with_no_marker_shows_no_proposal(card, tmp_path):
    n = deposit(card, tmp_path, "# Notes\n\n- une puce\n- [ ] une case\n")
    card.cards.write("1", Comment(artifact=n, line=3, mark="conform"), DIRECTOR)
    assert proposals(card) == []


def test_what_the_handler_is_told_cites_the_marker(card, tmp_path):
    n = deposit(card, tmp_path, TEXT)
    card.cards.write(
        "1", Comments(comments=[Comment(artifact=n, line=4, mark="conform"), Comment(artifact=n, line=6, mark="adjust")]), DIRECTOR
    )
    body = card.sessions.get("card-1").messages[-1].body
    assert "cadrage.md ligne 4 [P2] (« - [P2] pas de courriel ») : validée" in body
    assert "cadrage.md ligne 6 (« Un mot libre. ») : invalidée" in body

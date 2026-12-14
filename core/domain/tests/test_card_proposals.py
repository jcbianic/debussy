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
    return card.cards.deposits.deposit("1", "notes", [f], HANDLER)[0].id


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


V1 = "# Cadrage\n\n- [P1] une seule liste\n- [P3] un export\n- [P7] une option\n"
V2 = "# Cadrage\n\n- [P1] une seule liste\n- [P3] un export en CSV\n- [P9] une nouveauté\n"


def two_versions(card, tmp_path):
    n = deposit(card, tmp_path, V1)
    card.cards.write("1", Comment(artifact=n, line=3, mark="conform"), DIRECTOR)
    card.cards.write("1", Comment(artifact=n, line=4, mark="adjust", text="pas de courriel"), DIRECTOR)
    return deposit(card, tmp_path, V2)


def latest(card):
    return card.cards.get("1").artifacts[-1].proposals


def test_a_proposal_of_the_same_text_keeps_its_mark_from_the_version_before(card, tmp_path):
    two_versions(card, tmp_path)
    p1 = latest(card)[0]
    assert (p1.id, p1.mark, p1.version, p1.was) == ("P1", "conform", 1, None)


def test_a_reworded_proposal_is_to_be_judged_again_and_recalls_its_old_mark(card, tmp_path):
    two_versions(card, tmp_path)
    p3 = latest(card)[1]
    assert (p3.id, p3.mark, p3.was, p3.version, p3.note) == ("P3", None, "adjust", 1, "pas de courriel")


def test_a_new_proposal_is_open_and_a_removed_one_is_gone(card, tmp_path):
    two_versions(card, tmp_path)
    assert [(p.id, p.mark, p.version, p.was) for p in latest(card)][2:] == [("P9", None, 0, None)]
    assert "P7" not in [p.id for p in latest(card)]


def test_a_renamed_file_starts_afresh(card, tmp_path):
    n = deposit(card, tmp_path, V1)
    card.cards.write("1", Comment(artifact=n, line=3, mark="conform"), DIRECTOR)
    f = tmp_path / "autre.md"
    f.write_text(V2)
    card.cards.deposits.deposit("1", "notes", [f], HANDLER)
    assert [(p.mark, p.version) for p in latest(card)] == [(None, 0)] * 3


def test_judging_a_proposal_again_recalls_the_old_mark_in_what_the_handler_is_told(card, tmp_path):
    n = two_versions(card, tmp_path)
    card.cards.write("1", Comment(artifact=n, line=4, mark="conform"), DIRECTOR)
    assert "[P3] (« - [P3] un export en CSV ») : validée (v1 : invalidée)" in card.sessions.get("card-1").messages[-1].body
    assert latest(card)[1].mark == "conform"


def test_a_first_mark_or_the_same_mark_recalls_nothing(card, tmp_path):
    n = two_versions(card, tmp_path)
    card.cards.write("1", Comment(artifact=n, line=4, mark="adjust"), DIRECTOR)  # P3 again invalidated: no recall
    card.cards.write("1", Comment(artifact=n, line=5, mark="conform"), DIRECTOR)  # P9, first mark
    body = card.sessions.get("card-1").messages[-1].body
    assert "v1" not in body

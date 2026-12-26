"""`Cards.progress`: how far many cards have come, read at once for a brick above (the Plan brick, card 265): each card's state, column,
activity word and outcome, whether it is archived, and its sub-cards counted. The ledger alone. Through the interface, on an in-memory ledger."""

import pytest

from conftest import sub_cards
from debussy.board import GroupIssues
from debussy.card import Arm, Change, NewCard
from debussy.git import Issue

BOARD = """
[board]
name = "Avancement"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "build"
label = "Construction"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }

[[states]]
id = "closed"
end = "failure"
"""

TABLEAU = Issue(12, "Le tableau", "https://github.com/acme/produit/issues/12", "Une page.", "open", ("octocat",))


@pytest.fixture
def prog(world):
    world.define("prog", BOARD)
    world.boards.issue_groups.set("prog", GroupIssues(id="backlog", label="À cadrer"))
    world.on_github["acme/produit"] = [TABLEAU]
    return world


def new(w, title="Une carte"):
    return w.cards.create(NewCard(title=title, board="prog")).id


def test_a_card_at_an_end_state_says_success_or_failure_and_one_in_progress_says_none(prog):
    won, lost, going = new(prog), new(prog), new(prog)
    prog.cards.set(str(won), Change.to_state("done"))
    prog.cards.set(str(lost), Change.to_state("closed"))
    found = prog.cards.progress(ids=[won, lost, going])
    assert {n: (p.state, p.outcome) for n, p in found.items()} == {
        won: ("done", "success"),
        lost: ("closed", "failure"),
        going: ("framing", ""),
    }
    assert found[going].word == prog.cards.get(str(going)).activity.word
    on = prog.cards.reads.on_board("prog")
    column = next(col.id for col in on.columns for s in col.states if s.state == "framing")
    assert found[going].column == column


def test_a_card_says_the_label_its_board_gives_its_state(prog):
    n = new(prog)
    prog.cards.set(str(n), Change.to_state("build"))
    p = prog.cards.progress(ids=[n])[n]
    assert (p.state, p.state_label) == ("build", "Construction")


def test_a_parent_card_counts_its_sub_cards_not_archived_and_a_later_split_does_not_move_the_card(prog):
    mother = new(prog)
    before = prog.cards.progress(ids=[mother])[mother]
    assert (before.sub_done, before.sub_failed, before.sub_total) == (0, 0, 0)
    made = sub_cards(prog.cards, str(mother), *(t for t in ("Lien", "Rendu", "Cycle", "Tri")))
    a, b, c, d = (m.id for m in made)
    prog.cards.set(str(a), Change.to_state("done"))
    prog.cards.set(str(b), Change.to_state("closed"))
    prog.cards.set(str(d), Change.archived(reason="en double"))
    after = prog.cards.progress(ids=[mother, c])
    assert (after[mother].sub_done, after[mother].sub_failed, after[mother].sub_total) == (1, 1, 3)
    assert (after[mother].state, after[mother].outcome) == (before.state, before.outcome)
    assert after[c].sub_total == 0


def test_an_archived_card_says_archived_and_is_not_finished(prog):
    c = new(prog)
    prog.cards.set(str(c), Change.archived(reason="en double"))
    p = prog.cards.progress(ids=[c])[c]
    assert p.archived and p.outcome == "" and p.state == "framing"
    assert not prog.cards.progress(ids=[new(prog)]).popitem()[1].archived


def test_an_archived_card_that_had_ended_stays_finished_in_its_outcome_but_says_archived(prog):
    c = new(prog)
    prog.cards.set(str(c), Change.to_state("done"))
    prog.cards.set(str(c), Change.archived(reason="rangée"))
    p = prog.cards.progress(ids=[c])[c]
    assert p.archived and p.outcome == "success"


def test_a_card_armed_from_an_issue_is_found_by_its_key(prog):
    armed = prog.cards.create(Arm(board="prog", issue=12)).id
    found = prog.cards.progress(issues=["acme/produit#12", "acme/produit#99"])
    assert list(found) == [armed] and found[armed].issue == "acme/produit#12"
    assert prog.cards.progress(ids=[armed], issues=["acme/produit#12"]).keys() == {armed}


def test_an_unknown_number_is_left_out_without_a_fault(prog):
    c = new(prog)
    assert prog.cards.progress(ids=[c, 999]).keys() == {c}
    assert prog.cards.progress() == {}


def test_the_batch_reads_the_ledger_alone(prog):
    prog.cards.create(Arm(board="prog", issue=12))
    made = [new(prog) for _ in range(3)]
    asked, fresh = list(prog.github_asked), list(prog.fresh_asked)
    prog.cards.progress(ids=made, issues=["acme/produit#12"])
    assert (prog.github_asked, prog.fresh_asked) == (asked, fresh)
    assert prog.lock_free()

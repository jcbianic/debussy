"""A decision is taken only when receivable (card 544): while its pieces are missing or older than the answers, the card says why
(`CardDetail.held`), the decision is refused `NOT_RECEIVABLE`, and the last piece that falls makes it awaited without another gesture."""

import pytest

from conftest import seen_of
from debussy.card import Ask, Change, Decide, NewCard, Write
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Recevable"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "demo"
label = "La démo"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "framing"

[[states]]
id = "build"
when = [{ decision = "framing" }, { demanded = true }]
demandable = ["demo"]
"""

HANDLER = Caller("session", "id-0001")


@pytest.fixture
def card(world):
    world.define("rec", BOARD)
    world.cards.create(NewCard(title="Le tri", board="rec", ask=Ask(required=["demo"])))
    return world


def put(w, tmp_path, type):
    f = tmp_path / f"{type}.md"
    f.write_text(type)
    w.cards.deposits.deposit("1", type, [f], HANDLER)


def decide(w):
    w.cards.write("1", Decide(seen=seen_of(w.cards, "1"), decision="framing", option="go"), DIRECTOR)


@pytest.mark.proves("544:C8")
def test_a_missing_piece_holds_the_decision_and_the_last_one_that_falls_makes_it_awaited(card, tmp_path):
    [x] = card.cards.get("1").held
    assert (x.id, [(r.kind, r.who, r.type) for r in x.reasons]) == (
        "framing",
        [("missing", "handler", "framing"), ("missing", "handler", "demo")],
    )
    with pytest.raises(DomainError) as e:
        decide(card)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NOT_RECEIVABLE")
    put(card, tmp_path, "framing")
    assert [r.type for r in card.cards.get("1").held[0].reasons] == ["demo"]  # the demanded piece still holds it
    put(card, tmp_path, "demo")
    shown = card.cards.get("1")
    assert ([x.id for x in shown.awaited], shown.held) == (["framing"], [])  # receivable, nobody did anything else
    decide(card)


@pytest.mark.proves("544:C7")
def test_a_card_that_is_not_receivable_is_archived_all_the_same(card):
    assert card.cards.get("1").held
    card.cards.set("1", Change.archived())
    shown = card.cards.get("1")
    assert shown.card.archived_at and shown.held == []


@pytest.mark.proves("544:C5")
def test_the_course_draws_a_decision_not_receivable_apart_from_one_awaited(card, tmp_path):
    status = lambda: [x.status for s in card.cards.get("1").course for x in s.decisions if x.decision == "framing"]  # noqa: E731
    assert status() == ["held"]
    put(card, tmp_path, "framing")
    put(card, tmp_path, "demo")
    assert status() == ["awaited"]


@pytest.mark.proves("544:C4")
def test_a_question_that_waits_refuses_the_verdict_and_its_answer_reopens_it(world, tmp_path):
    world.define(
        "rec",
        BOARD.replace(
            '[[states]]\nid = "framing"',
            '[[types.journal]]\nid = "question"\nlabel = "Question"\nby = "session"\n\n[[types.journal]]\nid = "answer"\nlabel = "Réponse"\nby = "director"\nanswers = "question"\n\n[[states]]\nid = "framing"',
            1,
        ),
    )
    world.cards.create(NewCard(title="Le tri", board="rec", ask=Ask(required=["demo"])))
    put(world, tmp_path, "framing")
    put(world, tmp_path, "demo")
    asked = world.cards.write("1", Write(kind="question", text="Une page ?"), HANDLER)
    assert [x.id for x in world.cards.get("1").awaited] == [] and [r.kind for r in world.cards.get("1").held[0].reasons] == ["question"]
    with pytest.raises(DomainError) as e:
        decide(world)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NOT_RECEIVABLE") and "question en attente" in e.value.why
    world.cards.write("1", Write(kind="answer", text="Une seule.", to=asked.entry.id), DIRECTOR)
    assert [x.id for x in world.cards.get("1").awaited] == ["framing"]
    decide(world)


@pytest.mark.proves("544:C6")
def test_the_board_places_a_card_with_the_same_held_as_its_page(card, tmp_path):
    on_board = lambda: next(p for col in card.cards.reads.on_board("rec").columns for s in col.states for p in s.cards)  # noqa: E731
    assert on_board().held == card.cards.get("1").held != []
    put(card, tmp_path, "framing")
    put(card, tmp_path, "demo")
    assert (on_board().held, [x.id for x in on_board().awaited]) == ([], ["framing"]) and card.cards.get("1").held == []

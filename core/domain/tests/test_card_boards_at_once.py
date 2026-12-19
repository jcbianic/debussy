"""`counts`, `awaiting` and `lines` read every board in one pass (card 577, T1.1): the statements they send do not grow with the boards
nor with the cards, and what they say is what each board's own reading said before. Through the interface, on an in-memory ledger."""

import json

import pytest

from conftest import World
from debussy.board import SetCapacity, SetPause
from debussy.card import Change, NewCard, Split, SubCard, Write
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.plan import Cut

BOARD = """
[board]
name = "Tableau"

[[types]]
id = "idea"
handler = "card-handler"
label = "Idée"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse du Directeur"
by = "director"
answers = "question"

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""

FREE = Caller("session", "id-0099")  # a session no card owns: the card's own rule holds it to none


def new(w, board, title="Une carte"):
    return str(w.cards.create(NewCard(title=title, board=board)).id)


def asking(w, c):
    w.cards.write(c, Write(kind="question", text="Une page ou deux ?"), FREE)


def awaiting_a_verdict(w, c, folder):
    f = folder / f"cadrage-{c}.md"
    f.write_text("le cadrage")
    w.cards.deposits.deposit(c, "framing", [f], FREE)


def world_of(boards, cards, folder):
    """`boards` boards, each with `cards` cards at work, of which one asks a question and one awaits a verdict (the rest work)."""
    w = World(cap=400, folder=folder / "boards")
    w.at = "2026-11-19T10:00:00Z"
    for b in range(boards):
        w.define(f"b{b}", BOARD)
        made = [new(w, f"b{b}", f"Carte {b}.{i}") for i in range(cards)]
        asking(w, made[0])
        awaiting_a_verdict(w, made[1], folder)
    return w


def statements(read, boards, cards, folder):
    """What `read` sends of statements on a world made anew, so that the memory of `awaiting` is empty."""
    w = world_of(boards, cards, folder)
    sent: list[str] = []
    w.ledger.db.set_trace_callback(sent.append)
    try:
        read(w)
    finally:
        w.ledger.db.set_trace_callback(None)
    return len([s for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH"))])


READS = {
    "counts": lambda w: w.cards.reads.counts(),
    "awaiting": lambda w: w.cards.reads.awaiting(),
    "lines": lambda w: w.cards.reads.lines(),
}


@pytest.mark.parametrize("read", READS)
def test_the_reads_of_every_board_do_not_grow_with_the_boards(read, tmp_path):
    one, five = (statements(READS[read], n, 3, tmp_path / f"n{n}") for n in (2, 5))
    assert one == five


@pytest.mark.parametrize("read", READS)
def test_the_reads_of_every_board_do_not_grow_with_the_cards(read, tmp_path):
    two, six = (statements(READS[read], 2, n, tmp_path / f"c{n}") for n in (2, 6))
    assert two == six


def test_awaiting_reads_its_receipts_in_the_same_statements_whatever_the_boards(tmp_path):
    one, five = (statements(lambda w: w.cards.reads.awaiting(), n, 3, tmp_path / f"r{n}") for n in (2, 5))
    assert one == five


def varied(folder):
    """A world with a board paused, a split card, a delegation and a full queue: what the three reads say of it."""
    w = World(cap=400, folder=folder / "boards")
    w.at = "2026-11-19T10:00:00Z"
    for b in ("calm", "paused", "split", "line"):
        w.define(b, BOARD)
    for b in ("calm", "paused", "split", "line"):
        asking(w, new(w, b, f"Question {b}"))
        awaiting_a_verdict(w, new(w, b, f"Verdict {b}"), folder)
        new(w, b, f"Travail {b}")
    w.define("broken", BOARD)
    new(w, "broken", "Travail broken")
    w.outdate("broken", BOARD + '[[decisions]]\nid = "go"\n')  # a board that no longer reads: it says why and counts nothing
    for b in ("calm", "line"):
        w.cards.set(new(w, b, f"Livrée {b}"), Change.to_state("done"))  # delivered within the week
    w.boards.set_pause("paused", SetPause(paused=True))
    w.boards.set_capacity("line", SetCapacity(value=1))
    mother = new(w, "split", "Mère")
    w.cards.split(mother, Split(cards=[SubCard(title="Un"), SubCard(title="Deux")]))
    return w


def said(w):
    return {
        "counts": w.cards.reads.counts(DIRECTOR).model_dump(mode="json"),
        "awaiting": w.cards.reads.awaiting(caller=DIRECTOR).model_dump(mode="json"),
        "lines": w.cards.reads.lines(DIRECTOR).model_dump(mode="json"),
        "on_board": {b: w.cards.reads.on_board(b).model_dump(mode="json") for b in ("calm", "paused", "split", "line")},
        "plan": w.plans.read(Cut()).model_dump(mode="json"),
    }


def test_what_the_three_reads_say_of_a_varied_world_is_what_they_said_before(tmp_path):
    got = said(varied(tmp_path))
    pinned = json.loads((__import__("pathlib").Path(__file__).parent / "boards_at_once.json").read_text())
    assert got == pinned


def test_the_activity_of_one_board_does_not_read_the_tables_of_the_others(tmp_path):
    """The pass reads one board at a time, in a loop: what it sends for one board does not grow with the boards of the instance."""

    def one_board(boards: int) -> list[str]:
        w = world_of(boards, 3, tmp_path / f"a{boards}")
        cards = w.cards._store.listed(board="b0")
        w.cards._reading.activity("b0", w.cards._cycle_for("b0"), cards)  # warm: what the process keeps from one read to the next
        sent: list[str] = []
        w.ledger.db.set_trace_callback(sent.append)
        try:
            w.cards._reading.activity("b0", w.cards._cycle_for("b0"), cards)
        finally:
            w.ledger.db.set_trace_callback(None)
        return sent

    one, five = one_board(1), one_board(5)
    assert len(one) == len(five), [s for s in five if s not in one]

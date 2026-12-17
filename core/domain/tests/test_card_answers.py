"""`Cards` and the lines of a journal that wait for an answer: a kind its type declares may answer another
(`answers`); a line of the answered kind waits until a line of an answering kind names it by its place in the journal (`to`). It counts
among what awaits the Director when he may write the answer, and makes the card `awaits`; the answer is told to the handler like
any line. Distinct from a questionnaire's answers (`Cards.answer`, ADR 0025). Through the interface, on an in-memory ledger shared with
`Sessions` and `Boards`."""

import pytest
from pydantic import ValidationError

from conftest import seen_of
from debussy.card import Change, Decide, NewCard, Write
from debussy.card import journal as j
from debussy.cycle import WaitingView
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

ASK = """
[board]
name = "Ask"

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

[[types.journal]]
id = "phase"
label = "Phase"

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }
"""

# the same, but a session answers (the Director may not): « Avis d'une session »
ADVICE = ASK.replace('label = "Réponse du Directeur"\nby = "director"', 'label = "Avis"\nby = "session"')

ADVICE_TOO = ASK.replace(  # two kinds answer the question: the Director's, and a session's
    '[[types.journal]]\nid = "phase"',
    '[[types.journal]]\nid = "advice"\nlabel = "Avis"\nby = "session"\nanswers = "question"\n\n[[types.journal]]\nid = "phase"',
)
CHAIN = ASK.replace(  # a session's follow-up answers the Director's answer
    '[[types.journal]]\nid = "phase"',
    '[[types.journal]]\nid = "followup"\nlabel = "Relance"\nby = "session"\nanswers = "answer"\n\n[[types.journal]]\nid = "phase"',
)
EITHER = ASK.replace('label = "Réponse du Directeur"\nby = "director"', 'label = "Réponse"')  # anyone may answer

HANDLER = Caller("session", "id-0001")  # the first session of the world: the handler of the first card
FREE = Caller("session", "id-0099")  # a session no card owns (and the ledger does not know): the card's own rule holds it to none
BOB = Caller("session", "id-0002")  # another session (`helper`)


@pytest.fixture
def ask(world):
    world.define("ask", ASK)
    world.define("advice", ADVICE)
    world.define("late", ASK + "\n[activity]\nlate = 1\n")
    for id, text in (("both", ADVICE_TOO), ("chain", CHAIN), ("either", EITHER)):
        world.define(id, text)
    return world


def new(w, board="ask", title="Un tableau"):
    return str(w.cards.create(NewCard(title=title, board=board)).id)


def put(w, c, text="Une page ou deux ?", kind="question", caller=None, to=0):
    return w.cards.write(c, Write(kind=kind, text=text, to=to), caller or (HANDLER if c == "1" else FREE))


def placed(w, c, board="ask"):
    """The card as its board shows it."""
    on = w.cards.reads.on_board(board)
    return next(p for col in on.columns for s in col.states for p in s.cards if str(p.card.id) == c)


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def tick(w, minutes):
    """The world's clock moves on: one second a reading."""
    for _ in range(minutes * 60):
        w.clock()


def deposit(w, c, tmp_path):
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    return w.cards.deposits.deposit(c, "framing", [f], HANDLER)[0]


# ---- what waits


def test_a_line_the_director_may_answer_makes_the_card_await_him_until_it_is_answered(ask):
    c = new(ask)
    assert ask.cards.get(c).activity.word == "running" and ask.cards.get(c).waiting == []
    q = put(ask, c, "  Une page ou deux ?  ").entry
    d = ask.cards.get(c)
    [line] = d.waiting
    assert (line.id, line.kind, line.label, line.text, line.at, line.actor, line.actor_name) == (
        q.id,
        "question",
        "Question au Directeur",
        "Une page ou deux ?",
        q.at,
        "id-0001",
        "card-handler · Un tableau",  # a session is read by the label its owner gives, its name staying its address
    )
    assert (line.by, [(k.id, k.label, k.by, k.answers) for k in line.answerable]) == (
        "director",
        [("answer", "Réponse du Directeur", "director", "question")],
    )
    assert [k.id for k in d.writable] == ["phase"]  # an answer is written through the line it answers, not on its own
    first = ask.sessions.get("card-1").messages[0].body  # and the handler is told how to name it
    typed = ask.boards.card_type("ask").text  # the type says how a line is named, read by the command the handler is sent to
    assert "répond à `question`" in typed and "--to" not in typed and "attend une réponse (`answer`)" in typed
    assert "[--to <n>]" not in first and "debussy board show --id ask --card-type" in first
    assert (d.activity.word, d.activity.since) == ("asks", q.at)  # its handler runs: the Director comes first
    assert (placed(ask, c).activity.word, placed(ask, c).activity.since) == ("asks", q.at)  # the board draws the same word
    answered = put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert (answered.entry.kind, answered.entry.to, answered.entry.text) == ("answer", q.id, "Une seule.")
    assert ask.cards.get(c).waiting == [] and ask.cards.get(c).activity.word == "running"
    assert placed(ask, c).activity.word == "running"


def test_the_answer_is_told_to_the_handler_like_any_line_written_by_another(ask):
    c = new(ask)
    q = put(ask, c).entry
    answered = put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert answered.told == "queued"
    body = ask.sessions.get("card-1").messages[-1].body
    assert body.startswith(f"Réponse du Directeur, ligne {q.id} : Une seule.")
    assert "Relis-la" not in body and "ta carte" not in body


def test_a_line_the_director_may_not_answer_does_not_await_him(ask):
    c = new(ask, "advice")
    q = put(ask, c).entry
    d = ask.cards.get(c)
    [line] = d.waiting
    assert (line.id, line.by, line.answerable) == (q.id, "session", [])  # the card says it waits, and for whom
    assert d.activity.word == "running" and placed(ask, c, "advice").activity.word == "running"
    advised = put(ask, c, "Une seule.", kind="answer", caller=BOB, to=q.id)  # a session answers: told to the handler
    assert advised.told == "queued" and ask.cards.get(c).waiting == []


def test_a_waiting_line_counts_next_to_the_decisions_since_the_earliest_of_them(ask, tmp_path):
    c = new(ask)
    q = put(ask, c).entry
    first = deposit(ask, c, tmp_path)
    assert q.at < first.at
    assert (ask.cards.get(c).activity.word, ask.cards.get(c).activity.since) == ("asks", q.at)
    with pytest.raises(DomainError) as e:  # the question still waits: the verdict is not receivable (card 544)
        ask.cards.write(c, Decide(seen=seen_of(ask.cards, c), decision="framing", option="go"))
    assert e.value.code == "NOT_RECEIVABLE"
    a = placed(ask, c).activity
    assert (a.word, a.since) == ("asks", q.at)
    put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert ask.cards.get(c).activity.word == "awaits"  # the answer reopens the verdict
    later = put(ask, c, "Et ensuite ?").entry
    deposit(ask, c, tmp_path)  # a decision awaits again, after the question: the question dates the wait
    assert ask.cards.get(c).activity.since == later.at


def test_a_card_on_its_board_carries_the_waiting_lines_the_director_may_answer_and_no_other(ask):
    c, advised = new(ask), new(ask, "advice")
    q = put(ask, c).entry
    put(ask, advised)  # only a session may answer this one
    [line] = placed(ask, c).waiting
    assert (line.id, line.kind, line.label, [k.id for k in line.answerable]) == (q.id, "question", "Question au Directeur", ["answer"])
    assert placed(ask, advised, "advice").waiting == [] and placed(ask, advised, "advice").activity.word == "running"
    assert ask.cards.get(advised).waiting  # its detail still says it waits, and for whom
    put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert placed(ask, c).waiting == []


def test_the_directors_queue_lists_a_card_that_awaits_only_a_waiting_line_and_not_one_a_session_answers(ask):
    c, quiet = new(ask), new(ask, "advice")
    q = put(ask, c).entry
    put(ask, quiet)  # only a session may answer this one
    [waits] = ask.cards.reads.awaiting().cards  # it asks: an answer is awaited
    assert (waits.card.id, waits.word, waits.since, waits.late) == (int(c), "asks", q.at, False)
    put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert ask.cards.reads.awaiting().cards == []


def test_the_directors_queue_lists_the_cards_that_ask_before_those_that_await(ask, tmp_path):
    waiting, asking = new(ask), new(ask)
    deposit(ask, waiting, tmp_path)  # awaits its verdict, the older wait
    put(ask, asking)  # asks an answer, the younger wait
    assert [(w.card.id, w.word) for w in ask.cards.reads.awaiting().cards] == [(int(asking), "asks"), (int(waiting), "awaits")]


def test_the_boards_threshold_makes_a_waiting_line_late(ask):
    c, quiet = new(ask, "late"), new(ask)
    q = put(ask, c).entry
    put(ask, quiet)
    assert not ask.cards.get(c).activity.late
    tick(ask, 1)
    assert ask.cards.get(c).activity.late and placed(ask, c, "late").activity.late
    assert not ask.cards.get(quiet).activity.late  # its board sets no threshold
    put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert not ask.cards.get(c).activity.late  # it no longer awaits


def test_an_archived_card_awaits_nothing(ask):
    c = new(ask)
    put(ask, c)
    ask.cards.set(c, Change.archived())
    assert ask.cards.get(c).waiting == [] and ask.cards.get(c).activity.word != "awaits"
    assert kind_of(lambda: put(ask, c, "x", kind="answer", caller=DIRECTOR, to=1)) == (Kind.REFUSED, "ARCHIVED")


# ---- the refusals


def test_an_answer_names_a_line_of_the_kind_it_answers_that_waits(ask):
    c = new(ask)
    q = put(ask, c).entry
    note = put(ask, c, "Je lis.", kind="phase").entry
    answer = lambda **kw: put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, **kw)  # noqa: E731
    assert kind_of(lambda: answer()) == (Kind.INVALID, "TO")  # it names nothing
    assert kind_of(lambda: answer(to=note.id)) == (Kind.INVALID, "TO")  # a line, but not of the kind it answers
    first = ask.cards.get(c).journal[0].id
    assert kind_of(lambda: answer(to=first)) == (Kind.INVALID, "TO")  # nor is the card's first line, one of the core's
    assert kind_of(lambda: answer(to=999)) == (Kind.NOT_FOUND, "TO")  # no such line
    assert kind_of(lambda: put(ask, c, "Je lis.", kind="phase", to=q.id)) == (Kind.INVALID, "TO")  # a kind that answers nothing: no `to`
    answer(to=q.id)
    assert kind_of(lambda: answer(to=q.id)) == (Kind.REFUSED, "ANSWERED")  # one answer to a line
    assert [w.id for w in ask.cards.get(c).waiting] == []
    assert len([e for e in ask.cards.get(c).journal if e.kind == "answer"]) == 1  # the refusals wrote nothing


def test_an_answer_keeps_the_rules_of_a_line_who_writes_it_and_what_it_says(ask):
    c = new(ask)
    q = put(ask, c).entry
    assert kind_of(lambda: put(ask, c, "x", kind="answer", caller=HANDLER, to=q.id)) == (Kind.REFUSED, "NOT_YOURS")
    assert kind_of(lambda: put(ask, c, " ", kind="answer", caller=DIRECTOR, to=q.id)) == (Kind.INVALID, "TEXT")
    with pytest.raises(ValidationError):
        Write(kind="answer", text="x", to=-1)


# ---- since when, and the edges


def test_a_waiting_line_the_journal_does_not_hold_is_left_out_of_the_cards_view():
    # since when a card awaits, and the line the board's rule leaves out as well, is the board's (`test_board_activity.py`)
    assert j.waiting([WaitingView(id=99, kind="question", label="Q")], [], {}, {}) == []


def test_a_board_edited_so_that_it_no_longer_declares_the_answering_kind_still_reads_and_its_answered_lines_reopen(ask):
    c = new(ask)
    q = put(ask, c).entry
    put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert ask.cards.get(c).waiting == []
    ask.define("ask", ASK.replace('id = "answer"', 'id = "verdict"'))  # the answering kind renamed: the old answer is of a kind unknown now
    d = ask.cards.get(c)
    assert [(w.id, [k.id for k in w.answerable]) for w in d.waiting] == [(q.id, ["verdict"])]  # reopened
    assert [(e.kind, e.label, e.to) for e in d.journal][-1] == ("answer", "", q.id)  # the old line is shown as it is
    assert placed(ask, c).activity.word == "asks"
    ask.define("ask", ASK.replace('answers = "question"\n', ""))  # no kind answers any more: nothing waits
    assert (ask.cards.get(c).waiting, ask.cards.get(c).activity.word) == ([], "running")


def test_two_answering_kinds_of_different_authors_offer_the_director_only_the_one_he_may_write(ask):
    c = new(ask, "both")
    q = put(ask, c).entry
    [line] = ask.cards.get(c).waiting
    assert (line.by, [k.id for k in line.answerable]) == ("", ["answer"])  # either may answer; the Director has one kind
    assert ask.cards.get(c).activity.word == "asks"
    assert put(ask, c, "Un avis.", kind="advice", caller=BOB, to=q.id).told == "queued"  # a session answers by the other
    assert ask.cards.get(c).waiting == []
    assert kind_of(lambda: put(ask, c, "Et moi.", kind="answer", caller=DIRECTOR, to=q.id)) == (Kind.REFUSED, "ANSWERED")


def test_an_answer_that_another_kind_answers_waits_itself(ask):
    c = new(ask, "chain")
    q = put(ask, c).entry
    a = put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id).entry
    [line] = ask.cards.get(c).waiting
    assert (line.id, line.kind, line.by, line.answerable) == (a.id, "answer", "session", [])  # it waits for a session's follow-up
    assert ask.cards.get(c).activity.word == "running"  # the Director has nothing to write: it does not await him
    put(ask, c, "Compris.", kind="followup", to=a.id)
    assert ask.cards.get(c).waiting == []


def test_today_a_line_a_session_asked_that_anyone_may_answer_awaits_the_director_and_its_author_may_answer_it(ask):
    c = new(ask, "either")
    q = put(ask, c).entry  # the handler's question
    [line] = ask.cards.get(c).waiting
    assert (line.by, [k.id for k in line.answerable]) == ("", ["answer"])
    assert ask.cards.get(c).activity.word == "asks"  # `by = ""` lets the Director write the answer: he is awaited, though a session may
    assert put(ask, c, "Je tranche.", kind="answer", to=q.id).told == ""  # the handler answers itself: told to no one
    assert ask.cards.get(c).waiting == [] and ask.cards.get(c).activity.word == "running"

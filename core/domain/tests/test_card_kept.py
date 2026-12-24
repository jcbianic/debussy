"""What was judged of a card is kept from a read to the next (`Reading._judged`), and so are the Director's waits on it (`Reading.waits`) and what the
engine's pass may have to tell of it (`Reading.due`): a board, a digest or a pass that reads again when one card moved reads that one, and what is
kept never answers the past. After each write, what is read of the
cards is what a reading that keeps nothing says. Through the interface, on an in-memory ledger."""

import pytest

from conftest import seen_of
from debussy import git
from debussy.card import (
    Answer,
    Answers,
    Ask,
    Change,
    Comment,
    Comments,
    Decide,
    Measure,
    NewCard,
    Progress,
    Split,
    SubCard,
    Write,
)
from debussy.journal import Entry, Journal
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import shifted

BOARD = """
[board]
name = "Gardé"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "questions"
label = "Questions"
form = "questionnaire"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse du Directeur"
by = "director"
answers = "question"

[[types]]
id = "fix"
label = "Correction"

[[states]]
id = "framing"

[[states]]
id = "build"
demandable = ["pr"]
when = [{ decision = "framing" }, { blockers = "done" }]

[[states]]
id = "done"
end = "success"
when = { children = "ended" }

[[states]]
id = "dropped"
end = "failure"

[activity]
late = 60
"""
RULES = """
[targets]
cost = { work = 0.1 }
stay = { framing = "30m", build = "30m" }
lead = { work = "1h" }

[targets.usual]
lines = { side = "low", low = 10 }

[watch]
steward = "gardien"
stalled = "10m"
"""
FORM = """
[[questions]]
id = "sort"
text = "Quel tri ?"
context = "Le tri."
options = [{ id = "activity", label = "Activité" }, { id = "created", label = "Création" }]
"""
FREE = Caller("session", "id-0099")  # a session no card owns: the card's own rule holds it to none


def said(w):
    """All that is said of the cards from what is kept: the tiles of their boards, the list, the Board Steward's signals, the journal's digest, and
    what the pass may have to tell of them."""
    reads, due = w.cards.reads, w.cards._reading.due
    on = {b: (reads.on_board(b).model_dump(), reads.signals(b, gaps=True).model_dump()) for b in ("kept", "other")}
    told = {b: due(w.boards.cycles(b), w.cards._store.listed(board=b)) for b in ("kept", "other")}
    return {
        **on,
        "list": w.cards.list(limit=50, activity=True).model_dump(),
        "digest": w.journal.digest("*", days=31).model_dump(),
        "due": told,
    }


def anew(w):
    """The same, said by a reading that keeps nothing."""
    reading = w.cards._reading
    kept, waited, due = reading._kept, reading._waited, reading._due
    reading._kept, reading._waited, reading._due = {}, {}, {}
    try:
        return said(w)
    finally:
        reading._kept, reading._waited, reading._due = kept, waited, due


def new(w, title, board="kept"):
    return str(w.cards.create(NewCard(title=title, board=board, type="work")).id)


def put(w, c, name, type="framing", body="le cadrage"):
    f = w.folder.parent / name
    f.write_text(body)
    return w.cards.deposits.deposit(c, type, [f], DIRECTOR)[0].id


def rest(w):
    """Every session at work ends its turn, and the one its messages in line start then."""
    while going := [
        r.id for s in w.sessions.list(limit=50).sessions for r in w.sessions.get(s.id).runs if r.status in ("starting", "running")
    ]:
        for run in going:
            w.agent.finish(run, cost=0.2)
        w.sessions.sweep()


def line(w, c, kind):
    return next(e.id for e in reversed(w.journal.of(f"card:{c}")) if e.kind == kind)


def life(w):
    """The cards of a board, from a write to the next: what was just written is told, the reads made meanwhile are the caller's."""
    write, change = w.cards.write, w.cards.set
    one, two, far = new(w, "Une carte"), new(w, "Une autre"), new(w, "Ailleurs", "other")
    yield "born"
    first = put(w, one, "a.md")
    yield "deposited"
    rest(w)
    yield "its handler rests: a verdict is awaited"
    w.cards.tell(one, "Regarde la marge")
    yield "told: the verdict waits for the answer"
    rest(w)
    yield "taken in, not a line written"
    write(one, Comment(artifact=first, text="Une marge plus large"))
    yield "commented"
    put(w, one, "b.md")
    rest(w)
    yield "deposited again"
    write(one, Decide(seen=seen_of(w.cards, one), decision="framing", option="revise", note="Trop long"))
    yield "sent back"
    third = put(w, one, "c.md")
    rest(w)
    yield "a third time"
    write(one, Comments(comments=[Comment(artifact=third, text="Presque")]))
    yield "commented in one sending"
    put(w, one, "d.md")
    rest(w)
    yield "a last time"
    write(one, Decide(seen=seen_of(w.cards, one), decision="framing", option="go"))
    yield "decided"
    form = put(w, one, "q.toml", "questions", FORM)
    yield "asked by a questionnaire"
    write(one, Answers(answers=[Answer(artifact=form, question="sort", option="activity")]))
    yield "answered"
    write(one, Write(kind="question", text="Une page ou deux ?"), FREE)
    yield "asked by a line"
    write(one, Write(kind="answer", text="Une", to=line(w, one, "question")))
    yield "answered by a line"
    write(one, Ask(required=["pr"]))
    yield "demanded"
    w.cards.deposits.deposit(one, "pr", url="https://github.com/acme/p/pull/1")
    yield "deposited a link"
    write(one, Progress(text="En route"))
    yield "said its progress"
    write(one, Measure(git.Tree("abc1234", False, "", (), {})))
    yield "measured"
    change(one, Change.titled("Un autre titre"))
    yield "renamed"
    change(one, Change.themed("La conversation"))
    yield "given a theme"
    change(one, Change.following(two))
    yield "following"
    change(one, Change.blocked(two))
    yield "blocked"
    put(w, two, "e.md")
    rest(w)
    write(two, Decide(seen=seen_of(w.cards, two), decision="framing", option="go"))
    change(two, Change.to_state("build"))
    yield "its blocker moved on"
    change(two, Change.to_state("done"))
    yield "its blocker arrived"
    change(one, Change.to_state("build"))
    yield "moved"
    change(one, Change.aside(reason="attendre"))
    yield "put aside"
    change(one, Change.aside(on=False))
    yield "back at work"
    w.at = shifted(w.at, 3600)
    yield "over its targets, not a line written"
    w.at = shifted(w.at, 3600)
    yield "still over them"
    change(one, Change.blocked(two, on=False))
    yield "unblocked"
    mother = new(w, "Une mère")
    yield "born beside them"
    subs = [str(x.id) for x in w.cards.split(mother, Split(cards=[SubCard(title="Un"), SubCard(title="Deux")]))]
    rest(w)
    yield "split"
    change(subs[0], Change.to_state("done"))
    yield "a sub-card done"
    change(subs[1], Change.to_state("done"))
    rest(w)
    w.at = shifted(w.at, 900)
    yield "the last one done: its parent card, left at rest, is stalled"
    change(subs[1], Change.parented(on=False))
    yield "a sub-card taken out"
    change(far, Change.to_type("fix"))
    yield "another type"
    change(two, Change.archived())
    yield "archived"
    change(two, Change.archived(on=False))
    yield "back in the lists"
    change(one, Change.to_state("done"))
    yield "done"
    w.at = shifted(w.at, 3600)
    yield "done for long, not a line written"
    w.define("kept", BOARD.replace("Verdict de cadrage", "Le Go") + RULES)
    yield "its board's file edited"
    w.define("kept", BOARD.replace('handler = "card-handler"\n', ""))
    yield "its board's rules gone, and its handler"
    w.cards.purge("kept")
    yield "its board deleted"
    change(far, Change.to_state("dropped"))
    yield "dropped"


@pytest.fixture
def two(world):
    world.define("kept", BOARD + RULES)
    world.define("other", BOARD)
    world.at = "2026-11-20T10:00:00Z"
    return world


def test_what_is_kept_of_a_card_never_answers_the_past(two):
    story, before = life(two), said(two)
    while what := next(story, ""):
        now = said(two)
        assert now == anew(two), what
        assert now != before, what  # else the write proved nothing
        two.at = shifted(two.at, 60)
        before = said(two)


@pytest.mark.parametrize("change", [Change.to_state("dropped"), Change.to_type("fix"), Change.archived(on=False)], ids=lambda c: c.field)
def test_a_card_that_moved_while_it_was_read_is_judged_again_where_it_is(two, change):
    c = new(two, "Une")
    put(two, c, "a.md")
    two.cards.set(c, Change.archived(on=change.field == "archived"))
    [row] = two.cards._store.listed(board="kept", archived=None)
    two.cards.set(c, change)
    two.cards._reading.activity("kept", two.boards.cycles("kept"), [row])  # its row read before the write, its journal after
    two.cards._reading.due(two.boards.cycles("kept"), [row])
    assert said(two) == anew(two)


def test_what_a_transaction_rolled_back_wrote_is_not_kept(two):
    """The place of a line rolled back is given to the next one written."""
    c = new(two, "Une")
    put(two, c, "a.md")
    rest(two)
    before, sent_back = said(two), {"decision": "framing", "option": "revise"}
    with pytest.raises(ZeroDivisionError), two.ledger.transaction():
        two.journal.write(Entry(owner=f"card:{c}", at=two.at, actor=DIRECTOR, kind="decision", data=sent_back))
        assert all(said(two)[what] != before[what] for what in ("kept", "digest", "due"))
        raise ZeroDivisionError
    two.cards.write(c, Progress(text="En route"))
    assert said(two) == anew(two)


READINGS = {"board": lambda w: w.cards.reads.on_board("kept"), "digest": lambda w: w.journal.digest("*"), "pass": lambda w: w.cards.sweep()}


@pytest.mark.parametrize("reading", [*READINGS.values()], ids=[*READINGS])
def test_what_is_read_again_reads_the_card_that_moved_alone(two, monkeypatch, reading):
    read: list[str] = []
    of_each = Journal.of_each

    def spy(self, owners, *args, **kwargs):
        read.extend(asked := list(owners))
        return of_each(self, asked, *args, **kwargs)

    monkeypatch.setattr(Journal, "of_each", spy)
    cards = [new(two, title) for title in ("Une", "Deux", "Trois")]
    rest(two)  # what a card owes is read of those at rest

    def again():
        read.clear()
        reading(two)
        return set(read)

    assert again() == {f"card:{c}" for c in cards}
    assert again() == set()
    two.cards.write(cards[1], Progress(text="En route"))
    assert again() == {f"card:{cards[1]}"}


def test_the_cards_kept_are_bounded_the_first_judged_going_first(two, monkeypatch):
    monkeypatch.setattr("debussy.card.reading.KEPT", 2)
    cards = [int(new(two, title)) for title in ("Une", "Deux", "Trois")]
    for c in cards:
        two.cards.get(str(c))
    assert list(two.cards._reading._kept) == cards[1:]
    assert said(two) == anew(two)

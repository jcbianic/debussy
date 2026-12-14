"""What waits on a board (`Cards.waiting`): every card not archived that waits, whatever the reason: first what waits for the Director
(a question he may answer, a verdict only he gives), then what the machine holds (the board is full, the card is not started, its state
is full or paused, a barrier holds its handler), each with its reason, its place in line and since when;
computed once in the brick, whatever the search of the board's page. Through the interface, on an in-memory ledger."""

from conftest import seen_of
from debussy.board import SetCapacity, SetPause
from debussy.card import Change, Decide, NewCard, Split, SubCard, Write
from debussy.cycle import DIRECTOR_WORDS
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.session import Start, Tell

WAIT = """
[board]
name = "Attente"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""


def new(w, title="Une carte"):
    return w.cards.create(NewCard(title=title, board="wait")).id


def reasons(w):
    return {x.card: (x.reason, x.rank) for x in w.cards.reads.waiting("wait").cards}


def test_a_board_without_limit_shows_what_waits_by_every_reason_a_search_changes_nothing(world):
    world.define("wait", WAIT)
    world.boards.set_capacity("wait", SetCapacity(value=1, state="landing"))
    world.paused = True  # the pass is held: no handler starts
    framing = [new(world) for _ in range(4)]
    placed, first, second = (new(world) for _ in range(3))
    for c in (placed, first, second):
        world.cards.set(str(c), Change.to_state("landing"))
    world.paused = False
    for name in "abcd":  # Session's capacity is full: the next handler is held by a soft barrier
        world.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    held = new(world)

    assert world.cards.reads.on_board("wait").turns.queue == []  # the board has no limit: what it calls its queue is empty
    waits = world.cards.reads.waiting("wait").cards
    assert len(waits) == 8
    assert reasons(world) == {
        **dict.fromkeys((*framing, placed), ("start", 0)),
        first: ("state", 1),
        second: ("state", 2),
        held: ("barrier", 0),
    }
    assert all(w.since for w in waits) and waits[0].title == "Une carte"
    world.cards.reads.on_board("wait", "introuvable")  # a search narrows the board's page, never the line
    assert len(world.cards.reads.waiting("wait").cards) == 8


def test_a_full_board_queues_its_cards_by_rank_first_and_a_paused_board_or_state_queues_the_rest(world):
    world.define("wait", WAIT)
    world.boards.set_capacity("wait", SetCapacity(value=1))
    running, next_, after = new(world), new(world), new(world)
    assert reasons(world) == {next_: ("capacity", 1), after: ("capacity", 2)}
    assert [w.card for w in world.cards.reads.waiting("wait").cards] == [next_, after]
    world.cards.set(str(running), Change.to_state("done"))
    world.boards.set_pause("wait", SetPause(paused=True))
    assert reasons(world) == {next_: ("paused", 1), after: ("paused", 2)}  # the board is paused: none starts


def test_a_paused_state_queues_the_cards_that_enter_it(world):
    world.define("wait", WAIT)
    a, b = new(world), new(world)
    world.boards.set_pause("wait", SetPause(paused=True, state="landing"))
    for c in (a, b):
        world.cards.set(str(c), Change.to_state("landing"))
    assert reasons(world) == {a: ("paused", 1), b: ("paused", 2)}


def test_nothing_waits_on_a_board_where_every_card_has_its_place(world):
    world.define("wait", WAIT)
    new(world)
    assert world.cards.reads.waiting("wait").cards == []


def test_a_split_s_cards_drawn_in_their_group_wait_as_any_other(world):
    world.define("wait", WAIT)
    world.paused = True  # the pass is held: no handler starts
    mother = new(world)
    world.cards.split(str(mother), Split(cards=[SubCard(title="Lien"), SubCard(title="Rendu")]))
    on = world.cards.reads.on_board("wait")
    assert sorted(p.card.id for col in on.columns for g in col.groups for p in g.cards) == [mother, mother + 1, mother + 2]
    assert reasons(world) == dict.fromkeys((mother, mother + 1, mother + 2), ("start", 0))  # none of them hides in a group


# ---- what waits for the Director

EXTRA = """[[types.artifacts]]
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

"""
YOURS = (  # the state `landing` awaits the verdict on the framing
    WAIT.replace("[[states]]", EXTRA + "[[states]]", 1).replace('id = "landing"', 'id = "landing"\nwhen = { decision = "framing" }')
    + "\n[activity]\nlate = 1\n"
)
HANDLER = Caller("session", "id-0001")  # the first session of the world: the handler of the first card
FREE = Caller("session", "id-0099")  # a session no card owns: the card's own rule holds it to none


def ask(w, c, text="Une page ou deux ?"):
    return w.cards.write(str(c), Write(kind="question", text=text), FREE).entry


def answer(w, c, q):
    w.cards.write(str(c), Write(kind="answer", text="Une.", to=q.id), DIRECTOR)


def verdict(w, c, tmp_path):
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    w.cards.deposits.deposit(str(c), "framing", [f], HANDLER)  # only the first card has an handler that deposits


def tick(w, minutes):
    for _ in range(minutes * 60):
        w.clock()


def yours(w, board="wait"):
    return [w_.card for w_ in w.cards.reads.waiting(board).cards if w_.reason in DIRECTOR_WORDS]


def test_what_waits_for_the_director_comes_first_asks_then_awaits_then_what_the_machine_holds(world, tmp_path):
    world.define("wait", YOURS)
    world.boards.set_capacity("wait", SetCapacity(value=2))
    awaits = new(world)  # the first card: its handler deposits
    verdict(world, awaits, tmp_path)
    asks = new(world)
    q = ask(world, asks)
    held = new(world)
    waits = world.cards.reads.waiting("wait").cards
    assert [(w.card, w.reason) for w in waits] == [(asks, "asks"), (awaits, "awaits"), (held, "capacity")]
    assert [w.rank for w in waits[:2]] == [0, 0] and not any(w.late for w in waits)
    assert waits[0].since == q.at and all(w.title == "Une carte" for w in waits)


def test_the_longest_wait_comes_first_in_a_group_and_a_late_one_says_so(world):
    world.define("wait", YOURS)
    first, second = new(world), new(world)
    ask(world, first)
    ask(world, second)
    assert yours(world) == [first, second] and not any(w.late for w in world.cards.reads.waiting("wait").cards)
    tick(world, 1)
    assert all(w.late for w in world.cards.reads.waiting("wait").cards)  # the board's `late` is one minute


def test_a_card_that_is_answered_or_given_its_verdict_leaves_the_line(world, tmp_path):
    world.define("wait", YOURS)
    c = new(world)
    verdict(world, c, tmp_path)
    q = ask(world, c)
    assert [w.reason for w in world.cards.reads.waiting("wait").cards] == ["asks"]  # it asks: never said to await
    answer(world, c, q)
    assert [w.reason for w in world.cards.reads.waiting("wait").cards] == ["awaits"]
    world.cards.write(str(c), Decide(seen=seen_of(world.cards, str(c)), decision="framing", option="go"))
    assert world.cards.reads.waiting("wait").cards == []


def test_a_paused_board_lists_no_card_that_waits_for_the_director_and_says_so(world):
    world.define("wait", YOURS)
    world.boards.set_capacity("wait", SetCapacity(value=1))
    asks = new(world)
    ask(world, asks)
    held = new(world)
    assert world.cards.reads.waiting("wait").paused is False
    world.boards.set_pause("wait", SetPause(paused=True))
    paused = world.cards.reads.waiting("wait")
    assert paused.paused is True and [(w.card, w.reason) for w in paused.cards] == [(held, "paused")]
    world.boards.set_pause("wait", SetPause(paused=False))
    assert [w.card for w in world.cards.reads.waiting("wait").cards if w.reason == "asks"] == [asks]


def test_what_waits_for_the_director_is_what_awaiting_lists_and_counts_on_every_board(world, tmp_path):
    for b in ("wait", "other"):
        world.define(b, YOURS)
    a = world.cards.create(NewCard(title="A", board="wait")).id
    verdict(world, a, tmp_path)
    mine = [world.cards.create(NewCard(title="B", board=b)).id for b in ("wait", "other", "wait", "other")]
    for c in mine:
        ask(world, c)
    for board in ("wait", "other"):
        listed = [x.card.id for x in world.cards.reads.awaiting().cards if x.card.board == board]
        assert yours(world, board) == listed == sorted(listed, key=lambda i: yours(world, board).index(i))
        assert len(listed) == world.cards.reads.counts().awaiting.get(board, 0) > 0
    world.boards.set_pause("other", SetPause(paused=True))  # a paused board is left out by both
    assert yours(world, "other") == [] == [x for x in world.cards.reads.awaiting().cards if x.card.board == "other"]
    assert world.cards.reads.counts().awaiting.get("other", 0) == 0
    world.cards.reads.on_board("wait", "introuvable")  # a search narrows the board's page, never what waits for the Director
    assert yours(world) == [x.card.id for x in world.cards.reads.awaiting().cards if x.card.board == "wait"] != []


def test_what_waits_and_what_awaits_the_director_place_the_live_cards_alone(world, monkeypatch):
    """A board's ended cards never wait (their activity is `done`): `waiting` and `awaiting` place none of them, the board's own
    reading (`on_board`) every one; a board's page reads all three on each tick, and its ended cards only grow."""
    from debussy.card import journal

    world.define("wait", WAIT)
    world.paused = True
    live = new(world)
    for _ in range(3):
        world.cards.set(str(new(world)), Change.to_state("done"))
    placed: list[int] = []
    activity = journal.activity

    def counted(c, *args, **kwargs):
        placed.append(c.id)
        return activity(c, *args, **kwargs)

    monkeypatch.setattr(journal, "activity", counted)
    assert [x.card for x in world.cards.reads.waiting("wait").cards] == [live]
    world.cards.reads.awaiting("wait")
    assert placed == [live, live]
    placed.clear()
    world.cards.reads.on_board("wait")
    assert len(placed) == 4


def test_what_waits_is_every_card_in_progress_even_when_many_newer_ones_have_ended(world):
    world.define("wait", WAIT)
    world.paused = True  # no handler starts: every live card waits its start
    old = [new(world) for _ in range(3)]
    for _ in range(12):
        world.cards.set(str(new(world)), Change.to_state("done"))
    shown = {p.card.id for col in world.cards.reads.on_board("wait").columns for s in col.states if s.state != "done" for p in s.cards}
    assert shown == set(old)
    assert {x.card for x in world.cards.reads.waiting("wait").cards} == set(old)
    assert {x.card for x in world.cards.reads.awaiting("wait").cards} <= set(old)

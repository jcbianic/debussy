"""What waits on a board (`Cards.reads.waiting`): every card not archived that waits, whatever the reason: first what waits for the Director
(a question he may answer, a verdict only he gives), then what the machine holds (the board is full, the card is not started, its state
is full or paused, a barrier holds its handler), each with its reason, its place in line and since when;
computed once in the brick, whatever the search of the board's page. Through the interface, on an in-memory ledger."""

from conftest import seen_of, sub_cards, write_agent
from debussy.agent import AssignmentTell, Birth
from debussy.board import SetCapacity, SetPause
from debussy.card import Change, Decide, NewCard, Write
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
    world.boards.pace.set_capacity("wait", SetCapacity(value=1, state="landing"))
    world.paused = True
    framing = [new(world) for _ in range(4)]
    placed, first, second = (new(world) for _ in range(3))
    for c in (placed, first, second):
        world.cards.set(str(c), Change.to_state("landing"))
    world.paused = False
    for name in "abcd":  # Session's capacity is full: the next handler is held by a soft barrier
        world.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    held = new(world)

    assert world.cards.reads.on_board("wait").turns.queue == []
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
    world.boards.pace.set_capacity("wait", SetCapacity(value=1))
    running, next_, after = new(world), new(world), new(world)
    assert reasons(world) == {next_: ("capacity", 1), after: ("capacity", 2)}
    assert [w.card for w in world.cards.reads.waiting("wait").cards] == [next_, after]
    world.cards.set(str(running), Change.to_state("done"))
    world.boards.pace.set_pause("wait", SetPause(paused=True))
    assert reasons(world) == {next_: ("paused", 1), after: ("paused", 2)}


def test_a_paused_state_queues_the_cards_that_enter_it(world):
    world.define("wait", WAIT)
    a, b = new(world), new(world)
    world.boards.pace.set_pause("wait", SetPause(paused=True, state="landing"))
    for c in (a, b):
        world.cards.set(str(c), Change.to_state("landing"))
    assert reasons(world) == {a: ("paused", 1), b: ("paused", 2)}


def test_nothing_waits_on_a_board_where_every_card_has_its_place(world):
    world.define("wait", WAIT)
    new(world)
    assert world.cards.reads.waiting("wait").cards == []


def test_a_split_s_cards_drawn_in_their_group_wait_as_any_other(world):
    world.define("wait", WAIT)
    world.paused = True
    mother = new(world)
    sub_cards(world.cards, str(mother), "Lien", "Rendu")
    on = world.cards.reads.on_board("wait")
    assert sorted(p.card.id for col in on.columns for g in col.groups for p in g.cards) == [mother, mother + 1, mother + 2]
    assert reasons(world) == dict.fromkeys((mother, mother + 1, mother + 2), ("start", 0))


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
    w.cards.deposits.deposit(str(c), "framing", [f], HANDLER)


def tick(w, minutes):
    for _ in range(minutes * 60):
        w.clock()


def yours(w, board="wait"):
    return [w_.card for w_ in w.cards.reads.waiting(board).cards if w_.reason in DIRECTOR_WORDS]


def test_what_waits_for_the_director_comes_first_asks_then_awaits_then_what_the_machine_holds(world, tmp_path):
    world.define("wait", YOURS)
    world.boards.pace.set_capacity("wait", SetCapacity(value=2))
    awaits = new(world)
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
    assert yours(world) == [first, second] and {(w.late, w.late_by) for w in world.cards.reads.waiting("wait").cards} == {(False, 0)}
    tick(world, 1)
    assert all(w.late and w.late_by for w in world.cards.reads.waiting("wait").cards)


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
    world.boards.pace.set_capacity("wait", SetCapacity(value=1))
    asks = new(world)
    ask(world, asks)
    held = new(world)
    assert world.cards.reads.waiting("wait").paused is False
    world.boards.pace.set_pause("wait", SetPause(paused=True))
    paused = world.cards.reads.waiting("wait")
    assert paused.paused is True and [(w.card, w.reason) for w in paused.cards] == [(held, "paused")]
    world.boards.pace.set_pause("wait", SetPause(paused=False))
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
    world.boards.pace.set_pause("other", SetPause(paused=True))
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
    assert placed == [live]  # one reading of the board in progress, shared at the ledger's mark
    placed.clear()
    world.cards.reads.on_board("wait")
    assert len(placed) == 4


def test_waiting_the_boards_lines_and_awaiting_share_one_reading_of_a_board_in_progress_at_a_mark_of_the_ledger(world, monkeypatch):
    """The Home reads the boards' lines, what awaits the Director and what the cards of its threads do, a board's page what waits and what
    awaits on it: each reads the board's cards in progress, once for all of them while the ledger has not moved, again once it has, or once
    the clock is far."""
    from debussy.card import Cards, journal
    from debussy.kernel.clock import shifted

    world.define("wait", WAIT)
    world.paused = True
    live = new(world)
    placed: list[int] = []
    activity = journal.activity

    def counted(c, *args, **kwargs):
        placed.append(c.id)
        return activity(c, *args, **kwargs)

    def every_read():
        world.cards.reads.waiting("wait")
        world.cards.reads.lines()
        world.cards.reads.awaiting("wait")
        world.cards.reads.awaiting()
        world.cards.reads.doing(["wait"])

    monkeypatch.setattr(journal, "activity", counted)
    world.at = "2026-11-08T10:00:00Z"
    every_read()
    assert placed == [live]  # before: once a read, five times
    other = new(world)  # the ledger moved
    every_read()
    assert sorted(placed) == [live, live, other]
    world.at = shifted(world.at, Cards.AWAITING_AGE_S + 1)  # what the files and the clock say is read again
    every_read()
    assert sorted(placed) == [live, live, live, other, other]


def test_a_board_read_whole_gives_what_waits_and_what_awaits_their_reading_and_says_what_they_would_have_read(world, monkeypatch):
    """A board's page reads its cards, then what waits and what awaits on it: the cards in progress are placed once for the three."""
    from debussy.card import journal

    world.define("wait", WAIT)
    world.paused = True
    lives = [new(world), new(world, "Une autre")]
    ended = new(world)
    world.cards.set(str(ended), Change.to_state("done"))
    apart = world.cards.reads.waiting("wait"), world.cards.reads.awaiting("wait")
    world.cards.set(str(new(world)), Change.to_state("done"))  # the ledger moved: nothing is kept
    placed: list[int] = []
    activity = journal.activity

    def counted(c, *args, **kwargs):
        placed.append(c.id)
        return activity(c, *args, **kwargs)

    monkeypatch.setattr(journal, "activity", counted)
    world.cards.reads.on_board("wait")
    assert len(placed) == 4
    assert (world.cards.reads.waiting("wait"), world.cards.reads.awaiting("wait")) == apart
    assert len(placed) == 4, "read with the board, not again"
    new(world)
    placed.clear()
    world.cards.reads.on_board("wait", query="autre")  # a search reads some of the cards: it gives nothing to who reads them all
    assert len(world.cards.reads.waiting("wait").cards) == len(lives) + 1


def test_readers_of_a_board_at_a_mark_wait_for_its_one_reading_under_way_rather_than_read_it_again(world, monkeypatch):
    """A page's server rendering sends its reads at once, each on a thread of the gateway: those that meet a board being read wait for
    that reading, and say what it says."""
    import sys
    import threading
    import time

    from debussy.card import journal

    world.define("wait", WAIT)
    world.paused = True
    cards = {new(world), new(world, "Une autre")}
    placed: list[int] = []
    reading, go = threading.Event(), threading.Event()
    activity = journal.activity

    def counted(c, *args, **kwargs):
        placed.append(c.id)
        if threading.current_thread() is first:
            reading.set()
            go.wait(10)
        return activity(c, *args, **kwargs)

    said: dict[str, object] = {}
    monkeypatch.setattr(journal, "activity", counted)
    first = threading.Thread(target=lambda: said.update(waiting=world.cards.reads.waiting("wait")))
    second = threading.Thread(target=lambda: said.update(lines=world.cards.reads.lines()))
    first.start()
    assert reading.wait(10)

    def waits(t):  # blocked on the reading under way
        frame = sys._current_frames().get(t.ident)
        while frame is not None:
            if frame.f_code.co_name == "result" and "concurrent" in frame.f_code.co_filename:
                return True
            frame = frame.f_back
        return False

    second.start()
    deadline = time.monotonic() + 10
    while not waits(second) and len(placed) < 3 and time.monotonic() < deadline:  # before: it read the board again
        time.sleep(0.001)
    go.set()
    first.join()
    second.join()
    assert sorted(placed) == sorted(cards)  # the board's cards, read once
    assert said == {"waiting": world.cards.reads.waiting("wait"), "lines": world.cards.reads.lines()}


def test_a_reading_of_a_board_that_fails_is_read_again_by_the_next_reader(world, monkeypatch):
    import pytest

    from debussy.kernel.errors import DomainError, not_found

    world.define("wait", WAIT)
    world.paused = True
    live = new(world)
    holding = world.boards.holding

    def gone(board):
        raise not_found("UNKNOWN", f"pas de board {board!r}")

    monkeypatch.setattr(world.boards, "holding", gone)
    with pytest.raises(DomainError):
        world.cards.reads.waiting("wait")
    monkeypatch.setattr(world.boards, "holding", holding)
    assert [x.card for x in world.cards.reads.waiting("wait").cards] == [live]  # at the same mark: not the failure kept


def test_a_card_in_a_list_says_no_brief_and_its_own_page_does(world):
    """The console reads a board's cards again at each move: a brief, whose size nothing bounds, is read on the card's page."""
    world.define("wait", WAIT)
    world.paused = True
    card = world.cards.create(NewCard(title="Une carte", brief="Tout le contexte.", board="wait")).id
    placed = [p for col in world.cards.reads.on_board("wait").columns for s in col.states for p in s.cards]
    assert [(p.card.id, "brief" in p.card.model_dump()) for p in placed] == [(card, False)]
    assert world.cards.get(str(card)).card.brief == "Tout le contexte."


def test_a_board_whose_whole_reading_fails_leaves_no_reading_behind(world, monkeypatch):
    import pytest

    from debussy.kernel.errors import DomainError, not_found

    world.define("wait", WAIT)
    world.paused = True
    live = new(world)
    holding = world.boards.holding

    def gone(board):
        raise not_found("UNKNOWN", f"pas de board {board!r}")

    monkeypatch.setattr(world.boards, "holding", gone)
    with pytest.raises(DomainError):
        world.cards.reads.on_board("wait")
    monkeypatch.setattr(world.boards, "holding", holding)
    assert [x.card for x in world.cards.reads.waiting("wait").cards] == [live]


def test_what_waits_is_every_card_in_progress_even_when_many_newer_ones_have_ended(world):
    world.define("wait", WAIT)
    world.paused = True
    old = [new(world) for _ in range(3)]
    for _ in range(12):
        world.cards.set(str(new(world)), Change.to_state("done"))
    shown = {p.card.id for col in world.cards.reads.on_board("wait").columns for s in col.states if s.state != "done" for p in s.cards}
    assert shown == set(old)
    assert {x.card for x in world.cards.reads.waiting("wait").cards} == set(old)
    assert {x.card for x in world.cards.reads.awaiting("wait").cards} <= set(old)


def test_a_card_that_waits_for_a_delegation_says_so_as_data_with_no_sentence_and_no_id_in_a_text(world):
    world.define("wait", WAIT)
    write_agent(world.folder.parent / "agents", "sh4b0a", persona='name = "Vivaldi"\n')
    c = new(world)
    world.agent.finish(world.sessions.get(f"card-{c}").runs[-1].id)
    world.sessions.sweep()
    key = world.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    world.assignments.tell(AssignmentTell(name="icones", text="x", birth=Birth(role="sh4b0a", owner=key)))
    session = world.sessions.get("icones").session
    a = world.cards.get(str(c)).activity
    assert a.waits_for == "delegation"
    assert [x.model_dump(exclude_defaults=True) for x in a.waits_on] == [
        {"verb": "report", "agent": "sh4b0a", "agent_name": "Vivaldi", "session": session.id}
        | ({"label": session.title} if session.title else {})
    ]

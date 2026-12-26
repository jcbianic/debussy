"""A board's watch (ADR 0046, D3, D4): the pass tells the task stewards, once per stop, of each card stalled; each keeps `pool` cards
at most, a new one is born when all are full, a card finished or archived frees its place. A message, never a barrier; one the pause
refused is told by a later pass. Through the interface, on an in-memory ledger."""

import pytest

from conftest import World, seen_of, sub_cards
from debussy.agent import AssignmentTell
from debussy.card import Answer, Change, Decide, NewCard, Progress, Write
from debussy.kernel.caller import DIRECTOR, Caller

WATCHED = """
[board]
name = "Veille"

[[types]]
id = "idea"
handler = "card-handler"

[watch]
steward = "gardien"
stalled = "1m"
pool = 5

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""

ASKING = WATCHED.replace("pool = 5\n", "pool = 5\n\n[activity]\nlate = 60\n").replace(
    'id = "idea"\nhandler = "card-handler"\n',
    """id = "idea"
handler = "card-handler"

[[types.journal]]
id = "question"
by = "session"

[[types.journal]]
id = "answer"
by = "director"
answers = "question"
""",
)

HANDLER = Caller("session", "id-0001")


@pytest.fixture
def watched(tmp_path):
    w = World(cap=40, folder=tmp_path / "boards")  # room for the handlers and the task stewards
    w.define("veille", WATCHED)
    return w


def new(w, title="Une carte"):
    return str(w.cards.create(NewCard(title=title, board="veille")).id)


def stall(w, n=1):
    """`n` new cards, whose handlers rest, a minute ago: stalled."""
    cards = [new(w, f"Carte {i}") for i in range(n)]
    for c in cards:
        w.agent.finish(w.sessions.get(w.cards.get(c).handler.name).runs[-1].id)
    w.sessions.sweep()
    tick(w, 1)
    return cards


def tick(w, minutes):
    for _ in range(minutes * 60):
        w.clock()


def stewards(w):
    """Each task steward born, by name, with the cards it was told, in order."""
    found = {}
    for a in w.assignments.list(owner="board:veille").assignments:
        if a.role == "gardien" and a.current is not None:  # one the pause refused has no session yet
            found[a.name] = [
                int(m.body.split("La carte ")[1].split(" ")[0]) for m in w.sessions.get(a.current.id).messages if "La carte " in m.body
            ]
    return found


def test_seven_stalled_cards_with_a_pool_of_five_are_kept_by_two_task_stewards(watched):
    cards = stall(watched, 7)
    watched.sweep()
    kept = stewards(watched)
    assert {name: len(told) for name, told in kept.items()} == {"task-veille-1": 5, "task-veille-2": 2}
    assert sorted(c for told in kept.values() for c in told) == sorted(int(c) for c in cards)
    (first, *_) = watched.assignments.list(owner="board:veille").assignments
    assert first.owner == "board:veille"


def test_the_message_names_the_card_since_when_and_where_to_read_it_not_what_to_do(watched):
    (c,) = stall(watched)
    since = watched.cards.get(c).activity.since
    watched.sweep()
    a = watched.assignments.get("task-veille-1").assignment
    said = watched.sessions.get(a.current.id).messages[-1].body
    assert f"La carte {c} « Carte 0 » est arrêtée depuis {since} (il y a 1 min), sans explication" in said
    assert f"debussy card show --id {c}" in said and "relaunch" not in said and "dire pourquoi" not in said
    assert "Tu gardes au plus" in watched.agent.launches[-1][0].prompt


def test_the_pass_replayed_tells_nothing_twice(watched):
    stall(watched, 3)
    watched.sweep()
    before = stewards(watched)
    watched.sweep()
    watched.sweep()
    assert stewards(watched) == before


def test_a_card_that_goes_on_and_stops_again_is_told_again_to_the_same_task_steward(watched):
    (c,) = stall(watched)
    watched.sweep()
    watched.cards.relaunch(c)
    watched.agent.finish(watched.sessions.get("card-1").runs[-1].id)
    watched.sessions.sweep()
    tick(watched, 1)
    watched.sweep()
    assert stewards(watched) == {"task-veille-1": [int(c), int(c)]}


def test_a_card_waiting_for_a_job_is_not_told_while_the_job_lasts_but_once_it_ended_without_a_word(watched):
    c = new(watched)
    watched.executor.stay = True
    job = watched.queue.submit(["debussy", "test"], "/w", Caller("session", "id-0001"))
    watched.agent.finish(watched.sessions.get("card-1").runs[-1].id)
    watched.sessions.sweep()
    tick(watched, 7)  # a job of seven minutes, a threshold of one
    watched.sweep()
    assert stewards(watched) == {}
    watched.executor.finish(job.id, 0)
    watched.queue.sweep()
    watched.sweep()
    assert stewards(watched) == {"task-veille-1": [int(c)]}  # its stop dates from its handler's rest: nothing explains it now


def test_a_card_that_said_why_is_not_told(watched):
    (c,) = stall(watched)
    watched.cards.write(c, Progress(text="J'attends la CI."), HANDLER)
    watched.sweep()
    assert stewards(watched) == {}


def test_a_card_finished_frees_its_place_and_the_next_one_is_kept_by_the_same_task_steward(watched):
    cards = stall(watched, 5)
    watched.sweep()
    watched.cards.set(cards[0], Change.to_state("done"))
    watched.sweep()
    (late,) = stall(watched)
    watched.sweep()
    kept = stewards(watched)
    assert list(kept) == ["task-veille-1"] and kept["task-veille-1"][-1] == int(late)


def test_a_card_archived_frees_its_place_too(watched):
    cards = stall(watched, 5)
    watched.sweep()
    watched.cards.set(cards[0], Change.archived(reason="en double"))
    watched.sweep()
    (late,) = stall(watched)
    watched.sweep()
    assert list(stewards(watched)) == ["task-veille-1"]
    assert stewards(watched)["task-veille-1"][-1] == int(late)


def test_a_message_the_pause_refused_is_told_by_a_later_pass(watched):
    (c,) = stall(watched)
    watched.paused = True
    watched.sweep()
    assert stewards(watched) == {}
    watched.paused = False
    tick(watched, 1)  # the pass's age (`Settled`)
    watched.sweep()
    assert stewards(watched) == {"task-veille-1": [int(c)]}


def test_a_board_without_a_watch_tells_no_one(watched):
    watched.define("libre", WATCHED.replace('[watch]\nsteward = "gardien"\nstalled = "1m"\npool = 5\n', ""))
    c = watched.cards.create(NewCard(title="Libre", board="libre")).id
    watched.agent.finish(watched.sessions.get(watched.cards.get(str(c)).handler.name).runs[-1].id)
    watched.sessions.sweep()
    tick(watched, 60)
    watched.sweep()
    assert watched.assignments.list(owner="board:libre").assignments == []


def test_a_place_is_freed_by_the_ledger_even_when_the_card_is_past_the_boards_first_five_hundred(tmp_path):
    """A kept card too old to be among the 500 newest the board's page reads keeps its place in the pool."""
    w = World(cap=40, folder=tmp_path / "boards")
    w.define("veille", WATCHED.replace("pool = 5", "pool = 1") + '\n[[types]]\nid = "plain"\n')
    (first,) = stall(w)
    w.sweep()
    for i in range(500):  # newer cards, which give no handler: the first is now out of the page's 500
        w.cards.create(NewCard(title=f"Pleine {i}", board="veille", type="plain"))
    (second,) = stall(w)
    w.sweep()
    assert stewards(w) == {"task-veille-1": [int(first)], "task-veille-2": [int(second)]}


def kept_on_board(w, card):
    """The `kept_by` of the card's activity, as the board's page reads it."""
    placed = [p for col in w.cards.reads.on_board("veille").columns for at in col.states for p in at.cards]
    return next(p.activity.kept_by for p in placed if str(p.card.id) == card)


def test_a_stalled_card_says_who_keeps_it_once_told(watched):
    (c,) = stall(watched)
    assert watched.cards.get(c).activity.stalled
    assert watched.cards.get(c).activity.kept_by == "" and kept_on_board(watched, c) == ""
    watched.sweep()
    assert watched.cards.get(c).activity.kept_by == "task-veille-1"
    assert kept_on_board(watched, c) == "task-veille-1"


def test_a_card_that_goes_on_loses_its_keeper_though_the_watch_still_keeps_it(watched):
    (c,) = stall(watched)
    watched.sweep()
    watched.cards.write(c, Progress(text="Je reprends."), HANDLER)
    assert not watched.cards.get(c).activity.stalled
    assert watched.cards.get(c).activity.kept_by == "" and kept_on_board(watched, c) == ""


@pytest.fixture
def asking(tmp_path):
    w = World(cap=40, folder=tmp_path / "boards")
    w.define("veille", ASKING)
    return w


def stop_again(w, c, relaunch=True):
    """The card goes on (relaunched, unless the Director's answer already woke it) and stops again, a minute later."""
    if relaunch:
        w.cards.relaunch(c)
    w.agent.finish(w.sessions.get("card-1").runs[-1].id)
    w.sessions.sweep()
    tick(w, 1)


def questions(w, c):
    return [x for x in w.journal.of(f"card:{c}") if x.kind == "question"]


def said_to_the_steward(w):
    a = w.assignments.list(owner="board:veille").assignments[0]
    return w.sessions.get(a.current.id).messages[-1].body


def last_try(w):
    """A stalled card told to its task steward at its first try, then at its last: the card."""
    (c,) = stall(w)
    w.sweep()
    stop_again(w, c)
    w.sweep()
    return c


def fall_back(w):
    """The same stop lasts `stalled` minutes after the call, and a pass."""
    tick(w, 1)
    w.sweep()


def answered(w, c):
    """The Director asked with the fixed sentence, answers it: the card goes on."""
    (*_, q) = questions(w, c)
    w.cards.write(c, Write(kind="answer", text="Relance-la.", to=q.id), DIRECTOR)


@pytest.mark.proves("660:C1")
@pytest.mark.proves("660:C6")
def test_the_last_try_tells_the_task_steward_and_asks_the_director_nothing(asking):
    (c,) = stall(asking)
    asking.sweep()
    assert "Essai 1/2" in said_to_the_steward(asking)
    stop_again(asking, c)
    asking.sweep()
    said = said_to_the_steward(asking)
    assert said.endswith("Essai 2/2. Dernier essai : Debussy interroge le Directeur seulement si personne ne l'a fait.")
    assert "le Directeur est interrogé" not in said
    assert questions(asking, c) == []
    assert stewards(asking) == {"task-veille-1": [int(c), int(c)]}


@pytest.mark.proves("660:C2")
def test_without_a_question_stalled_minutes_after_the_call_the_core_asks_the_director_once(asking):
    c = last_try(asking)
    asking.sweep()
    assert questions(asking, c) == []
    fall_back(asking)
    (q,) = questions(asking, c)
    assert (q.actor.kind, q.actor.ref) == ("engine", "sweep") and "la relancer, la déplacer, ou la fermer" in q.text
    fall_back(asking)
    fall_back(asking)
    assert len(questions(asking, c)) == 1
    assert stewards(asking) == {"task-veille-1": [int(c), int(c)]}
    assert asking.cards.get(c).activity.word == "asks"
    assert not asking.cards.get(c).activity.late
    asking.at = "2026-11-08T12:00:00Z"  # the clock counts seconds from 10:00: an hour and more after the question
    assert asking.cards.get(c).activity.late


@pytest.mark.proves("660:C1")
@pytest.mark.parametrize("who", ["steward", "handler"])
def test_a_question_of_an_agent_stands_and_the_core_adds_none(asking, who):
    c = last_try(asking)
    session = asking.assignments.list(owner="board:veille").assignments[0].current.id
    caller = Caller("session", session) if who == "steward" else HANDLER
    asking.cards.write(c, Write(kind="question", text="La CI est rouge : je la relance ?"), caller)
    fall_back(asking)
    fall_back(asking)
    assert [q.text for q in questions(asking, c)] == ["La CI est rouge : je la relance ?"]


@pytest.mark.proves("660:C3")
def test_a_new_stop_after_the_last_try_without_a_question_asks_with_no_third_call(asking):
    c = last_try(asking)
    stop_again(asking, c)
    asking.sweep()
    assert len(questions(asking, c)) == 1
    assert stewards(asking) == {"task-veille-1": [int(c), int(c)]}


@pytest.mark.proves("660:C3")
def test_a_card_that_goes_on_after_the_last_try_is_asked_nothing(asking):
    c = last_try(asking)
    asking.cards.relaunch(c)
    asking.cards.write(c, Progress(text="Je reprends."), HANDLER)
    fall_back(asking)
    assert questions(asking, c) == []


@pytest.mark.proves("660:C4")
def test_after_the_directors_answer_a_new_stop_tells_the_task_steward_once_before_any_question(asking):
    c = last_try(asking)
    fall_back(asking)
    for asked in (1, 2):
        answered(asking, c)
        stop_again(asking, c, relaunch=False)
        asking.sweep()
        asking.sweep()
        assert len(questions(asking, c)) == asked
        assert len(stewards(asking)["task-veille-1"]) == 2 + asked
        fall_back(asking)
        assert len(questions(asking, c)) == asked + 1


@pytest.mark.proves("660:C4")
def test_the_call_after_an_answer_says_so_and_never_counts_past_the_tries(asking):
    c = last_try(asking)
    fall_back(asking)
    answered(asking, c)
    stop_again(asking, c, relaunch=False)
    asking.sweep()
    said = said_to_the_steward(asking)
    assert said.endswith("Après une réponse du Directeur : Debussy l'interroge de nouveau seulement si personne ne l'a fait.")
    line = watch_lines(asking, c)[-1].text
    assert "signalée à task-veille-1, après une réponse du Directeur (arrêtée depuis " in line
    (card,) = keepers(asking).keepers[0].cards
    assert (card.n, card.tries) == (2, 2)
    assert "3/2" not in said + line


ANSWERING = ASKING.replace(
    'answers = "question"\n',
    'answers = "question"\n\n[[types.artifacts]]\nid = "questions"\nlabel = "Questions"\nform = "questionnaire"\n',
)

QUESTIONNAIRE = """
[[questions]]
id = "q"
text = "Garder la colonne ?"
context = "Ce qui est demandé."
options = [{ id = "keep", label = "La garder" }, { id = "drop", label = "La retirer" }]
"""


@pytest.mark.proves("660:C4")
def test_an_answer_to_a_questionnaire_opens_a_call_too(asking, tmp_path):
    asking.define("veille", ANSWERING)
    c = last_try(asking)
    f = tmp_path / "questions.toml"
    f.write_text(QUESTIONNAIRE)
    (q, *_) = asking.cards.deposits.deposit(c, "questions", [f], HANDLER)
    asking.cards.write(c, Answer(artifact=q.id, question="q", option="keep"), DIRECTOR)
    stop_again(asking, c, relaunch=False)
    asking.sweep()
    assert questions(asking, c) == []
    assert len(stewards(asking)["task-veille-1"]) == 3


def test_after_a_mere_message_of_the_director_a_new_stop_asks_at_once(asking):
    c = last_try(asking)
    asking.assignments.tell(AssignmentTell(name="card-1", text="Où en es-tu ?"))
    stop_again(asking, c, relaunch=False)
    asking.sweep()
    assert len(questions(asking, c)) == 1
    assert len(stewards(asking)["task-veille-1"]) == 2


@pytest.mark.proves("660:C5")
def test_debussy_paused_no_call_after_an_answer_until_it_resumes(asking):
    c = last_try(asking)
    fall_back(asking)
    answered(asking, c)
    stop_again(asking, c, relaunch=False)
    asking.paused = True
    asking.sweep()
    assert len(stewards(asking)["task-veille-1"]) == 2 and len(questions(asking, c)) == 1
    asking.paused = False
    tick(asking, 1)  # the pass's age (`Settled`)
    asking.sweep()
    asking.sweep()
    assert len(stewards(asking)["task-veille-1"]) == 3 and len(questions(asking, c)) == 1


@pytest.mark.proves("660:C5")
def test_debussy_paused_the_question_due_waits_until_it_resumes(asking):
    c = last_try(asking)
    asking.paused = True
    fall_back(asking)
    assert questions(asking, c) == []
    asking.paused = False
    tick(asking, 1)  # the pass's age (`Settled`)
    asking.sweep()
    asking.sweep()
    assert len(questions(asking, c)) == 1


OTHER_KINDS = ASKING.replace(
    'answers = "question"\n',
    'answers = "question"\n'
    '\n[[types.journal]]\nid = "note"\nanswers = "question"\n'  # anyone may answer with it, the Director too
    '\n[[types.journal]]\nid = "scope"\nby = "session"\n'
    '\n[[types.journal]]\nid = "scope-answer"\nby = "director"\nanswers = "scope"\n',
)


@pytest.mark.proves("660:C4")
@pytest.mark.parametrize(("asked", "answer"), [("question", "note"), ("scope", "scope-answer")])
def test_an_answer_of_the_director_of_any_kind_opens_a_call(asking, asked, answer):
    asking.define("veille", OTHER_KINDS)
    c = last_try(asking)
    asking.cards.write(c, Write(kind=asked, text="Quoi ?"), HANDLER)
    (*_, q) = [x for x in asking.journal.of(f"card:{c}") if x.kind == asked]
    asking.cards.write(c, Write(kind=answer, text="Ceci.", to=q.id), DIRECTOR)
    stop_again(asking, c, relaunch=False)
    asking.sweep()
    assert len(stewards(asking)["task-veille-1"]) == 3


def test_debussy_paused_a_card_finished_still_ends_its_keepers_rotation(asking):
    (c,) = stall(asking)
    asking.sweep()
    rest(asking)
    asking.paused = True
    asking.cards.set(c, Change.to_state("done"))
    asking.sweep()
    assert [a.archived for a in gardiens(asking)] == [True] and len(rotations(asking)) == 1


@pytest.mark.proves("660:C5")
def test_debussy_paused_the_pass_reads_the_mark_alone_though_a_question_is_due_and_asks_it_within_30_s_of_the_resume(asking):
    c = last_try(asking)
    asking.paused = True
    fall_back(asking)  # due, and held back by the pause
    with asking.ledger.metered() as took:
        asking.boards.sweep()
    assert took.statements <= 1  # the mark (ADR 0087, D7)
    asking.paused = False  # a file, not the ledger: only the pass's age brings it back
    for _ in range(30):
        asking.clock()
    asking.boards.sweep()
    assert len(questions(asking, c)) == 1


def test_a_card_that_enters_a_new_state_starts_its_tries_again(asking):
    c = last_try(asking)
    fall_back(asking)
    asking.cards.set(c, Change.to_state("done"))
    assert len(questions(asking, c)) == 1


def test_a_type_with_no_question_kind_writes_nothing_and_says_it_is_the_last_try(watched):
    (c,) = stall(watched)
    watched.sweep()
    stop_again(watched, c)
    watched.sweep()
    last = watched.sessions.get(watched.assignments.list(owner="board:veille").assignments[0].current.id).messages[-1].body
    assert "Essai 2/2" in last and "aucune question" in last
    fall_back(watched)
    assert questions(watched, c) == []
    assert watched.cards.get(c).activity.word != "asks"


def test_an_old_key_of_the_same_stop_tells_nothing_and_one_of_another_counts_for_the_first_try(asking):
    (c,) = stall(asking)
    since = asking.cards.get(c).activity.since
    asking.boards._store.set_told("veille", int(c), "watch", (since,))
    asking.sweep()
    assert stewards(asking) == {}
    asking.boards._store.set_told("veille", int(c), "watch", ("2000-01-01T00:00:00Z",))
    asking.sweep()
    assert stewards(asking) == {"task-veille-1": [int(c)]}
    assert questions(asking, c) == []


def watch_lines(w, c):
    return [x for x in w.journal.lines(owners=[f"card:{c}"], limit=50)[0] if x.kind == "watch"]


def test_every_signal_writes_a_watch_line_that_keeps_the_card_stalled(asking):
    (c,) = stall(asking)
    asking.sweep()
    (line,) = watch_lines(asking, c)
    assert (line.actor.kind, line.actor.ref) == ("engine", "sweep")
    assert "task-veille-1" in line.text and "essai 1/2" in line.text and "arrêtée depuis" in line.text
    assert asking.cards.get(c).activity.stalled  # the line is the core's, not an explanation
    stop_again(asking, c)
    asking.sweep()
    assert [x.text.split("essai ")[1][:3] for x in watch_lines(asking, c)] == ["1/2", "2/2"]


def test_a_replayed_pass_writes_no_second_line_and_a_new_stop_writes_one(asking):
    (c,) = stall(asking)
    asking.sweep()
    asking.sweep()
    assert len(watch_lines(asking, c)) == 1
    asking.boards._store.set_told("veille", int(c), "watch", ("2000-01-01T00:00:00Z",))  # a stop of another stamp is told again
    asking.sweep()
    assert len(watch_lines(asking, c)) == 2


def keepers(w):
    """The task stewards of the board's watch, as `BoardStewards.on_board` reads them."""
    return next(m for m in w.boards.stewards.on_board("veille").stewards if m.id == "watch")


def test_the_stewards_read_who_keeps_which_card_at_which_try(asking):
    (c,) = stall(asking)
    assert [x.card for x in keepers(asking).cards if not x.told] == [int(c)]
    asking.sweep()
    stop_again(asking, c)
    asking.sweep()
    fall_back(asking)
    watch = keepers(asking)
    assert [x for x in watch.cards if not x.told] == []
    (k,) = watch.keepers
    assert k.name == "task-veille-1" and k.session and k.status
    (card,) = k.cards
    assert (card.id, card.n, card.tries, card.asks) == (int(c), 2, 2, True)
    assert card.title == "Carte 0" and card.state == "build"
    assert card.told_at == watch_lines(asking, c)[-1].at
    assert card.since
    assert k.last_card == int(c)


def test_a_stop_not_yet_due_is_not_said_stopped_and_one_due_is_once(watched):
    c = new(watched)
    watched.agent.finish(watched.sessions.get("card-1").runs[-1].id)
    watched.sessions.sweep()
    watch = keepers(watched)
    assert [x.card for x in watch.cards if not x.told] == [int(c)]
    assert (watch.unsaid, watch.stopped) == ([], 0)
    tick(watched, 1)
    watch = keepers(watched)
    assert (watch.unsaid, watch.stopped) == ([int(c)], 1)
    watched.sweep()
    assert (keepers(watched).unsaid, keepers(watched).stopped) == ([], 1)
    stop_again(watched, c)
    assert (keepers(watched).unsaid, keepers(watched).stopped) == ([int(c)], 1)


def test_a_card_whose_director_is_asked_is_neither_stopped_nor_unsaid_and_awaits_him(asking):
    last_try(asking)
    fall_back(asking)
    watch = keepers(asking)
    assert watch.keepers[0].cards[0].asks
    assert (watch.unsaid, watch.stopped) == ([], 0)
    t = asking.cards.reads.awaiting("veille").boards["veille"]
    assert (t.total, t.asks, t.awaits, t.failed, t.verdict) == (1, 1, 0, 0, 0)


def test_a_card_whose_type_asks_nothing_says_so(watched):
    stall(watched, 1)
    watched.sweep()
    (card,) = keepers(watched).keepers[0].cards
    assert (card.n, card.asks) == (1, False)


def rest(w, name="task-veille-1", cost=0.0):
    """The keeper `name` at rest: its run finished (a keeper that works is not archived), at `cost`; its session."""
    session = w.assignments.get(name).assignment.current.id
    w.agent.finish(w.sessions.get(session).runs[-1].id, result="Gardée.", cost=cost)
    w.sessions.sweep()
    return session


def gardiens(w):
    return [a for a in w.assignments.list(owner="board:veille", archived=None).assignments if a.role == "gardien"]


def rotations(w):
    return [x for x in w.journal.of("board:veille") if x.kind == "rotation"]


def test_a_card_finished_leaves_the_keepers_and_its_rotation_ends(asking):
    (c,) = stall(asking)
    asking.sweep()
    rest(asking)
    asking.cards.set(c, Change.to_state("done"))
    asking.sweep()
    assert keepers(asking).keepers == []  # the keeper has no card and no live assignment
    assert [(a.name, a.archived) for a in gardiens(asking)] == [("task-veille-1", True)]
    (line,) = rotations(asking)
    assert line.text == "task-veille-1 : rotation finie" and line.data == {"keeper": "task-veille-1"}


def test_a_keeper_that_still_works_keeps_its_line_and_is_archived_by_a_later_pass_at_rest(asking):
    (c,) = stall(asking)
    asking.sweep()
    asking.cards.set(c, Change.to_state("done"))
    asking.sweep()
    (k,) = keepers(asking).keepers
    assert k.name == "task-veille-1" and k.cards == [] and rotations(asking) == []
    rest(asking)
    asking.sweep()
    assert keepers(asking).keepers == [] and len(rotations(asking)) == 1


def test_a_card_that_goes_on_but_is_not_finished_keeps_its_keeper(asking):
    (c,) = stall(asking)
    asking.sweep()
    rest(asking)
    asking.cards.write(c, Progress(text="Je reprends."), HANDLER)
    asking.sweep()
    (k,) = keepers(asking).keepers
    assert k.name == "task-veille-1" and [x.id for x in k.cards] == [int(c)]
    assert [a.archived for a in gardiens(asking)] == [False] and rotations(asking) == []


def test_a_new_stop_goes_to_a_keeper_born_again_under_the_same_name_and_costs_its_rotation_alone(asking):
    (c,) = stall(asking)
    asking.sweep()
    first = rest(asking, cost=0.5)
    asking.cards.set(c, Change.to_state("done"))
    asking.sweep()
    assert keepers(asking).keepers == []
    stall(asking)
    asking.sweep()
    (k,) = keepers(asking).keepers
    assert k.name == "task-veille-1" and k.session and k.session != first
    rest(asking, cost=0.25)
    (k,) = keepers(asking).keepers
    assert k.cost_usd == 0.25 and keepers(asking).cost_usd == 0.75  # the post's total keeps the old rotation


def test_a_switched_off_post_archives_no_keeper_until_it_is_back_on(asking):
    (c,) = stall(asking)
    asking.sweep()
    rest(asking)
    asking.cards.set(c, Change.to_state("done"))
    asking.boards.stewards.switch("veille", "watch", False)
    asking.sweep()
    assert [a.archived for a in gardiens(asking)] == [False] and rotations(asking) == []
    asking.boards.stewards.switch("veille", "watch", True)
    asking.sweep()
    assert [a.archived for a in gardiens(asking)] == [True] and len(rotations(asking)) == 1


def test_the_director_writing_to_an_archived_keeper_by_its_key_makes_no_line_and_the_namesake_stays_alone(asking):
    (c,) = stall(asking)
    asking.sweep()
    rest(asking)
    old = gardiens(asking)[0].key
    asking.cards.set(c, Change.to_state("done"))
    asking.sweep()
    assert keepers(asking).keepers == []
    asking.assignments.tell(AssignmentTell(name=old, text="Encore ?"))  # archived, it answers and stays archived
    assert keepers(asking).keepers == []
    stall(asking)
    asking.sweep()
    asking.assignments.tell(AssignmentTell(name=old, text="Et maintenant ?"))
    (k,) = keepers(asking).keepers
    assert k.name == "task-veille-1" and k.session != asking.assignments.get(old).sessions[0].id


def test_a_board_without_a_watch_has_no_steward_to_show(tmp_path):
    w = World(folder=tmp_path / "boards")
    w.define("veille", WATCHED.replace('[watch]\nsteward = "gardien"\nstalled = "1m"\npool = 5\n', ""))
    assert w.boards.stewards.on_board("veille").stewards == []


def test_a_task_steward_costs_what_its_assignments_cost_its_relief_included_and_says_its_last_words(watched):
    stall(watched)
    watched.sweep()
    first = watched.assignments.get("task-veille-1").assignment.current.id
    run = watched.sessions.get(first).runs[-1].id
    watched.agent.usage(run, used=150_000, window=200_000)
    watched.agent.finish(run, result="La carte 1 est gardée.", cost=0.5)
    watched.sessions.sweep()
    assert keepers(watched).keepers[0].last_said == "La carte 1 est gardée."
    stall(watched)
    watched.sweep()
    watched.debussy.sweep()
    watched.leave()
    watch = keepers(watched)
    (k,) = watch.keepers
    owned = [a for a in watched.assignments.list(owner="board:veille", archived=None).assignments if a.role == "gardien"]
    assert len(owned) == 2
    total = round(sum(a.cost_usd for a in owned), 4)
    assert total > 0 and round(watch.cost_usd, 4) == total and round(k.cost_usd, 4) == total


def test_the_notices_a_suspended_post_holds_back_are_counted(watched):
    stall(watched, 2)
    watched.boards.stewards.switch("veille", "watch", False)
    watched.sweep()
    watch = keepers(watched)
    assert (watch.status, watch.held) == ("off", 2)
    watched.boards.stewards.switch("veille", "watch", True)
    assert keepers(watched).held == 0


SHIPPING = """
[board]
name = "Veille"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "demo"
label = "La démo"

[[types.artifacts]]
id = "pr"
label = "La PR"

[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }]

[watch]
steward = "gardien"
stalled = "1m"
pool = 5

[[states]]
id = "validation"

[[states]]
id = "landing"
from = ["validation"]
when = [{ decision = "validation" }, { artifact = "pr" }]

[[states]]
id = "delivered"
end = "success"
"""


def told(w):
    a = w.assignments.get("task-veille-1").assignment
    return w.sessions.get(a.current.id).messages[-1].body


def test_the_message_names_who_a_card_waits_for_and_what_it_owes(tmp_path):
    w = World(cap=40, folder=tmp_path / "boards")
    w.define("veille", SHIPPING)
    c = str(w.cards.create(NewCard(title="Livrer", board="veille", type="work")).id)
    demo = tmp_path / "demo.md"
    demo.write_text("la démo")
    w.cards.deposits.deposit(c, "demo", [demo], HANDLER)
    w.agent.finish(w.sessions.get("card-1").runs[-1].id)
    w.sessions.sweep()
    w.cards.write(c, Decide(seen=seen_of(w.cards, c), decision="validation", option="ok"))  # it wakes the handler: which rests again
    w.agent.finish(w.sessions.get("card-1").runs[-1].id)
    w.sessions.sweep()
    tick(w, 1)
    assert w.cards.get(c).activity.word == "idle"
    w.sweep()
    assert "Elle attend : handler : déposer « La PR »." in told(w)


def test_the_message_says_nothing_is_identified_for_a_failed_card_that_owes_nothing(watched):
    (c,) = stall(watched)
    watched.cards.relaunch(c)
    watched.agent.finish(watched.sessions.get("card-1").runs[-1].id, rc=1, error=True)
    watched.sessions.sweep()
    tick(watched, 1)
    assert watched.cards.get(c).activity.word == "failed"
    watched.sweep()
    assert "Elle attend : rien d'identifié." in told(watched)


def test_a_task_steward_past_its_threshold_is_relieved_by_the_pass_and_the_next_card_goes_to_its_relief(watched):
    stall(watched)
    watched.sweep()
    steward = watched.assignments.get("task-veille-1").assignment.current.id
    run = watched.sessions.get(steward).runs[-1].id
    watched.agent.usage(run, used=150_000, window=200_000)
    watched.agent.finish(run, result="La carte 1 est gardée.")
    watched.sessions.sweep()
    (second,) = stall(watched)
    watched.sweep()
    watched.debussy.sweep()
    watched.leave()

    found = [a for a in watched.assignments.list(owner="board:veille", archived=None).assignments if a.role == "gardien"]
    assert [(a.name, a.archived) for a in found] == [("task-veille-1", False), ("task-veille-1", True)]
    prompt = watched.agent.launches[-1][0].prompt
    assert "La carte 1 est gardée." in prompt and f"La carte {second} " in prompt
    assert [x.text for x in watched.journal.page("board:veille").lines if x.kind == "handover"] == [
        "task-veille-1, fin de son dernier run : La carte 1 est gardée."
    ]


def settle(w, *cards):
    """The handlers of `cards` rest, whatever message woke them on the way, a minute ago."""
    for _ in range(4):
        w.sessions.sweep()
        for c in cards:
            run = w.sessions.get(w.cards.get(str(c)).handler.name).runs[-1]
            if run.status != "done":
                w.agent.finish(run.id)
    w.sessions.sweep()
    tick(w, 1)


def cut(w, parent="1", n=2):
    """The card `parent` cut into `n` sub-cards, each with a handler; its own handler and theirs then rest."""
    sub_cards(w.cards, parent, *(f"Part {i}" for i in range(n)))
    settle(w, parent, *(int(parent) + 1 + i for i in range(n)))


def end(w, parent, *numbers):
    """The sub-cards `numbers` ended: the engine wakes the parent's handler, which rests again."""
    for n in numbers:
        w.cards.set(str(n), Change.to_state("done"))
    w.sweep()
    settle(w, parent)


def test_a_parent_card_whose_sub_cards_work_is_not_told_stalled(asking):
    (c,) = [new(asking)]
    cut(asking, c)
    for _ in range(2):
        asking.sweep()
    told = stewards(asking)
    assert int(c) not in [n for cards in told.values() for n in cards]
    assert questions(asking, c) == []
    assert asking.cards.get(c).activity.stalled is False


def test_a_stalled_sub_card_is_still_told(asking):
    c = new(asking)
    cut(asking, c)
    asking.sweep()
    told = [n for cards in stewards(asking).values() for n in cards]
    assert sorted(told) == [2, 3]


def test_a_parent_card_is_watched_again_once_its_sub_cards_ended(asking):
    c = new(asking)
    cut(asking, c)
    asking.sweep()
    end(asking, c, 2, 3)
    asking.sweep()
    assert asking.cards.get(c).activity.stalled is True
    assert int(c) in [n for cards in stewards(asking).values() for n in cards]


def test_the_watch_s_figures_do_not_count_a_parent_card_that_waits_for_its_sub_cards(watched):
    gated = '[[states]]\nid = "validation"\nwhen = {{ children = "ended" }}\n\n[[states]]\nid = "done"'
    watched.define("veille", WATCHED.replace('[[states]]\nid = "done"', gated.format()))
    c = new(watched)
    cut(watched, c)
    assert (keepers(watched).unsaid, keepers(watched).stopped) == ([2, 3], 2)
    end(watched, c, 2, 3)
    assert (keepers(watched).unsaid, keepers(watched).stopped) == ([1], 1)

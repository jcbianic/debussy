"""What a card is doing now, as its board says it (ADR 0023): the word, since when and whether it is
late, from what the owner tells of itself (`Works`: its handler, its sessions' runs, its place in line), what it awaits from the
Director and the board's end states and `[activity]` (`first`, `late`). Through `Boards.rules`, on an in-memory ledger; the card's own
inputs are made by hand."""

from dataclasses import replace

import pytest

from debussy.cycle import Cycles, DecisionView, Doing, Facts, Line, Wait, WaitedOn, Works
from debussy.cycle import model as c

DOING = """
[board]
name = "Doing"

[[types]]
id = "idea"
handler = "card-handler"

[[types.artifacts]]
id = "framing"

[[types.decisions]]
id = "framing"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[types.journal]]
id = "question"
by = "session"

[[types.journal]]
id = "answer"
by = "director"
answers = "question"

[[states]]
id = "building"

[[states]]
id = "review"
when = { decision = "framing" }

[[states]]
id = "shipped"
end = "success"
"""

ENTERED = "2026-11-09T10:00:00Z"
AT = {3: "2026-11-09T10:03:00Z", 5: "2026-11-09T10:05:00Z", 8: "2026-11-09T10:08:00Z"}  # when the lines of the journal were written
RAN = ("2026-11-09T10:10:00Z", "2026-11-09T10:20:00Z")  # when the last run of its handler started and ended
NOW = "2026-11-09T10:40:00Z"

AWAITING = Facts(state="building", type="idea", deposits={"framing": 5})  # the Director alone takes « framing », on the deposit at 5
ASKING = Facts(state="building", type="idea", lines=(Line(3, "question"),))  # a line he may answer
CALM = Facts(state="building", type="idea")


def _rules(world, text: str) -> Cycles:
    world.define("other", text)
    rules: Cycles = world.boards.cycles("other")
    return rules


@pytest.fixture
def rules(world) -> Cycles:
    world.define("doing", DOING)
    rules: Cycles = world.boards.cycles("doing")
    return rules


RESTING = Works(handled=True, handler_status="idle", started_at=RAN[0])  # a handler at rest, the card's own to say


def doing(rules: Cycles, facts: Facts = CALM, works: Works = RESTING, now: str = NOW) -> Doing:
    cards = rules.cards
    return cards.doing(facts, cards.awaited(facts), cards.waiting(facts), works, at=AT, entered=ENTERED, now=now)


def test_a_card_at_an_end_state_is_done_whatever_its_sessions_do(rules):
    busy = Works(handled=True, handler_status="running", active=2, turn=1)
    assert doing(rules, Facts(state="shipped", type="idea", deposits={"framing": 5}), busy).word == "done"
    assert doing(rules, AWAITING, busy).word == "awaits"


@pytest.mark.parametrize(
    ("works", "word"),
    [
        (Works(handled=True, handler_status="running", active=1), "running"),
        (Works(handled=True, handler_status="idle", active=1), "running"),  # what its handler delegated works
        (Works(handled=True, handler_status="held"), "queued"),  # a soft barrier holds it
        (Works(handled=True, turn=2), "queued"),  # its board is full and it waits its turn
        (Works(handled=True), "unstarted"),  # its type gives it a handler it does not have
        (Works(handled=True, handler_status="idle"), "idle"),
        (Works(handled=True, handler_status="failed"), "failed"),
        (Works(handled=True, handler_status="lost"), "failed"),
        (Works(), "manual"),  # its type gives it none
        (Works(active=1), "running"),  # a session it was given by hand
        (Works(handled=True, handler_status="idle", handed=True), "handed"),
        (Works(handled=True, handed=True), "handed"),
        (Works(handed=True), "handed"),  # no handler for its type
        (Works(handled=True, handler_status="running", active=1, handed=True), "running"),  # its handler's run comes first
        (Works(handled=True, handler_status="idle", active=1, handed=True), "running"),
        (Works(handled=True, handler_status="held", handed=True), "queued"),
        (Works(handled=True, turn=2, handed=True), "queued"),
        (Works(handled=True, handler_status="failed", handed=True), "failed"),
    ],
)
def test_a_card_is_doing_what_its_sessions_and_its_handler_say(rules, works, word):
    assert doing(rules, CALM, works).word == word


def test_a_card_in_the_hand_of_its_stage_steward_waits_for_the_stage_and_yields_to_what_the_director_does(rules):
    held = replace(RESTING, handed=True)
    assert doing(rules, CALM, held).waits_for == "stage"
    assert doing(rules, AWAITING, held).word == "awaits"
    assert doing(rules, CALM, replace(held, paused="2026-11-19T09:00:00Z")).word == "paused"
    assert doing(rules, Facts(state="shipped", type="idea", deposits={"framing": 5}), held).word == "done"


def test_a_card_awaits_a_verdict_he_takes_and_asks_an_answer_for_a_line_he_may_answer(rules):
    assert doing(rules, AWAITING).word == "awaits" and doing(rules, ASKING).word == "asks"
    assert rules.cards.awaited(CALM) == [] and doing(rules, CALM).word == "idle"
    taken = Facts(state="building", type="idea", decisions={"framing": ("go", 6)}, deposits={"framing": 5})
    assert doing(rules, taken).word == "idle"
    taken_by_anyone = Facts(state="building", type="idea", lines=(Line(3, "question"), Line(4, "answer", 3)))
    assert doing(rules, taken_by_anyone).word == "idle"


def test_the_board_says_whether_a_failed_handler_comes_before_the_directors_wait(world, rules):
    failed = Works(handled=True, handler_status="failed", started_at=RAN[0], ended_at=RAN[1])
    assert doing(rules, AWAITING, failed).word == "awaits"  # `first = "awaits"`, the default
    world.define("failing", DOING + '\n[activity]\nfirst = "failed"\n')
    assert doing(world.boards.cycles("failing"), AWAITING, failed).word == "failed"
    assert doing(world.boards.cycles("failing"), AWAITING).word == "awaits"


def test_a_card_never_awaits_both_asks_comes_before_awaits(rules):
    both = Facts(state="building", type="idea", deposits={"framing": 5}, lines=(Line(3, "question"),))
    assert doing(rules, both).word == "asks"
    answered = Facts(state="building", type="idea", deposits={"framing": 5}, lines=(Line(3, "question"), Line(8, "answer", 3)))
    assert doing(rules, answered).word == "awaits"


def test_the_board_s_order_puts_a_failed_handler_against_asks_as_against_awaits(world):
    failed = Works(handled=True, handler_status="failed", started_at=RAN[0], ended_at=RAN[1])
    assert doing(_rules(world, DOING), ASKING, failed).word == "asks"
    assert doing(_rules(world, DOING + '\n[activity]\nfirst = "failed"\n'), ASKING, failed).word == "failed"


def asking(rules: Cycles, facts: Facts = CALM, works: Works = RESTING, now: str = NOW, opened=(3,)) -> Doing:
    cards = rules.cards
    return cards.doing(facts, cards.awaited(facts), cards.waiting(facts), works, at=AT, entered=ENTERED, now=now, opened=opened)


@pytest.mark.parametrize(
    ("works", "word"),
    [
        (RESTING, "asks"),
        (Works(handled=True, handler_status="held"), "asks"),
        (Works(handled=True), "asks"),
        (Works(), "asks"),
        (Works(handled=True, handler_status="running", active=1), "asks"),
        (Works(handled=True, turn=2), "asks"),
        (Works(handled=True, handler_status="failed"), "asks"),  # `first = "awaits"`, the default
    ],
)
def test_open_questions_make_a_card_ask_before_its_work_and_its_failure(rules, works, word):
    assert asking(rules, CALM, works).word == word


def test_open_questions_come_before_the_verdict_they_hold_back(rules):
    assert asking(rules, AWAITING).word == "asks"
    assert asking(rules, ASKING).word == "asks"


def test_a_card_that_asks_is_dated_by_its_earliest_open_question_and_is_late_as_the_board_says(world, rules):
    assert asking(rules, opened=(8, 3)) == Doing("asks", AT[3])
    assert asking(rules, opened=(99,)).since == ENTERED  # a line `at` does not hold dates nothing
    world.define("late", DOING + "\n[activity]\nlate = 1\n")
    assert asking(world.boards.cycles("late"), now="2027-01-01T00:00:00Z").late is True


def test_a_card_asks_since_its_earliest_waiting_line_and_awaits_since_its_decision_or_the_last_answer(rules):
    assert doing(rules, AWAITING).since == AT[5]
    assert doing(rules, ASKING).since == AT[3]
    both = Facts(state="building", type="idea", deposits={"framing": 5}, lines=(Line(3, "question"),))
    assert doing(rules, both) == Doing("asks", AT[3])
    assert doing(rules, Facts(state="building", type="idea", deposits={"framing": 8}, lines=(Line(3, "question"),))).since == AT[3]
    answered = Facts(state="building", type="idea", deposits={"framing": 5}, lines=(Line(3, "question"), Line(8, "answer", 3)))
    assert doing(rules, answered) == Doing("awaits", AT[8])
    early = Facts(state="building", type="idea", deposits={"framing": 8}, lines=(Line(3, "question"), Line(5, "answer", 3)))
    assert doing(rules, early).since == AT[8]
    assert (
        doing(rules, Facts(state="building", type="idea", lines=(Line(99, "question"),))).since == ENTERED
    )  # a line not in `at`: left out


def test_the_other_words_say_since_when_by_the_run_of_the_handler_or_the_card_s_entry(rules):
    started, ended = RAN
    since = lambda **works: doing(rules, CALM, Works(**works)).since  # noqa: E731
    assert since(handled=True, handler_status="failed", started_at=started, ended_at=ended) == ended
    assert since(handled=True, handler_status="idle", started_at=started, ended_at=ended) == ended
    assert since(handled=True, handler_status="idle", started_at=started) == started
    assert since(handled=True, handler_status="held", started_at=started) == started
    assert since(handled=True, handler_status="running", started_at=started, active=1) == ENTERED
    assert since(handled=True) == ENTERED and since() == ENTERED
    assert doing(rules, Facts(state="shipped", type="idea"), Works(handled=True, handler_status="idle", ended_at=ended)).since == ENTERED


def test_a_card_awaiting_the_director_longer_than_its_board_allows_is_late(world):
    world.define("late", DOING + "\n[activity]\nlate = 30\n")
    late = world.boards.cycles("late")
    assert not doing(late, AWAITING, now="2026-11-09T10:34:59Z").late  # 29 minutes and 59 seconds
    assert doing(late, AWAITING, now="2026-11-09T10:35:00Z").late and doing(late, AWAITING).late  # 30 minutes
    assert doing(late, ASKING, now="2026-11-09T10:33:00Z").late  # one threshold weighs both words: a waiting line is dated like a decision
    assert not doing(late, CALM).late  # it awaits no one


def test_how_late_a_card_is_counts_the_times_it_waited_its_boards_threshold_and_is_none_without_one(world, rules):
    world.define("late", DOING + "\n[activity]\nlate = 30\n")
    late = world.boards.cycles("late")
    waited = {"10:34:59": 0, "10:35:00": 1, "11:05:00": 2, "13:05:00": 6}  # it waits since 10:05
    assert {at: doing(late, AWAITING, now=f"2026-11-09T{at}Z").late_by for at in waited} == waited
    assert doing(late, CALM).late_by is None and doing(rules, AWAITING).late_by is None


def test_a_card_is_never_late_when_its_board_sets_no_threshold(rules):
    assert doing(rules, AWAITING, now="2027-01-01T00:00:00Z") == Doing("awaits", AT[5])


def test_a_card_on_no_board_has_no_end_state_awaits_first_and_is_never_late():
    none = Cycles.none()
    assert none.cards.states == []
    cards = none.cards
    assert cards.doing(CALM, [], [], Works(), at={}, entered=ENTERED, now=NOW) == Doing("manual", ENTERED)
    assert cards.doing(Facts(state="shipped"), [], [], Works(active=1), at={}, entered=ENTERED, now=NOW).word == "running"
    framing = DecisionView(id="framing", label="Cadrage", on=["framing"], options=[])
    failed = Works(handled=True, handler_status="failed")
    long_after = "2027-01-01T00:00:00Z"
    assert cards.doing(AWAITING, [framing], [], failed, at=AT, entered=ENTERED, now=long_after) == Doing("awaits", AT[5])


def test_since_when_a_card_awaits_is_the_earliest_of_its_decisions_not_before_the_last_answer():
    at = {3: "10:03", 5: "10:05", 8: "10:08"}
    since = lambda on=(), deposits=None, replies=(): c.awaiting_since(on, deposits or {}, at, "10:00", replies)  # noqa: E731
    assert since() == ""
    assert since([["framing"]], {"framing": 5}) == "10:05" and since([[]]) == "10:00"
    assert since([["framing"]], {"framing": 5}, replies=[8]) == "10:08"
    assert since([["framing"]], {"framing": 8}, replies=[3]) == "10:08"
    assert since([["framing"]], {"framing": 5}, replies=[99]) == "10:05"
    assert c.awaiting_since([["framing"]], {"framing": 3}, at, "10:04") == "10:04"


def test_since_when_a_card_asks_is_its_earliest_waiting_line():
    at = {3: "10:03", 5: "10:05"}
    assert c.asking_since([5, 3], at) == "10:03" and c.asking_since([], at) == "" and c.asking_since([99], at) == ""


@pytest.mark.parametrize("failed_first", [False, True])
def test_a_card_put_aside_says_paused_before_anything_but_done(failed_first):
    """ADR 0059: `paused` comes right after `done`, whatever the card asks or awaits and whatever its handler did."""
    held = {
        **{"asks": True, "awaits": True, "failed_first": failed_first, "handled": True},
        **{"handler_status": "failed", "active": 1, "turn": 2, "paused": True},
    }
    assert c.activity(end=False, **held) == "paused"
    assert c.activity(end=True, **held) == "done"
    assert c.activity(end=False, **{**held, "paused": False}) in ("asks", "failed")


SHIPPING = """
[board]
name = "Shipping"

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


def said(d):
    """What a doing waits for, in the words an agent reads."""
    return ", ".join(x.words for x in d.waits_on)


@pytest.mark.parametrize(
    ("on", "words"),
    [
        (WaitedOn(verb="redeposit", label="La démo", why="answers"), "redéposer « La démo » (antérieur aux réponses)"),
        (WaitedOn(verb="redeposit", label="La démo", why="feedback"), "redéposer « La démo » (antérieur aux retours du Directeur)"),
        (
            WaitedOn(verb="redeposit", label="La démo", why="verdict", verdict="Corriger"),
            "redéposer « La démo » (antérieur au verdict « Corriger »)",
        ),
        (WaitedOn(verb="move", label="Validation", verdict="Corriger"), "verdict « Validation » : Corriger"),
        (WaitedOn(verb="report", agent="a1", agent_name="Vivaldi", session="s1"), "rapport de Vivaldi (session s1)"),
        (WaitedOn(verb="below", label="card-7"), "message à une sous-session de card-7, attend une place"),
        (WaitedOn(verb="stage", label="Atterrissage"), "stage steward de l'état Atterrissage"),
    ],
)
def test_what_a_card_waits_for_is_data_and_its_words_are_the_agents(on, words):
    assert on.words == words


def test_a_card_that_asks_waits_for_the_director_and_names_the_line(rules):
    d = doing(rules, ASKING)
    assert (d.waits_for, said(d)) == ("director", "réponse à la question 3")


def test_a_card_with_open_questions_waits_for_the_director_and_names_the_questionnaire(rules):
    cards = rules.cards
    d = cards.doing(CALM, [], [], RESTING, at=AT, entered=ENTERED, now=NOW, opened=[8])
    assert (d.waits_for, said(d)) == ("director", "réponse au questionnaire 8")


def test_a_card_that_awaits_a_verdict_waits_for_the_director_and_names_the_decision(rules):
    d = doing(rules, AWAITING)
    assert (d.waits_for, said(d)) == ("director", "framing")


def test_a_card_in_line_waits_for_the_queue_and_names_its_session(rules):
    cards = rules.cards
    d = cards.doing(CALM, [], [], Works(handled=True, turn=2), at=AT, entered=ENTERED, now=NOW, session="card-7")
    assert (d.waits_for, said(d)) == ("queue", "session card-7")


def test_a_card_in_line_whose_message_waits_with_no_gate_known_says_the_message_and_not_its_session(rules):
    """A message that waits for a relief or an owner put aside has no barrier written: the queue's own words for it (the wait's fallback)
    are what the card says, even when it also has a turn (before card 227 it said `session card-7`)."""
    held = Works(handled=True, turn=2, waits=(MESSAGE,))
    d = rules.cards.doing(CALM, [], [], held, at=AT, entered=ENTERED, now=NOW, session="card-7")
    assert (d.waits_for, said(d), d.waits_at) == ("queue", MESSAGE.on.words, SENT)


def test_a_card_in_line_that_knows_its_gate_names_the_gate_and_not_its_session(rules):
    why = "4 sessions en cours sur 4 : en attente d'une place"
    held = Works(handled=True, turn=2, waits=(Wait("queue", WaitedOn(verb="barrier", label=why), "2026-11-09T10:20:00Z"),))
    d = rules.cards.doing(CALM, [], [], held, at=AT, entered=ENTERED, now=NOW, session="card-7")
    assert (d.waits_for, said(d), d.waits_at) == ("queue", why, "2026-11-09T10:20:00Z")


def test_a_card_whose_decision_is_green_waits_for_its_handler_to_deposit_what_the_next_state_asks(world):
    cards = _rules(world, SHIPPING).cards
    # the demo was deposited (3) and « Validation » taken green after it (5): only the pull request lacks
    f = Facts(state="validation", type="work", deposits={"demo": 3}, decisions={"validation": ("ok", 5)})
    d = cards.doing(f, cards.awaited(f), cards.waiting(f), RESTING, at=AT, entered=ENTERED, now=NOW)
    assert (d.word, d.waits_for, said(d)) == ("idle", "handler", "déposer « La PR »")


def test_a_card_that_lacks_a_decision_does_not_wait_for_its_handler(world):
    cards = _rules(world, SHIPPING).cards
    f = Facts(state="validation", type="work", deposits={"demo": 3})
    d = cards.doing(f, cards.awaited(f), cards.waiting(f), RESTING, at=AT, entered=ENTERED, now=NOW)
    assert (d.word, d.waits_for) == ("awaits", "director")


def test_an_idle_card_that_lacks_nothing_waits_for_no_one(rules):
    taken = Facts(state="review", type="idea", deposits={"framing": 5}, decisions={"framing": ("go", 6)})
    d = doing(rules, taken)
    assert (d.word, d.waits_for, said(d)) == ("idle", "", "")


WATCH = '\n[watch]\nsteward = "gardien"\nstalled = "5m"\n'
HOUR = "2026-11-09T11:20:00Z"  # an hour after the end of the last run
SENT = "2026-11-09T10:30:00Z"
DONE = Works(handled=True, handler_status="done", started_at=RAN[0], ended_at=RAN[1])
WORKING = Wait("delegation", WaitedOn(verb="report", agent="reviewer", session="relecture"), "2026-11-09T10:25:00Z", going=True)
JOB_IN_LINE = Wait("job", WaitedOn(verb="job", n=415, label="debussy test", place=2), SENT)
JOB_RUNNING = Wait("job", WaitedOn(verb="job", n=415, label="debussy test"), "2026-11-09T11:13:00Z", going=True)  # 7 minutes before HOUR
MESSAGE = Wait("queue", WaitedOn(verb="place", label="card-7"), SENT)
TO_DELEGATION = Wait("queue", WaitedOn(verb="place", label="relecture"), SENT)
TAKEN = Facts(state="review", type="idea", deposits={"framing": 5}, decisions={"framing": ("go", 6)})
OWING = Facts(state="validation", type="work", deposits={"demo": 3}, decisions={"validation": ("ok", 5)})


@pytest.mark.parametrize(
    ("works", "facts", "expected"),
    [
        # a delegation at work, its handler done: it goes on, and says who is awaited since when
        (replace(DONE, waits=(WORKING,)), CALM, ("running", "delegation", WORKING.on.words, WORKING.since, False)),
        # a message for its handler waits a place: in line since it came
        (replace(DONE, waits=(MESSAGE,)), CALM, ("queued", "queue", MESSAGE.on.words, SENT, False)),
        # a message for a delegation
        (replace(DONE, waits=(TO_DELEGATION,)), CALM, ("queued", "queue", TO_DELEGATION.on.words, SENT, False)),
        # a job in line for a place: queued since it was asked
        (replace(DONE, waits=(JOB_IN_LINE,)), CALM, ("queued", "job", JOB_IN_LINE.on.words, SENT, False)),
        # a job that runs for longer than the watch's threshold: running since it started, never stalled
        (replace(DONE, waits=(JOB_RUNNING,)), CALM, ("running", "job", JOB_RUNNING.on.words, JOB_RUNNING.since, False)),
        # a failed card is failed first, a job at work or not; but something works for it: never stalled
        (replace(DONE, handler_status="failed", waits=(JOB_RUNNING,)), CALM, ("failed", "", "", RAN[1], False)),
        # a failed card is failed first; its delegation at work keeps it from being stalled
        (replace(DONE, handler_status="failed", waits=(WORKING,)), CALM, ("failed", "", "", RAN[1], False)),
        # a handler in a run is the card's work: a wait is not shown, the date is that of the entry as before
        (replace(DONE, handler_status="running", ended_at="", waits=(WORKING,)), CALM, ("running", "", "", ENTERED, False)),
        # the Director's turn comes before the work
        (replace(DONE, waits=(WORKING,)), ASKING, ("asks", "director", "réponse à la question 3", AT[3], False)),
        # nothing moves: idle, stalled
        (DONE, TAKEN, ("idle", "", "", RAN[1], True)),
        # a deposit is due: idle, stalled, whatever else
        (DONE, OWING, ("idle", "handler", "déposer « La PR »", RAN[1], True)),
    ],
)
def test_a_wait_outside_the_run_makes_the_card_running_or_queued_and_never_stalled(world, works, facts, expected):
    cards = _rules(world, (SHIPPING if facts is OWING else DOING) + WATCH).cards
    d = cards.doing(facts, cards.awaited(facts), cards.waiting(facts), works, at=AT, entered=ENTERED, now=HOUR)
    assert (d.word, d.waits_for, said(d), d.since, d.stalled) == expected


CHAIN = """
[board]
name = "Chain"

[[types]]
id = "idea"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "questions"
label = "Questions"
form = "questionnaire"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }
"""
STALE = "redéposer « Le cadrage » (antérieur aux réponses)"


def _chain(world):
    cards = _rules(world, CHAIN).cards
    return cards, lambda f, works=RESTING, **kw: cards.doing(
        f, cards.awaited(f), cards.waiting(f), works, at=AT, entered=ENTERED, now=NOW, **kw
    )


def test_a_framing_older_than_the_answers_is_due_and_its_handler_is_to_deposit_it_again(world):
    cards, doing_ = _chain(world)
    f = Facts(state="framing", type="idea", deposits={"framing": 3, "questions": 4}, interactive_at=5)
    d = doing_(f)
    assert (d.word, d.waits_for, said(d)) == ("idle", "handler", STALE)
    assert cards.awaited(f) == []
    assert [x.id for x in cards.due(f)] == ["framing"]


def test_the_framing_deposited_again_after_the_answers_is_awaited_by_the_director(world):
    cards, doing_ = _chain(world)
    f = Facts(state="framing", type="idea", deposits={"framing": 8, "questions": 4}, interactive_at=5)
    d = doing_(f)
    assert (d.word, d.waits_for, said(d)) == ("awaits", "director", "Verdict de cadrage")
    assert [x.id for x in cards.awaited(f)] == ["framing"] and cards.due(f) == []


def test_a_framing_never_deposited_is_due_as_absent(world):
    _, doing_ = _chain(world)
    d = doing_(Facts(state="framing", type="idea"))
    assert (d.word, d.waits_for, said(d)) == ("idle", "handler", "déposer « Le cadrage »")


def test_an_open_questionnaire_asks_and_nothing_is_due(world):
    cards, doing_ = _chain(world)
    f = Facts(state="framing", type="idea", deposits={"framing": 3, "questions": 4}, interactive_at=4, unresolved=("questions",))
    d = doing_(f, opened=[4])
    assert (d.word, d.waits_for) == ("asks", "director")
    assert cards.due(f) == [] and cards.awaited(f) == []


def test_a_card_whose_handler_runs_is_running_whatever_is_due(world):
    _, doing_ = _chain(world)
    d = doing_(
        Facts(state="framing", type="idea", deposits={"framing": 3}, interactive_at=5),
        Works(handled=True, handler_status="running", active=1),
    )
    assert (d.word, d.waits_for) == ("running", "")


def test_a_decision_taken_after_its_pieces_is_neither_awaited_nor_due(world):
    cards, _ = _chain(world)
    f = Facts(state="framing", type="idea", deposits={"framing": 3}, decisions={"framing": ("go", 4)}, interactive_at=5)
    assert cards.awaited(f) == [] and cards.due(f) == []

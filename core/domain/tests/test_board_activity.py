"""What a card is doing now, as its board says it (ADR 0023; shared with the lane, ADR 0024, D14): the word, since when and whether it is
late, from what the owner tells of itself (`Works`: its orchestrator, its sessions' runs, its place in line), what it awaits from the
Director and the board's end states and `[activity]` (`first`, `late`). Through `Boards.rules`, on an in-memory ledger; the card's own
inputs are made by hand."""

import pytest

from debussy.board import DecisionView, Doing, Facts, Line, Rules, Works
from debussy.board import model as m

DOING = """
[board]
name = "Doing"

[[types]]
id = "idea"
orchestrator = "card-orchestrator"

[[types.artifacts]]
id = "framing"

[[types.decisions]]
id = "framing"
on = ["framing"]
by = "director"
options = [{ id = "go", label = "Go", green = true }]

[[types.decisions]]
id = "check"
options = [{ id = "ok", label = "Vu", green = true }]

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
id = "checked"
when = { decision = "check" }

[[states]]
id = "shipped"
end = "success"
"""

ENTERED = "2026-11-09T10:00:00Z"
AT = {3: "2026-11-09T10:03:00Z", 5: "2026-11-09T10:05:00Z", 8: "2026-11-09T10:08:00Z"}  # when the lines of the journal were written
RAN = ("2026-11-09T10:10:00Z", "2026-11-09T10:20:00Z")  # when the last run of its orchestrator started and ended
NOW = "2026-11-09T10:40:00Z"

AWAITING = Facts(state="building", type="idea", deposits={"framing": 5})  # the Director alone takes « framing », on the deposit at 5
ASKING = Facts(state="building", type="idea", lines=(Line(3, "question"),))  # a line he may answer
CALM = Facts(state="building", type="idea")


@pytest.fixture
def rules(world) -> Rules:
    world.define("doing", DOING)
    rules: Rules = world.boards.rules("doing")
    return rules


RESTING = Works(orchestrated=True, orchestrator_status="idle", started_at=RAN[0])  # an orchestrator at rest, the card's own to say


def doing(rules: Rules, facts: Facts = CALM, works: Works = RESTING, now: str = NOW) -> Doing:
    cards = rules.cards
    return cards.doing(facts, cards.awaited(facts), cards.waiting(facts), works, at=AT, entered=ENTERED, now=now)


# ---- the word


def test_a_card_at_an_end_state_is_done_whatever_its_sessions_do(rules):
    busy = Works(orchestrated=True, orchestrator_status="running", active=2, turn=1)
    assert doing(rules, Facts(state="shipped", type="idea", deposits={"framing": 5}), busy).word == "done"
    assert doing(rules, AWAITING, busy).word == "awaits"  # the same card, not at the end of its board


@pytest.mark.parametrize(
    ("works", "word"),
    [
        (Works(orchestrated=True, orchestrator_status="running", active=1), "running"),
        (Works(orchestrated=True, orchestrator_status="idle", active=1), "running"),  # what its orchestrator delegated works
        (Works(orchestrated=True, orchestrator_status="held"), "queued"),  # a soft gate holds it
        (Works(orchestrated=True, turn=2), "queued"),  # its board is full and it waits its turn
        (Works(orchestrated=True), "unstarted"),  # its type gives it an orchestrator it does not have
        (Works(orchestrated=True, orchestrator_status="idle"), "idle"),
        (Works(orchestrated=True, orchestrator_status="failed"), "failed"),
        (Works(orchestrated=True, orchestrator_status="lost"), "failed"),
        (Works(), "manual"),  # its type gives it none
        (Works(active=1), "running"),  # a session it was given by hand
    ],
)
def test_a_card_is_doing_what_its_sessions_and_its_orchestrator_say(rules, works, word):
    assert doing(rules, CALM, works).word == word


def test_a_card_awaits_the_director_only_for_what_he_alone_takes_or_may_answer(rules):
    assert doing(rules, AWAITING).word == "awaits" and doing(rules, ASKING).word == "awaits"
    assert [x.id for x in rules.cards.awaited(CALM)] == ["check"] and doing(rules, CALM).word == "idle"  # a session may take « check »
    only_a_session = Facts(state="building", type="idea", decisions={"framing": ("go", 6)}, deposits={"framing": 5})
    assert doing(rules, only_a_session).word == "idle"  # « framing » is taken: nothing waits for him
    taken_by_anyone = Facts(state="building", type="idea", lines=(Line(3, "question"), Line(4, "answer", 3)))
    assert doing(rules, taken_by_anyone).word == "idle"  # an answered line waits for no one


def test_the_board_says_whether_a_failed_orchestrator_comes_before_the_directors_wait(world, rules):
    failed = Works(orchestrated=True, orchestrator_status="failed", started_at=RAN[0], ended_at=RAN[1])
    assert doing(rules, AWAITING, failed).word == "awaits"  # `first = "awaits"`, the default
    world.define("failing", DOING + '\n[activity]\nfirst = "failed"\n')
    assert doing(world.boards.rules("failing"), AWAITING, failed).word == "failed"
    assert doing(world.boards.rules("failing"), AWAITING).word == "awaits"  # its orchestrator did not fail


def asking(rules: Rules, facts: Facts = CALM, works: Works = RESTING, now: str = NOW, opened=(3,)) -> Doing:
    cards = rules.cards
    return cards.doing(facts, cards.awaited(facts), cards.waiting(facts), works, at=AT, entered=ENTERED, now=now, opened=opened)


@pytest.mark.parametrize(
    ("works", "word"),
    [
        (RESTING, "asks"),  # its orchestrator rests: an interactive session is awaited
        (Works(orchestrated=True, orchestrator_status="held"), "asks"),
        (Works(orchestrated=True), "asks"),
        (Works(), "asks"),
        (Works(orchestrated=True, orchestrator_status="running", active=1), "running"),  # it works: the answers go to its queue
        (Works(orchestrated=True, orchestrator_status="idle", active=1), "running"),
        (Works(orchestrated=True, turn=2), "queued"),  # its turn comes first
        (Works(orchestrated=True, orchestrator_status="failed"), "failed"),
    ],
)
def test_open_questions_make_a_card_ask_unless_its_work_or_its_failure_comes_first(rules, works, word):
    assert asking(rules, CALM, works).word == word


def test_open_questions_never_hide_what_only_the_director_takes_and_a_question_line_stays_a_wait(rules):
    assert asking(rules, AWAITING).word == "awaits" and asking(rules, ASKING).word == "awaits"
    assert doing(rules, ASKING).word == "awaits"  # a line of the journal he may answer is not a questionnaire's question


def test_a_card_that_asks_is_dated_by_its_earliest_open_question_and_is_never_late(world, rules):
    assert asking(rules, opened=(8, 3)) == Doing("asks", AT[3], False)
    assert asking(rules, opened=(99,)).since == ENTERED  # a line `at` does not hold dates nothing
    world.define("late", DOING + "\n[activity]\nlate = 1\n")
    assert asking(world.boards.rules("late"), now="2027-01-01T00:00:00Z").late is False
    assert doing(world.boards.rules("late"), ASKING, now="2027-01-01T00:00:00Z").late is True


# ---- since when


def test_a_card_that_awaits_has_awaited_since_the_earliest_of_its_decisions_and_its_waiting_lines(rules):
    assert doing(rules, AWAITING).since == AT[5]  # since the last deposit its decision is taken on
    assert doing(rules, ASKING).since == AT[3]  # since the line was written
    both = Facts(state="building", type="idea", deposits={"framing": 5}, lines=(Line(3, "question"),))
    assert doing(rules, both).since == AT[3]
    assert doing(rules, Facts(state="building", type="idea", deposits={"framing": 8}, lines=(Line(3, "question"),))).since == AT[3]
    assert (
        doing(rules, Facts(state="building", type="idea", lines=(Line(99, "question"),))).since == ENTERED
    )  # a line not in `at`: left out


def test_the_other_words_say_since_when_by_the_run_of_the_orchestrator_or_the_card_s_entry(rules):
    started, ended = RAN
    since = lambda **works: doing(rules, CALM, Works(**works)).since  # noqa: E731
    assert since(orchestrated=True, orchestrator_status="failed", started_at=started, ended_at=ended) == ended  # since its run ended
    assert since(orchestrated=True, orchestrator_status="idle", started_at=started, ended_at=ended) == ended
    assert since(orchestrated=True, orchestrator_status="idle", started_at=started) == started  # a run not ended: since it started
    assert since(orchestrated=True, orchestrator_status="held", started_at=started) == started  # held since it was asked
    assert (
        since(orchestrated=True, orchestrator_status="running", started_at=started, active=1) == ENTERED
    )  # the others: since it entered its state
    assert since(orchestrated=True) == ENTERED and since() == ENTERED
    assert (
        doing(rules, Facts(state="shipped", type="idea"), Works(orchestrated=True, orchestrator_status="idle", ended_at=ended)).since
        == ENTERED
    )


# ---- late


def test_a_card_awaiting_the_director_longer_than_its_board_allows_is_late(world):
    world.define("late", DOING + "\n[activity]\nlate = 30\n")
    late = world.boards.rules("late")
    assert not doing(late, AWAITING, now="2026-11-09T10:34:59Z").late  # 29 minutes and 59 seconds
    assert doing(late, AWAITING, now="2026-11-09T10:35:00Z").late and doing(late, AWAITING).late  # 30 minutes
    assert doing(late, ASKING, now="2026-11-09T10:33:00Z").late  # a waiting line is dated like a decision awaited, and the threshold holds
    assert not doing(late, CALM).late  # it awaits no one


def test_a_card_is_never_late_when_its_board_sets_no_threshold(rules):
    assert doing(rules, AWAITING, now="2027-01-01T00:00:00Z") == Doing("awaits", AT[5], False)


# ---- no board


def test_a_card_on_no_board_has_no_end_state_awaits_first_and_is_never_late():
    none = Rules.none()
    assert none.cards.states == []
    cards = none.cards
    assert cards.doing(CALM, [], [], Works(), at={}, entered=ENTERED, now=NOW) == Doing("manual", ENTERED, False)
    assert (
        cards.doing(Facts(state="shipped"), [], [], Works(active=1), at={}, entered=ENTERED, now=NOW).word == "running"
    )  # no word ends it
    framing = DecisionView(id="framing", label="Cadrage", on=["framing"], by="director", options=[])
    failed = Works(orchestrated=True, orchestrator_status="failed")
    long_after = "2027-01-01T00:00:00Z"
    assert cards.doing(AWAITING, [framing], [], failed, at=AT, entered=ENTERED, now=long_after) == Doing("awaits", AT[5], False)


# ---- the rule that says since when it awaits, pure


def test_since_when_a_card_awaits_is_the_earliest_of_its_decisions_and_its_waiting_lines():
    at = {3: "10:03", 5: "10:05", 8: "10:08"}
    since = lambda on=(), deposits=None, lines=(): m.awaiting_since(on, deposits or {}, at, "10:00", lines)  # noqa: E731
    assert since() == ""  # nothing awaited
    assert since([["framing"]], {"framing": 5}) == "10:05" and since([[]]) == "10:00"  # a decision on nothing: the card's entry
    assert since([["framing"]], {"framing": 5}, lines=[8]) == "10:05"
    assert since([["framing"]], {"framing": 8}, lines=[3]) == "10:03"
    assert since(lines=[8, 5]) == "10:05"
    assert since(lines=[99]) == ""  # a line the journal does not hold is left out

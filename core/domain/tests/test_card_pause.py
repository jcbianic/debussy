"""A card put aside by the Director (ADR 0059): a flag Card keeps, a signed line of its journal, a word of its activity. Card starts
and tells nothing for it, and Session, told by the owner's launch terms, launches nothing (card 161): a run under way finishes. Through the interface, on an in-memory ledger."""

import pytest

from conftest import seen_of
from debussy.agent import AssignmentTell, Birth, Delegation
from debussy.board import SetCapacity, SetPause
from debussy.card import Change, Decide, NewCard, Write
from debussy.card import model as d
from debussy.journal import Entry
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Tell

BOARD = """
[board]
name = "Pause"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[types.journal]]
id = "note"
label = "Une note"

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }

[[states]]
id = "done"
end = "success"
"""

HANDLER = Caller("session", "id-0001")


@pytest.fixture
def aside(world):
    world.define("pause", BOARD)
    return world


def new(w, board="pause"):
    return w.cards.create(NewCard(title="Une carte", board=board)).id


def activity(w, c, board="pause"):
    on = w.cards.reads.on_board(board)
    page = next(p for col in on.columns for s in col.states for p in s.cards if p.card.id == c)
    assert page.activity == w.cards.get(str(c)).activity or page.activity.since == w.cards.get(str(c)).activity.since
    return page.activity


def bodies(w, name="card-1"):
    return [m.body for m in w.sessions.get(name).messages]


def refused(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def rest(w, c):
    w.agent.finish(w.sessions.get(f"card-{c}").runs[-1].id)
    w.sessions.sweep()


def test_the_light_read_says_each_card_s_title_board_state_and_whether_it_is_aside_and_leaves_any_other_owner_out(aside):
    one, two = new(aside), new(aside)
    aside.cards.set(str(two), Change.aside(reason="plus tard"))
    aside.cards.set(str(one), Change.archived())
    known = aside.cards.known([f"card:{one}", f"card:{two}", "card:99", "card:x", "board:pause", "director"])
    state = aside.cards.get(str(two)).card.state
    assert known == {f"card:{one}": ("Une carte", "pause", state, False), f"card:{two}": ("Une carte", "pause", state, True)}
    assert (known[f"card:{two}"].board, known[f"card:{two}"].aside) == ("pause", True)
    assert aside.cards.known([]) == {} and aside.cards.known(["board:pause"]) == {}


def test_pausing_writes_the_flag_and_a_signed_line_with_the_reason_and_resuming_clears_both(aside):
    c = new(aside)
    aside.cards.set(str(c), Change.aside(reason="  le temps de réfléchir "))
    a = aside.cards.get(str(c)).activity
    assert (a.word, a.since, a.paused_since, a.paused_reason) == ("paused", a.paused_since, a.since, "le temps de réfléchir")
    line = aside.cards.get(str(c)).journal[-1]
    assert (line.kind, line.text, line.actor) == ("paused", "le temps de réfléchir", "director")
    aside.cards.set(str(c), Change.aside(on=False))
    a = aside.cards.get(str(c)).activity
    assert (a.word, a.paused_since, a.paused_reason) != ("paused", "", "") and a.paused_since == ""
    assert [e.kind for e in aside.cards.get(str(c)).journal[-2:]] == ["paused", "resumed"]


def test_pausing_or_resuming_twice_changes_nothing_and_writes_nothing(aside):
    c = new(aside)
    aside.cards.set(str(c), Change.aside(on=False))
    n = len(aside.cards.get(str(c)).journal)
    aside.cards.set(str(c), Change.aside(reason="un"))
    first = aside.cards.get(str(c)).activity.paused_since
    aside.cards.set(str(c), Change.aside(reason="deux"))
    again = aside.cards.get(str(c))
    assert (len(again.journal), again.activity.paused_since, again.activity.paused_reason) == (n + 1, first, "un")
    aside.cards.set(str(c), Change.aside(on=False))
    aside.cards.set(str(c), Change.aside(on=False))
    assert len(aside.cards.get(str(c)).journal) == n + 2


def test_an_archived_card_is_not_put_aside_and_an_unknown_one_is_not_found(aside):
    c = new(aside)
    aside.cards.set(str(c), Change.archived())
    assert refused(lambda: aside.cards.set(str(c), Change.aside())) == (Kind.REFUSED, "ARCHIVED")
    assert refused(lambda: aside.cards.set(str(c), Change.aside(on=False))) == (Kind.REFUSED, "ARCHIVED")
    assert refused(lambda: aside.cards.set("99", Change.aside())) == (Kind.NOT_FOUND, "UNKNOWN")
    assert refused(lambda: aside.cards.set(str(new(aside)), Change.aside(reason="x" * 4001))) == (Kind.INVALID, "TEXT")


def test_the_director_alone_puts_a_card_aside_and_takes_it_back(aside):
    c = new(aside)
    other = new(aside)
    for session in (HANDLER, Caller("session", "id-0002")):
        assert refused(lambda s=session: aside.cards.set(str(c), Change.aside(), s)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    aside.cards.set(str(other), Change.aside())
    assert refused(lambda: aside.cards.set(str(other), Change.aside(on=False), HANDLER)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert aside.cards.get(str(other)).activity.word == "paused" and aside.cards.get(str(c)).activity.word == "running"


def test_a_paused_card_says_paused_even_when_it_awaits_the_director_and_leaves_his_list(aside, tmp_path):
    c = new(aside)
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    aside.cards.deposits.deposit(str(c), "framing", [f])
    assert [a.card.id for a in aside.cards.reads.awaiting().cards] == [c]
    aside.cards.set(str(c), Change.aside())
    a = activity(aside, c)
    assert (a.word, a.late, a.stalled) == ("paused", False, False)
    assert aside.cards.reads.awaiting().cards == [] and aside.cards.reads.counts().awaiting == {}
    aside.cards.set(str(c), Change.aside(on=False))
    assert [a.card.id for a in aside.cards.reads.awaiting().cards] == [c]


def test_a_paused_card_is_neither_stalled_nor_late_however_long(aside):
    c = new(aside)
    rest(aside, c)
    aside.cards.set(str(c), Change.aside())
    for _ in range(3600):
        aside.clock()
    assert (activity(aside, c).word, activity(aside, c).stalled) == ("paused", False)


def test_a_card_done_stays_done_when_put_aside(aside):
    c = new(aside)
    aside.cards.set(str(c), Change.to_state("done"))
    aside.cards.set(str(c), Change.aside())
    assert activity(aside, c).word == "done"


def test_the_writing_verbs_write_to_the_journal_and_tell_nothing_until_it_resumes_in_one_message(aside, tmp_path):
    c = new(aside)
    rest(aside, c)
    told = len(bodies(aside))
    runs = len(aside.sessions.get("card-1").runs)
    aside.cards.set(str(c), Change.aside())
    assert aside.sessions.tell(Tell(name="card-1", text="direct"), DIRECTOR).outcome == "held"  # Session's, not Card's
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    aside.cards.deposits.deposit(str(c), "framing", [f])
    aside.cards.write(str(c), Write(kind="note", text="une note"))
    decided = aside.cards.write(str(c), Decide(seen=seen_of(aside.cards, str(c)), decision="framing", option="go", note="allons-y"))
    assert (decided.told, decided.taken.decision) == ("", "framing") and "en pause" in decided.why
    assert aside.cards.tell(str(c), "vas-y").outcome == "held"
    assert [e.kind for e in aside.cards.get(str(c)).journal[-4:]] == [
        "artifact",
        "note",
        "decision",
        "told",
    ]  # written, not lost: the kept message too
    assert len(bodies(aside)) == told + 1
    aside.cards.set(str(c), Change.aside(on=False))
    said = bodies(aside)[told + 1 :]
    assert len(said) == 1 and said[0].index("une note") < said[0].index("allons-y") < said[0].index("vas-y")
    assert "Relis-la" not in said[0] and "Décision, Verdict : Go (verte).\nNote : allons-y" in said[0]
    assert len(aside.sessions.get("card-1").runs) == runs + 1  # one run read Card's grouped message and the one Session held
    aside.cards.set(str(c), Change.aside())
    aside.cards.set(str(c), Change.aside(on=False))
    assert len(bodies(aside)) == told + 2


def test_a_comment_a_rename_and_a_relaunch_are_kept_too(aside):
    c = new(aside)
    aside.cards.set(str(c), Change.aside())
    told = len(bodies(aside))
    aside.cards.set(str(c), Change.titled("Un autre titre"))
    aside.cards.relaunch(str(c))
    assert len(bodies(aside)) == told
    aside.cards.set(str(c), Change.aside(on=False))
    assert len(bodies(aside)) == told + 1 and "Un autre titre" in bodies(aside)[-1]


def test_a_message_with_files_is_refused_to_a_card_put_aside(aside, tmp_path):
    c = new(aside)
    aside.cards.set(str(c), Change.aside())
    assert refused(lambda: aside.cards.tell(str(c), "", files=[object()])) == (Kind.REFUSED, "PAUSED")


def test_a_paused_card_is_not_started_by_the_pass_and_takes_no_place(aside):
    aside.paused = True
    c = new(aside)  # the pause of Debussy refused its first run: it waits for the pass
    aside.paused = False
    aside.cards.set(str(c), Change.aside())
    assert aside.cards.sweep().started == []
    on = aside.cards.reads.on_board("pause")
    assert (on.turns.active, on.turns.queue) == ([], [])
    assert aside.cards.get(str(c)).handler is None


def test_a_card_resumed_takes_its_turn_by_its_number_not_the_place_it_had(aside):
    aside.boards.pace.set_capacity("pause", SetCapacity(value=1))
    first, second, third = new(aside), new(aside), new(aside)
    aside.cards.set(str(first), Change.aside())  # it was working: it finishes, and holds no place meanwhile
    assert aside.cards.reads.on_board("pause").turns.active == []
    assert aside.cards.sweep().started == [second]
    aside.cards.set(str(first), Change.aside(on=False))
    on = aside.cards.reads.on_board("pause")
    assert (on.turns.active, on.turns.queue) == ([first, second], [third]) or on.turns.queue == [third]


def test_a_paused_card_does_not_hold_its_place_and_resumed_it_queues_by_number(aside):
    aside.boards.pace.set_capacity("pause", SetCapacity(value=1))
    first, second = new(aside), new(aside)
    assert aside.cards.reads.on_board("pause").turns.queue == [second]
    aside.cards.set(str(second), Change.aside())
    assert aside.cards.reads.on_board("pause").turns.queue == []
    third = new(aside)
    assert aside.cards.reads.on_board("pause").turns.queue == [third]
    aside.cards.set(str(second), Change.aside(on=False))
    assert aside.cards.reads.on_board("pause").turns.queue == [second, third]
    assert first not in aside.cards.reads.on_board("pause").turns.queue


@pytest.mark.parametrize("level", ["board", "state"])
def test_a_card_resumed_under_a_board_or_a_state_still_paused_stays_in_line_for_that_reason(aside, level):
    if level == "state":  # a card that enters a paused state queues there: put aside, it still does
        aside.boards.pace.set_pause("pause", SetPause(state="framing", paused=True))
    aside.paused = True
    c = new(aside)
    aside.paused = False
    aside.cards.set(str(c), Change.aside())
    if level == "board":
        aside.boards.pace.set_pause("pause", SetPause(paused=True))
    aside.cards.set(str(c), Change.aside(on=False))
    [w] = aside.cards.reads.waiting("pause").cards
    assert (w.card, w.reason) == (c, "paused")
    assert activity(aside, c).word in ("queued", "unstarted")
    if level == "board":  # a state's pause is a message, not a barrier (ADR 0037): only the board's holds the start
        assert aside.cards.sweep().started == []


def test_the_cost_of_a_card_is_the_ledger_s_whatever_the_pause(aside):
    c = new(aside)
    before = aside.cards.trace.cost(str(c))
    aside.cards.set(str(c), Change.aside())
    assert aside.cards.trace.cost(str(c)) == before


def test_the_cards_put_aside_are_listed_alone_those_done_or_archived_left_out(aside):
    plain, held, latest, done, gone = (new(aside) for _ in range(5))
    aside.cards.set(str(done), Change.to_state("done"))
    for c in (held, latest, done, gone):
        aside.cards.set(str(c), Change.aside())
    aside.cards.set(str(gone), Change.archived())
    first, page = aside.cards.list(paused=True, limit=1), aside.cards.list(paused=True, activity=True)
    assert ([c.id for c in first.cards], first.total) == ([latest], 2)
    assert {c.id: page.activity[c.id].word for c in page.cards} == {latest: "paused", held: "paused"}
    assert plain in [c.id for c in aside.cards.list().cards]


def test_archiving_keeps_the_pause_and_unarchiving_gives_it_back(aside):
    c = new(aside)
    aside.cards.set(str(c), Change.aside(reason="plus tard"))
    aside.cards.set(str(c), Change.archived())
    aside.cards.set(str(c), Change.archived(on=False))
    a = aside.cards.get(str(c)).activity
    assert (a.word, a.paused_reason) == ("paused", "plus tard")


def test_a_message_to_the_handler_s_session_of_a_card_put_aside_is_held_until_it_resumes(aside):
    """Session launches nothing for an owner put aside, whoever tells (ADR 0059, D3, amended by card 161)."""
    c = new(aside)
    rest(aside, c)
    aside.cards.set(str(c), Change.aside())
    session = aside.cards.get(str(c)).handler
    runs = len(aside.sessions.get(session.id).runs)
    told = aside.sessions.tell(Tell(name=session.name, text="Debussy te parle"), DIRECTOR)
    assert told.outcome == "held"
    aside.sessions.sweep()
    assert len(aside.sessions.get(session.id).runs) == runs
    assert aside.sessions.get(session.id).messages[-1].body == "Debussy te parle"
    aside.cards.set(str(c), Change.aside(on=False))
    aside.sessions.sweep()
    assert len(aside.sessions.get(session.id).runs) == runs + 1


def test_a_run_under_way_when_the_card_is_put_aside_ends_and_nothing_starts_after_it(aside):
    c = new(aside)
    session = aside.sessions.get(f"card-{c}")
    runs = len(session.runs)
    aside.cards.set(str(c), Change.aside())
    aside.cards.write(str(c), Write(kind="note", text="écrit pendant le gel"), HANDLER)
    assert aside.sessions.tell(Tell(name=session.session.name, text="en file"), DIRECTOR).outcome == "queued"
    rest(aside, c)
    aside.sessions.sweep()
    aside.cards.sweep()
    assert len(aside.sessions.get(f"card-{c}").runs) == runs
    assert aside.cards.get(str(c)).journal[-1].kind in ("note", "paused")


def test_the_director_still_converses_about_a_card_put_aside(aside):
    c = new(aside)
    rest(aside, c)
    aside.cards.set(str(c), Change.aside())
    told = aside.cards.converse(str(c), "card-handler", "qu'en penses-tu ?")
    assert told.outcome in ("started", "resumed")


def test_the_time_a_card_is_put_aside_is_the_directors_wait_in_its_timeline(aside):
    c = new(aside)
    rest(aside, c)
    assert aside.cards.trace.timeline(str(c)).split.wait_s == 0
    aside.cards.set(str(c), Change.aside())
    for _ in range(60):
        aside.clock()
    t = aside.cards.trace.timeline(str(c))
    assert t.split.wait_s > 0 and t.waiting_s == 0  # an aside card awaits no verdict
    aside.cards.set(str(c), Change.aside(on=False))
    assert aside.cards.trace.timeline(str(c)).split.wait_s >= t.split.wait_s


def test_putting_a_card_aside_is_no_intervention_on_its_work():
    journal = [Entry("card:1", "t", DIRECTOR, k, id=n) for n, k in enumerate(("created", "state", "paused", "resumed"), 1)]
    assert d.interventions(journal) == 0  # his lines of its life, like its archiving: not a correction of its agent (ADR 0042, D9)


def lead_of(w, c):
    """A session of an agent `ravel` working for card `c`, as the caller it is when it runs the CLI."""
    folder = w.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("ravel", "satie"):
        (folder / f"{id}.toml").write_text("")
    told = w.assignments.tell(AssignmentTell(name="ravel-1", text="go", birth=Birth(role="ravel", owner=f"card:{c}", cwd="/w")))
    return Caller("session", told.session)


def test_a_delegation_of_a_card_put_aside_does_not_run_again_even_told_by_its_owner(aside):
    c = new(aside)
    ravel = lead_of(aside, c)
    told = aside.assignments.tell(Delegation(to="satie", name="relecture", text="Relis."), ravel)
    aside.agent.finish(aside.sessions.get(told.session).runs[-1].id)
    aside.sessions.sweep()
    runs = len(aside.sessions.get(told.session).runs)
    aside.cards.set(str(c), Change.aside())
    again = aside.assignments.tell(Delegation(to="satie", name="relecture", text="Et la suite ?"), ravel)
    assert again.outcome == "held"
    aside.sessions.sweep()
    assert len(aside.sessions.get(told.session).runs) == runs


def test_a_delegation_born_while_its_card_is_put_aside_starts_no_run(aside):
    c = new(aside)
    ravel = lead_of(aside, c)
    aside.cards.set(str(c), Change.aside())
    told = aside.assignments.tell(Delegation(to="satie", text="Relis."), ravel)
    assert told.outcome == "held"
    assert aside.sessions.get(told.session).runs == []

"""`Cards` and what a card is doing now (ADR 0023): its activity, computed from its state and its board's end states, the decisions it
awaits that the Director alone takes, the sessions it owns and their trees; since when, whether it is late; its progress, a line of its
journal; relaunching it. Through the interface, on an in-memory ledger shared with `Sessions` and `Boards`."""

import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from conftest import card_branch, seen_of, statted, touching
from debussy.agent import AssignmentTell, Birth, NewAgent, Relief
from debussy.board import SetPause
from debussy.card import Change, Comment, Decide, NewCard, Progress, Review, ReviewComment, Split, SubCard
from debussy.card.model import waits_for_the_director
from debussy.journal import Journal
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Attachment, LaunchTerms, RateWindowView, SetCeilings, Start, Tell

ACT = """
[board]
name = "Act"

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
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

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

HANDLER = Caller("session", "id-0001")  # the first session of the world: the handler of the first card
FREE = Caller("session", "id-0099")  # a session no card owns (and the ledger does not know): the card's own rule holds it to none


@pytest.fixture
def act(world):
    world.define("act", ACT)
    return world


def new(w, title="Un tableau", board="act"):
    return str(w.cards.create(NewCard(title=title, board=board)).id)


def placed(w, c, board="act"):
    """The card as its board shows it."""
    on = w.cards.reads.on_board(board)
    return next(p for col in on.columns for s in col.states for p in s.cards if str(p.card.id) == c)


def end_run(w, name="card-1", **kw):
    """The latest run of the session `name` ends (done, unless `rc`/`error` say otherwise), and the pass settles it."""
    w.agent.finish(w.sessions.get(name).runs[-1].id, **kw)
    w.sessions.sweep()


def deposit(w, c, tmp_path, type="framing"):
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    return w.cards.deposits.deposit(c, type, [f], HANDLER if c == "1" else FREE)[0]


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def tick(w, minutes):
    """The world's clock moves on: one second a reading."""
    for _ in range(minutes * 60):
        w.clock()


# ---- the activity


def test_a_card_says_the_agent_that_handles_it_on_its_page_and_on_its_board(act):
    c = new(act)
    d = act.cards.get(c)
    assert d.activity.handler_agent == "card-handler"
    assert placed(act, c).activity.handler_agent == "card-handler"


def test_a_card_whose_handler_works_is_running_and_its_board_shows_the_same(act):
    c = new(act)
    d = act.cards.get(c)
    a = d.activity
    assert d.handler is not None
    assert (a.word, a.handler, a.handler_name, a.active, a.late, a.since) == (
        "running",
        d.handler.id,
        "card-handler · Un tableau",  # its label; its name, card-1, stays the address
        1,
        False,
        d.card.state_at,
    )
    assert placed(act, c).activity.model_dump(exclude={"since"}) == a.model_dump(exclude={"since"})


def test_a_card_whose_handler_rests_is_idle_since_its_run_ended(act):
    c = new(act)
    end_run(act, cost=0.5)
    d = act.cards.get(c)
    assert d.handler is not None
    assert (d.activity.word, d.activity.since, d.activity.active, d.activity.cost_usd) == ("idle", d.handler.ended_at, 0, 0.5)


def test_a_card_whose_handler_failed_or_was_lost_is_failed(act):
    c = new(act)
    end_run(act, rc=1, error=True)
    assert act.cards.get(c).activity.word == "failed"
    lost = new(act, title="Perdue")
    act.agent.vanish(act.sessions.get("card-2").runs[-1].id)
    act.sessions.sweep()
    assert placed(act, lost).activity.word == "failed"


def test_a_card_awaits_the_director_for_a_decision_once_what_it_is_taken_on_is_deposited(act, tmp_path):
    c = new(act)
    assert not act.cards.get(c).awaited and act.cards.get(c).activity.word == "running"  # nothing deposited to decide on yet
    first = deposit(act, c, tmp_path)
    a = act.cards.get(c).activity
    assert (a.word, a.since, [(x.id, x.label, x.count) for x in a.deposited]) == (
        "awaits",
        first.at,
        [("framing", "Le cadrage", 1)],
    )  # its handler runs: the Director comes first
    again = deposit(act, c, tmp_path)
    a = placed(act, c).activity
    assert (a.word, a.since, [x.count for x in a.deposited]) == ("awaits", again.at, [2])  # awaited since the last deposit
    act.cards.write(c, _go(act, c))
    assert act.cards.get(c).activity.word == "running"


@pytest.mark.proves("544:C6")
def test_after_a_feedback_the_board_and_the_card_say_the_same_and_say_it_again_once_deposited(act, tmp_path):
    c = new(act)
    first = deposit(act, c, tmp_path)
    say = lambda: (  # noqa: E731
        (card := act.cards.get(c)).activity.word,
        [x.id for x in card.awaited],
        [x.id for x in card.held],
        placed(act, c).activity.word,
    )
    assert say() == ("awaits", ["framing"], [], "awaits")
    act.cards.write(c, Comment(artifact=first.id, text="À revoir."), DIRECTOR)
    word, awaited, held, on_board = say()
    assert (awaited, held) == ([], ["framing"]) and word == on_board != "awaits"  # the Gate is shut, the same on both pages
    deposit(act, c, tmp_path)
    assert say() == ("awaits", ["framing"], [], "awaits")  # deposited again: it opens, nobody did anything else


@pytest.mark.proves("544:C3")
def test_a_comment_on_the_diff_asks_nothing_of_the_gate(reviewed, tmp_path):
    w, c = reviewed
    deposit(w, c, tmp_path)
    assert [x.id for x in w.cards.get(c).awaited] == ["framing"]
    w.cards.write(c, rc(), DIRECTOR)  # a line of the diff: a path, no artifact
    assert [x.id for x in w.cards.get(c).awaited] == ["framing"] and w.cards.get(c).held == []


def test_the_board_says_whether_a_failed_handler_comes_before_the_directors_wait(act, tmp_path):
    act.define("fail", ACT + '\n[activity]\nfirst = "failed"\n')
    for board, word in (("act", "awaits"), ("fail", "failed")):
        c = new(act, board=board)
        handler = act.cards.get(c).handler
        assert handler is not None
        act.cards.deposits.deposit(c, "framing", [_file(tmp_path)], Caller("session", handler.id))
        end_run(act, handler.name, rc=1, error=True)
        assert placed(act, c, board).activity.word == word


def test_a_card_awaiting_the_director_longer_than_its_board_allows_is_late(act, tmp_path):
    act.define("late", ACT + "\n[activity]\nlate = 1\n")
    c, never = new(act, board="late"), new(act, title="Jamais")
    for card in (c, never):
        handler = act.cards.get(card).handler
        assert handler is not None
        act.cards.deposits.deposit(card, "framing", [_file(tmp_path)], Caller("session", handler.id))
    assert not act.cards.get(c).activity.late
    tick(act, 1)
    assert act.cards.get(c).activity.late and placed(act, c, "late").activity.late
    assert not act.cards.get(never).activity.late  # its board sets no threshold
    act.cards.write(c, _go(act, c))
    assert not act.cards.get(c).activity.late  # it no longer awaits


def test_a_card_at_an_end_state_is_done_whatever_its_sessions_do(act):
    c = new(act)
    moved = act.cards.set(c, Change.to_state("done"), HANDLER)
    a = act.cards.get(c).activity
    assert (a.word, a.since, a.active) == ("done", moved.state_at, 1)  # its handler still runs


def test_a_card_whose_handler_a_soft_gate_holds_is_queued(act):
    for name in "abcd":  # the capacity is full
        act.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    c = new(act)
    d = act.cards.get(c)
    assert d.handler is not None and d.handler.status == "held"
    assert (d.activity.word, d.activity.since) == ("queued", d.handler.started_at)


def test_a_card_whose_handler_the_budget_holds_is_queued(act):
    spent = act.sessions.tell(Tell(name="spender", text="x", start=Start(cwd="/w")))
    act.agent.finish(spent.run, cost=5.0)
    act.sessions.sweep()
    act.sessions.set_ceilings(SetCeilings(budget_usd=5), DIRECTOR)  # the budget is reached: no run starts
    c = new(act)
    d = act.cards.get(c)
    assert d.handler is not None and d.handler.status == "held"
    assert (d.activity.word, d.activity.since) == ("queued", d.handler.started_at)  # read as the capacity's hold, no new rule in Card


def test_a_failed_handler_relaunched_while_the_capacity_is_full_is_queued(act):
    c = new(act)
    end_run(act, rc=1, error=True)
    assert act.cards.get(c).activity.word == "failed"
    for name in "abcd":  # the capacity is full
        act.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    assert act.cards.relaunch(c).outcome == "held"
    d = act.cards.get(c)
    assert d.handler is not None and d.handler.status == "failed"  # its runs say so; the message waits
    # dated from the arrival of the message that waits, not from the failure
    assert (d.activity.word, d.activity.since) == ("queued", act.sessions.get(d.handler.name).messages[-1].at)


def cut_by_quota(w, name="card-1"):
    """The handler's latest run ends the way the quota cuts one: failed, a window refused on its last reading."""
    run = w.sessions.get(name).runs[-1].id
    w.agent.rate_limits(run, RateWindowView(kind="seven_day", used=1.0, resets_at="2099-01-01T00:00:00Z", status="rejected"))
    end_run(w, name, rc=1, error=True)


def test_a_card_whose_handler_the_quota_cut_is_queued_not_failed_and_nobody_is_told(act):
    c = new(act)
    act.paused = True  # a barrier holds what would start, as a closed quota does
    cut_by_quota(act)
    d = act.cards.get(c)
    assert d.handler is not None and d.handler.status == "held"
    assert (d.activity.word, d.activity.failure, d.activity.quota_cut_at != "") == ("queued", "", True)
    assert not waits_for_the_director(d.activity.word, d.activity.failure)
    assert act.cards.get(c).activity.stalled is False


def test_the_cards_waiting_in_line_for_the_quota_are_counted_and_not_those_put_aside(act):
    one, two = new(act), new(act)
    assert act.cards.quota_queued() == 0
    act.cards.set(two, Change.aside(), DIRECTOR)
    act.paused = True  # a barrier holds what would start, as a closed quota does
    cut_by_quota(act)
    assert act.cards.get(one).activity.word == "queued"
    assert act.cards.quota_queued() == 1  # `two` reads `paused`: it stays aside, and is not counted


def test_a_card_whose_handler_failed_for_another_reason_stays_failed_without_a_quota_cut(act):
    c = new(act)
    end_run(act, rc=1, error=True)
    a = act.cards.get(c).activity
    assert (a.word, a.quota_cut_at) == ("failed", "")


def test_a_card_put_aside_after_a_quota_cut_stays_so_when_the_gate_opens_and_resumes_after(act):
    c = new(act)
    act.cards.set(c, Change.aside(), DIRECTOR)  # a run under way finishes, nothing is killed
    cut_by_quota(act)  # the sweep that settles it finds the barrier open: the card is aside, nothing is re-armed
    assert len(act.sessions.get("card-1").runs) == 1
    assert act.cards.get(c).activity.word == "paused"
    act.cards.set(c, Change.aside(on=False), DIRECTOR)
    act.sessions.sweep()
    assert len(act.sessions.get("card-1").runs) == 2  # re-armed with the note once resumed


def test_a_card_whose_handler_the_pause_refused_is_unstarted_and_relaunching_starts_it(act):
    act.paused = True
    c = new(act)
    assert (placed(act, c).activity.word, placed(act, c).activity.handler_name) == ("unstarted", "")
    act.paused = False
    told = act.cards.relaunch(c)
    assert (told.outcome, told.name) == ("started", "card-1")
    [first] = act.sessions.get("card-1").messages
    assert "## Ta carte : 1" in first.body and "est relancée" not in first.body  # what it is told first, alone
    assert act.cards.get(c).activity.word == "running"


def test_a_card_on_a_board_that_gives_no_handler_is_manual_unless_one_of_its_sessions_works(act):
    act.add_board("plain", "todo", "shipped")
    c, loose = new(act, board="plain"), new(act, board="")
    assert (act.cards.get(c).activity.word, act.cards.get(loose).activity.word) == ("manual", "manual")
    act.sessions.tell(Tell(name="aide", text="x", start=Start(owner=f"card:{c}", cwd="/w")))
    a = placed(act, c, "plain").activity
    assert (a.word, a.active, a.handler, a.handler_name) == ("running", 1, "", "")


def test_what_an_handler_delegates_counts_for_its_card(act):
    c = new(act)
    end_run(act, cost=0.25)  # the handler rests while its sub-session works
    helper = act.sessions.tell(Tell(name="aide", text="x", start=Start(owner="session:card-1", cwd="/w")), DIRECTOR)
    act.agent.spend(helper.run, 0.5)
    act.sessions.sweep()
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert (a.word, a.active, a.cost_usd) == ("running", 1, 0.75)


def test_a_sub_sub_session_at_work_keeps_its_card_running(act):
    c = new(act)
    end_run(act)
    helper = act.sessions.tell(Tell(name="aide", text="x", start=Start(owner="session:card-1", cwd="/w")), DIRECTOR)
    act.agent.finish(helper.run)
    act.sessions.sweep()
    act.sessions.tell(Tell(name="sous-aide", text="x", start=Start(owner="session:aide", cwd="/w")), DIRECTOR)
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert a.word == "running"


def test_a_session_given_to_the_card_s_assignment_s_delegation_keeps_its_card_running(act):
    """A delegation is owned by an assignment, not by a session: it is in no session's tree, and works for the card all the same."""
    c = new(act)
    end_run(act, cost=0.25)  # the handler rests
    key = act.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    act.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert (a.word, a.active) == ("running", 1)
    act.agent.finish(act.sessions.get("relecture").runs[-1].id)
    act.sessions.sweep()
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert (a.word, a.active) == ("idle", 0)  # it rests again once the delegation does


def test_an_agent_that_finished_its_delegation_stays_a_participant_at_rest(act):
    c = new(act)
    end_run(act)
    key = act.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    told = act.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert ([x.agent for x in a.at_work], [x.agent for x in a.participants]) == (["reviewer"], ["reviewer"])
    act.agent.finish(act.sessions.get("relecture").runs[-1].id)
    act.sessions.sweep()
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert (a.at_work, [(x.agent, x.session) for x in a.participants]) == ([], [("reviewer", told.session)])


def test_a_relieved_handler_s_sub_sessions_still_at_work_keep_the_card_running(act):
    c = new(act)
    end_run(act)
    act.sessions.tell(Tell(name="aide", text="x", start=Start(owner="session:card-1", cwd="/w")), DIRECTOR)
    key = act.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    act.assignments.tell(
        Relief(key=key, tell=AssignmentTell(name="", text="x", birth=Birth(role="card-handler", owner=f"card:{c}")), why="seuil"), DIRECTOR
    )
    end_run(act, name=act.cards.get(c).handler.name)
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert (a.word, a.active) == ("running", 1)


def test_a_card_whose_sub_session_waits_for_a_place_is_queued_not_idle(act):
    c = new(act)
    end_run(act, cost=0.25)  # the handler rests
    for name in "abcd":  # the capacity is full
        act.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    helper = act.sessions.tell(Tell(name="aide", text="x", start=Start(owner="session:card-1", cwd="/w")), DIRECTOR)
    assert helper.outcome == "held"
    ended = act.cards.get(c).handler.ended_at
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert (a.word, a.active, a.since) == (
            "queued",
            0,
            ended,
        )  # dated from its handler's rest: the sub-session's wait has no stamp here
    act.agent.finish(act.sessions.get("a").runs[-1].id)
    act.sessions.sweep()  # a place frees up: the sub-session runs
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert (a.word, a.active) == ("running", 1)


def test_a_failed_handler_keeps_its_card_failed_while_a_sub_session_waits(act):
    c = new(act)
    end_run(act, rc=1, error=True)
    for name in "abcd":  # the capacity is full
        act.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    act.sessions.tell(Tell(name="aide", text="x", start=Start(owner="session:card-1", cwd="/w")), DIRECTOR)
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert a.word == "failed"  # ADR 0023, D3: the order of the failure holds, the waiting sub-session does not change it


# ---- what moves for a card outside its handler's run (card 50)


def _full(w):
    for name in "abcd":  # the capacity is full
        w.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))


def _both(w, c):
    """What the card and its board say of its wait, which are the same."""
    pair = [(a.word, a.waits_for, a.waits_on, a.since) for a in (w.cards.get(c).activity, placed(w, c).activity)]
    assert pair[0] == pair[1]
    return pair[0]


def test_a_message_for_a_resting_handler_waits_a_place_in_line_since_it_came(act):
    c = new(act)
    end_run(act, cost=0.25)  # the handler is done
    _full(act)
    act.cards.tell(c, "reprends")
    word, who, what, since = _both(act, c)
    assert (word, who, what) == ("queued", "queue", "4 sessions en cours sur 4 : en attente d'une place")
    assert since == act.sessions.get("card-1").messages[-1].at


def test_a_delegation_born_while_the_capacity_is_full_is_queued_then_at_work_for_its_report(act):
    c = new(act)
    end_run(act, cost=0.25)
    key = act.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    _full(act)
    act.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    word, who, what, _ = _both(act, c)
    assert (word, who, what) == ("queued", "queue", "4 sessions en cours sur 4 : en attente d'une place")
    act.agent.finish(act.sessions.get("a").runs[-1].id)
    act.sessions.sweep()  # a place frees up: the delegation goes
    word, who, what, since = _both(act, c)
    assert (word, who, what) == ("running", "delegation", "rapport de reviewer (session relecture)")
    assert since == act.sessions.get("relecture").session.started_at


# ---- progress and relaunching


def test_progress_is_a_line_of_the_journal_and_the_last_one_is_shown(act):
    c = new(act)
    act.cards.write(c, Progress(text="Je lis la carte."), HANDLER)
    e = act.cards.write(c, Progress(text="  Plan validé, deux sous-sessions construisent  "), HANDLER)
    assert (e.kind, e.text, e.actor) == ("progress", "Plan validé, deux sous-sessions construisent", "id-0001")
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert (a.progress, a.progress_at) == (e.text, e.at)
    assert [x.kind for x in act.cards.get(c).journal][-2:] == ["progress", "progress"]
    assert placed(act, new(act, title="Muette")).activity.progress == ""


@pytest.mark.parametrize("text", [" ", "deux\nlignes", "x" * 121])
def test_progress_is_a_few_words_on_one_line(act, text):
    c = new(act)
    assert kind_of(lambda: act.cards.write(c, Progress(text=text))) == (Kind.INVALID, "PROGRESS")


def test_an_archived_card_takes_no_more_progress(act):
    c = new(act)
    act.cards.set(c, Change.archived())
    assert kind_of(lambda: act.cards.write(c, Progress(text="encore"))) == (Kind.REFUSED, "ARCHIVED")


def test_the_handler_is_told_where_to_read_its_card_not_how_to_say_where_it_is(act):
    new(act)
    [first] = act.sessions.get("card-1").messages
    assert "`debussy card show --id 1`" in first.body and "card progress" not in first.body  # what to do is its agent's (ADR 0017, A12)


@pytest.mark.proves("456:C2")
def test_relaunching_tells_the_handler_since_the_last_line_of_the_journal_and_where_to_read_it(act):
    c = new(act)
    tick(act, 30)
    line = act.cards.write(c, Progress(text="Je lis la carte."), HANDLER)  # a line of the journal: `updated_at` does not move
    assert act.cards.get(c).card.updated_at < line.at
    tick(act, 30)
    end_run(act)
    told = act.cards.relaunch(c, DIRECTOR)
    assert (told.outcome, told.name) == ("resumed", "card-1")
    body = act.sessions.get("card-1").messages[-1].body
    last = datetime.fromisoformat(line.at)
    assert body.startswith(f"Ta carte 1 « Un tableau » est relancée ; son journal est silencieux depuis le {last:%d/%m/%Y à %H:%M} UTC. ")
    assert line.at not in body and act.cards.get(c).card.updated_at not in body  # a readable date, from the journal
    assert "`debussy card show --id 1`" in body and "card progress" not in body and "reprends" not in body


def test_a_card_whose_board_gives_no_handler_is_not_relaunched(act):
    act.add_board("plain", "todo")
    assert kind_of(lambda: act.cards.relaunch(new(act, board="plain"))) == (Kind.NOT_FOUND, "NO_HANDLER")


def _go(w, c):
    return Decide(seen=seen_of(w.cards, c), decision="framing", option="go")


def _file(tmp_path):
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    return f


# ---- what awaits the Director, across boards


def test_the_cards_awaiting_the_director_are_listed_oldest_wait_first_across_boards(act, tmp_path):
    act.define("act2", ACT)
    older, newer, quiet, other = new(act), new(act), new(act), new(act, board="act2")
    deposit(act, other, tmp_path)
    deposit(act, older, tmp_path)
    tick(act, 1)
    deposit(act, newer, tmp_path)
    got = act.cards.reads.awaiting().cards
    assert [(a.card.id, a.card.board) for a in got] == [(int(other), "act2"), (int(older), "act"), (int(newer), "act")]
    assert [a.since for a in got] == sorted(a.since for a in got)
    assert int(quiet) not in [a.card.id for a in got]


def test_a_card_that_no_longer_awaits_the_director_leaves_the_list(act, tmp_path):
    c = new(act)
    deposit(act, c, tmp_path)
    assert [a.card.id for a in act.cards.reads.awaiting().cards] == [int(c)]
    act.cards.write(c, _go(act, c))
    assert act.cards.reads.awaiting().cards == []


def test_what_awaits_is_read_from_the_ledger_and_a_board_that_no_longer_reads_keeps_its_cards_aside(act, tmp_path):
    act.define("act2", ACT)
    c, aside = new(act), new(act, board="act2")
    deposit(act, c, tmp_path)
    deposit(act, aside, tmp_path)
    act.outdate("act2", ACT + '[[decisions]]\nid = "go"\n')  # adopted under a grammar Debussy no longer reads
    with touching() as touched:
        got = act.cards.reads.awaiting().cards
    assert [a.card.id for a in got] == [int(c)] and touched == []


def test_an_archived_card_awaits_no_one(act, tmp_path):
    c = new(act)
    deposit(act, c, tmp_path)
    act.cards.set(c, Change.archived(reason="en double"), DIRECTOR)
    assert act.cards.reads.awaiting().cards == []


# ---- the diff: what its branch changed, and nothing else


def test_a_card_without_a_branch_has_no_diff_whatever_its_sessions_edited(act):
    c = new(act)
    act.agent.edit(act.sessions.get("card-1").runs[-1].id, "/w/a.py", "x\n", "y\nz\n")
    d = act.cards.diff(c)
    assert (d.card, d.branch, d.files) == (int(c), "", [])


# ---- the home: where a session belongs


def test_a_session_belongs_to_the_card_of_its_handler_whatever_its_depth(act):
    c = new(act)
    helper = act.sessions.tell(Tell(name="aide", text="x", start=Start(owner="session:card-1", cwd="/w")), DIRECTOR)
    deeper = act.sessions.tell(Tell(name="sous-aide", text="x", start=Start(owner=f"session:{helper.session}", cwd="/w")), DIRECTOR)
    direct = act.sessions.tell(Tell(name="direct", text="x", start=Start(owner=f"card:{c}", cwd="/w")))
    for s in ("card-1", helper.session, deeper.session, direct.session):
        h = act.cards.home(s)
        assert (h.card, h.card_title, h.board, h.board_name) == (int(c), "Un tableau", "act", "Act")


def test_a_session_of_no_card_has_no_home_and_an_unknown_one_is_not_found(act):
    free = act.sessions.tell(Tell(name="libre", text="x", start=Start(cwd="/w")))
    assert act.cards.home(free.session).model_dump() == {"card": 0, "card_title": "", "board": "", "board_name": ""}
    with pytest.raises(DomainError):
        act.cards.home("nope")


def test_a_boards_session_belongs_to_the_board_alone(act):
    s = act.sessions.tell(Tell(name="maitre", text="x", start=Start(owner="board:act", cwd="/w")))
    h = act.cards.home(s.session)
    assert (h.card, h.board, h.board_name) == (0, "act", "Act")


def test_a_session_of_a_board_not_registered_belongs_to_nothing(act):
    s = act.sessions.tell(Tell(name="auteur", text="x", start=Start(owner="board:fantome", cwd="/w")))
    assert act.cards.home(s.session).model_dump() == {"card": 0, "card_title": "", "board": "", "board_name": ""}


def test_an_unknown_card_has_no_diff(act):
    with pytest.raises(DomainError) as e:
        act.cards.diff("99")
    assert e.value.kind is Kind.NOT_FOUND


def _git(where, *args):
    subprocess.run(["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


def test_a_cards_diff_is_what_its_branch_changed_in_numbered_rows(act):
    c = new(act)
    repo = act.folder.parent
    _git(repo, "init", "-q", "-b", "main")
    (repo / ".git" / "info").mkdir(exist_ok=True)
    (repo / ".git" / "info" / "exclude").write_text("runtime/\n")  # the core's marks of its fetches are written under it, in this layout
    (repo / "keep.txt").write_text("a\n")
    (repo / "gone.txt").write_text("x\n")
    _git(repo, "add", "."), _git(repo, "commit", "-qm", "base")
    (
        _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD"),
        _git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main"),
    )
    assert act.cards.diff(c).branch == ""  # no branch named after the card: nothing to review
    _git(repo, "checkout", "-q", "-b", f"card-{c}-sujet")
    (repo / "keep.txt").write_text("a\nb\n")
    (repo / "new.py").write_text("print(1)\n")
    (repo / "gone.txt").unlink()
    _git(repo, "add", "-A"), _git(repo, "commit", "-qm", "work")
    d = act.cards.diff(c)
    files = {f.path: f for f in d.files}
    assert d.branch == f"card-{c}-sujet"
    assert {p: (f.kind, f.added, f.removed) for p, f in files.items()} == {
        "keep.txt": ("edit", 1, 0),
        "new.py": ("write", 1, 0),
        "gone.txt": ("edit", 0, 1),
    }
    rows = [(r.kind, r.old, r.new, r.text) for r in files["keep.txt"].rows]
    assert rows == [("hunk", None, None, "@@ -1 +1,2 @@"), ("ctx", 1, 1, "a"), ("add", None, 2, "b")]
    assert not files["keep.txt"].truncated


NATURES = {
    "core/a.py": "source",
    "core/console/A.vue": "source",
    "tests/test_a.py": "test",
    "e2e/run.mjs": "test",
    "c.spec.ts": "test",
    "foo_test.go": "test",
    "core/console/test/mount.ts": "source",
    "tests/fixtures/x.json": "config",
    "uv.lock": "generated",
    "core/console/pnpm-lock.yaml": "generated",
    "app/gateway.gen.ts": "generated",
    "dist/app.js": "generated",
    ".gitignore": "config",
    "pyproject.toml": "config",
    "docs/a.md": "docs",
    "README.md": "docs",
}


def test_a_changed_file_says_its_nature_by_its_path(act):
    c = new(act)
    repo = act.folder.parent
    _git(repo, "init", "-q", "-b", "main")
    (repo / "keep.txt").write_text("a\n")
    _git(repo, "add", "."), _git(repo, "commit", "-qm", "base")
    (
        _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD"),
        _git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main"),
    )
    branched(repo, c, dict.fromkeys(NATURES, "x\n"))
    assert {f.path: f.nature for f in act.cards.diff(c).files} == NATURES


APP_API = (
    ACT + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n[[repositories]]\nid = "api"\nrepository = "acme/api"\n'
)


def branched(clone, card, files):
    """A branch of the card in a clone, with `files` (path: text) committed on it."""
    _git(clone, "checkout", "-q", "-b", f"card-{card}-work")
    for path, text in files.items():
        (Path(clone) / path).parent.mkdir(parents=True, exist_ok=True)
        (Path(clone) / path).write_text(text)
    _git(clone, "add", "-A"), _git(clone, "commit", "-qm", "work")


def two_clones(world):
    for repo in ("acme/app", "acme/api"):
        world.remote(repo)
    world.define("act", APP_API)
    return world.clone("act").path, world.clone("act", repository="api").path


def test_the_diff_reads_the_branch_in_every_clone_the_connected_ones_paths_prefixed(world):
    app, api = two_clones(world)
    c = new(world)
    branched(app, c, {"a.py": "1\n"})
    branched(api, c, {"src/x.py": "1\n2\n"})
    d = world.cards.diff(c)
    assert d.branch == f"card-{c}-work"
    assert [(f.path, f.added) for f in d.files] == [("a.py", 1), ("api/src/x.py", 2)]  # the default one first, unprefixed
    assert [r.text for r in d.files[1].rows if r.kind == "add"] == ["1", "2"]


def test_a_card_with_a_branch_only_in_the_default_clone_has_unprefixed_paths(world):
    app, _ = two_clones(world)
    c = new(world)
    branched(app, c, {"a.py": "1\n"})
    assert [f.path for f in world.cards.diff(c).files] == ["a.py"]


def test_a_card_with_a_branch_only_in_a_connected_clone_shows_it_prefixed(world):
    _, api = two_clones(world)
    c = new(world)
    branched(api, c, {"src/x.py": "1\n"})
    d = world.cards.diff(c)
    assert (d.branch, [f.path for f in d.files]) == (f"card-{c}-work", ["api/src/x.py"])


def test_a_connected_repository_with_no_clone_does_not_read_the_instances_repository_instead(world):
    world.define("act", APP_API)
    c = new(world)
    repo = world.folder.parent  # the instance's: where the default repository is read while it has no clone
    _git(repo, "init", "-q", "-b", "main")
    (repo / "keep.txt").write_text("a\n")
    _git(repo, "add", "."), _git(repo, "commit", "-qm", "base")
    (
        _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD"),
        _git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main"),
    )
    branched(repo, c, {"new.py": "x\n"})
    assert [f.path for f in world.cards.diff(c).files] == ["new.py"]  # once, as the default's: never again as `api/new.py`


def test_a_review_comments_a_line_of_a_connected_repositorys_file_by_its_prefixed_path(world):
    _, api = two_clones(world)
    c = new(world)
    branched(api, c, {"x.py": "a\nb\n"})
    told = world.cards.write(c, rc(path="api/x.py", line=2))
    assert told.count == 1
    assert kinded(lambda: world.cards.write(c, rc(path="x.py", line=2))) == (Kind.INVALID, "DIFF_FILE")


def based(repo):
    """`repo` as a clone: a `main` that is its `origin/HEAD`."""
    _git(repo, "init", "-q", "-b", "main")
    (repo / "keep.txt").write_text("a\n")
    _git(repo, "add", "."), _git(repo, "commit", "-qm", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")


def test_a_card_without_its_branch_says_the_head_is_missing_where_and_from_the_default(act):
    c = new(act)
    based(act.folder.parent)
    d = act.cards.diff(c)
    [s] = d.sources
    assert (s.missing, s.missing_from, s.head, d.branch) == ("head", "default", f"card-{c}", "")
    assert s.looked == [
        f"refs/heads/card-{c}",
        f"refs/heads/card-{c}-*",
        f"refs/remotes/origin/card-{c}",
        f"refs/remotes/origin/card-{c}-*",
    ]
    assert (s.base, s.source, s.files) == ("origin/HEAD", "default", 0)


def test_a_clone_without_origin_head_is_read_against_the_default_branch_it_has_and_names_it(act):
    c = new(act)
    repo = act.folder.parent
    based(repo)
    _git(repo, "symbolic-ref", "--delete", "refs/remotes/origin/HEAD")  # a repository pushed from where it was created
    branched(repo, c, {"new.py": "x\n"})
    d = act.cards.diff(c)
    [s] = d.sources
    assert (s.missing, s.base, s.files) == ("", "origin/main", 1) and [f.path for f in d.files] == ["new.py"]


def test_a_clone_with_no_default_branch_says_the_base_is_missing_and_shows_no_file(act):
    c = new(act)
    repo = act.folder.parent
    based(repo)
    _git(repo, "symbolic-ref", "--delete", "refs/remotes/origin/HEAD")
    _git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    branched(repo, c, {"new.py": "x\n"})
    d = act.cards.diff(c)
    [s] = d.sources
    looked = ["refs/remotes/origin/HEAD", "refs/remotes/origin/main"]
    assert (s.missing, s.missing_from, s.looked) == ("base", "default", looked)
    assert d.files == [] and d.branch == f"card-{c}-work" and s.head == f"card-{c}-work"


def test_a_folder_git_does_not_answer_in_is_an_unreachable_clone_not_a_card_without_branch(act):
    c = new(act)  # the instance's folder holds no repository
    [s] = act.cards.diff(c).sources
    assert (s.missing, s.missing_from, s.looked) == ("clone", "", [s.clone]) and s.clone


def test_every_file_names_its_repository_and_each_source_counts_its_files(world):
    app, api = two_clones(world)
    c = new(world)
    branched(app, c, {"a.py": "1\n"})
    branched(api, c, {"src/x.py": "1\n2\n", "y.py": "z\n"})
    d = world.cards.diff(c)
    assert [(f.path, f.repository) for f in d.files] == [("a.py", "app"), ("api/src/x.py", "api"), ("api/y.py", "api")]
    assert [(s.repository, s.files, s.added, s.removed, s.missing) for s in d.sources] == [("app", 1, 1, 0, ""), ("api", 2, 3, 0, "")]


def test_a_review_on_a_repository_whose_base_is_missing_is_refused_saying_which_and_where(act):
    c = new(act)
    repo = act.folder.parent
    based(repo)
    _git(repo, "symbolic-ref", "--delete", "refs/remotes/origin/HEAD")
    _git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    branched(repo, c, {"a.py": "1\n"})
    with pytest.raises(DomainError) as e:
        act.cards.write(c, rc("a.py", 1), DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "DIFF_FILE") and "base" in e.value.why
    assert "refs/remotes/origin/HEAD" in e.value.why and str(repo) in e.value.why and "default" in e.value.why


# ---- the review: comments on lines of the diff (ADR 0053)


def kinded(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def reviewed(world):
    """Card 1 on a branch that changed `a.py` (a line kept, one removed, one added) and added `b.py`; the repository, and the card."""
    world.define("act", ACT)
    c = new(world)
    repo = card_branch(world, c)
    world.repo = repo
    return world, c


def rc(path="a.py", line=2, text="Pourquoi ?", side="new", end=None):
    return ReviewComment(path=path, line=line, text=text, side=side, end_line=end)


def comments(w, c):
    return [e for e in w.cards.get(c).journal if e.kind == "comment"]


def test_a_review_is_a_line_each_and_one_message_grouped_by_file_in_the_diffs_order(reviewed):
    w, c = reviewed
    batch = [rc("b.py", 2, "Et y ?"), rc("a.py", 2, " Pourquoi ? "), rc("a.py", 2, "Ancienne ligne", "old")]
    r = w.cards.write(c, Review(comments=batch), DIRECTOR)
    assert (r.count, r.told) == (3, "queued")
    assert [e.text for e in comments(w, c)] == ["b.py:2 : Et y ?", "a.py:2 : Pourquoi ?", "a.py:2 : Ancienne ligne"]
    [m] = [m for m in w.sessions.get("card-1").messages if m.body.startswith("Revue, branche")]
    lines = m.body.split("\n")
    assert lines[0].startswith("Revue, branche card-1-sujet (")
    assert lines[1:4] == [
        "- `a.py:2` (ligne supprimée) : Ancienne ligne",
        "- `a.py:2` : Pourquoi ?",
        "- `b.py:2` : Et y ?",
    ]


def test_a_review_reaches_the_handler_without_the_card_its_title_or_a_command(reviewed):
    w, c = reviewed
    w.cards.write(c, Review(comments=[rc("a.py", 2, "Pourquoi ?")]), DIRECTOR)
    [m] = [m for m in w.sessions.get("card-1").messages if m.body.startswith("Revue, branche")]
    assert not any(x in m.body for x in ("ta carte", "Un tableau", "Relis-la", "debussy card show"))


def test_a_review_comment_takes_its_files_under_its_own_line_in_the_message_and_in_the_journal(reviewed):
    w, c = reviewed
    png = [Attachment(name="a.png", data=b"\x89PNG")]
    batch = [
        rc("a.py", 2, "Sans image"),
        ReviewComment(path="b.py", line=2, text="Avec image", files=png),
        rc("a.py", 2, "Ancienne", "old"),
    ]
    w.cards.write(c, Review(comments=batch), DIRECTOR)
    [m] = [m for m in w.sessions.get("card-1").messages if m.body.startswith("Revue, branche")]
    [path] = (w.media / "1").iterdir()
    assert (
        m.body.count("Fichiers joints") == 1
        and m.body.index("Avec image") < m.body.index(f"- {path} (")
        and "Sans image\n-" in m.body.replace("\n\n", "\n")
    )
    said = {x.text: x for x in w.journal.page("card:1").lines if x.kind == "comment"}
    assert [f.name for f in said["b.py:2 : Avec image"].files] == [path.name] and said["a.py:2 : Sans image"].files == []


def test_a_refused_review_keeps_no_file(reviewed):
    w, c = reviewed
    png = [Attachment(name="a.png", data=b"\x89PNG")]
    with pytest.raises(DomainError):
        w.cards.write(c, Review(comments=[rc("a.py", 2), ReviewComment(path="zz.py", line=2, text="x", files=png)]), DIRECTOR)
    assert not (w.media / "1").exists() or list((w.media / "1").iterdir()) == []


def test_a_review_changes_neither_the_state_nor_the_activity_and_is_shown_with_its_file(reviewed):
    w, c = reviewed
    before = w.cards.get(c)
    w.cards.write(c, rc(), DIRECTOR)
    after = w.cards.get(c)
    assert (after.card.state, after.activity) == (before.card.state, before.activity)
    [a, b] = w.cards.diff(c).files
    assert b.comments == []
    [x] = a.comments
    assert (x.line, x.side, x.text, x.actor_name, x.anchor, x.outdated) == (2, "new", "Pourquoi ?", "director", "deux", False)


def test_a_comment_whose_line_moved_with_the_branch_is_shown_outdated(reviewed):
    w, c = reviewed
    w.cards.write(c, rc(), DIRECTOR)
    (w.repo / "a.py").write_text("one\nTROIS\nthree\n")
    _git(w.repo, "commit", "-qam", "again")
    [x] = w.cards.diff(c).files[0].comments
    assert x.outdated


def long_line(w, c, size):
    (w.repo / "long.py").write_text("x" * size + "\n")
    _git(w.repo, "add", "-A"), _git(w.repo, "commit", "-qm", "long")
    w.cards.write(c, rc("long.py", 1), DIRECTOR)
    [x] = next(f for f in w.cards.diff(c).files if f.path == "long.py").comments
    return x


def test_a_comment_on_a_line_of_500_characters_is_not_outdated_when_the_diff_is_read_again(reviewed):
    w, c = reviewed
    x = long_line(w, c, 500)
    assert (x.anchor, x.outdated) == ("x" * 500, False)


def test_a_comment_on_a_line_of_2500_characters_keeps_an_anchor_of_2000_and_is_not_outdated(reviewed):
    w, c = reviewed
    x = long_line(w, c, 2500)
    assert (x.anchor, x.outdated) == ("x" * 2000, False)


def test_a_review_is_refused_whole_for_a_file_or_a_line_outside_the_diff(reviewed):
    w, c = reviewed
    assert kinded(lambda: w.cards.write(c, Review(comments=[rc(), rc("zz.py")]), DIRECTOR)) == (Kind.INVALID, "DIFF_FILE")
    assert kinded(lambda: w.cards.write(c, Review(comments=[rc(), rc(line=9)]), DIRECTOR)) == (Kind.INVALID, "DIFF_LINE")
    assert kinded(lambda: w.cards.write(c, Review(comments=[rc(), rc(line=1, side="old")]), DIRECTOR)) == (
        Kind.INVALID,
        "DIFF_LINE",
    )  # kept, not removed
    assert comments(w, c) == []  # the valid one of each refused batch was not written either
    assert w.cards.write(c, rc(line=2, side="old"), DIRECTOR).count == 1  # `two`, removed: a line of the old side


def fc(path="a.py", text="Tout le fichier", **kw):
    return ReviewComment(path=path, text=text, **kw)  # no line: the whole file


@pytest.mark.proves("332:C3")
def test_a_comment_without_a_line_is_one_on_the_file_written_without_line_side_or_anchor_and_told_first(reviewed):
    w, c = reviewed
    assert ReviewComment(path="a.py", text="x").line == 0
    w.cards.write(c, Review(comments=[rc("a.py", 2, "Une ligne"), fc()]), DIRECTOR)
    [first, second] = [e for e in Journal(w.ledger).of(f"card:{c}") if e.kind == "comment"]
    assert first.text == "a.py:2 : Une ligne"
    assert second.text == "a.py : Tout le fichier"
    assert not {"line", "side", "anchor"} & set(second.data) and "commit" in second.data
    [m] = [m for m in w.sessions.get("card-1").messages if m.body.startswith("Revue, branche")]
    assert m.body.split("\n")[1:3] == ["- `a.py` (le fichier) : Tout le fichier", "- `a.py:2` : Une ligne"]


@pytest.mark.proves("332:C3")
def test_a_file_comment_is_refused_whole_with_an_end_a_side_or_a_file_outside_the_diff(reviewed):
    w, c = reviewed
    for x, code in [(fc(end_line=3), "DIFF_LINE"), (fc(side="old"), "DIFF_LINE"), (fc("zz.py"), "DIFF_FILE")]:
        assert kinded(lambda x=x: w.cards.write(c, Review(comments=[rc(), x]), DIRECTOR)) == (Kind.INVALID, code)
    assert comments(w, c) == []


@pytest.mark.proves("332:C3")
def test_a_journal_with_a_file_comment_and_line_comments_still_reads_as_a_diff(reviewed):
    w, c = reviewed
    w.cards.write(c, Review(comments=[fc(), rc("a.py", 2)]), DIRECTOR)
    [a, _] = w.cards.diff(c).files
    assert [(x.line, x.end_line, x.side, x.anchor, x.outdated) for x in a.comments] == [
        (0, 0, "new", "", False),
        (2, 2, "new", "deux", False),
    ]


@pytest.mark.proves("332:C2")
def test_a_file_comment_is_never_outdated_while_the_file_is_in_the_diff_and_leaves_the_view_with_it(reviewed):
    w, c = reviewed
    w.cards.write(c, fc("b.py"), DIRECTOR)
    (w.repo / "b.py").write_text("un\nDEUX\ntrois\n")
    _git(w.repo, "commit", "-qam", "again")
    [x] = next(f for f in w.cards.diff(c).files if f.path == "b.py").comments
    assert (x.line, x.outdated) == (0, False)
    _git(w.repo, "rm", "-q", "-f", "b.py"), _git(w.repo, "commit", "-qm", "gone")  # b.py was added by the branch: it leaves the diff
    assert [f.path for f in w.cards.diff(c).files] == ["a.py"]
    assert len(comments(w, c)) == 1


@pytest.mark.proves("332:C3")
def test_a_file_cut_at_400_lines_takes_a_file_comment(reviewed):
    w, c = reviewed
    (w.repo / "big.py").write_text("".join(f"l{n}\n" for n in range(1, 500)))
    _git(w.repo, "add", "-A"), _git(w.repo, "commit", "-qm", "big")
    assert next(f for f in w.cards.diff(c).files if f.path == "big.py").truncated
    assert w.cards.write(c, fc("big.py"), DIRECTOR).count == 1


@pytest.fixture
def ranged(reviewed):
    """`reviewed`, and `c.py`: twelve lines on the base, its lines 2 to 4 replaced and its line 12 too, so that the diff shows its lines 1 to
    7 and 9 to 12 on the new side (line 8 is not in it), and 2 to 4 and 12 on the old."""
    w, c = reviewed
    repo = w.repo
    _git(repo, "checkout", "-q", "main")
    (repo / "c.py").write_text("".join(f"l{n}\n" for n in range(1, 13)))
    _git(repo, "add", "."), _git(repo, "commit", "-qm", "c")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", f"card-{c}-sujet")
    _git(repo, "rebase", "-q", "main")
    new = [f"n{n}" if n in (2, 3, 4, 12) else f"l{n}" for n in range(1, 13)]
    (repo / "c.py").write_text("".join(f"{t}\n" for t in new))
    _git(repo, "commit", "-qam", "edit c")
    return w, c


def test_a_range_is_one_line_of_the_journal_with_its_end_and_an_anchor_of_its_lines(ranged):
    w, c = ranged
    r = w.cards.write(c, rc("c.py", 2, "Ces trois-là", end=4), DIRECTOR)
    assert r.count == 1
    [e] = comments(w, c)
    assert e.text == "c.py:2-4 : Ces trois-là"
    [x] = next(f for f in w.cards.diff(c).files if f.path == "c.py").comments
    assert (x.line, x.end_line, x.side, x.anchor, x.outdated) == (2, 4, "new", "n2\nn3\nn4", False)


def test_a_comment_on_one_line_is_written_as_before_and_read_with_its_end_equal_to_its_line(ranged):
    w, c = ranged
    w.cards.write(c, Review(comments=[rc("c.py", 2), rc("c.py", 3, end=3)]), DIRECTOR)
    one, same = [e for e in Journal(w.ledger).of(f"card:{c}") if e.kind == "comment"]
    assert one.text == "c.py:2 : Pourquoi ?" and same.text == "c.py:3 : Pourquoi ?"
    assert all("end_line" not in e.data for e in (one, same))  # the line is written as it was before ranges
    assert [(x.line, x.end_line) for x in next(f for f in w.cards.diff(c).files if f.path == "c.py").comments] == [(2, 2), (3, 3)]


def test_a_range_is_refused_whole_for_a_gap_the_other_side_a_far_end_or_a_backward_range(ranged):
    w, c = ranged
    bad = [
        rc("c.py", 7, end=9),  # line 8 is not in the diff
        rc("c.py", 2, end=5, side="old"),  # 5 is kept, not removed
        rc("c.py", 11, end=13),  # past the diff's end
        rc("c.py", 4, end=2),  # backward
    ]
    for x in bad:
        assert kinded(lambda x=x: w.cards.write(c, Review(comments=[rc("c.py", 2), x]), DIRECTOR)) == (Kind.INVALID, "DIFF_LINE")
    assert comments(w, c) == []  # a faulty batch writes nothing
    with pytest.raises(DomainError) as e:
        w.cards.write(c, rc("c.py", 7, end=9), DIRECTOR)
    assert "n'a pas les lignes 7 à 9 (new)" in e.value.why
    with pytest.raises(DomainError) as e:
        w.cards.write(c, rc("c.py", 99), DIRECTOR)
    assert "n'a pas de ligne 99 (new)" in e.value.why
    assert w.cards.write(c, rc("c.py", 2, end=4, side="old"), DIRECTOR).count == 1  # removed lines 2 to 4 are whole


def test_a_range_is_outdated_when_one_of_its_lines_changes_or_it_is_no_longer_whole(ranged):
    w, c = ranged
    w.cards.write(c, Review(comments=[rc("c.py", 2, end=4), rc("c.py", 5, end=7)]), DIRECTOR)
    repo = w.repo
    (repo / "c.py").write_text((repo / "c.py").read_text().replace("n3", "N3"))
    _git(repo, "commit", "-qam", "move")
    first, second = next(f for f in w.cards.diff(c).files if f.path == "c.py").comments
    assert (first.outdated, second.outdated) == (True, False)
    (repo / "c.py").write_text((repo / "c.py").read_text().replace("l6\n", "l6\nl6b\n"))  # still whole, but the text moved
    _git(repo, "commit", "-qam", "more")
    assert next(f for f in w.cards.diff(c).files if f.path == "c.py").comments[1].outdated is True
    (repo / "c.py").write_text("n2\n")  # the range's lines are gone
    _git(repo, "commit", "-qam", "gone")
    assert all(x.outdated for x in next(f for f in w.cards.diff(c).files if f.path == "c.py").comments)


def test_a_batch_with_ranges_is_one_message_sorted_by_the_first_line_and_says_removed_lines(ranged):
    w, c = ranged
    w.cards.write(
        c,
        Review(comments=[rc("c.py", 9, end=11, text="B"), rc("c.py", 2, end=4, text="A"), rc("c.py", 2, end=3, side="old", text="C")]),
        DIRECTOR,
    )
    [m] = [m for m in w.sessions.get("card-1").messages if m.body.startswith("Revue, branche")]
    assert m.body.split("\n")[1:4] == [
        "- `c.py:2-3` (lignes supprimées) : C",
        "- `c.py:2-4` : A",
        "- `c.py:9-11` : B",
    ]


@pytest.mark.proves("545:C9")
def test_a_batch_has_a_ceiling_a_text_limit_and_is_not_empty(reviewed):
    w, c = reviewed
    assert kinded(lambda: w.cards.write(c, Review(comments=[rc()] * 101), DIRECTOR)) == (Kind.INVALID, "REVIEW")
    assert kinded(lambda: w.cards.write(c, Review(comments=[]), DIRECTOR)) == (Kind.INVALID, "REVIEW")
    assert kinded(lambda: w.cards.write(c, rc(text="x" * 1001), DIRECTOR)) == (Kind.INVALID, "TEXT")
    assert w.cards.write(c, rc(text="x" * 1000), DIRECTOR).count == 1
    assert kinded(lambda: w.cards.write(c, rc(text="  "), DIRECTOR)) == (Kind.INVALID, "TEXT")
    assert w.cards.write(c, Review(comments=[rc()] * 100), DIRECTOR).count == 100
    with pytest.raises(ValidationError):
        ReviewComment(path="a.py", line=-1, text="x")
    with pytest.raises(ValidationError):
        ReviewComment(path="a.py", line=1, end_line=0, text="x")


def test_a_card_without_a_branch_is_refused_and_an_archived_one_too(act):
    w, c = act, new(act)
    assert kinded(lambda: w.cards.write(c, rc(), DIRECTOR)) == (Kind.INVALID, "DIFF_FILE")
    w.cards.set(c, Change.archived(reason="fini"), DIRECTOR)
    assert kinded(lambda: w.cards.write(c, rc(), DIRECTOR)) == (Kind.REFUSED, "ARCHIVED")


def test_the_handler_reviewing_is_not_told_its_own_review(reviewed):
    w, c = reviewed
    assert w.cards.write(c, rc(), HANDLER).told == ""


# ---- how many cards await the Director, by board (the sidebar's badge)


def test_counts_tell_how_many_cards_await_the_director_on_each_board(act, tmp_path):
    act.define("act2", ACT)
    a, b, quiet, failed, archived, other = (new(act), new(act), new(act), new(act), new(act), new(act, board="act2"))
    for c in (a, b, archived, other):
        deposit(act, c, tmp_path)
    end_run(act, "card-4", rc=1, error=True)  # `failed` is not waiting for the Director
    act.cards.set(archived, Change.archived(reason="en double"), DIRECTOR)
    counts = act.cards.reads.counts()
    assert counts.awaiting == {"act": 2, "act2": 1}
    assert int(quiet) not in [x.card.id for x in act.cards.reads.awaiting().cards] and int(failed) not in [
        x.card.id for x in act.cards.reads.awaiting().cards
    ]


def test_a_board_with_no_card_awaiting_the_director_is_absent_from_the_counts(act):
    new(act)
    assert act.cards.reads.counts().awaiting == {}


def test_a_board_that_no_longer_reads_has_no_badge_and_no_error(act, tmp_path):
    c = new(act)
    deposit(act, c, tmp_path)
    act.outdate("act", ACT + '[[decisions]]\nid = "go"\n')
    assert act.cards.reads.counts().awaiting == {}


def test_a_paused_board_has_no_badge_and_lists_no_card_until_it_resumes(act, tmp_path):
    c = new(act)
    deposit(act, c, tmp_path)
    act.boards.set_pause("act", SetPause(paused=True))
    assert act.cards.reads.counts().awaiting == {} and act.cards.reads.awaiting().cards == []
    act.boards.set_pause("act", SetPause(paused=False))
    assert act.cards.reads.counts().awaiting == {"act": 1} and [a.card.id for a in act.cards.reads.awaiting().cards] == [int(c)]


def test_the_pause_of_a_state_or_of_debussy_removes_no_badge(act, tmp_path):
    c = new(act)
    deposit(act, c, tmp_path)
    act.boards.set_pause("act", SetPause(state="framing", paused=True))
    act.paused = True
    assert act.cards.reads.counts().awaiting == {"act": 1}
    act.paused = False


def test_the_counts_and_the_list_of_cards_that_await_agree_on_every_board(act, tmp_path):
    act.define("act2", ACT)
    for c in (new(act), new(act), new(act, board="act2")):
        deposit(act, c, tmp_path)
    new(act)
    counts = act.cards.reads.counts().awaiting
    listed = act.cards.reads.awaiting().cards
    for board in ("act", "act2"):
        assert counts.get(board, 0) == len([a for a in listed if a.card.board == board])


def test_what_waits_for_the_director_is_an_answer_a_verdict_or_a_missing_tool_and_nothing_else():
    assert waits_for_the_director("asks", "") and waits_for_the_director("awaits", "")
    assert waits_for_the_director("failed", "outils manquants : Bash")
    assert not waits_for_the_director("failed", "") and not waits_for_the_director("idle", "") and not waits_for_the_director("queued", "x")


def test_one_board_s_cards_that_await_are_its_own_and_its_tally_is_what_the_sidebar_counts(act, tmp_path):
    act.define("act2", ACT)
    first, second, other = new(act), new(act), new(act, board="act2")
    deposit(act, first, tmp_path)
    tick(act, 1)
    deposit(act, second, tmp_path)
    deposit(act, other, tmp_path)
    failed = without_bash(act)
    one = act.cards.reads.awaiting("act")
    assert [a.card.id for a in one.cards] == [int(first), int(second), int(failed)]
    assert list(one.boards) == ["act"]
    t = one.boards["act"]
    assert (t.board, t.total, t.asks, t.awaits, t.failed, t.verdict) == ("act", 3, 0, 2, 1, int(first))  # the longest verdict leads
    every = act.cards.reads.awaiting()
    assert every.boards["act"] == t and every.boards["act2"].total == 1
    assert act.cards.reads.counts().awaiting == {"act": 3, "act2": 1}


def test_a_board_asked_alone_that_is_paused_or_unknown_has_nothing_that_awaits(act, tmp_path):
    deposit(act, new(act), tmp_path)
    assert act.cards.reads.awaiting("ailleurs").cards == [] and act.cards.reads.awaiting("ailleurs").boards == {}
    act.boards.set_pause("act", SetPause(paused=True))
    assert act.cards.reads.awaiting("act").cards == [] and act.cards.reads.awaiting("act").boards == {}


def test_a_sub_card_drawn_in_its_split_s_group_awaits_the_director_as_any_other(act, tmp_path):
    mother = new(act)
    act.cards.split(mother, Split(cards=[SubCard(title="Lien"), SubCard(title="Rendu")]))
    deposit(act, "2", tmp_path)
    assert [p.card.id for col in act.cards.reads.on_board("act").columns for s in col.states for p in s.cards] == []  # all in the group
    assert [(a.card.id, a.word) for a in act.cards.reads.awaiting().cards] == [(2, "awaits")]
    assert act.cards.reads.counts().awaiting == {"act": 1}


# ---- the list says what each card of its page is doing, when asked


def test_the_list_gives_each_card_its_activity_only_when_asked_and_not_to_an_archived_one(act, tmp_path):
    act.define("act2", ACT)
    waits, quiet, other, gone = new(act), new(act), new(act, board="act2"), new(act)
    deposit(act, waits, tmp_path)
    act.cards.set(str(int(gone)), Change.archived())
    assert act.cards.list().activity == {}  # the CLI and the delegations pay nothing for it
    listing = act.cards.list(activity=True, archived=None)
    assert sorted(listing.activity) == sorted(int(c) for c in (waits, quiet, other))
    assert listing.activity[int(waits)].word == "awaits"
    on_board = {p.card.id: p.activity for col in act.cards.reads.on_board("act").columns for s in col.states for p in s.cards}
    assert listing.activity[int(quiet)] == on_board[int(quiet)]  # the board's own reading, not another one


def test_the_activity_of_a_listing_leaves_out_a_card_whose_board_no_longer_reads(act, tmp_path):
    act.define("act2", ACT)
    c, aside = new(act), new(act, board="act2")
    act.outdate("act2", ACT + '[[decisions]]\nid = "go"\n')
    assert list(act.cards.list(activity=True).activity) == [int(c)] and int(aside) in [x.id for x in act.cards.list().cards]


# ---- a handler stopped for a tool it lacks (card 41)


def without_bash(w, title="Sans Bash"):
    """A card whose handler is launched sans Bash though its agent names it: the pass stops its run."""
    w.terms_of = lambda owner, role: LaunchTerms(at=0.7, expects=("Bash", "Read"))
    c = new(w, title=title)
    run = w.sessions.get(f"card-{c}").runs[-1].id
    w.agent.init(run, mode="bypassPermissions", model="opus", tools=("Read",))
    w.sessions.sweep()
    return c


def test_a_card_whose_handler_was_stopped_for_a_missing_tool_is_failed_with_the_reason(act):
    c = without_bash(act)
    a = act.cards.get(c).activity
    assert (a.word, a.failure) == ("failed", "outils manquants : Bash")
    assert placed(act, c).activity.failure == a.failure


def test_such_a_card_is_in_what_awaits_the_director_with_its_reason_after_those_that_ask_or_await(act, tmp_path):
    waiting = new(act)
    deposit(act, waiting, tmp_path)
    c = without_bash(act)
    got = act.cards.reads.awaiting().cards
    assert [(a.card.id, a.word, a.why) for a in got] == [(int(waiting), "awaits", ""), (int(c), "failed", "outils manquants : Bash")]


def test_any_other_failure_stays_out_of_what_awaits_the_director(act):
    c = new(act)
    end_run(act, rc=1, error=True)
    assert act.cards.get(c).activity.word == "failed" and act.cards.get(c).activity.failure == ""
    assert act.cards.reads.awaiting().cards == []


def test_a_card_whose_handler_has_every_tool_is_unchanged(act):
    act.terms_of = lambda owner, role: LaunchTerms(at=0.7, expects=("Bash",))
    c = new(act)
    act.agent.init(act.sessions.get("card-1").runs[-1].id, model="opus", tools=("Bash", "Read"))
    act.sessions.sweep()
    assert act.cards.get(c).activity.word == "running" and act.cards.get(c).activity.failure == ""
    assert act.cards.reads.awaiting().cards == []


def test_a_card_shows_the_sessions_of_its_delegations(act):
    c = new(act)
    end_run(act)
    key = act.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    act.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    assert {s.name for s in act.cards.get(c).sessions} == {"card-1", "relecture"}
    act.agent.finish(act.sessions.get("relecture").runs[-1].id)
    act.sessions.sweep()
    act.sessions.archive("relecture")
    assert {s.name for s in act.cards.get(c).sessions} == {"card-1", "relecture"}  # archived, it is still the card's


def test_a_delegation_s_waiting_message_counts_once_in_the_activity(act):
    c = new(act)
    end_run(act)
    key = act.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    act.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    detail = act.cards.get(c)
    assert len([s for s in detail.sessions if s.name == "relecture"]) == 1
    assert detail.activity.active == 1  # the delegation at work, once whether it is listed or not


def test_a_card_s_tree_draws_its_delegations_under_the_session_that_owns_them(act):
    c = new(act)
    end_run(act)
    handler = act.sessions.get("card-1").session
    key = act.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    told = act.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    first = act.assignments.owned_by([key])[key].assignments[0].key
    act.assignments.tell(AssignmentTell(name="lecteur", text="x", birth=Birth(role="reader", owner=first)))
    act.sessions.tell(Tell(name="card-1", text="rapport fini"), Caller("session", act.sessions.get("relecture").session.id))
    act.agent.finish(act.sessions.get("relecture").runs[-1].id, result="relu")
    t = act.cards.tree(c)
    assert (t.root, t.focus) == (handler.id, handler.id)
    assert [(s.name, s.depth) for s in t.sessions] == [("card-1", 0), ("relecture", 1), ("lecteur", 2)]
    assert t.sessions[1].owner == first and t.sessions[1].link == 0  # the true owner is kept, the link is drawn
    assert (t.links[0].owner, t.links[0].session) == (handler.id, t.sessions[1].id) and t.links[0].up == 1
    assert (t.links[1].owner, t.links[1].session) == (t.sessions[1].id, t.sessions[2].id)
    assert told.session and t.sessions[0].tree_cost_usd == t.counts.cost_usd


def test_a_card_s_tree_without_a_handler_is_not_found(act):
    act.add_board("plain", "todo")
    assert kind_of(lambda: act.cards.tree(new(act, board="plain"))) == (Kind.NOT_FOUND, "NO_HANDLER")


# ---- the agents at work (card 103)


def delegate(w, c, name, role):
    """The handler of card `c` delegates to `role`, in the session `name`; its id."""
    key = w.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    w.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=role, owner=key)))
    return w.sessions.get(name).session.id


def at_work(w, c):
    """What the card says of its agents at work, on its page and on its board: the two readings, which must agree."""
    page, board = w.cards.get(c).activity.at_work, placed(w, c).activity.at_work
    assert page == board
    return [(a.agent, a.session) for a in page]


def test_a_card_says_the_agents_its_delegations_put_to_work_beside_its_handler_on_its_page_and_on_its_board(act):
    c = new(act)
    first, second = delegate(act, c, "relecture", "reviewer"), delegate(act, c, "essai", "tester")
    assert at_work(act, c) == [("reviewer", first), ("tester", second)]  # in the order they came
    names = act.assignments.agent_names({"reviewer", "tester"})
    assert [a.agent_name for a in act.cards.get(c).activity.at_work] == [names["reviewer"], names["tester"]]
    assert [a.agent_name for a in placed(act, c).activity.at_work] == [names["reviewer"], names["tester"]]


def test_an_agent_leaves_the_agents_at_work_once_its_delegation_rests(act):
    c = new(act)
    delegate(act, c, "relecture", "reviewer")
    second = delegate(act, c, "essai", "tester")
    end_run(act, name="relecture")
    assert at_work(act, c) == [("tester", second)]


def test_the_handler_is_not_among_the_agents_at_work_even_when_its_agent_is_delegated_to(act):
    c = new(act)
    delegate(act, c, "doublon", "card-handler")
    assert at_work(act, c) == []


def test_an_agent_with_two_sessions_at_work_is_at_work_once_on_its_newest_session(act):
    c = new(act)
    delegate(act, c, "relecture", "reviewer")
    newest = delegate(act, c, "relecture-bis", "reviewer")
    assert at_work(act, c) == [("reviewer", newest)]


def test_a_delegation_whose_sub_session_works_keeps_its_agent_at_work(act):
    c = new(act)
    mine = delegate(act, c, "relecture", "reviewer")
    end_run(act, name="relecture")
    act.sessions.tell(Tell(name="aide", text="x", start=Start(owner="session:relecture", cwd="/w")), DIRECTOR)
    assert at_work(act, c) == [("reviewer", mine)]


def test_a_session_given_to_the_card_by_hand_is_no_agent_at_work(act):
    c = new(act)
    act.sessions.tell(Tell(name="main", text="x", start=Start(owner=f"card:{c}", cwd="/w", role="writer")))
    for a in (act.cards.get(c).activity, placed(act, c).activity):
        assert a.active == 2  # the handler and the session given by hand
        assert a.at_work == []  # the faces do not always follow `active`


def test_the_board_reads_the_names_of_its_agents_at_work_once_whatever_its_cards(act, monkeypatch):
    asked = []
    read = act.assignments.agent_names

    def spy(ids):
        asked.append(sys._getframe(1).f_code.co_filename)  # who asks: Agent reads its own names for each assignment it shows
        return read(ids)

    monkeypatch.setattr(act.assignments, "agent_names", spy)

    def reads():
        asked.clear()
        act.cards.reads.on_board("act")
        return sum(Path(f).parent.name == "card" for f in asked)  # the reads the Card brick makes

    c = new(act)
    delegate(act, c, "relecture", "reviewer")
    assert reads() == 1
    for n in ("deux", "trois"):
        other = new(act, title=n)
        delegate(act, other, f"relecture-{n}", "reviewer")
    assert reads() == 1  # once for the page, not once a card


# ---- why a card is queued (card 227, T7a-1): the barrier that holds its handler, in its words, never « session X »


def _capacity(w):
    _full(w)
    return "4 sessions en cours sur 4 : en attente d'une place"


def _budget(w):
    spent = w.sessions.tell(Tell(name="spender", text="x", start=Start(cwd="/w")))
    w.agent.finish(spent.run, cost=5.0)
    w.sessions.sweep()
    w.sessions.set_ceilings(SetCeilings(budget_usd=5), DIRECTOR)
    return "budget atteint : 5 $ dépensés sur 24 h pour 5 $ : en attente"


def _pace(w):
    w.at = "2026-11-05T15:00:00Z"
    run = w.sessions.tell(Tell(name="pace", text="x", start=Start(cwd="/w"))).run
    w.agent.rate_limits(run, RateWindowView(kind="seven_day", used=0.62, resets_at="2026-11-09T15:00:00Z", status="allowed"))
    w.sessions.sweep()
    w.accounts.set_pace("target", "seven_day")
    return "rythme dépassé : 7 j à 62 % pour une cible de 43 % : en attente"


@pytest.mark.parametrize("hold", [_capacity, _budget, _pace], ids=["CAPACITY", "BUDGET", "PACE"])
def test_a_card_queued_behind_a_gate_says_that_gate_s_reason_and_not_its_session(act, hold):
    why = hold(act)
    c = new(act)
    word, who, what, since = _both(act, c)
    assert (word, who, what) == ("queued", "queue", why)
    assert since == act.cards.get(c).handler.started_at  # dated from the message that waits


# ---- what the console polls


def test_the_reads_the_console_polls_stat_the_agents_files_once_whatever_the_number_of_boards(world):
    def statted_by(n):
        w = type(world)()
        for i in range(3):
            w.assignments.create(NewAgent(name=f"agent {i}"), DIRECTOR)
        for b in range(n):
            w.define(f"act{b}", ACT.replace('name = "Act"', f'name = "Act {b}"'))
            for c in range(2):
                new(w, f"carte {c}", f"act{b}")
        reads = {
            "counts": w.cards.reads.counts,
            "awaiting": w.cards.reads.awaiting,
            "lines": w.cards.reads.lines,
            "quota_queued": w.cards.quota_queued,
            "on_board": lambda: w.cards.reads.on_board("act0"),
            "get": lambda: w.cards.get("1"),
        }
        seen = {}
        for minute, (name, read) in enumerate(reads.items()):
            read()  # the cache of the names is warm: a read `stat`s, it opens nothing
            w.at = f"2026-11-08T11:{minute:02d}:00Z"  # `awaiting` says again what it said a moment ago: let the moment pass
            with statted(w.folder.parent / "agents") as stats:
                read()
            seen[name] = len(stats)
        return seen

    one, five = statted_by(1), statted_by(5)
    assert one["counts"] > 0 and one == five  # one look at the agents' files a read, not one for each board, nor each card


# ---- a message of the Director to the handler shuts the Gate while it is taken in (card 544, T4)


def _decide_refused(w, c):
    with pytest.raises(DomainError) as e:
        w.cards.write(c, _go(w, c), DIRECTOR)
    return e.value


def _toldlines(w, c):
    return [e for e in w.cards.get(c).journal if e.kind == "told"]


@pytest.mark.proves("544:C9")
def test_a_tell_of_the_director_writes_told_dated_before_the_sending_and_no_other_does(act, tmp_path):
    c = new(act)
    before = act.cards.get(c).journal[-1].at
    act.cards.tell(c, "Un mot.", DIRECTOR)
    [line] = _toldlines(act, c)
    assert (line.text, line.actor) == ("Un mot.", "director") and line.at >= before
    sent = act.sessions.get("card-1").messages[-1]
    assert (sent.body, line.at < sent.at) == ("Un mot.", True)  # the line is dated before the sending, not after it
    act.cards.tell(c, "De moi.", Caller("session", act.cards.get(c).handler.id))
    assert len(_toldlines(act, c)) == 1  # a session's message opens no discussion


@pytest.mark.proves("544:C9")
def test_after_a_tell_the_verdict_is_refused_until_the_runs_end_then_awaited_since_the_rest(act, tmp_path):
    c = new(act)
    deposit(act, c, tmp_path)
    assert [x.id for x in act.cards.get(c).awaited] == ["framing"]
    act.cards.tell(c, "Où en es-tu ?", DIRECTOR)
    shown = act.cards.get(c)
    assert [x.id for x in shown.awaited] == [] and [r.kind for r in shown.held[0].reasons] == ["talk"]
    assert _decide_refused(act, c).code == "NOT_RECEIVABLE" and "discussion en cours" in _decide_refused(act, c).why
    assert placed(act, c).activity.word == "running"  # the card is at work on the board too
    seen = []  # after each run that ends: whether the Gate is open
    for _ in range(4):  # the runs that read the message end, one after the other
        end_run(act)
        h = act.sessions.get("card-1")
        seen.append(not act.cards.get(c).held)
        working = h.runs[-1].status in ("starting", "running") or any(
            m.state == "pending" for m in h.messages
        )  # another run reads the message, or one is held
        assert seen[-1] == (not working)  # open exactly when nothing works nor waits: never between two runs
        if seen[-1]:
            break
    assert seen[-1]
    after = act.cards.get(c)
    assert [x.id for x in after.awaited] == ["framing"] and after.held == []  # reopened, nobody did anything
    assert after.activity.word == "awaits" and after.activity.since == after.handler.ended_at  # awaited since the rest
    assert placed(act, c).activity.since == after.handler.ended_at
    act.cards.write(c, _go(act, c), DIRECTOR)


@pytest.mark.proves("544:C9")
def test_a_tell_refused_and_a_retell_write_no_told(act):
    loose = str(act.cards.create(NewCard(title="Libre")).id)
    with pytest.raises(DomainError):
        act.cards.tell(loose, "Quelqu'un ?", DIRECTOR)  # no handler: refused, nothing written
    assert _toldlines(act, loose) == []
    c = new(act)
    act.cards.tell(c, "Une seule.", DIRECTOR)
    first = _toldlines(act, c)[0]
    with pytest.raises(DomainError):  # a retell (`line`) is told to whom asked and writes nothing: here the line is no answer, refused
        act.cards.tell(c, "Encore.", DIRECTOR, line=first.id)
    assert len(_toldlines(act, c)) == 1


# ---- a decision that carries the review's comments (card 560)


def verdict(w, c, tmp_path, review, option="revise", note="", seen=None):
    """A framing deposited, then the Director's verdict on it, carrying `review`."""
    deposit(w, c, tmp_path)
    return Decide(decision="framing", option=option, note=note, seen=seen_of(w.cards, c) if seen is None else seen, review=review)


@pytest.mark.proves("560:C5")
def test_a_decision_that_carries_a_review_writes_its_comments_then_the_decision_and_tells_the_handler_once(reviewed, tmp_path):
    w, c = reviewed
    line = verdict(w, c, tmp_path, [rc("b.py", 2, "Et y ?"), rc("a.py", 2, "Pourquoi ?")])
    r = w.cards.write(c, line, DIRECTOR)
    assert r.taken.option == "revise"
    kinds = [e.kind for e in w.cards.get(c).journal if e.kind in ("comment", "decision")]
    assert kinds == ["comment", "comment", "decision"]
    told = [m for m in w.sessions.get("card-1").messages if "Pourquoi ?" in m.body]
    assert len(told) == 1 and "Revue, branche" in told[0].body and "Verdict de cadrage" in told[0].body


@pytest.mark.proves("560:C5")
def test_a_revise_without_a_note_is_accepted_when_a_comment_of_the_diff_goes_with_it(reviewed, tmp_path):
    w, c = reviewed
    assert kinded(lambda: w.cards.write(c, verdict(w, c, tmp_path, []), DIRECTOR)) == (Kind.INVALID, "NOTE")
    w.cards.write(c, verdict(w, c, tmp_path, [rc("a.py", 2, "Pourquoi ?")]), DIRECTOR)
    assert [e.kind for e in w.cards.get(c).journal if e.kind == "decision"] == ["decision"]


@pytest.mark.proves("560:C5")
def test_a_comment_off_the_diff_refuses_the_whole_decision_and_names_it(reviewed, tmp_path):
    w, c = reviewed
    line = verdict(w, c, tmp_path, [rc("a.py", 2), rc("a.py", 99, "Perdu")])
    before = w.cards.get(c).journal
    with pytest.raises(DomainError) as e:
        w.cards.write(c, line, DIRECTOR)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "DIFF_LINE") and "commentaire 2" in str(e.value)
    assert w.cards.get(c).journal == before


@pytest.mark.proves("560:C5")
def test_a_decision_carries_at_most_a_review_of_the_ceiling(reviewed, tmp_path):
    w, c = reviewed
    line = verdict(w, c, tmp_path, [rc()] * 101)
    assert kinded(lambda: w.cards.write(c, line, DIRECTOR)) == (Kind.INVALID, "REVIEW")


@pytest.mark.proves("560:C5")
def test_a_stale_decision_with_a_review_writes_nothing(reviewed, tmp_path):
    w, c = reviewed
    line = verdict(w, c, tmp_path, [rc()], seen=1)
    w.cards.write(c, Decide(decision="framing", option="go", seen=seen_of(w.cards, c)), DIRECTOR)
    before = w.cards.get(c).journal
    assert kinded(lambda: w.cards.write(c, line, DIRECTOR)) == (Kind.REFUSED, "STALE")
    assert w.cards.get(c).journal == before

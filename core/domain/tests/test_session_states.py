"""`Sessions.states`: what a brick above reads of many sessions at once (their status, their messages, their trees), in one read,
whatever their number, and the same as `find` says of them."""

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.session import LaunchTerms, SessionState, SetCeilings, Start, Tell


def queries(world, act) -> list[str]:
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        act()
    finally:
        world.ledger.db.set_trace_callback(None)
    return [s for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH"))]


def make(world, name: str, owner: str = "", cost: float = 0.0):
    told = world.sessions.tell(Tell(name=name, text="x", owner=owner, role="lead", start=Start(cwd="/w")), DIRECTOR)
    if cost:
        world.agent.finish(told.run, cost=cost)
        world.sessions.sweep()
    return world.sessions.get(name).session


def test_a_state_says_what_find_says_of_a_session_and_of_its_tree(world):
    top = make(world, "top", "ticket:1")
    sub = world.sessions.tell(Tell(name="sub", text="y", owner=f"session:{top.name}", role="sub", start=Start(cwd="/w")), DIRECTOR)
    assert sub.run
    world.sessions.tell(Tell(owner=f"session:{top.name}", role="sub", text="encore"), DIRECTOR)
    [seen] = world.sessions.find(owner="ticket:1")
    got = world.sessions.states([top.id])[top.id]
    assert isinstance(got, SessionState)
    for field in (
        "id",
        "name",
        "owner",
        "role",
        "status",
        "started_at",
        "ended_at",
        "archived",
        "pending",
        "pending_since",
        "tree_active",
        "tree_pending",
        "tree_cost_usd",
        "failure",
        "cut_at",
        "label",
        "live",
        "busy",
    ):
        assert getattr(got, field) == getattr(seen, field), field
    assert (got.tree_active, got.tree_pending) == (1, 1)


def test_a_session_is_busy_while_it_goes_or_its_tree_works_and_rests_otherwise(world):
    top = world.sessions.tell(Tell(name="top", text="x", owner="ticket:1", role="lead", start=Start(cwd="/w")), DIRECTOR)
    assert world.sessions.get("top").session.busy
    sub = world.sessions.tell(Tell(name="sub", text="y", owner="session:top", role="sub", start=Start(cwd="/w")), DIRECTOR)
    world.agent.finish(top.run)
    world.sessions.sweep()
    resting = world.sessions.get("top").session
    assert (resting.live, resting.busy, world.sessions.states([top.session])[top.session].busy) == (False, True, True)
    assert sub.run
    assert not make(world, "alone", "ticket:2", cost=1.0).busy


def test_sessions_read_together_each_say_their_own_tree_and_what_waits_for_them(world):
    alone, top = make(world, "alone", "ticket:1", cost=1.0), make(world, "top", "ticket:2", cost=2.0)
    below = make(world, "below", "session:top", cost=0.5)
    for n in range(world.sessions.capacity().cap):
        make(world, f"busy-{n}", f"ticket:busy-{n}")  # the house is full: what is told now waits
    for at, name in (("2026-11-08T10:00:00Z", "below"), ("2026-11-08T10:05:00Z", "below"), ("2026-11-08T10:10:00Z", "alone")):
        world.at = at
        world.sessions.tell(Tell(name=name, text="encore"), DIRECTOR)
    got = world.sessions.states([alone.id, top.id, below.id])
    said = {x.name: (x.pending, x.pending_since, x.tree_active, x.tree_pending, x.tree_cost_usd) for x in got.values()}
    assert said == {
        "alone": (1, "2026-11-08T10:10:00Z", 0, 0, 1.0),
        "top": (0, "", 0, 1, 2.5),
        "below": (2, "2026-11-08T10:00:00Z", 0, 0, 0.5),
    }


def test_an_unknown_id_is_left_out_and_no_id_reads_nothing(world):
    assert world.sessions.states([]) == {}
    assert queries(world, lambda: world.sessions.states([])) == []
    assert world.sessions.states(["nope"]) == {}


def test_the_queries_of_states_do_not_depend_on_the_number_of_sessions(world):
    ids = [make(world, f"s{n}", f"ticket:{n}", cost=1.0).id for n in range(2)]
    few = len(queries(world, lambda: world.sessions.states(ids)))
    ids += [make(world, f"t{n}", f"ticket:{n + 9}", cost=1.0).id for n in range(6)]
    assert len(queries(world, lambda: world.sessions.states(ids))) == few
    assert len(world.sessions.states(ids)) == 8


def test_a_finished_run_says_its_last_sentence_and_the_session_awaits_until_a_message_comes(world):
    told = world.sessions.tell(Tell(name="s", text="x", owner="ticket:1", role="lead", start=Start(cwd="/w")), DIRECTOR)
    world.agent.finish(told.run, result="Fini.")
    world.sessions.sweep()
    got = world.sessions.states([told.session])[told.session]
    assert (got.said, got.awaits) == ("Fini.", True)
    world.sessions.tell(Tell(name="s", text="encore"), DIRECTOR)
    assert world.sessions.states([told.session])[told.session].awaits is False


def test_what_a_session_said_is_one_line_of_200_characters_at_most(world):
    told = world.sessions.tell(Tell(name="s", text="x", owner="ticket:1", role="lead", start=Start(cwd="/w")), DIRECTOR)
    world.agent.finish(told.run, result="\n".join(["mot " * 25] * 5))
    world.sessions.sweep()
    said = world.sessions.states([told.session])[told.session].said
    assert "\n" not in said and 0 < len(said) <= 200


def test_a_run_that_failed_for_want_of_a_tool_says_nothing(world):
    world.terms_of = lambda owner, role: LaunchTerms(at=0.7, expects=("Bash",))
    told = world.sessions.tell(Tell(name="s", text="x", owner="ticket:1", role="lead", start=Start(cwd="/w")), DIRECTOR)
    world.agent.init(told.run, tools=("Read",), model="opus")
    world.sessions.sweep()
    got = world.sessions.states([told.session])[told.session]
    assert got.failure and got.said == "" and got.awaits is False


def test_a_session_hears_the_sender_of_the_last_message_delivered_to_it(world):
    told = world.sessions.tell(Tell(name="s", text="x", owner="ticket:1", role="lead", start=Start(cwd="/w")), DIRECTOR)
    assert world.sessions.states([told.session])[told.session].heard == "director"
    world.agent.finish(told.run)
    world.sessions.sweep()
    other = Caller("session", make(world, "other", "ticket:2").id)
    again = world.sessions.tell(Tell(name="s", text="et moi"), other)
    world.sessions.sweep()
    assert again.outcome in ("queued", "resumed", "started")
    assert world.sessions.states([told.session])[told.session].heard == other.ref


def test_a_message_that_waits_is_not_yet_heard(world):
    told = world.sessions.tell(Tell(name="s", text="x", owner="ticket:1", role="lead", start=Start(cwd="/w")), DIRECTOR)
    world.agent.finish(told.run)
    world.sessions.sweep()
    other = Caller("session", make(world, "other", "ticket:2").id)
    for name in "abcd":
        world.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    world.sessions.tell(Tell(name="s", text="en attente"), other)
    assert world.sessions.states([told.session])[told.session].heard == "director"


def waiting_behind_a_full_house(world):
    """A world of one place: `first` runs in it, `second` waits for it. The two sessions are read by `states`."""
    full = type(world)(cap=1)
    first = full.sessions.tell(Tell(name="first", text="x", start=Start(cwd="/w")), DIRECTOR)
    second = full.sessions.tell(Tell(name="second", text="x", start=Start(cwd="/w")), DIRECTOR)
    assert (first.outcome, second.outcome) == ("started", "held")
    return full, first, second


def test_a_session_held_by_the_capacity_says_which_gate_holds_it_and_why(world):
    full, first, second = waiting_behind_a_full_house(world)
    try:
        got = full.sessions.states([first.session, second.session])
        assert got[first.session].held == ""
        waits = got[second.session]
        assert (waits.held, waits.held_why) == ("CAPACITY", "1 sessions en cours sur 1 : en attente d'une place")
        assert waits.held_at  # dated by the clock when the verdict was written
        full.sessions.sweep()
        assert full.sessions.states([second.session])[second.session].held_at == waits.held_at
    finally:
        full.close()


def test_the_reason_is_gone_once_the_session_launches(world):
    full, first, second = waiting_behind_a_full_house(world)
    try:
        full.agent.finish(first.run)
        full.sessions.sweep()
        launched = full.sessions.states([second.session])[second.session]
        assert (launched.live, launched.held, launched.held_why, launched.held_at) == (True, "", "", "")
    finally:
        full.close()


def test_the_reason_changes_with_the_gate_that_holds(world):
    full, first, second = waiting_behind_a_full_house(world)
    try:
        full.sessions.set_ceilings(SetCeilings(budget_usd=0.01), DIRECTOR)
        full.agent.finish(first.run, cost=1.0)
        full.sessions.sweep()
        waits = full.sessions.states([second.session])[second.session]
        assert (waits.status, waits.held) == ("held", "BUDGET")
        assert "budget atteint" in waits.held_why
    finally:
        full.close()


def test_a_pass_that_changes_nothing_writes_nothing(world):
    full, _first, _second = waiting_behind_a_full_house(world)
    try:
        full.sessions.sweep()  # the verdict is the one `tell` kept: nothing to write

        def writes() -> list[str]:
            sent: list[str] = []
            full.ledger.db.set_trace_callback(sent.append)
            try:
                full.sessions.sweep()
            finally:
                full.ledger.db.set_trace_callback(None)
            return [s for s in sent if s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))]

        assert writes() == []
    finally:
        full.close()


def test_a_state_carries_the_dates_of_its_last_run(world):
    world.at = "2026-11-08T10:00:00Z"
    told = world.sessions.tell(Tell(name="s", text="x", owner="ticket:1", role="lead", start=Start(cwd="/w")), DIRECTOR)
    running = world.sessions.states([told.session])[told.session]
    assert (running.run_started_at, running.run_ended_at) == ("2026-11-08T10:00:00Z", None)
    world.at = "2026-11-08T10:05:00Z"
    world.agent.finish(told.run)
    world.sessions.sweep()
    again = world.sessions.tell(Tell(name="s", text="encore"), DIRECTOR)
    world.agent.finish(again.run)
    world.sessions.sweep()
    got = world.sessions.states([told.session])[told.session]
    assert (got.run_started_at, got.run_ended_at) == ("2026-11-08T10:05:00Z", "2026-11-08T10:05:00Z")


def test_a_run_the_sleep_cut_says_so_in_its_view_and_a_failure_says_nothing(world):
    told = world.sessions.tell(Tell(name="s", text="x", start=Start(cwd="/w")), DIRECTOR)
    world.agent.finish(told.run, rc=1, error=True, result="API Error: Your computer went to sleep mid-response")
    world.sessions.sweep()
    assert [r.cut for r in world.sessions.get("s").runs] == ["sleep"]
    told = world.sessions.tell(Tell(name="t", text="x", start=Start(cwd="/w")), DIRECTOR)
    world.agent.finish(told.run, rc=1, error=True, result="boom")
    world.sessions.sweep()
    assert [r.cut for r in world.sessions.get("t").runs] == [""]

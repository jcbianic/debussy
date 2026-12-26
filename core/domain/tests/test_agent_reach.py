"""`Chains.reach`: what works for an owner through its assignments and the delegations below them, at any depth up to a bound,
in a constant number of reads, in the order the pass and the pages above have always read it. The owners are made up (`ticket:7`)."""

from dataclasses import replace

from debussy.agent import AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR
from debussy.session import Start, Tell


def born(world, name, owner, role="lead", finish=False):
    told = world.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=role, owner=owner)), DIRECTOR)
    if finish:
        world.agent.finish(told.run, cost=1.0)
        world.sessions.sweep()
    return told


def key(world, name) -> str:
    key: str = world.assignments.get(name).assignment.key
    return key


def queries(world, act) -> list[str]:
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        act()
    finally:
        world.ledger.db.set_trace_callback(None)
    return [s for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH"))]


def test_a_chain_of_nine_levels_is_followed_down_to_depth_seven_for_a_depth_of_eight(world):
    owner = "ticket:7"
    for n in range(9):
        born(world, f"n{n}", owner)
        owner = key(world, f"n{n}")
    got = world.assignments.chains.reach(["ticket:7"], 8)["ticket:7"]
    assert [(a.depth, a.name) for a in got.assignments] == [(n, f"n{n}") for n in range(8)]
    shallow = world.assignments.chains.reach(["ticket:7"], 3)["ticket:7"]
    assert [a.depth for a in shallow.assignments] == [0, 1, 2]


def test_two_parents_whose_children_were_born_in_turn_keep_each_level_in_its_parents_order(world):
    first = born(world, "p1", "ticket:7", role="a").name
    second = born(world, "p2", "ticket:7", role="b").name
    for child, parent in (("c1", first), ("c2", second), ("c3", first), ("c4", second)):
        born(world, child, key(world, parent), role="c")
    got = world.assignments.chains.reach(["ticket:7"], 8)["ticket:7"]
    # a level is its parents' order (the newest first: p2, p1), then each one's children, the newest first: not the level's newest first
    assert [a.name for a in got.assignments] == ["p2", "p1", "c4", "c2", "c3", "c1"]
    assert [a.name for a in got.below()] == [s.name for a in got.assignments if a.depth for s in a.sessions]


def test_an_owner_with_nothing_has_an_empty_reach_and_the_sessions_given_by_hand_are_apart(world):
    world.sessions.tell(Tell(name="by-hand", text="x", owner="ticket:8", role="lead", start=Start(cwd="/w")), DIRECTOR)
    got = world.assignments.chains.reach(["ticket:7", "ticket:8"], 8)
    assert (got["ticket:7"].assignments, got["ticket:7"].direct) == ((), ())
    assert [s.name for s in got["ticket:8"].direct] == ["by-hand"] and got["ticket:8"].assignments == ()


def test_the_current_session_of_an_assignment_is_the_live_one_before_an_archived_one_and_the_last_saved_among_equals(world):
    world.at = "2026-11-10T10:00:00Z"
    born(world, "lead-1", "ticket:7")
    owner = key(world, "lead-1")
    first = world.sessions.tell(Tell(name="s1", text="x", owner=owner, role="lead", start=Start(cwd="/w")), DIRECTOR).session
    store = world.sessions._store  # a relief births a second session of the role: here it is saved as a copy, in the same second
    store.save_session(replace(store.session(first), id="second", name="s2"))
    world.sessions.archive(first, DIRECTOR)
    ids = [first, "second"]
    seen = world.assignments.chains.reach(["ticket:7"], 8)["ticket:7"]
    oracle = world.assignments.owned_by(["ticket:7"])["ticket:7"]
    assert [s.name for s in seen.assignments[0].sessions] == [s.name for s in oracle.sessions]
    assert seen.current().name == oracle.current().name
    world.sessions.archive(ids[1], DIRECTOR)
    seen = world.assignments.chains.reach(["ticket:7"], 8)["ticket:7"]
    oracle = world.assignments.owned_by(["ticket:7"])["ticket:7"]
    assert len(ids) == len({s.id for s in seen.assignments[0].sessions}) == 2 and seen.current().id == oracle.current().id
    assert (seen.assignment().key, seen.assignment().archived) == (oracle.assignment().key, oracle.assignment().archived)


def test_the_label_of_the_handler_is_the_one_find_gives(world):
    born(world, "lead-1", "ticket:7")
    handler = world.assignments.chains.reach(["ticket:7"], 8)["ticket:7"].current()
    assert handler.label == world.assignments.owned_by(["ticket:7"])["ticket:7"].current().label


def test_a_reach_unlabelled_says_the_same_work_each_session_by_its_name_and_asks_no_label(world, monkeypatch):
    born(world, "lead-1", "ticket:7")
    born(world, "aide", key(world, "lead-1"), role="aide")
    shown = world.assignments.chains.reach(["ticket:7"], 8)["ticket:7"]

    def asked(owners):
        raise AssertionError("no label is read")

    monkeypatch.setattr(world.assignments.chains, "labels", asked)
    bare = world.assignments.chains.reach(["ticket:7"], 8, labelled=False)["ticket:7"]
    assert bare.current().label == bare.current().name != shown.current().label  # its name, not « <agent> · … »
    assert replace(bare.current(), label=shown.current().label) == shown.current()
    assert [s.id for s in bare.below()] == [s.id for s in shown.below()] and len(bare.assignments) == 2


def test_the_queries_of_reach_do_not_depend_on_the_number_of_delegations(world):
    born(world, "lead-1", "ticket:7", finish=True)
    few = len(queries(world, lambda: world.assignments.chains.reach(["ticket:7"], 8)))
    owner = key(world, "lead-1")
    for n in range(6):
        born(world, f"d{n}", owner, role="d", finish=True)
        owner = key(world, f"d{n}") if n % 2 else owner
    assert len(queries(world, lambda: world.assignments.chains.reach(["ticket:7"], 8))) == few
    assert len(world.assignments.chains.reach(["ticket:7"], 8)["ticket:7"].assignments) == 7


def test_the_session_ids_below_owners_are_those_of_their_reach_read_without_their_states(world, monkeypatch):
    first = born(world, "p1", "ticket:7", role="a").name
    born(world, "c1", key(world, first), role="c")
    world.sessions.tell(Tell(name="by-hand", text="x", owner="ticket:7", role="lead", start=Start(cwd="/w")), DIRECTOR)
    born(world, "other", "ticket:8")
    reach = world.assignments.chains.reach(["ticket:7", "ticket:8", "ticket:9"], 8)
    wanted = {o: {s.id for s in [*r.direct, *(s for a in r.assignments for s in a.sessions)]} for o, r in reach.items()}

    def refused(ids):
        raise AssertionError("the states are not read")

    monkeypatch.setattr(world.sessions, "states", refused)
    got = world.assignments.chains.session_ids(["ticket:7", "ticket:8", "ticket:9"], 8)
    assert {o: set(ids) for o, ids in got.items()} == wanted and got["ticket:9"] == [] and len(got["ticket:7"]) == 3
    few = len(queries(world, lambda: world.assignments.chains.session_ids(["ticket:7"], 8)))
    assert len(queries(world, lambda: world.assignments.chains.session_ids(["ticket:7", "ticket:8", "ticket:9"], 8))) == few


def test_a_reached_assignment_carries_the_thread_it_was_born_with_and_so_does_a_delegation(world):
    world.assignments.tell(
        AssignmentTell(name="a", text="x", birth=Birth(role="lead", owner="ticket:x", cwd="/w", thread="stage:todo")), DIRECTOR
    )
    world.assignments.tell(
        AssignmentTell(name="b", text="x", birth=Birth(role="aide", owner=key(world, "a"), cwd="/w", thread="task:3")), DIRECTOR
    )
    got = world.assignments.chains.reach(["ticket:x"], 8)["ticket:x"]
    assert {a.name: a.thread for a in got.assignments} == {"a": "stage:todo", "b": "task:3"}

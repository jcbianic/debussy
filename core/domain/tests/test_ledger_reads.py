"""The reads the engine and the console repeat find their rows by an index: none scans a table that only grows (the runs, the messages,
the jobs, the cards). Each verb is called through its interface on the World's ledger; every query it sent is asked for its plan. A
scan read from the newest row back and stopped by its limit (`ORDER BY id DESC LIMIT`) reads no more than it keeps, and a scan of a
partial index no more than the few rows its WHERE holds: both are bounded."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from debussy.agent import AssignmentTell, Birth
from debussy.artifact import Artifacts
from debussy.card import NewCard, Split, SubCard
from debussy.kernel.caller import DIRECTOR
from debussy.session import SetCeilings, Start, Tell

BOARD = """
[board]
name = "Découpage"

[[types]]
id = "spike"
label = "Essai"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""

GROWING = {"runs", "messages", "jobs", "cards", "a"}  # `a`: the assignments, in the climb below an owner
BOUNDED = "ORDER BY id DESC LIMIT"


def scans(world: Any, act: Callable[[], object]) -> list[str]:
    """The plans of what `act` sent to the ledger that scan a growing table, each with its query."""
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        act()
    finally:
        world.ledger.db.set_trace_callback(None)
    partial = {r[0] for r in world.ledger.db.execute("SELECT name FROM sqlite_master WHERE type = 'index' AND sql LIKE '% WHERE %'")}
    found = []
    for sql in dict.fromkeys(s for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH"))):
        for row in world.ledger.db.execute("EXPLAIN QUERY PLAN " + sql):
            step = str(row[3]).split()
            if step[0] == "SCAN" and step[1] in GROWING and BOUNDED not in sql and not partial & set(step):
                found.append(f"{row[3]}: {sql}")
    return found


def test_the_live_runs_a_period_s_spend_and_a_session_s_messages_are_read_by_an_index(world):
    world.sessions.set_ceilings(SetCeilings(budget_usd=5, period="day"), DIRECTOR)
    told = world.sessions.tell(Tell(name="a", text="x", start=Start(cwd="/w")), DIRECTOR)
    world.sessions.tell(Tell(name="a", text="encore"), DIRECTOR)
    assert scans(world, lambda: (world.sessions.capacity(), world.sessions.get("a"), world.sessions.sweep())) == []
    world.agent.finish(told.run)
    assert scans(world, world.sessions.sweep) == []


def test_the_line_of_jobs_is_read_by_an_index(world):
    for _ in range(3):
        world.queue.submit(["true"], "/w", DIRECTOR, detached=True)
    assert (
        scans(world, lambda: (world.queue.list(0), world.queue.get(1), world.queue.held(), world.queue.sweep(), world.queue.report(bool)))
        == []
    )


def test_a_card_s_sub_cards_are_read_by_an_index(world):
    world.define("cut", BOARD)
    mother = world.cards.create(NewCard(title="Regrouper", board="cut")).id
    world.cards.split(str(mother), Split(cards=[SubCard(title="Lien"), SubCard(title="Rendu")]))
    assert scans(world, lambda: world.cards.get(str(mother))) == []


def test_the_messages_sessions_sent_are_read_by_an_index(world):
    told = world.sessions.tell(Tell(name="a", text="x", start=Start(cwd="/w")), DIRECTOR)
    world.sessions.tell(Tell(name="b", text="y", start=Start(cwd="/w")), DIRECTOR)
    ids = [world.sessions.get("a").session.id, world.sessions.get("b").session.id]
    assert told.run
    assert scans(world, lambda: world.sessions.sent(ids)) == []
    plans = []
    world.ledger.db.set_trace_callback(lambda s: plans.append(s) if "messages" in s and s.lstrip().upper().startswith("SELECT") else None)
    world.sessions.sent(ids)
    world.ledger.db.set_trace_callback(None)
    assert any("messages_sender" in str(r[3]) for sql in plans for r in world.ledger.db.execute("EXPLAIN QUERY PLAN " + sql))


def test_the_tree_of_an_assignment_is_computed_once_and_read_by_the_owner_indexes(world):
    """`Assignments.costs` walks the delegations and sessions below an assignment: the recursion's table is materialized, each step
    finds its rows by `(owner_kind, owner_ref)` with the reference already text, and no step scans `assignments` or `sessions`."""
    world.at = "2026-11-10T10:00:00Z"
    for name, owner in (("lead-1", "ticket:1"), ("writer", "assignment:1"), ("lead-b", "assignment:2")):
        told = world.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=name.split("-")[0], owner=owner)), DIRECTOR)
        world.agent.finish(told.run, cost=1.0)
        world.sessions.sweep()
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        world.at = "2026-11-12T10:00:00Z"
        world.assignments.costs("lead")
    finally:
        world.ledger.db.set_trace_callback(None)
    trees = list(dict.fromkeys(s for s in sent if s.lstrip().upper().startswith("WITH RECURSIVE") and "d(root" in s))
    assert trees
    for sql in trees:
        plan = [str(r[3]) for r in world.ledger.db.execute("EXPLAIN QUERY PLAN " + sql)]
        assert any(p.startswith("MATERIALIZE d") for p in plan), plan
        assert not any(p.startswith("CO-ROUTINE d") for p in plan), plan
        by_owner = [p for p in plan if "assignments_owner" in p or "sessions_owner" in p]
        assert by_owner and all("owner_ref=?" in p for p in by_owner), plan
        assert not [p for p in plan if p.startswith("SCAN") and p.split()[1] in {"assignments", "sessions", "c", "s"}], plan


def test_a_list_of_sessions_or_of_assignments_is_cut_and_counted_on_an_index_alone(world):
    """There are thousands of them, each some 4 KB of what it was launched with: a page, its total and its counts by status read the
    rows of those they show, never a row to know whether it is one of them."""
    for n in range(3):
        _birth(world, f"lead-{n}", f"ticket:{n}")
    lists = (
        lambda: world.sessions.list(limit=2),
        lambda: world.sessions.list(limit=2, roots=True, status="ended"),
        lambda: world.assignments.list(limit=2),
        lambda: world.assignments.list(limit=2, archived=True),
    )
    for act in lists:
        sent: list[str] = []
        world.ledger.db.set_trace_callback(sent.append)
        try:
            act()
        finally:
            world.ledger.db.set_trace_callback(None)
        plans = [str(r[3]) for s in dict.fromkeys(sent) if " FROM " in s for r in world.ledger.db.execute("EXPLAIN QUERY PLAN " + s)]
        whole = [p for p in plans if p.startswith("SCAN") and p.split()[1] in {"sessions", "assignments", "s", "x"}]
        assert whole and all("COVERING INDEX" in p for p in whole), whole


def test_the_sessions_below_one_and_their_runs_are_read_from_it_alone(world):
    """By who their owner is, then by their ids. The reads say in which order the tables are joined: left free, SQLite's planner starts,
    in some of its versions, from every session or from every run."""
    told = world.sessions.tell(Tell(name="a", text="x", start=Start(cwd="/w")), DIRECTOR)
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        world.sessions.states([told.session])
        world.sessions.tree(told.session)
        world.sessions.trees([told.session])
        world.sessions.runs_of([told.session])
        world.sessions.by_model([f"session:{told.session}"])
    finally:
        world.ledger.db.set_trace_callback(None)
    below = [s for s in dict.fromkeys(sent) if s.startswith("WITH RECURSIVE")]
    assert len(below) == 5
    for sql in below:
        plan = [str(r[3]) for r in world.ledger.db.execute("EXPLAIN QUERY PLAN " + sql)]
        assert not [p for p in plan if p.startswith("SCAN") and p.split()[1] in {"sessions", "runs", "s", "r"}], plan
        assert all("owner_ref=?" in p for p in plan if "sessions_owner" in p), plan


def test_what_the_runs_of_a_role_said_of_their_servers_is_found_from_its_sessions(world):
    _birth(world, "lead-1", "ticket:1")
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        world.sessions.servers_seen(["lead"])
    finally:
        world.ledger.db.set_trace_callback(None)
    plan = [str(r[3]) for s in sent for r in world.ledger.db.execute("EXPLAIN QUERY PLAN " + s)]
    assert any("SEARCH s USING INDEX sessions_role" in p for p in plan), plan
    assert not [p for p in plan if p.startswith("SCAN") and p.split()[1] in {"s", "r", "x", "y"}], plan


def test_what_many_owners_hold_is_read_by_their_key(world):
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    Artifacts(world.ledger, media=Path("unused")).of_each(["ticket:12", "ticket:13"])
    world.ledger.db.set_trace_callback(None)
    [read] = sent
    plan = " / ".join(str(r[3]) for r in world.ledger.db.execute("EXPLAIN QUERY PLAN " + read))
    assert "SEARCH artifacts" in plan and "SCAN artifacts" not in plan, plan


def _birth(world, name: str, owner: str):
    return world.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role="lead", owner=owner)), DIRECTOR)


def test_the_owner_of_an_assignment_is_found_by_the_primary_key(world):
    _birth(world, "a", "ticket:1")
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        world.assignments.list(archived=None)
    finally:
        world.ledger.db.set_trace_callback(None)
    queries = [s for s in dict.fromkeys(sent) if "JOIN assignments o" in s and s.lstrip().upper().startswith("SELECT")]
    assert queries  # the page (its count reads the table alone, with no join)
    for sql in queries:
        plan = [str(r[3]) for r in world.ledger.db.execute("EXPLAIN QUERY PLAN " + sql)]
        assert any("SEARCH o USING INTEGER PRIMARY KEY" in p for p in plan), plan
        assert not any(p.startswith("SCAN o") for p in plan), plan


def test_what_an_owner_gave_an_agent_is_found_from_the_owner(world):
    """An owner has a few assignments, an agent hundreds: SQLite, which keeps no statistics here, would take the agent's index."""
    _birth(world, "a", "ticket:1")
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        world.assignments.list(owner="ticket:1", role="lead")
    finally:
        world.ledger.db.set_trace_callback(None)
    plans = [
        str(r[3]) for s in dict.fromkeys(sent) if "FROM assignments x" in s for r in world.ledger.db.execute("EXPLAIN QUERY PLAN " + s)
    ]
    found = [p for p in plans if p.startswith(("SEARCH x", "SCAN x"))]
    assert found and all("assignments_owner" in p or "PRIMARY KEY" in p for p in found), plans


def test_an_assignment_is_named_for_its_owner_only_by_a_canonical_reference(world):
    _birth(world, "parent", "ticket:1")
    _birth(world, "child", "assignment:1")
    refs = ["abc", "", "0", "01", " 1", "1abc"]
    for i, ref in enumerate(refs):
        _birth(world, f"odd-{i}", "ticket:9")
        world.ledger.db.execute("UPDATE assignments SET owner_kind = 'assignment', owner_ref = ? WHERE name = ?", (ref, f"odd-{i}"))
    found = {a.name: a for a in world.assignments.list(archived=None, named=False).assignments}
    assert found["child"].owner_name == "parent"
    for i, ref in enumerate(refs):
        assert found[f"odd-{i}"].owner_name != "parent", ref


def test_the_costs_of_an_agent_scan_no_table_that_grows(world):
    """`Assignments.costs` reads the sessions of the agent's assignments in one joined read, by the owner index."""
    world.at = "2026-11-10T10:00:00Z"
    for n in range(3):
        told = world.assignments.tell(AssignmentTell(name=f"lead-{n}", text="x", birth=Birth(role="lead", owner=f"ticket:{n}")), DIRECTOR)
        world.agent.finish(told.run, cost=1.0)
        world.sessions.sweep()
    world.at = "2026-11-12T10:00:00Z"
    assert scans(world, lambda: world.assignments.costs("lead")) == []


def test_the_board_and_the_line_scan_no_table_that_grows(world):
    """A board's column and the engine's line read what works for the cards through `Assignments.reach`, by the owner indexes."""
    world.at = "2026-11-19T10:00:00Z"
    world.define(
        "col",
        BOARD.replace('[[states]]\nid = "framing"', '[[states]]\nid = "framing"').replace(
            'id = "spike"\nlabel = "Essai"', 'id = "spike"\nlabel = "Essai"\nhandler = "card-handler"'
        ),
    )
    for n in range(3):
        card = world.cards.create(NewCard(title=f"Carte {n}", board="col")).id
        owner = world.cards.get(str(card)).handler.owner
        for level in range(3):
            told = world.assignments.tell(AssignmentTell(name=f"d{n}-{level}", text="x", birth=Birth(role="helper", owner=owner)), DIRECTOR)
            owner = f"assignment:{world.assignments.get(told.name).assignment.id}"
    assert scans(world, lambda: world.cards.reads.on_board("col")) == []
    assert scans(world, lambda: world.cards._pass.line("col", world.cards._cycle_for("col"))) == []


def test_the_sessions_costs_of_assignments_are_read_with_the_list_outside_and_the_owner_index_inside(world):
    """`session_costs` drives from its `json_each` list and finds each assignment's sessions by `(owner_kind, owner_ref)`: the
    planner must not scan `sessions` with the list as the inner loop."""
    world.at = "2026-11-10T10:00:00Z"
    for name in ("lead-1", "lead-2"):
        told = _birth(world, name, "ticket:1")
        world.agent.finish(told.run, cost=1.0)
        world.sessions.sweep()
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        world.assignments.costs("lead")
    finally:
        world.ledger.db.set_trace_callback(None)
    queries = [s for s in dict.fromkeys(sent) if "FROM json_each" in s and "COUNT(*) FROM runs" in s]
    assert queries
    for sql in queries:
        plan = [str(r[3]) for r in world.ledger.db.execute("EXPLAIN QUERY PLAN " + sql)]
        assert plan[0].startswith("SCAN j"), plan
        assert any(p.startswith("SEARCH s USING INDEX") and "owner_ref=?" in p for p in plan), plan
        assert not any(p.startswith("SCAN s") for p in plan), plan

"""The reads the engine and the console repeat find their rows by an index: none scans a table that only grows (the runs, the messages,
the jobs, the cards). Each verb is called through its interface on the World's ledger; every query it sent is asked for its plan. A
scan read from the newest row back and stopped by its limit (`ORDER BY id DESC LIMIT`) reads no more than it keeps, and a scan of a
partial index no more than the few rows its WHERE holds: both are bounded."""

from collections.abc import Callable
from typing import Any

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
"""

GROWING = {"runs", "messages", "jobs", "cards"}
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
    world.sessions.tell(Tell(name="a", text="encore"), DIRECTOR)  # queued while it runs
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

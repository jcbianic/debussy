"""The Session brick's tables: rows in and out, the lookups, the read that carries counts and names, the queue of messages."""

import sqlite3

import pytest

from debussy.kernel.caller import Caller, Owner, engine
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session.model import Event, Message, Run, RunStatus, SessionEntry
from debussy.session.store import SORTS, SessionStore


def sess(i, name=None, **kw):
    return SessionEntry(**{"id": f"{i:08d}-aaaa", "name": name or f"s{i}", "started_at": f"2026-11-08T10:00:{i:02d}Z", **kw})


def sid(i):
    return f"{i:08d}-aaaa"


@pytest.fixture
def store():
    return SessionStore(open_ledger(":memory:"))


def test_session_round_trips_every_field(store):
    s = sess(
        1,
        owner=Owner("ticket", "12"),
        requester=Caller("session", "x"),
        status="done",
        cwd="/w",
        model="sonnet",
        effort="max",
        role="checker",
        title="Relecture de la partie A",
        thread="fil-1",
        ended_at="e",
        cost_usd=1.5,
        archived_at="a",
        archived_reason="fini",
    )
    store.save_session(s)
    assert store.session(s.id) == s


def test_save_session_updates_in_place(store):
    store.save_session(sess(1))
    store.save_session(sess(1, status="running"))
    assert [x.entry.status for x in store.listed()] == ["running"]


def test_lookup_by_id_name_and_prefix(store):
    store.save_session(sess(1, "alpha"))
    store.save_session(sess(2, "beta"))
    assert store.session("alpha").id == sid(1) and store.session("00000002").name == "beta"
    assert store.session("0000") is None
    assert store.session("000") is None
    assert store.session("nope") is None and store.session("") is None


def test_prefix_wildcards_are_not_patterns(store):
    store.save_session(sess(1))
    assert store.session("%%%%") is None and store.session("____") is None


def test_a_name_is_unique_among_the_sessions_not_archived(store):
    store.save_session(sess(1, "alpha"))
    assert store.name_taken("alpha") and not store.name_taken("beta")
    with pytest.raises(sqlite3.IntegrityError):
        store.save_session(sess(2, "alpha"))
    store.save_session(sess(1, "alpha", archived_at="a"))
    assert not store.name_taken("alpha")
    store.save_session(sess(2, "alpha"))
    assert store.session("alpha").id == sid(2)


def test_an_archived_name_resolves_to_the_newest_that_carried_it(store):
    store.save_session(sess(1, "alpha", archived_at="a"))
    store.save_session(sess(2, "alpha", archived_at="a"))
    assert store.session("alpha").id == sid(2)


def test_the_ledger_refuses_a_status_it_does_not_know_and_an_owner_that_is_not_a_word(store):
    with pytest.raises(sqlite3.IntegrityError):
        store.save_session(sess(1, status="sleeping"))
    for kind in ("", "Ticket", "engine"):
        with pytest.raises(sqlite3.IntegrityError):
            store.save_session(sess(1, owner=Owner(kind, "1")))
    store.save_session(sess(1, owner=Owner("whatever-brick", "7")))  # any other word: Session names no brick
    assert (s := store.session(sid(1))) is not None and s.owner == Owner("whatever-brick", "7")


def test_listed_filters_and_orders_newest_first(store):
    store.save_session(sess(1, status="done", thread="a", archived_at="x"))
    store.save_session(sess(2, status="running", thread="a", role="r", owner=Owner("ticket", "12")))
    store.save_session(sess(3, status="running", thread="b"))

    def names(**kw):
        return [x.entry.name for x in store.listed(**kw)]

    assert names() == ["s3", "s2", "s1"]
    assert names(archived=False) == ["s3", "s2"] and names(archived=True) == ["s1"]
    assert names(status="running", thread="a") == ["s2"] and names(role="r") == ["s2"] and names(id=sid(3)) == ["s3"]
    assert names(owner=Owner("ticket", "12")) == ["s2"] and names(owner=Owner()) == ["s3", "s1"]
    assert names(limit=1) == ["s3"]


def test_listed_counts_runs_and_pending_and_names_the_sessions_behind_owner_and_requester(store):
    store.save_session(sess(1, "parent"))
    store.save_session(sess(2, "child", owner=Owner("session", sid(1)), requester=Caller("session", sid(1))))
    store.save_run(Run("r1", sid(2), 1, "done", "t"))
    store.add_message(Message(sid(2), "t", "un", state="delivered", run="r1"))
    store.add_message(Message(sid(2), "t", "deux"))
    [child] = store.listed(id=sid(2))
    assert (child.runs, child.pending, child.owner_name, child.requester_name) == (1, 1, "parent", "parent")
    [parent] = store.listed(id=sid(1))
    assert (parent.runs, parent.pending, parent.owner_name, parent.requester_name) == (0, 0, "", "")


def test_listed_dates_the_oldest_message_that_waits_and_forgets_it_once_delivered(store):
    store.save_session(sess(1))
    assert store.listed(id=sid(1))[0].pending_since == ""
    first = store.add_message(Message(sid(1), "t1", "un"))
    second = store.add_message(Message(sid(1), "t2", "deux"))
    assert store.listed(id=sid(1))[0].pending_since == "t1"
    store.deliver([first.id], "r1", "t3")
    assert store.listed(id=sid(1))[0].pending_since == "t2"
    store.deliver([second.id], "r1", "t3")
    assert store.listed(id=sid(1))[0].pending_since == ""


def test_runs_round_trip_and_order(store):
    store.save_session(sess(1))
    r2 = Run("r2", sid(1), 2, "running", "t2", engine("sweep"), pid=7)
    r1 = Run(
        "r1",
        sid(1),
        1,
        "stopped",
        "t1",
        ended_at="e",
        cost_usd=0.5,
        turns=3,
        result="ok",
        exit_code=0,
        transcript="/t",
        stop_reason="assez",
    )
    store.save_run(r2)
    store.save_run(r1)
    assert store.runs(sid(1)) == [r1, r2] and store.run("r1") == r1 and store.run("ghost") is None
    assert store.live_runs() == [r2] and store.count_live_runs() == 1
    store.save_run(Run("r2", sid(1), 2, "done", "t2", ended_at="e"))
    assert store.count_live_runs() == 0


def test_run_numbers_are_unique_per_session(store):
    store.save_session(sess(1))
    store.save_run(Run("r1", sid(1), 1, "done", "t"))
    with pytest.raises(sqlite3.IntegrityError):
        store.save_run(Run("r2", sid(1), 1, "done", "t"))


def test_messages_queue_deliver_and_undeliver(store):
    store.save_session(sess(1))
    a = store.add_message(Message(sid(1), "t1", "un"))
    b = store.add_message(Message(sid(1), "t2", "deux"))
    assert (a.id, b.id) == (1, 2) and store.count_pending() == 2
    assert [m.body for m in store.pending(sid(1))] == ["un", "deux"]
    assert store.deliver([a.id], "r1", "t3") == 1
    assert store.deliver([a.id], "r9", "t4") == 0
    assert store.deliver([], "r1", "t") == 0
    assert [(m.state, m.run) for m in store.messages(sid(1))] == [("delivered", "r1"), ("pending", "")]
    assert store.undeliver("r1") == 1 and store.count_pending() == 2


def test_waiting_lists_the_sessions_to_wake_archived_or_not(store):
    store.save_session(sess(1))
    store.save_session(sess(2))
    store.save_session(sess(3))
    store.save_session(sess(4, archived_at="a"))
    for i in (1, 2, 4):
        store.add_message(Message(sid(i), "t", "x"))
    store.save_run(Run("r2", sid(2), 1, "running", "t"))
    assert [s.name for s in store.waiting()] == ["s1", "s4"]
    store.save_run(Run("r2", sid(2), 1, "done", "t"))
    assert [s.name for s in store.waiting()] == ["s1", "s2", "s4"]


def test_transaction_commits_or_rolls_back(store):
    with store.transaction():
        store.save_session(sess(1))
    with pytest.raises(RuntimeError), store.transaction():
        store.save_session(sess(2))
        raise RuntimeError("boom")
    assert [x.entry.name for x in store.listed()] == ["s1"]


def test_events_trail(store):
    for i in range(3):
        store.log(Event(f"t{i}", Caller("session", "x"), "tell", sid(1), f"r{i}", detail=str(i)))
    evs = store.events(sid(1), limit=2)
    assert [e.detail for e in evs] == ["2", "1"] and evs[0].actor == Caller("session", "x") and len(store.events(sid(1))) == 3


def test_the_file_persists_across_openings(tmp_path):
    path = tmp_path / "deep" / "debussy.sqlite"
    SessionStore(open_ledger(path, migrate=True)).save_session(sess(1, "alpha"))
    assert [x.entry.name for x in SessionStore(open_ledger(path, migrate=True)).listed()] == ["alpha"]


def test_migration_2_gives_a_message_its_sender_as_a_caller_and_a_session_its_title(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[:1], migrate=True)
    ins = (
        "INSERT INTO sessions (id, name, started_at, owner_kind, requester_kind, status) VALUES (?, ?, 't', 'director', 'director', 'done')"
    )
    old.db.execute(ins, ("id-mother", "mother"))
    old.db.execute(ins, ("id-kid", "kid"))
    old.db.execute(ins, ("id-twin1", "twin"))
    old.db.execute("UPDATE sessions SET archived_at='t' WHERE id='id-twin1'")
    old.db.execute(ins, ("id-twin2", "twin"))  # "twin" names two sessions: it resolves to none
    for who in ("director", "mother", "sweep", "twin"):
        old.db.execute("INSERT INTO messages (session_id, at, sender, body) VALUES ('id-kid', 't', ?, 'x')", (who,))
    ledger = open_ledger(path, migrate=True)
    assert (ledger.version, ledger.migrated_from) == (len(MIGRATIONS), 1)
    store = SessionStore(ledger)
    assert [m.by for m in store.messages("id-kid")] == [
        Caller("director"),
        Caller("session", "id-mother"),
        Caller("engine", "sweep"),
        Caller("engine", "twin"),
    ]
    assert (s := store.session("id-kid")) is not None and s.title == ""


def test_migration_3_opens_the_owner_and_keeps_every_row(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[:2], migrate=True)
    old.db.execute(
        "INSERT INTO sessions (id, name, started_at, owner_kind, owner_ref, requester_kind, status, title, archived_at)"
        " VALUES ('id-a', 'alpha', 't', 'session', 'id-b', 'director', 'done', 'Un titre', 'x')"
    )
    old.db.execute(
        "INSERT INTO sessions (id, name, started_at, owner_kind, requester_kind, status) VALUES ('id-b', 'beta', 't', 'director', 'director', 'held')"
    )
    old.db.execute("INSERT INTO runs (id, session_id, n, status, started_at, by_kind) VALUES ('r1', 'id-a', 1, 'done', 't', 'director')")
    old.db.execute(
        "INSERT INTO messages (session_id, at, sender, sender_kind, sender_ref, body) VALUES ('id-a', 't', 'beta', 'session', 'id-b', 'x')"
    )
    del old
    store = SessionStore(open_ledger(path, migrate=True))
    assert (a := store.session("id-a")) is not None
    assert (a.owner, a.title, a.archived_at, store.run("r1") is not None) == (Owner("session", "id-b"), "Un titre", "x", True)
    assert [m.by for m in store.messages("id-a")] == [Caller("session", "id-b")]
    columns = [r["name"] for r in store._db.execute("PRAGMA table_info(messages)")]
    indexes = {r["name"] for r in store._db.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='sessions'")}
    assert "sender" not in columns and {"sessions_live_name", "sessions_name", "sessions_owner"} <= indexes
    store.save_session(sess(3, owner=Owner("ticket", "12")))
    with pytest.raises(sqlite3.IntegrityError):  # the runs still point at the sessions
        store.save_run(Run("r9", "nobody", 1, "done", "t"))


def test_a_message_keeps_the_caller_that_told_it(store):
    store.save_session(sess(1))
    m = store.add_message(Message(sid(1), "t", "x", by=Caller("session", "id-alpha")))
    assert store.messages(sid(1)) == [m] and m.by == Caller("session", "id-alpha") and m.id is not None


def test_listed_pages_with_an_offset_and_counted_says_how_many_match(store):
    for i in range(1, 6):
        store.save_session(sess(i, status="done" if i % 2 else "running"))

    def names(**kw):
        return [x.entry.name for x in store.listed(**kw)]

    assert names(limit=2) == ["s5", "s4"] and names(limit=2, offset=2) == ["s3", "s2"] and names(limit=2, offset=4) == ["s1"]
    assert names(offset=3) == ["s2", "s1"]
    assert store.counted() == 5 and store.counted(status="done") == 3
    assert store.counted(archived=True) == 0 and store.counted(statuses=("running", "done")) == 5
    assert names(statuses=("running",)) == ["s4", "s2"]


def test_a_page_shows_what_the_whole_list_shows_at_its_place_in_every_order(store):
    statuses: tuple[RunStatus, ...] = ("done", "failed", "running")
    for i in range(1, 8):  # two by two of one second, of one cost and of one status: the last saved comes first among equals
        owner = Owner("session", sid(1)) if i > 4 else Owner("ticket", "12")
        at, status = f"2026-11-08T10:00:{i // 2:02d}Z", statuses[i % 3]
        store.save_session(sess(i, started_at=at, status=status, cost_usd=float(i // 3), owner=owner))
        store.save_run(Run(f"r{i}", sid(i), 1, status, at, result=f"rapport {i}"))
        store.add_message(Message(sid(i), "t", "un", by=Caller("session", sid(1)), state="delivered" if i % 2 else "pending"))
    for sort in SORTS:
        for asc in (False, True):
            for query in ("", "s1"):  # what a session of `s1` is found by, its owner's name, is read by a search alone
                whole = store.listed(sort=sort, asc=asc, query=query)
                assert len(whole) == store.counted(query=query) == (4 if query else 7)
                pages = [x for at in range(0, 8, 3) for x in store.listed(sort=sort, asc=asc, query=query, limit=3, offset=at)]
                assert pages == whole, (sort, asc, query)
    assert [x.entry.name for x in store.listed()] == ["s7", "s6", "s5", "s4", "s3", "s2", "s1"]
    assert [x.entry.name for x in store.listed(asc=True)] == ["s1", "s3", "s2", "s5", "s4", "s7", "s6"]


def test_listed_searches_name_id_role_thread_folder_and_owner_ignoring_case(store):
    store.save_session(sess(1, name="alpha", thread="fil-Compta", cwd="/work/garden"))
    store.save_session(sess(2, name="beta", role="Checker", owner=Owner("ticket", "12")))
    store.save_session(sess(3, name="gamma", owner=Owner("session", sid(1))))

    def names(q):
        return [x.entry.name for x in store.listed(query=q)]

    assert names("ALPHA") == ["gamma", "alpha"]
    assert names("compta") == ["alpha"]
    assert names("garden") == ["alpha"] and names("checker") == ["beta"] and names("00000002") == ["beta"]
    assert names("ticket") == ["beta"] and names("director") == ["alpha"]
    assert names("  beta ") == ["beta"] and names("zzz") == []
    assert store.counted(query="alpha") == 2


def test_spent_sums_the_cost_of_the_runs_started_since_a_moment(store):
    store.save_session(sess(1))
    for n, (at, cost) in enumerate([("2026-11-01T09:00:00Z", 4.0), ("2026-11-08T09:00:00Z", 1.0), ("2026-11-08T10:00:00Z", None)], 1):
        store.save_run(Run(id=f"r{n}", session=sid(1), n=n, status="done", started_at=at, cost_usd=cost))
    assert (
        store.spent("2026-11-08T00:00:00Z") == 1.0
        and store.spent("2026-10-01T00:00:00Z") == 5.0
        and store.spent("2027-01-01T00:00:00Z") == 0.0
    )


def test_what_the_hub_spent_leaves_out_the_sessions_given_to_another_runner(store):
    def ran(i, runner, cost):
        store.save_session(sess(i, runner=runner))
        store.save_run(Run(id=f"r{i}", session=sid(i), n=1, status="done", started_at="2026-11-08T09:00:00Z", cost_usd=cost))

    since = "2026-11-08T00:00:00Z"
    ran(1, "", 1.0)
    ran(2, "", 0.5)
    assert (store.spent(since), store.spent(since, "r-1")) == (1.5, 0.0)
    ran(3, "r-1", 4.0)
    assert (store.spent(since), store.spent(since, "r-1")) == (1.5, 4.0)


def test_by_status_counts_the_sessions_not_archived(store):
    store.save_session(sess(1, status="done"))
    store.save_session(sess(2, status="done"))
    store.save_session(sess(3, status="failed", archived_at="a"))
    store.save_session(sess(4, status="running"))
    assert store.by_status() == {"done": 2, "running": 1}


def test_a_session_keeps_the_runner_it_was_born_at_and_a_row_of_before_is_the_hub_s(store):
    store.save_session(sess(1, runner="r-1"))
    store.save_session(sess(2))
    assert [store.session(n).runner for n in ("s1", "s2")] == ["r-1", ""]
    indexes = {r["name"] for r in store._db.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='sessions'")}
    assert "sessions_runner" in indexes


@pytest.mark.proves("577:T1.3")
def test_what_the_capacity_reads_of_the_runs_walks_the_runs_and_not_every_session_of_the_runner():
    """`spent` and `last_rate_limits` start from the runs' own indexes (a period, a rate limit): a runner holds thousands of sessions, a
    period or the last limit read only a few runs, so starting from the runner's sessions costs ~30 ms each on a real ledger."""
    ledger = open_ledger(":memory:")
    store = SessionStore(ledger)
    store.save_session(sess(1))
    store.save_run(Run(id="r1", session=sid(1), n=1, status="done", started_at="2026-11-08T09:00:00Z", cost_usd=1.0, rate_limits_at="x"))
    sql: list[str] = []
    ledger.db.set_trace_callback(sql.append)
    store.spent("2026-11-08T00:00:00Z")
    store.last_rate_limits()
    queries = [q for q in sql if "FROM runs" in q and q.startswith("SELECT")]
    assert len(queries) == 2
    for query in queries:
        plan = " ".join(r[3] for r in ledger.db.execute("EXPLAIN QUERY PLAN " + query))  # the trace says the statement with its values
        assert "sessions_runner" not in plan, plan

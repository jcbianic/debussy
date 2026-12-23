"""What the runs said of each MCP server, kept once a run has ended (`run_servers`, V20) and aggregated over a role's last 30 days
(`servers_seen`). Through `Sessions`, on a FakeAgent and an in-memory ledger; the pure reading of a trace on its own."""

import contextlib
import sqlite3

from conftest import touching
from debussy.session import Kit, McpServer, Sessions, Start, Tell
from debussy.session.trace import Call, Init, RunTrace, seen_servers, server_key

GITHUB = McpServer(command="npx")


def run_of(w, name, *, mcp="none", role="lead", owner="ticket:1"):
    """A run of a session of `role`; `mcp`: the Kit's servers by name, or the string `none` for a Kit that says nothing of them."""
    kit = None if mcp == "none" else Kit(mcp=dict.fromkeys(mcp, GITHUB))
    return w.sessions.tell(Tell(name=name, text="go", owner=owner, role=role, start=Start(cwd="/w", kit=kit))).run


def end(w, run):
    w.agent.finish(run, result="ok")
    w.sessions.sweep()


def seen(w, role="lead", days=30):
    return {(x.server, x.given): x for x in w.sessions.servers_seen([role], days)[role]}


def test_an_init_name_and_its_tools_meet_under_one_key():
    pairs = {  # the name `init` gives, the prefix of the tools
        "claude.ai Claude Docs": "claude_ai_Claude_Docs",
        "claude.ai Gmail": "claude_ai_Gmail",
        "claude.ai Stripe": "claude_ai_Stripe",
        "ev-test": "ev-test",
    }
    for name, prefix in pairs.items():
        assert server_key(name) == prefix
    t = RunTrace(init=Init(servers=(("claude.ai Gmail", "connected"),)), calls=(Call("mcp__claude_ai_Gmail__search", "x"),))
    assert [(s.server, s.status, s.ok) for s in seen_servers(t, None)] == [("claude_ai_Gmail", "connected", 1)]


def test_a_call_counts_for_its_server_and_an_unknown_status_is_pending():
    t = RunTrace(
        init=Init(servers=(("github", "connected"), ("slow", "starting"))),
        calls=(
            Call("mcp__github__a", "", ok=True),
            Call("mcp__github__b", "", ok=False),
            Call("mcp__gmail__c", "", ok=True),
            Call("Read", ""),
        ),
    )
    got = {s.server: (s.status, s.ok, s.ko) for s in seen_servers(t, None)}
    assert got == {"github": ("connected", 1, 1), "slow": ("pending", 0, 0), "gmail": ("", 1, 0)}


def test_given_is_judged_by_the_kit_of_its_run(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "connected"), ("claude.ai Gmail", "connected")))
    end(world, one)
    two = run_of(world, "two", owner="ticket:2")
    world.agent.init(two, servers=(("claude.ai Gmail", "connected"),))
    end(world, two)
    got = seen(world)
    assert set(got) == {("github", True), ("claude_ai_Gmail", False), ("claude_ai_Gmail", None)}


def test_a_run_that_ends_keeps_what_it_said_of_each_server(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "failed"),))
    world.agent.call(one, "mcp__github__x", "", ok=True)
    end(world, one)
    (x,) = world.sessions.servers_seen(["lead"])["lead"]
    assert (x.server, x.given, x.status, x.verdict, x.ok, x.ko) == ("github", True, "failed", "connected", 1, 0)  # a call that worked wins
    assert (x.session, x.n) == (world.sessions.get("one").session.id, 1)


def test_a_live_run_keeps_nothing(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "connected"),))
    assert world.sessions.servers_seen(["lead"])["lead"] == []
    end(world, one)
    assert len(world.sessions.servers_seen(["lead"])["lead"]) == 1


def test_the_verdict_is_the_last_run_that_has_one(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "failed"),))
    end(world, one)
    two = run_of(world, "two", mcp=["github"], owner="ticket:2")
    world.agent.init(two, servers=(("github", "pending"),))
    end(world, two)
    (x,) = world.sessions.servers_seen(["lead"])["lead"]
    assert (x.verdict, x.status) == ("failed", "failed")
    assert x.session == world.sessions.get("two").session.id  # the last run that said anything, not the one that judged


def test_among_the_runs_of_one_second_the_first_that_ended_speaks_for_all(world):
    one, two = run_of(world, "one", mcp=["github"]), run_of(world, "two", mcp=["github"], owner="ticket:2")
    for run, status in ((two, "failed"), (one, "connected")):
        world.agent.init(run, servers=(("github", status),))
        end(world, run)
    with world.ledger.lock:
        world.ledger.db.execute("UPDATE runs SET started_at='2026-11-08T10:00:00Z'")
    (x,) = world.sessions.servers_seen(["lead"], 36500)["lead"]
    assert (x.session, x.verdict, x.status) == (world.sessions.get("two").session.id, "failed", "failed")


def test_needs_auth_is_a_failure_and_a_failed_call_alone_judges_nothing(world):
    one = run_of(world, "one", mcp=["a", "b"])
    world.agent.init(one, servers=(("a", "needs-auth"),))
    world.agent.call(one, "mcp__b__x", "", ok=False)
    end(world, one)
    got = seen(world)
    assert (got["a", True].verdict, got["a", True].status) == ("failed", "needs-auth")
    assert (got["b", True].verdict, got["b", True].ko) == ("", 1)


def test_latest_says_seen_in_the_last_strict_run(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("claude.ai Gmail", "connected"),))
    end(world, one)
    assert seen(world)["claude_ai_Gmail", False].latest
    two = run_of(world, "two", mcp=["github"], owner="ticket:2")
    end(world, two)
    assert not seen(world)["claude_ai_Gmail", False].latest


def test_servers_seen_reads_the_window_alone(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "connected"),))
    end(world, one)
    run_of(world, "other", mcp=["github"], role="review", owner="ticket:2")
    with world.ledger.lock:
        world.ledger.db.execute("UPDATE runs SET ended_at='2000-01-01T00:00:00Z'")
    assert world.sessions.servers_seen(["lead"], 30)["lead"] == []
    assert len(world.sessions.servers_seen(["lead"], 36500)["lead"]) == 1
    assert world.sessions.servers_seen(["review"], 36500)["review"] == []


def test_servers_seen_touches_nothing_outside_the_ledger(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "connected"),))
    end(world, one)
    with touching() as t:
        world.sessions.servers_seen(["lead"])["lead"]
    assert t == []


def test_a_run_of_before_v20_breaks_nothing(world):
    one = run_of(world, "one")
    end(world, one)
    with world.ledger.lock:
        world.ledger.db.execute("DELETE FROM run_servers")
    assert world.sessions.servers_seen(["lead"])["lead"] == []


def test_last_given_says_whether_the_last_run_of_the_role_was_given_the_server(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "connected"),))
    end(world, one)
    assert seen(world)["github", True].last_given
    two = run_of(world, "two", mcp=["linear"], owner="ticket:2")
    world.agent.init(two, servers=(("linear", "connected"),))
    end(world, two)
    got = seen(world)
    assert not got["github", True].last_given and got["linear", True].last_given
    other = run_of(world, "other", mcp=["github"], role="other", owner="ticket:3")  # another role's run says nothing of this one
    end(world, other)
    assert not seen(world)["github", True].last_given


def test_mcp_tool_reads_the_server_and_the_tool_of_a_name():
    from debussy.session.trace import MCP_TOOL

    m = MCP_TOOL.match("mcp__claude_ai_Gmail__search_threads")
    assert m and (m[1], m[2]) == ("claude_ai_Gmail", "search_threads")


def test_a_trace_says_the_tools_of_each_server_with_their_calls():
    t = RunTrace(
        calls=(
            Call("mcp__github__list_pull_requests", "", ok=True),
            Call("mcp__github__list_pull_requests", "", ok=True),
            Call("mcp__github__create_pull_request", "", ok=False),
        )
    )
    (s,) = seen_servers(t, None)
    assert sorted(s.tools) == [("create_pull_request", 0, 1), ("list_pull_requests", 2, 0)]


def tools_of(w, server="github"):
    return {(x.tool, x.ok, x.ko): x for x in w.sessions.server_usage(server).tools}


def a_detailed_run(w, name="one", role="lead", owner="ticket:1"):
    run = run_of(w, name, mcp=["github"], role=role, owner=owner)
    w.agent.init(run, servers=(("github", "connected"),))
    for tool, ok in (("list_pull_requests", True), ("list_pull_requests", True), ("create_pull_request", False)):
        w.agent.call(run, f"mcp__github__{tool}", "", ok=ok)
    end(w, run)
    return run


def test_a_run_that_ends_keeps_its_tools_and_says_it_has_detail(world):
    a_detailed_run(world)
    assert set(tools_of(world)) == {("list_pull_requests", 2, 0), ("create_pull_request", 0, 1)}
    with world.ledger.lock:
        assert world.ledger.db.execute("SELECT tools FROM runs").fetchone()[0] == 1
    (x,) = [t for t in world.sessions.server_usage("github").tools if t.tool == "list_pull_requests"]
    assert x.roles == ["lead"] and x.last


def test_a_run_of_before_the_detail_counts_in_before_alone(world):
    a_detailed_run(world)
    old = a_detailed_run(world, "old", owner="ticket:2")
    with world.ledger.lock:
        world.ledger.db.execute("UPDATE runs SET tools = NULL WHERE session_id = (SELECT id FROM sessions WHERE name = 'old')")
        world.ledger.db.execute("DELETE FROM run_tools WHERE run_id = ?", (old,))
    u = world.sessions.server_usage("github")
    assert (u.before.ok, u.before.ko) == (2, 1)
    assert sum(t.ok for t in u.tools) == 2
    assert sum(x.ok for x in u.days) == 4  # the days still count both: they come from run_servers


def test_the_detail_starts_at_the_end_of_the_first_detailed_run(world):
    assert world.sessions.server_usage("github").since == ""
    first = a_detailed_run(world)
    a_detailed_run(world, "two", owner="ticket:2")
    with world.ledger.lock:
        ended = world.ledger.db.execute("SELECT ended_at FROM runs WHERE id = ?", (first,)).fetchone()[0]
    assert world.sessions.server_usage("github").since == ended


def test_the_days_are_thirty_zeros_included_and_the_window_drops_older_runs(world):
    a_detailed_run(world)
    u = world.sessions.server_usage("github")
    assert len(u.days) == 30 and u.days[-1].ok == 2 and u.days[-1].ko == 1 and sum(x.ok for x in u.days[:-1]) == 0
    with world.ledger.lock:
        world.ledger.db.execute("UPDATE runs SET started_at = '2000-01-01T00:00:00Z'")
    u = world.sessions.server_usage("github")
    assert len(u.days) == 30 and not any(x.ok or x.ko for x in u.days)
    assert u.tools == [] and (u.before.ok, u.before.ko) == (0, 0)


def test_server_usage_touches_nothing_outside_the_ledger(world):
    a_detailed_run(world)
    with touching() as t:
        world.sessions.server_usage("github")
    assert t == []


def test_a_ledger_of_before_the_detail_migrates_and_keeps_its_servers(tmp_path):
    from debussy.kernel.sqlite import Ledger
    from debussy.schema import MIGRATIONS, open_ledger
    from debussy.session import SCHEMA_V26

    path = tmp_path / "old.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(SCHEMA_V26)], migrate=True)
    old.db.execute(
        "INSERT INTO sessions(id, name, started_at, owner_kind, requester_kind, status) VALUES ('s', 'n', '2026-01-01T00:00:00Z', 'ticket', 'director', 'done')"
    )
    old.db.execute(
        "INSERT INTO runs(id, session_id, n, status, started_at, by_kind) VALUES ('r', 's', 1, 'done', '2026-01-01T00:00:00Z', 'director')"
    )
    old.db.execute("INSERT INTO run_servers VALUES ('r', 'github', 'connected', 3, 1, NULL)")
    old.db.commit()
    old.db.close()
    migrated = open_ledger(path, migrate=True)
    assert migrated.db.execute("SELECT server, ok, ko FROM run_servers").fetchall()[0][:] == ("github", 3, 1)
    assert migrated.db.execute("SELECT tools FROM runs").fetchone()[0] is None


def test_many_roles_are_read_in_one_statement_each_with_its_own_last_runs(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "connected"), ("claude.ai Gmail", "connected")))
    end(world, one)
    other = run_of(world, "other", role="review", owner="ticket:2")
    world.agent.init(other, servers=(("github", "failed"),))
    end(world, other)
    with world.ledger.metered() as took:
        got = world.sessions.servers_seen(["lead", "review", "idle"])
    assert took.statements == 2  # the mark, then the rows, whatever the number of roles
    with world.ledger.metered() as took:
        assert world.sessions.servers_seen(["lead", "review", "idle"]) == got
    assert took.statements == 1  # nothing moved: the mark alone
    assert got == {"lead": list(seen(world).values()), "review": list(seen(world, "review").values()), "idle": []}
    assert {(x.server, x.given, x.latest, x.last_given) for x in got["lead"]} == {
        ("github", True, False, True),
        ("claude_ai_Gmail", False, True, False),
    }
    assert [(x.server, x.given, x.verdict, x.last_given) for x in got["review"]] == [("github", None, "failed", False)]
    with world.ledger.metered() as took:
        assert world.sessions.servers_seen([]) == {}
    assert took.statements == 0


def test_a_kept_answer_never_says_the_past(file_world):
    """What another process writes is seen as what this one does: a run that ends, one that said nothing, sessions given another role, a
    run that leaves the window at the second it does, and one that comes back into it when the clock goes back."""
    w = file_world
    roles = ["lead", "review"]

    def said():
        got = {r: [(x.server, x.ok, x.last_given) for x in xs] for r, xs in w.sessions.servers_seen(roles).items()}
        fresh = Sessions(w.ledger, w.agent, media=w.folder, clock=lambda: w.at).servers_seen(roles)  # one that never read, asked now
        assert got == {r: [(x.server, x.ok, x.last_given) for x in xs] for r, xs in fresh.items()}
        return got

    w.at = "2026-11-08T10:00:00Z"
    assert said() == {"lead": [], "review": []}
    one = run_of(w, "one", mcp=["github"])
    w.agent.call(one, "mcp__github__x", "", ok=True)
    assert said()["lead"] == []  # it runs still
    end(w, one)
    assert said()["lead"] == [("github", 1, True)]
    w.at = "2026-11-08T11:00:00Z"
    end(w, run_of(w, "two", mcp=["linear"], owner="ticket:2"))  # it says nothing of any server, and the last run was not given this one
    assert said()["lead"] == [("github", 1, False)]
    with contextlib.closing(sqlite3.connect(w.ledger.path)) as other, other:  # another process
        other.execute("UPDATE sessions SET role = 'review'")
    assert said() == {"lead": [], "review": [("github", 1, False)]}
    for given in (("lead", "review"), ("review", "lead"), ("review", "review")):  # two sessions that swap their roles: as many of each
        with contextlib.closing(sqlite3.connect(w.ledger.path)) as other, other:
            other.executemany("UPDATE sessions SET role = ? WHERE name = ?", zip(given, ("one", "two"), strict=True))
        assert [r for r, xs in said().items() if xs] == [given[0]]
    w.at = "2026-12-08T09:59:59Z"
    assert said()["review"] == [("github", 1, False)]
    w.at = "2026-12-08T10:00:00Z"  # the thirty days of the first run are over
    assert said()["review"] == []
    w.at = "2026-12-08T09:59:59Z"
    assert said()["review"] == [("github", 1, False)]

"""What the runs said of each MCP server, kept once a run has ended (`run_servers`, V20) and aggregated over a role's last 30 days
(`servers_seen`). Through `Sessions`, on a FakeAgent and an in-memory ledger; the pure reading of a trace on its own."""

from conftest import touching
from debussy.session import Kit, McpServer, Start, Tell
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
    return {(x.server, x.given): x for x in w.sessions.servers_seen(role=role, days=days)}


def test_an_init_name_and_its_tools_meet_under_one_key():
    pairs = {  # M4: the name `init` gives, the prefix of the tools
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
    two = run_of(world, "two", owner="ticket:2")  # no kit: the account's
    world.agent.init(two, servers=(("claude.ai Gmail", "connected"),))
    end(world, two)
    got = seen(world)
    assert set(got) == {("github", True), ("claude_ai_Gmail", False), ("claude_ai_Gmail", None)}


def test_a_run_that_ends_keeps_what_it_said_of_each_server(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "failed"),))
    world.agent.call(one, "mcp__github__x", "", ok=True)
    end(world, one)
    (x,) = world.sessions.servers_seen(role="lead")
    assert (x.server, x.given, x.status, x.verdict, x.ok, x.ko) == ("github", True, "failed", "connected", 1, 0)  # a call that worked wins
    assert (x.session, x.n) == (world.sessions.get("one").session.id, 1)


def test_a_live_run_keeps_nothing(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "connected"),))
    assert world.sessions.servers_seen(role="lead") == []
    end(world, one)
    assert len(world.sessions.servers_seen(role="lead")) == 1


def test_the_verdict_is_the_last_run_that_has_one(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "failed"),))
    end(world, one)
    two = run_of(world, "two", mcp=["github"], owner="ticket:2")
    world.agent.init(two, servers=(("github", "pending"),))  # no verdict: pending
    end(world, two)
    (x,) = world.sessions.servers_seen(role="lead")
    assert (x.verdict, x.status) == ("failed", "failed")
    assert x.session == world.sessions.get("two").session.id  # the last run that said anything, not the one that judged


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
    two = run_of(world, "two", mcp=["github"], owner="ticket:2")  # clean: sees nothing
    end(world, two)
    assert not seen(world)["claude_ai_Gmail", False].latest


def test_servers_seen_reads_the_window_alone(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "connected"),))
    end(world, one)
    run_of(world, "other", mcp=["github"], role="review", owner="ticket:2")
    with world.ledger.lock:
        world.ledger.db.execute("UPDATE runs SET ended_at='2000-01-01T00:00:00Z'")
    assert world.sessions.servers_seen(role="lead", days=30) == []
    assert len(world.sessions.servers_seen(role="lead", days=36500)) == 1
    assert world.sessions.servers_seen(role="review", days=36500) == []


def test_servers_seen_touches_nothing_outside_the_ledger(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "connected"),))
    end(world, one)
    with touching() as t:
        world.sessions.servers_seen(role="lead")
    assert t == []


def test_a_run_of_before_v20_breaks_nothing(world):
    one = run_of(world, "one")
    end(world, one)
    with world.ledger.lock:
        world.ledger.db.execute("DELETE FROM run_servers")
    assert world.sessions.servers_seen(role="lead") == []


def test_last_given_says_whether_the_last_run_of_the_role_was_given_the_server(world):
    one = run_of(world, "one", mcp=["github"])
    world.agent.init(one, servers=(("github", "connected"),))
    end(world, one)
    assert seen(world)["github", True].last_given
    two = run_of(world, "two", mcp=["linear"], owner="ticket:2")  # its Kit no longer names github
    world.agent.init(two, servers=(("linear", "connected"),))
    end(world, two)
    got = seen(world)
    assert not got["github", True].last_given and got["linear", True].last_given
    other = run_of(world, "other", mcp=["github"], role="other", owner="ticket:3")  # another role's run says nothing of this one
    end(world, other)
    assert not seen(world)["github", True].last_given

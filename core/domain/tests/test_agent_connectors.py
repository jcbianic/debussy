"""The state of an agent's MCP connectors, one rule (ADR 0098, D10): worked out of what Session kept of its runs
(`ServerSeen`), the servers it names and those `mcp.toml` defines. The pure rule on its own, then through `Assignments.agent`."""

import pytest

from debussy.agent import Assignments, AssignmentTell, Birth
from debussy.agent import model as d
from debussy.session import ServerSeen

LEAD = Birth(role="lead", owner="ticket:7", cwd="/w", brief="Tu mènes.")


def seen(server, *, given=True, verdict="", status="", ok=0, ko=0, at="2026-11-08T10:00:00Z", latest=False, session="s1", n=1):
    return ServerSeen(server=server, given=given, ok=ok, ko=ko, session=session, n=n, at=at, verdict=verdict, status=status, latest=latest)


def lines(c):
    return [(x.server, x.state) for x in c.lines]


def strict(names, *rows, defined=None, unreadable="", harness="claude"):
    return d.connectors(tuple(names), set(names if defined is None else defined), unreadable, harness, list(rows))


def test_the_latest_run_that_judges_wins():
    # the session's verdict is the last run's that has one: Session aggregates it, Agent reads it as it comes
    c = strict(["github"], seen("github", verdict="failed", status="needs-auth", ko=2))
    (x,) = c.lines
    assert (x.state, x.status, x.ko) == ("failed", "needs-auth", 2)
    c = strict(["github"], seen("github", verdict="connected", status="connected", ok=3))
    assert lines(c) == [("github", "connected")]


def test_a_failed_call_alone_judges_nothing():
    c = strict(["github"], seen("github", verdict="", ko=4))
    assert lines(c) == [("github", "unknown")] and c.problems == 0


def test_never_seen_is_unknown_not_defined_is_undefined():
    c = strict(["github", "ghost"], defined={"github"})
    assert lines(c) == [("ghost", "undefined"), ("github", "unknown")]
    assert c.to_define == [] and c.problems == 1
    d_ = strict(["ghost"], seen("ghost", verdict="connected", ok=1), defined=set())
    assert lines(d_) == [("ghost", "undefined")]  # not defined wins over the history


def test_an_unreadable_file_defines_nothing():
    c = strict(["github"], seen("github", verdict="connected", ok=1), unreadable="mcp.toml : cassé", defined=set())
    assert lines(c) == [("github", "undefined")] and c.unreadable == "mcp.toml : cassé"


def test_a_leak_is_judged_on_what_its_run_was_given():
    c = strict(["github"], seen("claude_ai_Gmail", given=False, verdict="connected", status="connected", latest=True))
    assert [x.server for x in c.leaks] == ["claude_ai_Gmail"] and c.leaks[0].state == "undeclared" and c.problems == 1
    old = strict(["github"], seen("claude_ai_Gmail", given=None, verdict="connected", ok=1))  # a run of the account's: never a leak
    assert old.leaks == []


def test_a_clean_strict_run_clears_a_leak():
    c = strict(["github"], seen("claude_ai_Gmail", given=False, verdict="connected", latest=False))
    assert c.leaks == [] and c.problems == 0


def test_without_key_called_or_failed_are_shown_the_rest_counted():
    rows = [
        seen("claude_ai_Gmail", given=None, verdict="connected", ok=5),
        seen("claude_ai_Stripe", given=None, verdict="failed", status="failed"),
        seen("claude_ai_Docs", given=None, verdict="connected", status="connected"),  # connected, never called: idle
        seen("github", given=True, verdict="connected", ok=1),  # of a strict past: not this agent's account runs
    ]
    c = d.connectors(None, {"github"}, "", "claude", rows)
    assert lines(c) == [("claude_ai_Stripe", "failed"), ("claude_ai_Gmail", "connected")]
    assert (c.seen, c.idle, c.declared) == (3, 1, None)
    assert c.suggested == ["claude_ai_Gmail"] and c.to_define == ["claude_ai_Gmail"]
    assert c.problems == 1
    c = d.connectors(None, {"claude_ai_Gmail"}, "", "claude", rows)
    assert c.to_define == []


def test_vibe_reads_nothing():
    c = strict(["github"], seen("github", verdict="failed"), harness="vibe")
    assert lines(c) == [("github", "unread")] and c.problems == 0 and c.leaks == []
    assert d.connectors(None, set(), "", "vibe", [seen("x", given=None, ok=1, verdict="connected")]).lines == []


def test_the_worst_comes_first():
    rows = [
        seen("b-ok", verdict="connected", ok=1),
        seen("a-ko", verdict="failed", status="failed"),
        seen("c-ok", verdict="connected", ok=1),
    ]
    c = strict(["c-ok", "b-ok", "z-unknown", "a-ko", "ghost"], *rows, defined={"c-ok", "b-ok", "z-unknown", "a-ko"})
    assert lines(c) == [
        ("a-ko", "failed"),
        ("ghost", "undefined"),
        ("z-unknown", "unknown"),
        ("b-ok", "connected"),
        ("c-ok", "connected"),
    ]
    assert c.problems == 2


def test_an_empty_key_is_strict_with_no_server():
    c = strict([], seen("claude_ai_Gmail", given=False, verdict="connected", latest=True))
    assert c.declared == [] and c.lines == [] and len(c.leaks) == 1


def test_the_page_carries_the_connectors(world):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "agents" / "lead.toml").write_text('mcp = ["github"]\n')
    (root / "mcp.toml").write_text('[github]\ncommand = "npx"\n')
    a = Assignments(world.ledger, world.sessions, ids=world.registry, agents=root / "agents")
    a.tell(AssignmentTell(name="lead-7", text="Commence.", birth=LEAD))
    run = world.agent.launches[-1][0].run
    world.agent.init(run, servers=(("github", "connected"), ("claude.ai Gmail", "connected")))
    world.agent.finish(run, result="ok")
    world.sessions.sweep()
    c = a.agent("lead").connectors
    assert [(x.server, x.state) for x in c.lines] == [("github", "connected")]
    assert [x.server for x in c.leaks] == ["claude_ai_Gmail"]
    assert c.harness == "claude" and c.problems == 1

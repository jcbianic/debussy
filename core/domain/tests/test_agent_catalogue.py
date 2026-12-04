"""The catalogue of the instance's MCP connectors (ADR 0098): the pure rule `model.catalogue`, then through
`Assignments.connectors()` and `connector(name)` on an instance with `mcp.toml` and `.env.local`. No value of a variable leaves."""

import pytest

from debussy.agent import Assignments, AssignmentTell, Birth
from debussy.agent import model as d
from debussy.kernel.errors import DomainError
from debussy.session import ServerSeen

SECRET = "s3cr3t-307-VALUE"


def seen(server, *, given=True, verdict="", status="", ok=0, ko=0, at="2026-11-08T10:00:00Z", latest=False, session="s1", n=1):
    return ServerSeen(server=server, given=given, ok=ok, ko=ko, session=session, n=n, at=at, verdict=verdict, status=status, latest=latest)


def state_of(names, *rows, harness="claude", unread=False):
    declared = None if names is None else tuple(names)
    return d.connectors(declared, set(names or ()) | {r.server for r in rows if r.given is not False}, "", harness, list(rows), unread)


def table(entries):
    return [(e.server, e.state) for e in entries]


def test_a_server_takes_the_worst_state_of_the_agents_that_name_it():
    states = {
        "a": state_of(["github"], seen("github", verdict="connected", ok=1)),
        "b": state_of(["github"], seen("github", verdict="failed", status="needs-auth", ko=1)),
    }
    c = d.catalogue(states, {"github"}, "")
    assert table(c.entries) == [("github", "failed")]
    assert [(u.agent, u.mode, u.state) for u in c.entries[0].uses] == [("a", "strict", "connected"), ("b", "strict", "failed")]


def test_undefined_wins_over_what_the_runs_said():
    states = {"a": state_of(["ghost"], seen("ghost", verdict="connected", ok=1))}
    c = d.catalogue(states, set(), "mcp.toml : cassé")
    assert table(c.entries) == [("ghost", "undefined")] and c.unreadable == "mcp.toml : cassé"


def test_a_server_nobody_names_takes_the_worst_of_the_account_lines_else_unknown():
    states = {
        "a": state_of(None, seen("github", given=None, verdict="connected", ok=2)),
        "b": state_of(None, seen("github", given=None, verdict="failed", status="failed")),
    }
    assert table(d.catalogue(states, {"github", "notes"}, "").entries) == [("github", "failed"), ("notes", "unknown")]


def test_an_unread_agent_never_makes_a_server_fail():
    states = {"vibe": state_of(["github"], harness="vibe", unread=True)}
    c = d.catalogue(states, {"github"}, "")
    assert table(c.entries) == [("github", "unread")] and c.entries[0].uses[0].mode == "unread"


def test_the_seen_section_holds_neither_defined_nor_named_keys_sorted_by_calls():
    states = {
        "a": state_of(
            None, seen("ghost", given=None, verdict="connected", ok=1), seen("claude_ai_Gmail", given=None, verdict="connected", ok=5, ko=1)
        ),
        "b": state_of(["github"], seen("github", verdict="connected", ok=1), seen("claude_ai_Calendar", given=False, latest=True, ok=1)),
    }
    c = d.catalogue(states, {"github"}, "")
    assert table(c.entries) == [("github", "connected")]
    assert [(s.server, s.source, s.ok + s.ko) for s in c.seen] == [
        ("claude_ai_Gmail", "claude.ai", 6),
        ("claude_ai_Calendar", "claude.ai", 1),
        ("ghost", "account", 1),
    ]


def test_calls_add_up_and_the_last_run_is_the_latest_use():
    states = {
        "a": state_of(["github"], seen("github", verdict="connected", ok=2, ko=1, at="2026-11-08T10:00:00Z", session="s1", n=3)),
        "b": state_of(["github"], seen("github", verdict="connected", ok=4, at="2026-11-09T10:00:00Z", session="s2", n=7)),
    }
    (e,) = d.catalogue(states, {"github"}, "").entries
    assert (e.ok, e.ko, e.session, e.n, e.at) == (6, 1, "s2", 7, "2026-11-09T10:00:00Z")


def test_the_entries_go_worst_first_then_by_name():
    states = {"a": state_of(["zeta", "alpha", "beta"], seen("beta", verdict="failed", ko=1), seen("zeta", verdict="connected", ok=1))}
    c = d.catalogue(states, {"zeta", "alpha", "beta"}, "")
    assert table(c.entries) == [("beta", "failed"), ("alpha", "unknown"), ("zeta", "connected")]


def test_to_fix_counts_each_server_once():
    states = {"a": state_of(["a1", "a2", "a3", "a4"], seen("a1", verdict="failed", ko=1))}
    c = d.catalogue(states, {"a1", "a2", "a3"}, "")  # a1 failed, a4 undefined, a2 has a variable absent, a3 fine
    assert d.to_fix(c.entries, {"a1": ["X"], "a2": ["Y"]}) == 3


def test_variables_say_present_or_absent_by_name():
    assert d.variables(["A", "B"], {"A"}) == [d.Variable("A", True), d.Variable("B", False)]


# through Assignments, on an instance with mcp.toml and .env.local

LEAD = Birth(role="lead", owner="ticket:7", cwd="/w", brief="Tu mènes.")
MCP = (
    '[github]\ncommand = "npx"\nenv = ["GITHUB_TOKEN"]\n'
    '[notes]\ncommand = "x"\nenv = ["NOTES_KEY", "NOTES_EMPTY"]\n'
    '[plain]\ncommand = "y"\n'
    '[notion]\nurl = "https://mcp.example.com/mcp"\nenv = ["NOTION_TOKEN"]\nheaders = { Authorization = "Bearer ${NOTION_TOKEN}" }\n'
)


@pytest.fixture
def instance(world):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "agents" / "lead.toml").write_text('mcp = ["github", "notes", "plain", "ghost"]\n')
    (root / "mcp.toml").write_text(MCP)
    (root / ".env.local").write_text(f"GITHUB_TOKEN={SECRET}\nNOTION_TOKEN={SECRET}\nNOTES_EMPTY=\n")
    a = Assignments(world.ledger, world.sessions, ids=world.registry, agents=root / "agents")
    a.tell(AssignmentTell(name="lead-7", text="Commence.", birth=LEAD))
    run = world.agent.launches[-1][0].run
    world.agent.init(run, servers=(("github", "connected"), ("claude.ai Gmail", "connected")))
    world.agent.finish(run, result="ok")
    world.sessions.sweep()
    return a


def test_a_variable_present_one_empty_and_one_missing_say_present_absent_absent(instance):
    c = instance.connectors()
    by = {e.server: e for e in c.entries}
    assert [(v.name, v.present) for v in by["github"].variables] == [("GITHUB_TOKEN", True)]
    assert [(v.name, v.present) for v in by["notes"].variables] == [("NOTES_KEY", False), ("NOTES_EMPTY", False)]
    assert by["plain"].variables == []
    assert c.to_fix == 2  # notes (variables absent) and ghost (undefined), once each
    assert by["ghost"].state == "undefined" and not by["ghost"].defined


def test_no_view_carries_the_value_of_a_variable(instance):
    assert SECRET not in instance.connectors().model_dump_json()
    assert SECRET not in instance.connector("github").model_dump_json()


def test_a_server_page_has_the_definition_and_a_line_per_agent(instance):
    p = instance.connector("github")
    assert (p.entry.server, p.command, p.args) == ("github", "npx", [])
    assert [(u.agent, u.mode, u.state) for u in p.entry.uses] == [("lead", "strict", "connected")]
    assert p.entry.uses[0].agent_name


def test_the_seen_section_lists_only_what_a_run_called_that_the_instance_does_not_hold(instance, world):
    assert instance.connectors().seen == []  # lead's run saw Gmail without being given it, and called nothing of it
    instance.tell(AssignmentTell(name="lead-9", text="Encore.", birth=LEAD))
    run = world.agent.launches[-1][0].run
    world.agent.init(run, servers=(("github", "connected"), ("claude.ai Gmail", "connected")))
    world.agent.call(run, "mcp__claude_ai_Gmail__search", "", ok=True)
    world.agent.finish(run, result="ok")
    world.sessions.sweep()
    assert [(s.server, s.ok) for s in instance.connectors().seen] == [("claude_ai_Gmail", 1)]


def test_an_unknown_server_is_not_found_and_a_bad_name_invalid(instance):
    with pytest.raises(DomainError) as e:
        instance.connector("nope")
    assert (e.value.kind, e.value.code) == ("not_found", "NO_SERVER")
    with pytest.raises(DomainError) as e:
        instance.connector("a b")
    assert (e.value.kind, e.value.code) == ("invalid", "SERVER")


def a_run_calling(world, instance, name, *tools):
    instance.tell(AssignmentTell(name=name, text="Encore.", birth=LEAD))
    run = world.agent.launches[-1][0].run
    world.agent.init(run, servers=(("github", "connected"),))
    for tool, ok in tools:
        world.agent.call(run, f"mcp__github__{tool}", "", ok=ok)
    world.agent.finish(run, result="ok")
    world.sessions.sweep()


def test_a_server_page_says_its_tools_with_the_agents_that_called_them_and_where_the_detail_starts(instance, world):
    assert instance.connector("github").usage.tools == []  # the fixture's run called nothing
    a_run_calling(world, instance, "lead-8", ("list_pull_requests", True), ("list_pull_requests", True), ("create_pull_request", False))
    u = instance.connector("github").usage
    got = {t.tool: (t.ok, t.ko, [(a.id, a.name) for a in t.agents]) for t in u.tools}
    assert got["list_pull_requests"][:2] == (2, 0) and got["create_pull_request"][:2] == (0, 1)
    assert got["list_pull_requests"][2][0][0] == "lead" and got["list_pull_requests"][2][0][1]
    assert u.since and len(u.days) == 30 and u.days[-1].ok == 2
    page = instance.connector("github")
    assert (
        (page.entry.ok, page.entry.ko) == (sum(x.ok for x in u.days), sum(x.ko for x in u.days)) == (2, 1)
    )  # the head is what the bars add up to
    assert SECRET not in instance.connector("github").model_dump_json()


@pytest.mark.proves("352:C5")
def test_a_remote_server_says_its_kind_and_its_url_and_never_a_value(instance):
    by = {e.server: e for e in instance.connectors().entries}
    assert (by["github"].kind, by["ghost"].kind) == ("local", "")  # an undefined server has no kind
    page = instance.connector("notion")
    assert (page.entry.kind, page.url, page.transport) == ("remote", "https://mcp.example.com/mcp", "http")
    assert page.headers == {"Authorization": "Bearer ${NOTION_TOKEN}"}  # the template, never the value
    assert SECRET not in page.model_dump_json() and SECRET not in instance.connectors().model_dump_json()

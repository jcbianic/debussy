"""The state of an agent's MCP connectors, one rule (ADR 0098, D10): worked out of what Session kept of its runs
(`ServerSeen`), the servers it names and those `mcp.toml` defines. The pure rule on its own, then through `Assignments.agent`."""

import pytest

from debussy.agent import Assignments, AssignmentTell, Birth
from debussy.agent import model as d
from debussy.session import ServerSeen

LEAD = Birth(role="lead", owner="ticket:7", cwd="/w", brief="Tu mènes.")


def seen(
    server, *, given=True, verdict="", status="", ok=0, ko=0, at="2026-11-08T10:00:00Z", latest=False, session="s1", n=1, last_given=True
):
    return ServerSeen(
        server=server,
        given=given,
        ok=ok,
        ko=ko,
        session=session,
        n=n,
        at=at,
        verdict=verdict,
        status=status,
        latest=latest,
        last_given=last_given,
    )


def lines(c):
    return [(x.server, x.state) for x in c.lines]


def strict(names, *rows, defined=None, unreadable="", harness="claude", unread=False):
    return d.connectors(tuple(names), set(names if defined is None else defined), unreadable, harness, list(rows), unread)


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
    assert lines(d_) == [("ghost", "undefined")]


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


def test_without_key_called_or_failed_are_shown_the_rest_named_as_idle():
    rows = [
        seen("claude_ai_Gmail", given=None, verdict="connected", ok=5),
        seen("claude_ai_Stripe", given=None, verdict="failed", status="failed"),
        seen("claude_ai_Docs", given=None, verdict="connected", status="connected"),
        seen("github", given=True, verdict="connected", ok=1),
    ]
    c = d.connectors(None, {"github"}, "", "claude", rows)
    assert lines(c) == [("claude_ai_Stripe", "failed"), ("claude_ai_Gmail", "connected")]
    assert (c.seen, [x.server for x in c.idle], c.declared) == (3, ["claude_ai_Docs"], None)
    assert c.suggested == ["claude_ai_Gmail"] and c.to_define == ["claude_ai_Gmail"]
    assert c.problems == 1
    c = d.connectors(None, {"claude_ai_Gmail"}, "", "claude", rows)
    assert c.to_define == []


def test_a_harness_that_reads_nothing_of_the_connectors_is_judged_on_none():
    c = strict(["github"], seen("github", verdict="failed"), harness="zed", unread=True)
    assert lines(c) == [("github", "unread")] and c.problems == 0 and c.leaks == [] and c.unread
    assert d.connectors(None, set(), "", "zed", [seen("x", given=None, ok=1, verdict="connected")], True).lines == []
    assert strict(["github"], seen("github", verdict="failed"), harness="zed").problems == 1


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


def test_a_server_the_last_run_was_not_given_is_for_the_next_mission():
    c = strict(["github", "linear"], seen("github", verdict="connected"), seen("linear", verdict="connected", last_given=False))
    assert [(x.server, x.pending) for x in c.lines] == [("github", ""), ("linear", "next")]
    new = strict(["github"])
    assert [x.pending for x in new.lines] == ["next"] and new.detached == []


def test_a_server_the_last_run_was_given_and_the_key_dropped_stays_for_one_run():
    c = strict(["github"], seen("github", verdict="connected"), seen("linear", ok=2, verdict="connected"))
    assert [(x.server, x.pending) for x in c.detached] == [("linear", "gone")]
    clean = strict(["github"], seen("github"), seen("linear", last_given=False))
    assert clean.detached == []
    assert d.connectors(None, set(), "", "claude", [seen("linear")]).detached == []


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


def team(world, files, mcp=None):
    """An instance with these agent files (`{id: toml}`) and `mcp.toml`; its Assignments."""
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    for id, text in files.items():
        (root / "agents" / f"{id}.toml").write_text(text)
    if mcp is not None:
        (root / "mcp.toml").write_text(mcp)
    return root, Assignments(world.ledger, world.sessions, ids=world.registry, agents=root / "agents")


def run_of(world, a, role, servers, text="Commence."):
    a.tell(AssignmentTell(name=f"{role}-7", text=text, birth=Birth(role=role, owner="ticket:7", cwd="/w", brief="Tu mènes.")))
    run = world.agent.launches[-1][0].run
    world.agent.init(run, servers=servers)
    world.agent.finish(run, result="ok")
    world.sessions.sweep()


NONE = {"title": "", "description": ""}


def ids(links):
    return [x.id for x in links]


def test_a_failed_server_names_its_agents_and_goes_with_a_connected_run(world):
    _, a = team(world, {"lead": 'mcp = ["github"]\n', "scout": 'mcp = ["github"]\n'}, '[github]\ncommand = "npx"\n')
    assert a.connectors.troubles().failed == []
    run_of(world, a, "lead", (("github", "needs-auth"),))
    (t,) = a.connectors.troubles().failed
    assert (t.server, t.status, t.kind, ids(t.agents)) == ("github", "needs-auth", "local", ["lead"])
    run_of(world, a, "scout", (("github", "failed"),))
    (t,) = a.connectors.troubles().failed
    assert ids(t.agents) == ["lead", "scout"]
    run_of(world, a, "lead", (("github", "connected"),), "Encore.")
    run_of(world, a, "scout", (("github", "connected"),), "Encore.")
    assert a.connectors.troubles().failed == []


def test_an_undefined_server_goes_when_it_is_defined(world):
    root, a = team(world, {"lead": 'mcp = ["github", "ghost"]\n'}, '[github]\ncommand = "npx"\n')
    t = a.connectors.troubles()
    assert [(x.server, x.status, ids(x.agents)) for x in t.undefined] == [("ghost", "undefined", ["lead"])]
    assert t.unreadable == ""
    (root / "mcp.toml").write_text('[github]\ncommand = "npx"\n[ghost]\ncommand = "x"\n')
    assert a.connectors.troubles().undefined == []


def test_an_unreadable_file_leaves_every_named_server_undefined_and_says_why(world):
    _, a = team(world, {"lead": 'mcp = ["github"]\n'}, "[github\n")
    t = a.connectors.troubles()
    assert [x.server for x in t.undefined] == ["github"] and t.unreadable.startswith("mcp.toml")


def test_a_leak_goes_with_a_clean_strict_run(world):
    _, a = team(world, {"lead": 'mcp = ["github"]\n'}, '[github]\ncommand = "npx"\n')
    run_of(world, a, "lead", (("github", "connected"), ("claude.ai Gmail", "connected")))
    (t,) = a.connectors.troubles().undeclared
    assert (t.server, ids(t.agents)) == ("claude_ai_Gmail", ["lead"])
    run_of(world, a, "lead", (("github", "connected"),), "Encore.")
    assert a.connectors.troubles().undeclared == []


@pytest.mark.proves("352:C1")
def test_an_account_connector_nobody_defines_or_names_is_no_failure_but_stays_seen(world):
    _, a = team(world, {"lead": "", "scout": ""}, '[github]\ncommand = "npx"\n')
    run_of(world, a, "lead", (("claude.ai Gmail", "needs-auth"), ("claude.ai Notion", "failed")))
    run_of(world, a, "scout", (("claude.ai Gmail", "needs-auth"),))
    assert a.connectors.troubles().failed == []
    found = a.connectors.catalogue()
    seen_ = {s.server: s for s in found.seen}
    assert {k: v.failed for k, v in seen_.items()} == {"claude_ai_Gmail": True, "claude_ai_Notion": True}


@pytest.mark.proves("352:C2")
def test_a_defined_server_seen_failing_only_by_a_no_key_agent_is_a_failure(world):
    _, a = team(world, {"open": ""}, '[github]\ncommand = "npx"\n')
    run_of(world, a, "open", (("github", "failed"),))
    (t,) = a.connectors.troubles().failed
    assert (t.server, ids(t.agents)) == ("github", ["open"])


def test_agents_with_no_key_are_counted_and_the_key_lowers_the_count(world):
    root, a = team(world, {"lead": "", "scout": "", "poet": 'harness = "vibe"\n', "tight": "mcp = []\n"})
    assert ids(a.connectors.troubles().unrestricted) == ["lead", "scout"]
    (root / "agents" / "scout.toml").write_text("mcp = []\n")
    assert ids(a.connectors.troubles().unrestricted) == ["lead"]


@pytest.mark.proves("393:C7")
def test_an_agent_the_attention_names_carries_the_title_its_file_writes_and_none_when_it_writes_none(world):
    _, a = team(
        world,
        {"lead": 'title = "Cheffe"\ndescription = "Mène."\nmcp = ["github"]\n', "open": "", "plain": 'title = "Libre"\n'},
        '[github]\ncommand = "npx"\n',
    )
    run_of(world, a, "lead", (("github", "failed"),))
    t = a.connectors.troubles()
    (f,) = t.failed
    assert [(x.id, x.title, x.description) for x in f.agents] == [("lead", "Cheffe", "Mène.")]
    assert [(x.id, x.title, x.description) for x in t.unrestricted] == [("open", "", ""), ("plain", "Libre", "")]


def test_vibe_has_no_trouble(world):
    _, a = team(world, {"poet": 'harness = "vibe"\nmcp = ["ghost"]\n'}, "")
    t = a.connectors.troubles()
    assert (t.failed, t.undeclared, t.undefined, t.unrestricted) == ([], [], [], [])


def test_a_mixed_instance_is_told_whole(world):
    """Characterisation: the whole `connectors.troubles()` of a ledger that mixes every kind, frozen before the attention became a
    projection of the catalogue."""
    _, a = team(
        world,
        {
            "lead": 'mcp = ["github", "ghost"]\n',
            "scout": 'mcp = ["github", "linear"]\n',
            "open": "",
            "poet": 'harness = "vibe"\nmcp = ["ghost"]\n',
            "tight": "mcp = []\n",
        },
        '[github]\ncommand = "npx"\n[linear]\ncommand = "uvx"\n',
    )
    run_of(world, a, "lead", (("github", "needs-auth"), ("claude.ai Gmail", "connected")))
    run_of(world, a, "scout", (("github", "failed"), ("linear", "failed")))
    run_of(world, a, "open", (("github", "failed"),))
    assert a.connectors.troubles().model_dump() == {
        "failed": [
            {
                "server": "github",
                "status": "needs-auth",
                "kind": "local",
                "connectable": False,
                "agents": [
                    {"id": "lead", "name": "lead", **NONE},
                    {"id": "open", "name": "open", **NONE},
                    {"id": "scout", "name": "scout", **NONE},
                ],
            },
            {
                "server": "linear",
                "status": "failed",
                "kind": "local",
                "connectable": False,
                "agents": [{"id": "scout", "name": "scout", **NONE}],
            },
        ],
        "undeclared": [
            {
                "server": "claude_ai_Gmail",
                "status": "undeclared",
                "kind": "",
                "connectable": False,
                "agents": [{"id": "lead", "name": "lead", **NONE}],
            }
        ],
        "undefined": [
            {"server": "ghost", "status": "undefined", "kind": "", "connectable": False, "agents": [{"id": "lead", "name": "lead", **NONE}]}
        ],
        "unrestricted": [{"id": "open", "name": "open", **NONE}],
        "unreadable": "",
    }


def test_an_unreadable_file_is_told_whole(world):
    """Characterisation: the same, with `mcp.toml` unreadable."""
    _, a = team(world, {"lead": 'mcp = ["github"]\n', "open": "", "poet": 'harness = "vibe"\n'}, "[github\n")
    assert a.connectors.troubles().model_dump() == {
        "failed": [],
        "undeclared": [],
        "undefined": [
            {
                "server": "github",
                "status": "undefined",
                "kind": "",
                "connectable": False,
                "agents": [{"id": "lead", "name": "lead", **NONE}],
            }
        ],
        "unrestricted": [{"id": "open", "name": "open", **NONE}],
        "unreadable": "mcp.toml : Expected ']' at the end of a table declaration (at line 1, column 8)",
    }


def test_an_absent_variable_is_no_trouble_of_the_attention(world):
    root, a = team(world, {"lead": 'mcp = ["github"]\n'}, '[github]\ncommand = "npx"\nenv = ["GITHUB_TOKEN"]\n')
    before = a.connectors.troubles().model_dump()
    assert not (root / ".env.local").exists()
    assert (before["failed"], before["undefined"]) == ([], [])
    (root / ".env.local").write_text("GITHUB_TOKEN=x\n")
    assert a.connectors.troubles().model_dump() == before


# what an agent without a key loses when a key is written: the plan of the passage to strict


def test_the_strict_plan_keeps_the_servers_defined_and_loses_the_account_s_that_were_called():
    rows = [
        seen("github", given=None, verdict="connected", ok=4, ko=1),
        seen("claude_ai_Gmail", given=None, verdict="connected", ok=5),
        seen("claude_ai_Stripe", given=None, verdict="failed", status="failed", ko=2),
        seen("claude_ai_Docs", given=None, verdict="connected", status="connected"),
    ]
    c = d.connectors(None, {"github", "linear"}, "", "claude", rows)
    plan = d.strict_plan(c, {"github": ("GITHUB_TOKEN",), "linear": ()}, {"LINEAR_KEY"})
    assert plan is not None
    assert plan.account == 4 and plan.never_called == 1
    assert [(k.server, k.ok, k.ko, k.called, k.absent) for k in plan.keeps] == [
        ("github", 4, 1, True, ("GITHUB_TOKEN",)),
        ("linear", 0, 0, False, ()),
    ]
    assert [(x.server, x.ok, x.ko, x.to_define) for x in plan.loses] == [
        ("claude_ai_Stripe", 0, 2, True),
        ("claude_ai_Gmail", 5, 0, True),
        ("github", 4, 1, False),
    ]


def test_the_strict_plan_loses_only_what_the_key_does_not_name():
    rows = [seen("github", given=None, verdict="connected", ok=4), seen("claude_ai_Gmail", given=None, verdict="connected", ok=5)]
    c = d.connectors(None, {"github", "linear"}, "", "claude", rows)
    plan = d.strict_plan(c, {"github": (), "linear": ()}, set(), ["github"])
    assert plan is not None
    assert [(k.server, k.kept) for k in plan.keeps] == [("github", True), ("linear", False)]
    assert [x.server for x in plan.loses] == ["claude_ai_Gmail"]
    assert (plan.lost, plan.used) == (1, 1)
    none = d.strict_plan(c, {"github": ()}, set())
    assert none is not None and [x.server for x in none.loses] == ["claude_ai_Gmail", "github"]


def test_a_strict_agent_or_one_that_reads_nothing_has_no_plan():
    assert d.strict_plan(strict(["github"]), {"github": ()}, set()) is None
    assert d.strict_plan(d.connectors(None, set(), "", "vibe", [], True), {}, set()) is None


def test_the_mode_of_a_key_is_the_brick_s_word_in_every_view(world):
    _, a = team(
        world,
        {"free": "", "locked": "mcp = []\n", "named": 'mcp = ["github"]\n', "vibe": 'harness = "vibe"\n'},
        '[github]\ncommand = "npx"\n',
    )
    assert [(x.id, x.mcp_mode) for x in a.agents().agents] == [
        ("free", "account"),
        ("locked", "none"),
        ("named", "strict"),
        ("vibe", "unread"),
    ]
    assert a.agent("locked").connectors.mode == "none" and a.agent("free").connectors.mode == "account"
    assert a.agent("named").connectors.attachable == [] and a.agent("free").connectors.attachable == ["github"]
    assert d.mode(None, False) == "account" and d.mode([], False) == "none" and d.mode(["a"], True) == "unread"


@pytest.mark.proves("352:C3")
def test_a_url_table_changed_since_its_login_fails_as_a_remote_one_the_next_run(world):
    root, a = team(world, {"lead": 'mcp = ["notion"]\n'}, '[notion]\nurl = "https://mcp.notion.com/mcp"\n')
    run_of(world, a, "lead", (("notion", "connected"),))
    assert a.connectors.troubles().failed == []
    (root / "mcp.toml").write_text('[notion]\nurl = "https://mcp.notion.com/other"\n')  # the token is keyed by the url (ADR 0098, M2b)
    run_of(world, a, "lead", (("notion", "needs-auth"),), "Encore.")
    (t,) = a.connectors.troubles().failed
    assert (t.server, t.status, t.kind, t.connectable) == ("notion", "needs-auth", "remote", True)
    assert [e.connectable for e in a.connectors.catalogue().entries if e.server == "notion"] == [True]


def test_the_connectors_of_the_account_are_named_even_when_no_run_called_them(world):
    _, a = team(world, {"lead": ""}, '[github]\ncommand = "npx"\n')
    run_of(world, a, "lead", (("claude.ai Gmail", "connected"), ("github", "connected")))
    [gmail] = a.connectors.catalogue().seen  # neither defined nor called: the account's all the same, github being the instance's
    assert (gmail.server, gmail.source, gmail.ok, gmail.failed, ids(gmail.agents)) == ("claude_ai_Gmail", "claude.ai", 0, False, ["lead"])
    assert a.agent(gmail.agents[0].id).connectors.idle == ["claude_ai_Gmail", "github"]

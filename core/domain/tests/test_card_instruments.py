"""What a party used on a card (`Cards.instruments`): its tools (`Bash` by command), skills and connectors, added up over its sessions
and read from their traces, on demand. Through the interface, on an in-memory ledger and the fake runner."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard
from debussy.card import relations as rel
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Instruments"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
"""


@pytest.fixture
def card(world):
    world.define("instruments", BOARD)
    world.at = "2026-11-08T10:00:00Z"
    return world.cards.create(NewCard(title="Une carte", board="instruments")).id


def delegate(world, card, name):
    boss = world.assignments.get(f"card-{card}").assignment
    sender = world.sessions.get(boss.current.id).session.id
    return world.assignments.tell(
        AssignmentTell(name=name, text="Fais-le.", birth=Birth(role="developer", owner=boss.key, cwd="/w")), Caller("session", sender)
    )


# ---- Bash by command: the first simple command of the line


@pytest.mark.parametrize(
    ("line", "word"),
    [
        ("cd /w/debussy && git fetch", "git"),
        ("cd /w ; git fetch", "git"),
        ("(debussy --version 2>&1)", "debussy"),
        ("debussy run -- pnpm test", "debussy run"),
        ("debussy card show --id 3", "debussy card"),
        ("ls; wc -l", "ls"),
        ('T="node --test" ; $T a.js', "$T"),
        ("timeout 110 uv run pytest", "timeout"),
        ("/usr/bin/git status", "git"),
        ("FOO=1 BAR='a b' make all", "make"),
        ("{ grep x f; }", "grep"),
        ("cd a && cd b && sed -n 1p f", "sed"),
        ("  ", ""),
        ("", ""),
    ],
)
def test_bash_is_told_by_the_first_simple_command_of_its_line(line, word):
    assert rel.command(line) == word


# ---- the sum over sessions


def call(at, session, run, name, arg="", ok=True):
    return rel.Call(at, session, run, name, arg, ok)


def test_calls_are_added_up_by_name_most_used_first_and_bash_by_command():
    got = rel.instruments(
        1,
        "p",
        "P",
        [
            rel.Used(
                "s1",
                True,
                [
                    call("t1", "s1", 1, "Bash", "git status"),
                    call("t1", "s1", 1, "Read", "a"),
                    call("t1", "s1", 1, "Bash", "sed -n 1p f"),
                ],
            ),
            rel.Used("s2", True, [call("t2", "s2", 1, "Bash", "git log", ok=False), call("t2", "s2", 1, "Monitor")]),
        ],
    )
    assert [(t.name, t.uses) for t in got.tools] == [("Bash", 3), ("Monitor", 1), ("Read", 1)]  # a tie by name
    [bash, *_] = got.tools
    assert [(c.name, c.uses) for c in bash.commands] == [("git", 2), ("sed", 1)]
    assert [(c.at, c.session, c.run, c.arg, c.ok, c.command) for c in bash.calls][2:] == [("t2", "s2", 1, "git log", False, "git")]
    assert got.tools[2].commands == []


def test_skills_add_up_over_sessions_and_an_unread_trace_is_said_so():
    got = rel.instruments(
        1,
        "p",
        "P",
        [
            rel.Used("s1", True, skills=[("tdd", 2, ["t1", "t2"])]),
            rel.Used("s2", False, skills=[("tdd", 1, ["t3"]), ("plan", 5, ["t3"])]),
        ],
    )
    assert [(s.name, s.uses, s.at) for s in got.skills] == [("plan", 5, ["t3"]), ("tdd", 3, ["t1", "t2", "t3"])]
    assert got.readable is False


# ---- through the brick


def test_the_handler_by_default_and_a_delegation_by_name_or_key_read_their_sessions_traces(world, card):
    told = delegate(world, card, "dev-1")
    world.agent.call(told.run, "Bash", "git fetch")
    world.agent.call(told.run, "Skill", "", skill="tdd")
    mine = world.sessions.get(f"card-{card}").session
    world.agent.call(world.sessions.get(mine.id).runs[0].id, "Read", "/w/a")
    one = world.cards.instruments(str(card))
    assert (one.party_name, [t.name for t in one.tools], one.readable) == (f"card-{card}", ["Read"], True)
    by_name = world.cards.instruments(str(card), party="dev-1")
    key = world.assignments.get("dev-1").assignment.key
    assert world.cards.instruments(str(card), party=key) == by_name
    assert (by_name.card, by_name.party, [(t.name, t.uses) for t in by_name.tools]) == (card, key, [("Bash", 1), ("Skill", 1)])
    assert [(t.commands[0].name if t.commands else "") for t in by_name.tools] == ["git", ""]
    assert [(s.name, s.uses) for s in by_name.skills] == [("tdd", 1)]


def test_two_sessions_of_one_assignment_add_up_and_a_call_is_dated_by_the_start_of_its_run(world, card):
    world.at = "2026-11-08T10:01:00Z"
    told = delegate(world, card, "dev-1")
    world.agent.call(told.run, "Bash", "git fetch")
    world.agent.finish(told.run)
    world.sessions.sweep()
    key = world.assignments.get("dev-1").assignment.key
    world.at = "2026-11-08T10:05:00Z"
    second = world.sessions.tell(
        Tell(name="dev-1-bis", text="Reprends.", start=Start(owner=key, role="developer", cwd="/w")), Caller("session", told.session)
    )
    world.agent.call(second.run, "Bash", "git push")
    got = world.cards.instruments(str(card), party="dev-1")
    [bash] = got.tools
    assert (bash.uses, [(c.at, c.session) for c in bash.calls]) == (
        2,
        [("2026-11-08T10:01:00Z", told.session), ("2026-11-08T10:05:00Z", second.session)],
    )
    assert [(c.name, c.uses) for c in bash.commands] == [("git", 2)]


def test_the_agent_tool_is_a_tool_like_another(world, card):
    told = delegate(world, card, "dev-1")
    for _ in range(3):
        world.agent.call(told.run, "Agent", "")
    [agent] = world.cards.instruments(str(card), party="dev-1").tools
    assert (agent.name, agent.uses, agent.commands) == ("Agent", 3, [])


def test_a_trace_that_does_not_read_says_so_and_the_rest_is_given_all_the_same(world, card):
    first = delegate(world, card, "dev-1")
    world.agent.call(first.run, "Bash", "git fetch")
    world.agent.finish(first.run)
    world.sessions.sweep()
    key = world.assignments.get("dev-1").assignment.key
    second = world.sessions.tell(
        Tell(name="dev-1-bis", text="Reprends.", start=Start(owner=key, role="developer", cwd="/w")), Caller("session", first.session)
    )
    observe = world.agent.observe

    def failing(ref, steps=0):
        if ref.run == second.run:
            raise OSError("flux illisible")
        return observe(ref, steps)

    world.agent.observe = failing
    got = world.cards.instruments(str(card), party="dev-1")
    assert (got.readable, [(t.name, t.uses) for t in got.tools]) == (False, [("Bash", 1)])


def test_a_party_that_is_no_assignment_of_the_card_is_not_found(world, card):
    for party in ("director", "nobody", "engine:sweep"):
        with pytest.raises(DomainError) as e:
            world.cards.instruments(str(card), party=party)
        assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "PARTY")
    with pytest.raises(DomainError) as e:
        world.cards.instruments("99")
    assert e.value.kind == Kind.NOT_FOUND


def test_a_card_without_handler_has_no_party_to_default_to(world):
    world.define("plain", BOARD.replace('handler = "card-handler"\n', ""))
    n = world.cards.create(NewCard(title="x", board="plain")).id
    with pytest.raises(DomainError) as e:
        world.cards.instruments(str(n))
    assert e.value.code == "PARTY"


# ---- the MCP servers: connectors carry their tools, an MCP call is no tool


def mcp(world, run, server, tool, **kw):
    world.agent.call(run, f"mcp__{server}__{tool}", "", **kw)


def test_an_mcp_call_leaves_the_tools_for_its_connector_and_the_tools_add_up_to_the_old_total(world, card):
    told = delegate(world, card, "dev-1")
    world.agent.init(told.run, servers=(("github", "connected"),))
    world.agent.call(told.run, "Read", "/w/a")
    mcp(world, told.run, "github", "get_issue", at="2026-11-08T10:00:01Z")
    mcp(world, told.run, "github", "get_issue", at="2026-11-08T10:00:02Z")
    mcp(world, told.run, "github", "list_prs", at="2026-11-08T10:00:03Z", ok=False)
    got = world.cards.instruments(str(card), party="dev-1")
    assert [(t.name, t.uses) for t in got.tools] == [("Read", 1)]
    [gh] = got.connectors
    assert (gh.name, gh.status, gh.calls, gh.failing) == ("github", "connected", 3, False)
    assert [(t.name, t.uses) for t in gh.tools] == [("get_issue", 2), ("list_prs", 1)]
    assert [(c.at, c.ok) for c in gh.tools[1].calls] == [("2026-11-08T10:00:03Z", False)]
    assert sum(t.uses for t in got.tools) + gh.calls == 4


def test_a_server_of_the_init_never_called_stays_last_with_no_call_and_one_only_called_has_no_status(world, card):
    told = delegate(world, card, "dev-1")
    world.agent.init(told.run, servers=(("zulip", "connected"), ("gmail", "connected"), ("github", "connected")))
    mcp(world, told.run, "github", "get_me")
    mcp(world, told.run, "slack", "post")
    mcp(world, told.run, "slack", "post")
    got = world.cards.instruments(str(card), party="dev-1")
    assert [(c.name, c.status, c.calls) for c in got.connectors] == [
        ("slack", "", 2),
        ("github", "connected", 1),
        ("gmail", "connected", 0),  # no call: last, by name
        ("zulip", "connected", 0),
    ]
    assert got.connectors[2].tools == []


def test_a_server_failed_or_needing_auth_is_failing(world, card):
    told = delegate(world, card, "dev-1")
    world.agent.init(told.run, servers=(("a", "failed"), ("b", "needs-auth"), ("c", "connected"), ("d", "pending")))
    got = world.cards.instruments(str(card), party="dev-1")
    assert {c.name: c.failing for c in got.connectors} == {"a": True, "b": True, "c": False, "d": False}


def test_mcp_is_none_unused_used_or_unreadable(world, card):
    told = delegate(world, card, "dev-1")
    run = told.run
    key = lambda: world.cards.instruments(str(card), party="dev-1")  # noqa: E731
    assert key().mcp == "unreadable"  # no init read: nothing says there is none
    world.agent.init(run, servers=())
    assert key().mcp == "none"
    world.agent.init(run, servers=(("github", "connected"),))
    assert key().mcp == "unused"
    mcp(world, run, "github", "get_me")
    assert key().mcp == "used"
    observe = world.agent.observe

    def failing(ref, steps=0):
        raise OSError("flux illisible")

    world.agent.observe = failing
    assert key().mcp == "unreadable"
    world.agent.observe = observe


def test_mcp_is_timed_unless_a_call_of_a_server_has_no_stamp_of_its_own(world, card):
    told = delegate(world, card, "dev-1")
    assert world.cards.instruments(str(card), party="dev-1").mcp_timed is True  # no call: nothing is untimed
    mcp(world, told.run, "github", "get_me", at="2026-11-08T10:00:01Z")
    assert world.cards.instruments(str(card), party="dev-1").mcp_timed is True
    mcp(world, told.run, "github", "get_me")
    assert world.cards.instruments(str(card), party="dev-1").mcp_timed is False


def test_the_mcp_calls_of_two_sessions_of_the_party_add_up_and_the_latest_status_wins(world, card):
    world.at = "2026-11-08T10:01:00Z"
    told = delegate(world, card, "dev-1")
    world.agent.init(told.run, servers=(("github", "failed"),))
    mcp(world, told.run, "github", "get_me")
    world.agent.finish(told.run)
    world.sessions.sweep()
    key = world.assignments.get("dev-1").assignment.key
    world.at = "2026-11-08T10:05:00Z"
    second = world.sessions.tell(
        Tell(name="dev-1-bis", text="Reprends.", start=Start(owner=key, role="developer", cwd="/w")), Caller("session", told.session)
    )
    world.agent.init(second.run, servers=(("github", "connected"),))
    mcp(world, second.run, "github", "get_me")
    [gh] = world.cards.instruments(str(card), party="dev-1").connectors
    assert (gh.calls, gh.status, gh.failing, [t.uses for t in gh.tools]) == (2, "connected", False, [2])


def test_the_key_or_the_name_of_any_mission_of_a_party_reads_the_whole_party_under_the_key_of_its_oldest(world, card):
    world.at = "2026-11-08T10:01:00Z"
    one = delegate(world, card, "dev-1")
    world.at = "2026-11-08T10:02:00Z"
    two = delegate(world, card, "dev-2")
    world.agent.call(one.run, "Bash", "git fetch")
    world.agent.call(two.run, "Bash", "git push")
    oldest = world.assignments.get("dev-1").assignment.key
    newer = world.assignments.get("dev-2").assignment.key
    whole = world.cards.instruments(str(card), party=oldest)
    assert (whole.party, whole.party_name, [(t.name, t.uses) for t in whole.tools]) == (oldest, "dev-1", [("Bash", 2)])
    assert world.cards.instruments(str(card), party=newer) == whole
    assert world.cards.instruments(str(card), party="dev-2") == whole


# ---- a sub-session is a party (`session tell --create`), read through the same missions as `relations`


def sub(world, parent, name, role="", text="Fais-le."):
    return world.sessions.tell(
        Tell(name=name, text=text, start=Start(owner=f"session:{parent}", role=role, cwd="/w")), Caller("session", parent)
    )


def test_a_sub_session_party_is_read_by_its_name_or_its_key(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    told = sub(world, me, "aide")
    world.agent.call(told.run, "Bash", "git fetch")
    by_name = world.cards.instruments(str(card), party="aide")
    assert (by_name.party, by_name.party_name, [(t.name, t.uses) for t in by_name.tools]) == (
        f"session:{told.session}",
        "aide",
        [("Bash", 1)],
    )
    assert world.cards.instruments(str(card), party=f"session:{told.session}") == by_name


def test_sub_sessions_of_one_agent_add_up_their_traces_under_the_oldest_mission(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    world.at = "2026-11-08T10:01:00Z"
    one = sub(world, me, "dev-a", "developer")
    world.at = "2026-11-08T10:02:00Z"
    two = sub(world, me, "dev-b", "developer")
    world.agent.call(one.run, "Bash", "git fetch")
    world.agent.call(two.run, "Bash", "git push")
    got = world.cards.instruments(str(card), party="dev-b")
    assert (got.party, got.party_name) == (f"session:{one.session}", "dev-a")
    [bash] = got.tools
    assert (bash.uses, sorted(c.session for c in bash.calls)) == (2, sorted([one.session, two.session]))


def test_the_handler_s_instruments_hold_its_own_sessions_and_none_of_its_sub_sessions(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    told = sub(world, me, "aide")
    world.agent.call(told.run, "Bash", "git fetch")
    world.agent.call(world.sessions.get(me).runs[0].id, "Read", "/w/a")
    got = world.cards.instruments(str(card))
    assert (got.party_name, [t.name for t in got.tools]) == (f"card-{card}", ["Read"])


def test_every_party_relations_shows_is_one_instruments_answers_for_under_the_same_key_and_name(world, card):
    me = world.sessions.get(f"card-{card}").session.id
    delegate(world, card, "dev-1")
    sub(world, me, "dev-a", "reviewer")
    sub(world, me, "dev-b", "reviewer")
    sub(world, me, "aide")
    parties = world.cards.relations(str(card)).parties
    assert len(parties) >= 5
    for p in parties:
        if p.kind == "assignment":
            got = world.cards.instruments(str(card), p.key)
            assert got.party == p.key
            assert got.party_name == p.name or p.key.startswith("assignment:")  # an assignment is told by its name here, its label there
            assert world.cards.instruments(str(card), p.name).party == p.key

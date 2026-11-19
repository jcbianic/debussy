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
orchestrator = "card-orchestrator"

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


def test_skills_and_connectors_add_up_over_sessions_and_an_unread_trace_is_said_so():
    got = rel.instruments(
        1,
        "p",
        "P",
        [
            rel.Used("s1", True, skills=[("tdd", 2, ["t1", "t2"])], connectors=[("gh", "connected", 3)]),
            rel.Used("s2", False, skills=[("tdd", 1, ["t3"]), ("plan", 5, ["t3"])], connectors=[("gh", "connected", 4)]),
        ],
    )
    assert [(s.name, s.uses, s.at) for s in got.skills] == [("plan", 5, ["t3"]), ("tdd", 3, ["t1", "t2", "t3"])]
    assert [(c.name, c.status, c.calls) for c in got.connectors] == [("gh", "connected", 7)]
    assert got.readable is False


# ---- through the brick


def test_the_orchestrator_by_default_and_a_delegation_by_name_or_key_read_their_sessions_traces(world, card):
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


def test_a_card_without_orchestrator_has_no_party_to_default_to(world):
    world.define("plain", BOARD.replace('orchestrator = "card-orchestrator"\n', ""))
    n = world.cards.create(NewCard(title="x", board="plain")).id
    with pytest.raises(DomainError) as e:
        world.cards.instruments(str(n))
    assert e.value.code == "PARTY"

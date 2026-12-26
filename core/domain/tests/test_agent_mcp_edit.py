"""Attaching MCP servers to an agent by `Assignments.edit` (ADR 0098, ticket 05): the one write of the key `mcp`, the passage to strict
guarded by the domain, and the way back to the account's connectors, byte for byte."""

import os

import pytest

from debussy.agent import AgentEdit, Assignments, AssignmentTell, Birth
from debussy.agent import model as d
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

FILE = 'instructions = "Tu mènes."  # the lead\nallowed_tools = ["Read"]\n\n[[requires]]\nsources = ["a/b"]\n'
MCP = '[github]\ncommand = "npx"\n\n[linear]\ncommand = "linear"\n'


def world_of(world, text=FILE, mcp=MCP):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    path = root / "agents" / "lead.toml"
    path.write_text(text)
    if mcp is not None:
        (root / "mcp.toml").write_text(mcp)
    return Assignments(world.ledger, world.sessions, ids=world.registry, agents=root / "agents"), path


def edit(a, **kw):
    return a.edit("lead", AgentEdit(**kw), DIRECTOR)


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_an_attach_on_a_strict_agent_changes_the_line_of_mcp_alone(world):
    a, path = world_of(world, FILE + "")
    edit(a, connect=["github"], strict=True)
    before = path.read_text()
    edit(a, connect=["linear"])
    after = path.read_text()
    assert 'mcp = ["github", "linear"]' in after
    diff = [x for x in after.splitlines() if x not in before.splitlines()]
    assert diff == ['mcp = ["github", "linear"]']
    assert d.fingerprint(_kept(before)) != d.fingerprint(_kept(after))


def _kept(text):
    import json
    import tomllib

    t = tomllib.loads(text)
    return json.dumps({"id": "lead", "mcp": t.get("mcp"), "instructions": t.get("instructions", "")})


def test_detaching_the_last_server_leaves_an_empty_key(world):
    a, path = world_of(world, 'mcp = ["github"]\n' + FILE)
    edit(a, disconnect=["github"])
    assert "mcp = []" in path.read_text()


def test_an_agent_without_a_key_is_not_made_strict_without_saying_so(world):
    a, path = world_of(world)
    raw = path.read_bytes()
    assert refusal(lambda: edit(a, connect=["github"])) == (Kind.REFUSED, "STRICT")
    assert path.read_bytes() == raw


def test_with_strict_the_key_is_written(world):
    a, path = world_of(world)
    edit(a, connect=["github", "linear"], strict=True)
    assert 'mcp = ["github", "linear"]' in path.read_text()


def test_strict_then_back_to_the_account_gives_the_file_back_to_the_byte(world):
    a, path = world_of(world)
    raw = path.read_bytes()
    edit(a, connect=["github"], strict=True)
    assert path.read_bytes() != raw
    edit(a, account=True)
    assert path.read_bytes() == raw


@pytest.mark.proves("352:C9")
def test_strict_alone_writes_an_empty_key_on_an_agent_without_one(world):
    a, path = world_of(world)
    edit(a, strict=True)
    assert "mcp = []" in path.read_text()


@pytest.mark.proves("352:C9")
def test_strict_alone_writes_nothing_on_an_agent_that_has_a_key(world):
    a, path = world_of(world, 'mcp = ["github"]\n' + FILE)
    raw = path.read_bytes()
    edit(a, strict=True)
    assert path.read_bytes() == raw


@pytest.mark.proves("352:C9")
def test_a_session_is_refused_strict_alone_and_nothing_is_written(world):
    a, path = world_of(world)
    raw = path.read_bytes()
    with pytest.raises(DomainError) as e:
        a.edit("lead", AgentEdit(strict=True), Caller("session", "s1"))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "DIRECTOR")
    assert path.read_bytes() == raw


def test_the_refusals_write_nothing(world):
    a, path = world_of(world, 'mcp = ["github"]\n' + FILE)
    raw = path.read_bytes()
    assert refusal(lambda: edit(a, account=True, connect=["github"])) == (Kind.INVALID, "MCP")
    assert refusal(lambda: edit(a, account=True, disconnect=["github"])) == (Kind.INVALID, "MCP")
    assert refusal(lambda: edit(a, strict=True, account=True)) == (Kind.INVALID, "MCP")
    assert refusal(lambda: edit(a, connect=["ghost"])) == (Kind.NOT_FOUND, "NO_SERVER")
    assert refusal(lambda: edit(a, disconnect=["linear"])) == (Kind.NOT_FOUND, "NOT_CONNECTED")
    assert path.read_bytes() == raw


def test_a_server_not_defined_names_those_that_are_or_says_why_the_file_is_unreadable(world):
    a, _ = world_of(world, "mcp = []\n" + FILE)
    with pytest.raises(DomainError) as e:
        edit(a, connect=["ghost"])
    assert "github" in e.value.why and "linear" in e.value.why
    (world.folder.parent / "mcp.toml").write_text("[github\n")
    with pytest.raises(DomainError) as e:
        edit(a, connect=["github"])
    assert "mcp.toml" in e.value.why


def test_the_same_key_twice_writes_nothing(world):
    a, path = world_of(world, 'mcp = ["github"]\n' + FILE)
    os.utime(path, ns=(1, 1))
    edit(a, connect=["github"])
    assert path.stat().st_mtime_ns == 1
    edit(a, account=True)
    os.utime(path, ns=(1, 1))
    edit(a, account=True)
    assert path.stat().st_mtime_ns == 1


def test_two_attaches_in_a_row_keep_both(world):
    a, path = world_of(world, "mcp = []\n" + FILE)
    edit(a, connect=["github"])
    edit(a, connect=["linear"])
    assert 'mcp = ["github", "linear"]' in path.read_text()


def test_a_mission_born_before_the_attach_keeps_its_version(world):
    a, _ = world_of(world, 'mcp = ["github"]\n' + FILE)
    a.tell(AssignmentTell(name="lead-7", text="Commence.", birth=Birth(role="lead", owner="ticket:7", cwd="/w", brief="Tu mènes.")))
    edit(a, connect=["linear"])
    a.tell(AssignmentTell(name="lead-8", text="Suite.", birth=Birth(role="lead", owner="ticket:8", cwd="/w", brief="Tu mènes.")))
    versions = a.agent("lead").versions
    assert len(versions) == 2 and versions[0].fingerprint != versions[1].fingerprint


def test_the_refusal_names_what_is_lost_and_never_what_is_attached(world):
    from debussy.agent import Birth as B

    a, _ = world_of(world)
    a.tell(AssignmentTell(name="lead-7", text="Go.", birth=B(role="lead", owner="ticket:7", cwd="/w", brief="x")))
    run = world.agent.launches[-1][0].run
    world.agent.init(run, servers=(("github", "connected"), ("claude.ai Gmail", "connected")))
    world.agent.finish(run, result="ok")
    world.sessions.sweep()
    with pytest.raises(DomainError) as e:
        edit(a, connect=["github"])
    assert "Elle perd : " in e.value.why and "github (" not in e.value.why
    plan = a.connectors.strict_plan("lead", ["github"])
    assert [(k.server, k.kept) for k in plan.keeps] == [("github", True), ("linear", False)]
    assert all(x.server != "github" for x in plan.loses)

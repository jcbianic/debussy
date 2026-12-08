"""Naming hooks on an agent by `Assignments.edit` (ADR 0118, ticket T2): the one write of the key `hooks`, refused before any write."""

import pytest

from debussy.agent import AgentEdit, Assignments
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind

FILE = 'instructions = "Tu mènes."\n'
CATALOGUE = '[no-full-tests]\nevent = "PreToolUse"\nmatcher = "Bash"\ncommand = "instance:hooks/no-full-tests.py"\n\n[other]\nevent = "PostToolUse"\nmatcher = "*"\ncommand = "instance:hooks/other.py"\n'


def world_of(world, text=FILE, catalogue=CATALOGUE):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    path = root / "agents" / "lead.toml"
    path.write_text(text)
    if catalogue is not None:
        (root / "hooks.toml").write_text(catalogue)
    return Assignments(world.ledger, world.sessions, ids=world.registry, agents=root / "agents"), path


def edit(a, **kw):
    return a.edit("lead", AgentEdit(**kw), DIRECTOR)


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_adding_a_hook_writes_the_key_and_the_view_says_it(world):
    a, path = world_of(world)
    done = edit(a, hook=["no-full-tests"])
    assert 'hooks = ["no-full-tests"]' in path.read_text()
    assert [h.name for h in done.agent.hooks] == ["no-full-tests"]


def test_hooks_keep_their_order_and_a_name_twice_is_one(world):
    a, path = world_of(world)
    edit(a, hook=["no-full-tests", "no-full-tests"])
    edit(a, hook=["other", "no-full-tests"])
    assert 'hooks = ["no-full-tests", "other"]' in path.read_text()


def test_removing_a_hook_keeps_the_others_and_the_last_removes_the_key(world):
    a, path = world_of(world, FILE + 'hooks = ["no-full-tests", "other"]\n')
    edit(a, unhook=["other"])
    assert 'hooks = ["no-full-tests"]' in path.read_text()
    edit(a, unhook=["no-full-tests"])
    assert path.read_text() == FILE


def test_a_hook_the_catalogue_does_not_define_is_refused_and_nothing_is_written(world):
    a, path = world_of(world)
    raw = path.read_bytes()
    assert refusal(lambda: edit(a, hook=["ghost"])) == (Kind.NOT_FOUND, "NO_HOOK")
    assert path.read_bytes() == raw


def test_without_a_catalogue_the_refusal_says_so(world):
    a, _ = world_of(world, catalogue=None)
    with pytest.raises(DomainError) as e:
        edit(a, hook=["no-full-tests"])
    assert e.value.code == "NO_HOOK"
    assert "aucun hook" in str(e.value)


def test_removing_a_hook_the_key_does_not_hold_is_refused(world):
    a, path = world_of(world, FILE + 'hooks = ["other"]\n')
    raw = path.read_bytes()
    assert refusal(lambda: edit(a, unhook=["no-full-tests"])) == (Kind.NOT_FOUND, "NOT_HOOKED")
    assert path.read_bytes() == raw


def test_only_the_director_names_hooks(world):
    a, _ = world_of(world)
    from debussy.kernel.caller import Caller

    with pytest.raises(DomainError) as e:
        a.edit("lead", AgentEdit(hook=["no-full-tests"]), Caller("session", "s1"))
    assert e.value.kind == Kind.REFUSED

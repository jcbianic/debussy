"""The hooks an agent names (`hooks = [...]`) and the instance defines (`hooks.toml`, at its root, ADR 0118): what a launch gives, when it is
refused and why, what makes a version. Through `Assignments`, the ledger's world and a FakeAgent."""

import pytest

from debussy.agent import Assignments, AssignmentTell, Birth
from debussy.agent import model as d
from debussy.kernel.errors import DomainError
from debussy.session import Hook

LEAD = Birth(role="lead", owner="ticket:7", cwd="/w", brief="Tu mènes le ticket 7.")
GUARD = '[no-full-tests]\nevent = "PreToolUse"\nmatcher = "Bash"\ncommand = "instance:hooks/no-full-tests.py"\n'


def instance(world, agent, catalogue=GUARD, script="exec"):
    """The instance's files: the agent `lead`, `hooks.toml`, and the script `hooks/no-full-tests.py` ('exec', 'plain' or None)."""
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "agents" / "lead.toml").write_text(agent)
    if catalogue is not None:
        (root / "hooks.toml").write_text(catalogue)
    if script:
        (root / "hooks").mkdir(exist_ok=True)
        path = root / "hooks" / "no-full-tests.py"
        path.write_text("#!/usr/bin/env -S python3 -I\n")
        path.chmod(0o755 if script == "exec" else 0o644)
    return root


def born(world, agent, **files):
    instance(world, agent, **files)
    a = Assignments(world.ledger, world.sessions, ids=world.registry, agents=world.folder.parent / "agents")
    a.tell(AssignmentTell(name="lead-7", text="Commence.", birth=LEAD))
    return a


def terms(a):
    t = a.terms("assignment:1", "lead")
    assert t is not None
    return t


NAMES = 'hooks = ["no-full-tests"]\n'


@pytest.mark.proves("428:C5")
def test_a_hook_hooks_toml_defines_is_given_to_the_launch_as_a_key_of_place(world):
    a = born(world, NAMES)
    assert terms(a).refused == ""
    assert terms(a).kit.hooks == (Hook(event="PreToolUse", matcher="Bash", command="instance:hooks/no-full-tests.py"),)


@pytest.mark.proves("428:C2")
@pytest.mark.parametrize(
    ("catalogue", "why"),
    [
        (GUARD + 'env = ["X"]\n', "hooks.toml.no-full-tests : clé inconnue 'env'"),
        ('[no-full-tests]\nevent = "PreToolUse"\nmatcher = "Bash"\n', "hooks.toml.no-full-tests : command : obligatoire"),
        (GUARD.replace("PreToolUse", "Stop"), "hooks.toml.no-full-tests : event : PreToolUse ou PostToolUse est attendu"),
        (GUARD.replace("instance:hooks", "repo:hooks"), "hooks.toml.no-full-tests : command : une clé de lieu sous instance:"),
        (GUARD.replace("instance:hooks/no-full-tests.py", "instance:../x"), "hooks.toml.no-full-tests : command"),
        (GUARD.replace('"Bash"', '"a\\nb"'), "hooks.toml.no-full-tests : matcher"),
        ("[no-full-tests\n", "hooks.toml : "),
    ],
)
def test_an_unreadable_hooks_toml_refuses_the_launch_of_an_agent_that_names_a_hook_and_says_why(world, catalogue, why):
    a = born(world, NAMES, catalogue=catalogue)
    assert terms(a).refused.startswith(why)
    assert a.agent("lead").agent.hooks_problem == terms(a).refused  # the page says what the launch refuses with


@pytest.mark.proves("428:C3")
@pytest.mark.parametrize(
    ("files", "why"),
    [
        ({"catalogue": None}, "le hook 'no-full-tests' n'est pas défini dans hooks.toml"),
        ({"script": None}, "le hook 'no-full-tests' : le script instance:hooks/no-full-tests.py est absent"),
        ({"script": "plain"}, "le hook 'no-full-tests' : le script instance:hooks/no-full-tests.py n'est pas exécutable"),
    ],
)
def test_a_hook_that_is_missing_refuses_the_launch_naming_it(world, files, why):
    a = born(world, NAMES, **files)
    assert terms(a).refused == why
    shown = a.agent("lead").agent
    assert shown.hooks_problem == why and [h.name for h in shown.hooks] == ["no-full-tests"]


def test_a_name_hooks_toml_does_not_define_is_shown_without_an_event(world):
    a = born(world, 'hooks = ["ghost"]\n')
    assert [(h.name, h.event) for h in a.agent("lead").agent.hooks] == [("ghost", "")]


def test_a_hook_named_twice_is_shown_once(world):
    a = born(world, 'hooks = ["ghost", "ghost"]\n')
    assert [h.name for h in a.agent("lead").agent.hooks] == ["ghost"]


@pytest.mark.proves("428:C4")
def test_the_view_of_an_agent_shows_each_hook_with_its_event_its_matcher_and_its_command(world):
    a = born(world, NAMES)
    (h,) = a.agent("lead").agent.hooks
    assert (h.name, h.event, h.matcher, h.command) == ("no-full-tests", "PreToolUse", "Bash", "instance:hooks/no-full-tests.py")
    assert a.agent("lead").agent.hooks_problem == "" and not a.agent("lead").agent.hooks_unheld


def test_an_agent_that_names_no_hook_reads_nothing_of_hooks_toml_and_a_broken_one_does_not_refuse_it(world):
    a = born(world, 'instructions = "Tu mènes."\n', catalogue="[no-full-tests\n")
    assert terms(a).refused == "" and terms(a).kit.hooks == ()
    assert a.agent("lead").agent.hooks_problem == ""


@pytest.mark.proves("428:C7")
def test_the_hooks_are_worked_out_again_at_each_launch_from_the_names_of_the_birth(world):
    a = born(world, NAMES)
    root = world.folder.parent
    (root / "hooks.toml").write_text(GUARD.replace('"Bash"', '"Bash|Edit"'))
    assert [h.matcher for h in terms(a).kit.hooks] == ["Bash|Edit"]  # a definition changed applies to the next launch
    (root / "agents" / "lead.toml").write_text(
        'instructions = "Autre."\n'
    )  # the file no longer names it: the assignment keeps its birth's names
    assert [h.matcher for h in terms(a).kit.hooks] == ["Bash|Edit"]
    (root / "hooks.toml").write_text("")
    assert terms(a).refused == "le hook 'no-full-tests' n'est pas défini dans hooks.toml"


@pytest.mark.proves("428:C9")
def test_naming_hooks_makes_a_version_and_none_or_an_empty_list_does_not():
    base = '{"instructions": "Tu mènes.", "skills": ["a"]}'
    before = d.fingerprint(base)
    assert d.fingerprint('{"instructions": "Tu mènes.", "skills": ["a"], "hooks": []}') == before
    assert d.fingerprint('{"instructions": "Tu mènes.", "skills": ["a"], "hooks": null}') == before
    named = '{"instructions": "Tu mènes.", "skills": ["a"], "hooks": ["no-full-tests"]}'
    assert d.fingerprint(named) != before and d.changed(base, named) == ["hooks"]
    assert d.fingerprint('{"instructions": "Tu mènes.", "skills": ["a"], "hooks": ["b", "a"]}') == d.fingerprint(
        '{"instructions": "Tu mènes.", "skills": ["a"], "hooks": ["a", "b"]}'
    )


@pytest.mark.proves("428:C8")
def test_an_agent_on_vibe_that_names_hooks_is_shown_as_not_held_and_still_refused_when_one_is_missing(world):
    a = born(world, 'harness = "vibe"\nhooks = ["no-full-tests", "ghost"]\n')
    shown = a.agent("lead").agent
    assert shown.hooks_unheld and terms(a).refused == "le hook 'ghost' n'est pas défini dans hooks.toml"


@pytest.mark.proves("428:C8")
def test_a_switch_to_vibe_is_announced_as_dropping_the_hooks_the_agent_names(world):
    a = born(world, 'hooks = ["no-full-tests", "ghost"]\n')
    assert not a.agent("lead").agent.hooks_unheld
    assert [(u.kind, u.name) for h in a.agent("lead").harnesses if h.harness == "vibe" for u in h.unheld] == [
        ("hook", "no-full-tests"),
        ("hook", "ghost"),
    ]


@pytest.mark.parametrize("value", ['"x"', '["Bad Name"]', "[1]", '["' + "a" * 41 + '"]'])
def test_a_hooks_key_that_is_not_a_list_of_names_refuses_the_agent_file(world, value):
    with pytest.raises(DomainError) as e:
        born(world, f"hooks = {value}\n")
    assert e.value.code == "BAD_AGENT" and "lead.toml.hooks" in e.value.why

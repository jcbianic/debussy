"""A birth may mark its agent read-only (card 42, ADR 0068): at its launch the agent loses the tools that write (Write, Edit,
NotebookEdit) and delegate (Agent), and Bash is read as the patterns the bricks above hand over as reads. Declared, not proven: a Bash
pattern does not bound Bash under `bypassPermissions` (measured). The agent stays the file's: no new version, and the same assignment
without the mark is launched as before."""

import json

from debussy import agent as agent_brick
from debussy.agent import AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR

READS = ("Bash(read-one *)", "Bash(read-two *)")  # made-up: the module Git gives the real ones, through build.py


def declare(world, text):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "dev.toml").write_text(text)
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, agents=folder, reads=READS)


def born(world, name, **birth):
    world.assignments.tell(AssignmentTell(name=name, text="go", birth=Birth(role="dev", owner=f"board:{name}", **birth)), DIRECTOR)
    args = world.agent.launches[-1][0].args
    return json.loads(args[args.index("--agents") + 1])["dev"]


def test_a_read_only_birth_loses_the_tools_that_write_and_delegate_and_reads_bash_as_the_patterns(world):
    declare(world, 'allowed_tools = ["Read", "Write", "Edit", "Bash", "Agent", "Grep"]\n')
    defined = born(world, "talk", read_only=True)
    assert defined["tools"] == ["Read", *READS, "Grep"]  # Bash replaced where it stood
    assert defined["disallowedTools"] == ["Write", "Edit", "NotebookEdit", "Agent"]


def test_an_agent_with_every_tool_is_read_only_by_what_it_never_has(world):
    declare(world, 'instructions = "Tu codes."\n')
    defined = born(world, "talk", read_only=True)
    assert "tools" not in defined and defined["disallowedTools"] == ["Write", "Edit", "NotebookEdit", "Agent"]


def test_the_same_agent_born_without_the_mark_keeps_all_its_tools_and_the_version_is_the_same(world):
    declare(world, 'allowed_tools = ["Read", "Write", "Bash"]\n')
    assert born(world, "card")["tools"] == ["Read", "Write", "Bash"]
    born(world, "talk", read_only=True)
    assert len({v.fingerprint for v in world.assignments.agent("dev").versions}) == 1

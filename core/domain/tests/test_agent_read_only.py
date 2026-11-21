"""A birth may mark its agent read-only (ADR 0079): at its launch the agent loses the tools that write (Write, Edit,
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
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, ids=world.registry, agents=folder, reads=READS)


def born(world, name, **birth):
    world.assignments.tell(AssignmentTell(name=name, text="go", birth=Birth(role="dev", owner=f"ticket:{name}", **birth)), DIRECTOR)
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
    assert born(world, "work")["tools"] == ["Read", "Write", "Bash"]
    born(world, "talk", read_only=True)
    assert len({v.fingerprint for v in world.assignments.agent("dev").versions}) == 1


# ---- the mark is the assignment's, kept: what each launch says is worked out from it, not only the birth's (ADR 0079, after #741 and #740)

WHOLE = 'allowed_tools = ["Read", "Write", "Edit", "NotebookEdit", "Bash", "Agent"]\n'


def test_the_terms_of_a_read_only_assignment_say_its_tools_and_expect_none_that_write_or_delegate(world):
    declare(world, WHOLE)
    born(world, "talk", read_only=True)
    terms = world.assignments.terms("assignment:1", "dev")
    defined = json.loads(terms.args[terms.args.index("--agents") + 1])["dev"]
    assert defined["tools"] == ["Read", *READS] and defined["disallowedTools"] == ["Write", "Edit", "NotebookEdit", "Agent"]
    assert terms.expects == ("Read", "Bash")  # no Write, Edit, NotebookEdit, nor Task (the Agent tool): they are not there, so not expected


def test_a_read_only_assignment_stays_read_only_at_every_launch_not_at_its_birth_alone(world):
    declare(world, WHOLE)
    born(world, "talk", read_only=True)
    world.agent.finish(world.agent.launches[-1][0].run)
    world.sessions.sweep()
    world.assignments.tell(
        AssignmentTell(name="talk", text="et maintenant ?", birth=Birth(role="dev", owner="ticket:talk", read_only=True)), DIRECTOR
    )
    args = world.agent.launches[-1][0].args
    assert json.loads(args[args.index("--agents") + 1])["dev"]["tools"] == ["Read", *READS]
    assert len(world.agent.launches) >= 2 and world.sessions.get("talk").runs[-1].expects == ["Read", "Bash"]


def test_the_assignment_of_the_same_agent_without_the_mark_keeps_its_tools_and_expects_them_all(world):
    declare(world, WHOLE)
    born(world, "work")
    terms = world.assignments.terms("assignment:1", "dev")
    defined = json.loads(terms.args[terms.args.index("--agents") + 1])["dev"]
    assert defined["tools"] == ["Read", "Write", "Edit", "NotebookEdit", "Bash", "Agent"] and "disallowedTools" not in defined
    assert terms.expects == ("Read", "Write", "Edit", "NotebookEdit", "Bash", "Task")


def test_an_assignment_born_before_the_mark_was_kept_is_not_read_only(tmp_path):
    from debussy.kernel.sqlite import Ledger
    from debussy.schema import MIGRATIONS, open_ledger

    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(agent_brick.SCHEMA_V10)], migrate=True)
    old.db.execute(
        "INSERT INTO assignments (name, born_at, role, owner_kind, requester_kind) VALUES ('old', 't', 'dev', 'ticket', 'director')"
    )
    del old
    ledger = open_ledger(path, migrate=True)  # an in-memory test's ledger: the real one is never opened by a branch's code
    assert ledger.db.execute("SELECT read_only FROM assignments WHERE name = 'old'").fetchone()[0] == 0

"""What a run of an assignment is launched with: the agent the assignment keeps in Claude Code's words, worked out again at every launch
(ADR 0042, D9), never the arguments it was born with. Through `Assignments`, the ledger's world and a FakeAgent."""

import json

from debussy.agent import Assignments, AssignmentTell, Birth
from debussy.session import Tell

LEAD = Birth(role="lead", owner="ticket:7", cwd="/w", brief="Tu mènes le ticket 7.")
DECIDE = "Bash(debussy decide *)"


def write(world, toml):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text(toml)


def assignments(world, denied=(DECIDE,)):
    a = Assignments(world.ledger, world.sessions, ids=world.registry, agents=world.folder.parent / "agents", denied=denied)
    world.terms_of = a.terms
    return a


def tell(a, text="Continue."):
    return a.tell(AssignmentTell(name="lead-7", text=text, birth=LEAD))


def ends(world, told):
    world.agent.finish(told.run, result="Fini.")
    world.sessions.sweep()


def last(world):
    return list(world.agent.launches[-1][0].args)


def definition(args):
    return json.loads(args[args.index("--agents") + 1])["lead"]


def born_with(world, args):
    """The assignment as nightly.5 made it: its own arguments (and its session's) are the ones a former translation wrote."""
    with world.ledger.lock:
        world.ledger.db.execute("UPDATE assignments SET args = ?", (json.dumps(args),))
        world.ledger.db.execute("UPDATE sessions SET args = ?", (json.dumps(args),))
        world.ledger.db.commit()


def nightly_5(tools=("Bash", "Read")):
    """The translation nightly.5 gave an agent that has Bash: the pattern in the definition's `disallowedTools`, which removes Bash."""
    d = {"description": "L'agent lead de Debussy", "prompt": "", "tools": list(tools), "disallowedTools": [DECIDE]}
    return ["--agents", json.dumps({"lead": d}), "--agent", "lead"]


def test_an_assignment_born_before_resumes_with_the_agent_it_keeps_translated_now(world):
    write(world, 'allowed_tools = ["Bash", "Read"]\n')
    a = assignments(world)
    first = tell(a, "Commence.")
    ends(world, first)
    born_with(world, nightly_5())

    tell(a)

    assert f"--disallowedTools={DECIDE}" in last(world)
    assert "disallowedTools" not in definition(last(world)) and definition(last(world))["tools"] == ["Bash", "Read"]
    assert world.agent.launches[-1][1] is not None  # a resume, not a new session
    assert world.sessions.get(first.session).runs[-1].expects == ["Bash", "Read"]


def test_what_the_instance_denies_now_comes_with_the_next_resume_of_an_assignment_born_without(world):
    write(world, 'allowed_tools = ["Bash", "Read"]\n')
    first = tell(assignments(world, denied=("Bash(x *)",)), "Commence.")
    ends(world, first)

    tell(assignments(world, denied=("Bash(x *)", "Bash(y *)")))

    assert {"--disallowedTools=Bash(x *)", "--disallowedTools=Bash(y *)"} <= set(last(world))


def test_the_resume_does_not_read_the_agent_s_file_again(world):
    write(world, 'allowed_tools = ["Bash", "Read"]\n')
    a = assignments(world)
    ends(world, tell(a, "Commence."))
    write(world, "this is = not [valid")  # the file is broken after the birth

    tell(a)

    assert definition(last(world))["tools"] == ["Bash", "Read"]


def test_an_assignment_born_of_no_kept_agent_resumes_with_the_arguments_it_stored(world):
    a = assignments(world)
    ends(world, tell(a, "Commence."))
    born_with(world, ["--agents", "{}"])
    with world.ledger.lock:
        world.ledger.db.execute("UPDATE assignments SET agent = ''")
        world.ledger.db.commit()

    tell(a)

    assert last(world) == ["--agents", "{}"]


def test_the_same_translation_comes_after_a_renewal_an_archive_and_a_tell_by_name(world):
    write(world, 'allowed_tools = ["Bash", "Read"]\n')
    a = assignments(world)
    first = tell(a, "Commence.")
    world.agent.usage(first.run, used=150_000, window=200_000)
    ends(world, first)
    born_with(world, nightly_5())

    renewed = tell(a)  # past the threshold: a new session of the assignment
    assert renewed.session != first.session
    assert f"--disallowedTools={DECIDE}" in last(world) and "disallowedTools" not in definition(last(world))

    ends(world, renewed)
    born_with(world, nightly_5())
    world.sessions.tell(Tell(name=renewed.session, text="Par son nom."))  # `session tell --name`: no assignment speaks
    assert f"--disallowedTools={DECIDE}" in last(world) and "disallowedTools" not in definition(last(world))

    ends(world, _told(world))
    world.sessions.archive(renewed.session)
    born_with(world, nightly_5())
    tell(a, "Après l'archivage.")  # a tell after `session archive`: a new session
    assert f"--disallowedTools={DECIDE}" in last(world) and "disallowedTools" not in definition(last(world))


def _told(world):
    return type("T", (), {"run": world.agent.launches[-1][0].run})


def test_translating_again_changes_no_version_of_the_agent(world):
    write(world, 'allowed_tools = ["Bash", "Read"]\n')
    a = assignments(world)
    ends(world, tell(a, "Commence."))
    before = [(v.number, v.assignments, v.fingerprint) for v in a.agent("lead").versions]
    born_with(world, nightly_5())
    tell(a)
    assert [(v.number, v.assignments, v.fingerprint) for v in a.agent("lead").versions] == before

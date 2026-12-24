"""What an assignment says at each launch: the tools its run must have, read from the agent it keeps (never from the file now), with the
tools this instance never gives (ADR 0042, D9). Through `Assignments`, the ledger's world and a FakeAgent."""

import pytest

from conftest import stamped
from debussy.agent import Assignments, AssignmentTell, Birth
from debussy.session import LaunchTerms

LEAD = Birth(role="lead", owner="ticket:7", cwd="/w", brief="Tu mènes le ticket 7.")


def write(world, toml):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text(toml)


def assignments(world, denied=(), guidance=None):
    a = Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        denied=denied,
        paused=lambda o: world.aside(o),
        **({"guidance": guidance} if guidance else {}),
    )
    world.terms_of = a.terms
    return a


def tell(a, text="Commence."):
    return a.tell(AssignmentTell(name="lead-7", text=text, birth=LEAD))


def test_an_assignment_expects_the_tools_its_agent_names_and_answers_before_its_first_session(world):
    write(world, 'allowed_tools = ["Bash(debussy *)", "Read", "Grep", "Agent"]\n')
    a = assignments(world)
    tell(a)
    terms = a.terms("assignment:1", "lead")
    assert isinstance(terms, LaunchTerms) and terms.expects == ("Bash", "Read", "Task")
    assert world.sessions.get(world.sessions.held("assignment:1", "lead").id).runs[-1].expects == ["Bash", "Read", "Task"]


def test_what_the_instance_denies_in_part_makes_the_assignment_expect_the_tool(world):
    write(world, 'model = "opus"\n')
    a = assignments(world, denied=("Bash(debussy decide *)",))
    tell(a)
    assert a.terms("assignment:1", "lead").expects == ("Bash",)


def test_the_agent_the_assignment_keeps_decides_not_the_file_as_it_is_now(world):
    write(world, 'allowed_tools = ["Read"]\n')
    a = assignments(world)
    tell(a)
    write(world, 'allowed_tools = ["Read", "WebFetch"]\n')
    assert a.terms("assignment:1", "lead").expects == ("Read",)


def test_an_agent_that_names_nothing_expects_nothing(world):
    write(world, 'model = "opus"\n')
    a = assignments(world)
    tell(a)
    assert a.terms("assignment:1", "lead").expects == ()


def test_a_run_of_an_assignment_launched_without_bash_fails_naming_it(world):
    write(world, 'allowed_tools = ["Bash(debussy *)", "Read"]\n')
    a = assignments(world)
    told = tell(a)
    world.agent.init(told.run, mode="bypassPermissions", model="opus", tools=("Read",))
    world.sessions.sweep()
    run = world.sessions.get(told.session).runs[-1]
    assert run.status == "failed" and run.result == "outils manquants : Bash"


def test_a_delegation_says_paused_when_the_root_of_its_chain_is_put_aside(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("lead", "mid", "leaf"):
        (folder / f"{id}.toml").write_text("")
    world.aside = lambda owner: owner == "ticket:7"
    a = assignments(world)
    a.tell(AssignmentTell(name="lead-7", text="go", birth=LEAD))
    mid = a.tell(AssignmentTell(name="mid-7", text="go", birth=Birth(role="mid", owner="assignment:1", cwd="/w")))
    a.tell(AssignmentTell(name="leaf-7", text="go", birth=Birth(role="leaf", owner="assignment:2", cwd="/w")))
    assert mid.outcome in ("started", "held")
    assert [a.terms(f"assignment:{n}", r).paused for n, r in ((1, "lead"), (2, "mid"), (3, "leaf"))] == [True, True, True]


def test_an_assignment_whose_root_is_not_aside_is_not_paused(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("lead", "mid"):
        (folder / f"{id}.toml").write_text("")
    world.aside = lambda owner: owner == "ticket:8"
    a = assignments(world)
    a.tell(AssignmentTell(name="lead-7", text="go", birth=LEAD))
    a.tell(AssignmentTell(name="mid-7", text="go", birth=Birth(role="mid", owner="assignment:1", cwd="/w")))
    assert [a.terms(f"assignment:{n}", r).paused for n, r in ((1, "lead"), (2, "mid"))] == [False, False]


def test_a_launch_takes_the_persona_of_the_day_even_for_a_resumed_assignment(world):
    root = world.folder.parent
    (root / "personas").mkdir(exist_ok=True)
    (root / "personas" / "a.toml").write_text('name = "Alma"\npersonality = "Calme."\n')
    (root / "personas" / "b.toml").write_text('name = "Bruno"\npersonality = "Vif."\n')
    write(world, 'instructions = "Tu mènes."\n')
    a = assignments(world)
    (root / "cast.toml").write_text('lead = "a"\n')
    tell(a)
    kit = a.terms("assignment:1", "lead").kit
    assert (kit.persona, kit.instructions) == ("Tu t'appelles Alma.\nCalme.", "Tu mènes.")
    (root / "cast.toml").write_text('lead = "b"\n')
    stamped(root / "cast.toml")
    kit = a.terms("assignment:1", "lead").kit
    assert (kit.persona, kit.instructions) == ("Tu t'appelles Bruno.\nVif.", "Tu mènes.")
    (root / "cast.toml").write_text("")
    kit = a.terms("assignment:1", "lead").kit
    assert (kit.persona, kit.instructions) == ("", "Tu mènes.")
    (root / "cast.toml").write_text("")
    assert a.terms("assignment:1", "lead").kit.instructions == "Tu mènes."
    assert [v.number for v in a.agent("lead").versions] == [1]  # the persona is no part of the version


def test_an_mcp_tool_is_never_expected(world):
    write(world, 'allowed_tools = ["Read", "mcp__github__get_issue"]\n')
    a = assignments(world)
    tell(a)
    assert a.terms("assignment:1", "lead").expects == ("Read",)


def test_a_run_whose_mcp_server_is_still_pending_at_init_ends_done_with_nothing_missing(world):
    write(world, 'allowed_tools = ["Read", "mcp__github__get_issue"]\n')
    a = assignments(world)
    told = tell(a)
    world.agent.init(told.run, mode="bypassPermissions", model="opus", tools=("Read",), servers=(("github", "pending"),))
    world.agent.finish(told.run, result="Fait.", rc=0)
    world.sessions.sweep()

    run = world.sessions.get(told.session).runs[-1]
    assert run.status == "done" and run.missing == []


def test_a_launch_is_given_its_root_s_guidance_after_the_agent_s_instructions(world):
    write(world, 'instructions = "Tu es le chef."\n')
    asked = []

    def guidance(root, agent):
        asked.append((root, agent))
        return "GUIDE de la racine"

    a = assignments(world, guidance=guidance)
    tell(a)
    assert a.terms("assignment:1", "lead").kit.instructions == "Tu es le chef.\n\nGUIDE de la racine"
    assert ("ticket:7", "lead") in asked


@pytest.mark.proves("467:C2")
def test_a_delegate_of_a_delegate_is_given_the_guidance_of_the_root(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("lead", "mid", "leaf"):
        (folder / f"{id}.toml").write_text("")
    a = assignments(world, guidance=lambda root, agent: f"guide de {root} pour {agent}")
    a.tell(AssignmentTell(name="lead-7", text="go", birth=LEAD))
    a.tell(AssignmentTell(name="mid-7", text="go", birth=Birth(role="mid", owner="assignment:1", cwd="/w")))
    a.tell(AssignmentTell(name="leaf-7", text="go", birth=Birth(role="leaf", owner="assignment:2", cwd="/w")))
    assert a.terms("assignment:3", "leaf").kit.instructions == "guide de ticket:7 pour leaf"


def test_the_guidance_makes_no_version_of_the_agent(world):
    write(world, 'instructions = "Tu es le chef."\n')
    bare = assignments(world).instructions("lead")
    a = assignments(world, guidance=lambda root, agent: "GUIDE")
    tell(a)
    a.terms("assignment:1", "lead")
    assert a.instructions("lead") == bare


def test_an_owner_with_no_guidance_keeps_its_instructions_alone(world):
    write(world, 'instructions = "Tu es le chef."\n')
    a = assignments(world, guidance=lambda root, agent: "")
    tell(a)
    assert a.terms("assignment:1", "lead").kit.instructions == "Tu es le chef."

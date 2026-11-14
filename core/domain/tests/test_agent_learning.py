"""An agent learns from its assignments when the Director asks it (ADR 0042, D8): a learning, an assignment of `hr` owned by the agent
it studies, reads the assignments the Director chose and proposes a new version of its file, kept and shown on its page against its file
now. Through `Assignments`' interface, on the World's ledger (a FakeAgent runs nothing); the owners are made up (`ticket:7`)."""

from typing import Literal

import pytest
from pydantic import ValidationError

from debussy import agent as agent_brick
from debussy.agent import Agent, AssignmentTell, Birth, Learning
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings


def declare(world, id, text):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(text)


def play(world, n, owner=None, title=""):
    """An assignment of `lead`, `lead-<n>`, born of its file now and told once."""
    told = world.assignments.tell(
        AssignmentTell(name=f"lead-{n}", text="go", birth=Birth(role="lead", owner=owner or f"ticket:{n}", title=title))
    )
    return told


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code, e.value.why


def learning_of(world, id="lead"):
    """The session of the newest learning of `id`, and its first message."""
    learning = world.assignments.agent(id).learnings[0]
    assert learning.current is not None
    return learning, world.sessions.get(learning.current.id).messages[0].body


SHOWN = 100  # the assignments a brief lists at most

FILE = 'instructions = "Tu mènes."\nmodel = "sonnet"\n[persona]\nname = "Ravel"\n'


# ---- the agent that learns: the core's, with no function


def test_the_core_declares_no_hr_it_is_the_template_s_and_a_generic_agent_with_no_file(world, tmp_path):
    wired = agent_brick.wire(world.ledger, Settings(home=None, runtime=tmp_path), world.sessions)
    assert "hr" not in [a.id for a in wired.agents().agents]  # a template of the package, pulled by the Director (ADR 0032, D6 bis)


# ---- the launch: the Director's, from the agent's page


def test_a_learning_is_born_owned_by_the_agent_it_studies_and_told_its_file_and_the_assignments_chosen(world):
    declare(world, "lead", FILE)
    play(world, 7, title="Mène le ticket 7")
    told = world.assignments.learn("lead", Learning(among="all"))
    assert told.outcome == "started"
    learning, brief = learning_of(world)
    assert (learning.role, learning.owner, learning.requester, learning.title) == ("hr", "agent:lead", "director", "Apprendre : Ravel")
    assert learning.cwd == str(world.folder.parent)  # the instance's repository: its `agents/` is there to read
    assert "« Ravel » (lead)" in brief and "toutes ses affectations" in brief
    assert '```toml\ninstructions = "Tu mènes."' in brief
    assert "- assignment:1 lead-7 « Mène le ticket 7 » pour ticket:7, née le" in brief and "version 1, 1 session(s), $0.00" in brief
    assert "### Version 1\n\n- toutes les permissions de Claude Code\n\nTu mènes." in brief
    args = world.agent.launches[-1][0].args
    assert "--append-system-prompt" not in args and "tools" not in " ".join(args)  # no file: generic, no restriction (ADR 0042, D1 bis)
    declare(world, "hr", 'instructions = "Tu relis."\nallowed_tools = ["Read"]\n')
    world.assignments.learn("lead", Learning(among="all"))
    args = world.agent.launches[-1][0].args
    assert args[args.index("--append-system-prompt") + 1].startswith("Tu relis.") and '"tools": ["Read"]' in " ".join(
        args
    )  # a pulled file speaks for it


def test_the_director_chooses_its_version_now_the_last_ones_or_all(world):
    declare(world, "lead", FILE)
    play(world, 1)
    play(world, 2)
    declare(world, "lead", FILE.replace("Tu mènes.", "Tu mènes, et tu testes."))  # a new version
    play(world, 3)
    choices: list[tuple[Literal["version", "last", "all"], int, list[str], list[str]]] = [
        ("version", 5, ["lead-3"], ["lead-1", "lead-2"]),
        ("last", 2, ["lead-3", "lead-2"], ["lead-1"]),
        ("all", 5, ["lead-3", "lead-2", "lead-1"], []),
    ]
    for among, last, read, unread in choices:
        world.assignments.learn("lead", Learning(among=among, last=last))
        _, brief = learning_of(world)
        assert all(f" {x} " in brief for x in read) and not any(f" {x} " in brief for x in unread), among
    assert "### Version 2" in brief and "### Version 1" in brief and "Tu mènes, et tu testes." in brief


def test_an_agent_the_instance_writes_no_file_for_is_told_as_the_core_declares_it(world):
    play(world, 7)
    world.assignments.learn("lead", Learning(among="all"))
    _, brief = learning_of(world)
    assert "L'instance ne lui écrit pas de fichier" in brief


def test_only_the_director_launches_a_learning(world):
    declare(world, "lead", FILE)
    told = play(world, 7)
    assert refusal(lambda: world.assignments.learn("lead", Learning(), Caller("session", told.session)))[:2] == (
        Kind.REFUSED,
        "DIRECTOR",
    )


def test_nothing_to_read_is_refused_and_an_agent_nobody_knows_is_not_found(world):
    assert refusal(lambda: world.assignments.learn("ghost", Learning()))[:2] == (Kind.NOT_FOUND, "UNKNOWN")
    declare(world, "lead", FILE)
    assert refusal(lambda: world.assignments.learn("lead", Learning(among="all")))[:2] == (Kind.REFUSED, "NOTHING")
    play(world, 7)
    declare(world, "lead", FILE.replace("Tu mènes.", "Tu mènes vite."))  # no assignment born of it yet
    kind, code, why = refusal(lambda: world.assignments.learn("lead", Learning(among="version")))
    assert (kind, code) == (Kind.REFUSED, "NOTHING") and "relisez les dernières, ou toutes" in why


def test_a_choice_of_the_last_ones_counts_from_one():
    with pytest.raises(ValidationError):
        Learning(among="last", last=0)
    with pytest.raises(ValidationError):
        Learning.model_validate({"among": "some"})


# ---- the proposal: the learning's, kept and shown against the file now


def proposed(world, file, why="Il oubliait les tests (assignment:1).", id="lead"):
    learning, _ = learning_of(world, id)
    return world.assignments.propose(file, why, Caller("session", learning.current.id))


def test_a_learning_proposes_the_file_of_the_agent_it_studies_shown_on_its_page_against_its_file_now(world):
    declare(world, "lead", FILE)
    play(world, 7)
    world.assignments.learn("lead", Learning(among="all"))
    new = FILE.replace("Tu mènes.", "Tu mènes, et tu écris le test d'abord.")
    p = proposed(world, new)
    assert (p.assignment, p.assignment_name, p.why, p.file, p.decision) == (
        "assignment:2",
        "hr-1",
        "Il oubliait les tests (assignment:1).",
        new,
        "",
    )
    assert (p.changes, p.version, p.error) == (["instructions"], True, "")
    assert p.diff[:2] == ["--- agents/lead.toml", "+++ agents/lead.toml (proposé)"]
    assert '-instructions = "Tu mènes."' in p.diff and '+instructions = "Tu mènes, et tu écris le test d\'abord."' in p.diff
    d = world.assignments.agent("lead")
    assert [x.id for x in d.proposals] == [p.id] and d.proposals[0].session is not None
    assert [(x.role, x.owner) for x in d.learnings] == [("hr", "agent:lead")]
    assert [a.name for a in d.assignments] == ["lead-7"]  # a learning plays hr, not the agent it studies


def test_a_proposal_that_changes_only_its_persona_or_its_model_makes_no_version(world):
    declare(world, "lead", FILE)
    play(world, 7)
    world.assignments.learn("lead", Learning(among="all"))
    p = proposed(world, FILE.replace("sonnet", "opus").replace("Ravel", "Maurice"))
    assert (p.changes, p.version) == ([], False)


def test_a_proposal_of_its_permissions_says_which_change(world):
    declare(world, "lead", FILE)
    play(world, 7)
    world.assignments.learn("lead", Learning(among="all"))
    first = proposed(world, FILE)
    p = proposed(world, 'skills = ["tdd"]\ndisallowed_tools = ["WebFetch"]\n' + FILE)
    assert (p.changes, p.version) == (["skills", "disallowed_tools"], True)
    assert [x.id for x in world.assignments.agent("lead").proposals] == [p.id, first.id]  # newest first


def test_a_proposal_that_does_not_read_is_refused_saying_why(world):
    declare(world, "lead", FILE)
    play(world, 7)
    world.assignments.learn("lead", Learning(among="all"))
    kind, code, why = refusal(lambda: proposed(world, 'effort = "énorme"\n'))
    assert (kind, code) == (Kind.INVALID, "BAD_AGENT") and why.startswith("la proposition.effort")
    assert refusal(lambda: proposed(world, "instructions = \n"))[:2] == (Kind.INVALID, "BAD_AGENT")
    assert refusal(lambda: proposed(world, FILE, why="  "))[:2] == (Kind.INVALID, "WHY")
    assert world.assignments.agent("lead").proposals == []


def test_only_a_learning_proposes(world):
    declare(world, "lead", FILE)
    told = play(world, 7)
    assert refusal(lambda: world.assignments.propose(FILE, "parce que", DIRECTOR))[:2] == (Kind.REFUSED, "LEARNING")
    assert refusal(lambda: world.assignments.propose(FILE, "parce que", Caller("session", told.session)))[:2] == (
        Kind.REFUSED,
        "LEARNING",
    )


def test_an_agent_the_core_declares_too_is_told_so_and_one_born_before_its_agent_was_kept_says_where_to_read_it(world):
    world.assignments = agent_brick.Assignments(
        world.ledger, world.sessions, agents=world.folder.parent / "agents", core=(Agent("lead", instructions="Tu mènes."),)
    )
    play(world, 7)
    world.ledger.db.execute("UPDATE assignments SET agent = '' WHERE name = 'lead-7'")  # born before agent.SCHEMA_V4
    world.assignments.learn("lead", Learning(among="all"))
    _, brief = learning_of(world)
    assert "Le core le déclare aussi" in brief
    assert "Née avant que l'affectation garde son agent : ses sessions disent ce qu'il était." in brief


def test_a_brief_lists_the_newest_assignments_and_says_how_many_more_there_are(world):
    for n in range(SHOWN + 2):
        world.assignments.birth(f"lead-{n}", Birth(role="lead", owner=f"ticket:{n}"))
    world.assignments.learn("lead", Learning(among="all"))
    _, brief = learning_of(world)
    assert " lead-101 " in brief and " lead-0 " not in brief
    assert "- et 2 autres, plus anciennes : `debussy agent show --name lead` les liste" in brief


def test_a_proposal_that_no_longer_reads_says_why_and_changes_nothing(world):
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, agents=world.folder.parent / "agents", functions=("chief",))
    declare(world, "lead", FILE)
    play(world, 7)
    world.assignments.learn("lead", Learning(among="all"))
    proposed(world, 'function = "chief"\ninstructions = "Tu commandes."\n')
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, agents=world.folder.parent / "agents")
    [p] = world.assignments.agent("lead").proposals
    assert "une fonction parmi" in p.error and (p.changes, p.version) == ([], False)


# ---- the Director's decision: accepted, the agent's file is written; refused, nothing is


TESTED = FILE.replace("Tu mènes.", "Tu mènes, et tu testes.")


def learnt(world, new=TESTED):
    """`lead` declared, played once, a learning launched and its proposal of `new` made: the proposal."""
    declare(world, "lead", FILE)
    play(world, 7)
    world.assignments.learn("lead", Learning(among="all"))
    return proposed(world, new)


def test_an_accepted_proposal_writes_the_agents_file_and_its_next_assignment_is_born_of_it(world):
    p = learnt(world)
    decided = world.assignments.decide("lead", p.id, accept=True)
    assert decided.decision == "accepted" and decided.decided_at
    assert (world.folder.parent / "agents" / "lead.toml").read_text() == p.file
    assert (decided.changes, decided.version) == (["instructions"], True)  # what it changed: read against the file it was proposed over
    assert '+instructions = "Tu mènes, et tu testes."' in decided.diff
    play(world, 8)
    d = world.assignments.agent("lead")
    assert [(a.name, a.version) for a in d.assignments] == [("lead-8", 2), ("lead-7", 1)] and d.versions[0].declared


def test_a_refused_proposal_writes_nothing_and_a_decision_is_taken_once(world):
    p = learnt(world)
    assert world.assignments.decide("lead", p.id, accept=False).decision == "refused"
    assert (world.folder.parent / "agents" / "lead.toml").read_text() == FILE
    kind, code, why = refusal(lambda: world.assignments.decide("lead", p.id, accept=True))
    assert (kind, code) == (Kind.REFUSED, "DECIDED") and "déjà refusée" in why


def test_an_agent_with_no_file_gets_one_and_its_folder_too(world):
    world.assignments.birth("lead-7", Birth(role="lead", owner="ticket:7"))
    world.assignments.learn("lead", Learning(among="all"))
    p = proposed(world, 'instructions = "Tu mènes."\n')
    world.assignments.decide("lead", p.id, accept=True)
    assert (world.folder.parent / "agents" / "lead.toml").read_text() == 'instructions = "Tu mènes."\n'


def test_an_acceptance_is_refused_when_the_file_changed_since_or_the_proposal_no_longer_reads(world):
    p = learnt(world)
    declare(world, "lead", FILE + "# relu par le Directeur\n")
    kind, code, why = refusal(lambda: world.assignments.decide("lead", p.id, accept=True))
    assert (kind, code) == (Kind.REFUSED, "CHANGED") and "agents/lead.toml a changé depuis la proposition" in why
    assert world.assignments.agent("lead").proposals[0].decision == ""
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, agents=world.folder.parent / "agents", functions=("chief",))
    declare(world, "lead", FILE)
    world.assignments.learn("lead", Learning(among="all"))
    q = proposed(world, 'function = "chief"\n')
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, agents=world.folder.parent / "agents")
    assert refusal(lambda: world.assignments.decide("lead", q.id, accept=True))[:2] == (Kind.REFUSED, "BAD_AGENT")


def test_only_the_director_decides_a_proposal_of_that_agent_and_debussy_bare_writes_nowhere(world):
    p = learnt(world)
    learning, _ = learning_of(world)
    assert refusal(lambda: world.assignments.decide("lead", p.id, True, Caller("session", learning.current.id)))[:2] == (
        Kind.REFUSED,
        "DIRECTOR",
    )
    assert refusal(lambda: world.assignments.decide("scribe", p.id, accept=True))[:2] == (Kind.NOT_FOUND, "PROPOSAL")
    bare = agent_brick.Assignments(world.ledger, world.sessions)
    assert refusal(lambda: bare.decide("lead", p.id, accept=True))[:2] == (Kind.REFUSED, "NO_INSTANCE")


def test_an_empty_proposal_declares_nothing(world):
    declare(world, "lead", FILE)
    play(world, 7)
    world.assignments.learn("lead", Learning(among="all"))
    assert refusal(lambda: proposed(world, "\n"))[:2] == (Kind.INVALID, "BAD_AGENT")


def test_a_proposal_read_against_a_file_that_no_longer_reads_is_read_against_the_agent_as_declared(world):
    learnt(world)
    declare(world, "lead", "modele = 1\n")
    [p] = world.assignments.agent("lead").proposals
    assert (p.changes, p.version) == (["instructions"], True)  # against the core's agent: none here, so no instructions


def test_two_decisions_at_once_end_as_one(world, monkeypatch):
    p = learnt(world)
    monkeypatch.setattr(world.assignments._store, "decide", lambda *a: False)  # the other process decided between the read and the write
    assert refusal(lambda: world.assignments.decide("lead", p.id, accept=False))[:2] == (Kind.REFUSED, "DECIDED")

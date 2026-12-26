"""What the reads of Agent that the pages ask in a loop cost, pinned (ADR 0116, criterion C6): the SQL statements of `owned_by`, `reach`,
`session_ids`, `roots`, `labels`, `list(owner=)` and `get`, the `stat`s of `naming`, and the files a launch reads for its kit.

The numbers are those measured on the base of ADR 0116 (`origin/next` at 88d3e361d). They are lowered only by a change that reads less,
never raised: a ticket that moves a source of these reads (the fund, the persona, the cast) keeps them equal."""

import pytest

from conftest import stamped, statted, touching, write_agent
from debussy.agent import AgentEdit, AssignmentTell, Birth, NewAgent
from debussy.kernel.caller import DIRECTOR
from debussy.session import Start, Tell

TICKET = "ticket:7"


def born(world, name, owner, role="lead", finish=False):
    told = world.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=role, owner=owner)), DIRECTOR)
    if finish:
        world.agent.finish(told.run, cost=1.0)
        world.sessions.sweep()
    return told


def key(world, name) -> str:
    key: str = world.assignments.get(name).assignment.key
    return key


def queries(world, act) -> list[str]:
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        act()
    finally:
        world.ledger.db.set_trace_callback(None)
    return [s for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH"))]


def chain(world, depth):
    """A chain of `depth` assignments, each delegating to the next, under `TICKET`."""
    owner = TICKET
    for n in range(depth):
        born(world, f"n{n}", owner, finish=True)
        owner = key(world, f"n{n}")


@pytest.mark.proves("385:C6")
def test_the_polled_reads_of_agent_keep_their_count(world):
    for n in range(3):
        born(world, f"top{n}", f"ticket:{n + 1}", finish=True)
    chain(world, 8)
    for n in range(10):
        world.sessions.tell(Tell(name=f"by-hand-{n}", text="x", owner=TICKET, role="lead", start=Start(cwd="/w")), DIRECTOR)
    owners = ["ticket:1", "ticket:2", "ticket:3"]
    sessions = [s.id for s in world.sessions.find(owners=[TICKET], archived=None)][:10]
    named = [key(world, n) for n in ("n0", "n1", "top0")]
    counted = {
        "owned_by": len(queries(world, lambda: world.assignments.owned_by(owners))),
        "reach": len(queries(world, lambda: world.assignments.chains.reach([TICKET], 8))),
        "session_ids": len(queries(world, lambda: world.assignments.chains.session_ids([TICKET], 8))),
        "roots": len(queries(world, lambda: world.assignments.chains.roots(sessions))),
        "labels": len(queries(world, lambda: world.assignments.chains.labels(named))),
        "list": len(queries(world, lambda: world.assignments.list(owner=TICKET))),
        "get": len(queries(world, lambda: world.assignments.get("n0"))),
    }
    assert counted == {"owned_by": 5, "reach": 5, "session_ids": 1, "roots": 2, "labels": 3, "list": 7, "get": 11}


@pytest.mark.proves("385:C6")
def test_naming_stats_each_agent_file_once_and_reads_the_cast_once(world):
    ids = []
    for who in ("Verdi", "Satie", "Fauré"):
        id = world.assignments.create(NewAgent(name="x"), DIRECTOR).id
        world.assignments.edit(id, AgentEdit(persona=""), DIRECTOR)
        write_agent(world.folder.parent / "agents", id, "", f'name = "{who}"\n')
        ids.append(id)
    root = world.folder.parent
    world.assignments.agent_names(ids)
    with statted(root) as once:
        world.assignments.agent_names(ids)
    with statted(root) as many, world.assignments.naming():
        for _ in range(5):
            world.assignments.agent_names(ids)
    assert len(once) == len(many) == 14  # a read stats the instance's files once, however many times it names
    assert [p for p in many if p.endswith("cast.toml")] == [str(root / "cast.toml")]
    with touching() as touched:
        world.assignments.agent_names(ids)
    assert touched == []


def test_a_list_of_assignments_and_an_agents_page_name_on_one_stat_of_each_file(world):
    write_agent(world.folder.parent / "agents", "lead", 'instructions = "Tu mènes."\n', 'name = "Alma"\n')
    born(world, "n0", TICKET, finish=True)
    root = world.folder.parent / "personas"  # what is read to name, and for nothing else on these pages
    world.assignments.agent_names(["lead"])
    with statted(root) as once:
        world.assignments.agent_names(["lead"])
    reads = (world.assignments.list, lambda: world.assignments.agent("lead"), lambda: world.assignments.trace.assignments("lead"))
    for read in reads:
        with statted(root) as seen:
            read()
        assert once and seen == once
    with statted(world.folder.parent) as seen:
        world.assignments.trace.assignments("lead")  # one that an assignment plays is known: its file alone is asked for its name
    assert seen.count(str(world.folder.parent / "agents" / "lead.toml")) == 1


KIT = Birth(role="lead", owner=TICKET, cwd="/w", brief="Tu mènes.")


@pytest.mark.proves("385:C6")
def test_a_launch_reads_the_same_files(world):
    root = world.folder.parent
    id = "lead"
    write_agent(
        root / "agents", id, 'instructions = "Tu mènes."\nskills = ["alpha"]\nmcp = ["srv"]\n', 'name = "Alma"\npersonality = "Calme."\n'
    )
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=KIT), DIRECTOR)
    with statted(root) as seen:
        terms = world.assignments.terms("assignment:1", "lead")
    assert terms is not None and terms.kit is not None
    assert (terms.kit.persona, terms.kit.instructions, terms.kit.skills) == ("Tu t'appelles Alma.\nCalme.", "Tu mènes.", ("alpha",))
    # the kit: the agent's file, the persona and the cast that plays it, the skills' library and the MCP settings; nothing else
    assert {p.removeprefix(str(root)) for p in seen} == {
        "/agents",
        "/agents/lead.toml",
        "/cast.toml",
        "/library.toml",
        "/mcp.toml",
        "/personas",
        "/personas/lead.toml",
    }
    assert len(seen) == 15


@pytest.mark.proves("428:C3")
def test_a_launch_of_an_agent_that_names_a_hook_adds_hooks_toml_and_its_script_to_the_files_it_reads(world):
    root = world.folder.parent
    write_agent(root / "agents", "lead", 'instructions = "Tu mènes."\nhooks = ["guard"]\n')
    (root / "hooks").mkdir()
    (root / "hooks" / "guard.py").write_text("#!/bin/sh\n")
    (root / "hooks" / "guard.py").chmod(0o755)
    (root / "hooks.toml").write_text('[guard]\nevent = "PreToolUse"\nmatcher = "Bash"\ncommand = "instance:hooks/guard.py"\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=KIT), DIRECTOR)
    with statted(root) as seen:
        terms = world.assignments.terms("assignment:1", "lead")
    assert terms is not None and terms.refused == "" and len(terms.kit.hooks) == 1
    reads = {p.removeprefix(str(root)) for p in seen}
    assert {"/hooks.toml", "/hooks/guard.py"} <= reads
    assert not any(p.startswith("/hooks") for p in reads - {"/hooks.toml", "/hooks/guard.py"})


@pytest.mark.proves("385:C6")
def test_listing_the_personas_names_their_holders_without_reading_back_the_cast(world):
    ids = [world.assignments.create(NewAgent(name=who), DIRECTOR).id for who in ("Verdi", "Satie", "Fauré")]
    root = world.folder.parent
    stamped(root / "personas")  # else listed again, were the last one born in the same tick as a listing
    world.library.personas.list()
    with statted(root) as seen:
        views = world.library.personas.list()  # personas.list -> names -> agent_names -> of: ends, on the names kept
    assert sorted((v.word, v.agent, v.agent_name) for v in views) == sorted(
        (w, id, name) for w, id, name in zip(("verdi", "satie", "faure"), ids, ("Verdi", "Satie", "Fauré"), strict=True)
    )
    assert [p for p in seen if p.endswith("cast.toml")] == [str(root / "cast.toml")] * 2
    assert (
        len(seen) == 21
    )  # the base's 20, and the listing of `agents/` the port `files` makes once (it was a `stat` of each agent's file, for each line of the cast)

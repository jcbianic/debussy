"""`debussy assignment …` through typer, on the in-memory bricks: each verb calls `Assignments` and prints its view. The owners are made up
(`ticket:7`): Agent names no brick above it."""

import json
from dataclasses import replace

import pytest
from typer.testing import CliRunner

from conftest import write_agent
from debussy.agent import AgentEdit, Assignments, AssignmentTell, Birth
from debussy.card import NewCard
from debussy.kernel.instance import read
from debussy.kernel.settings import Settings
from debussy.session import Start, Tell
from debussy_cli import app as debussy
from debussy_cli import wiring

run = CliRunner()


def agent(world, monkeypatch, *args, noun="assignment"):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    return run.invoke(debussy.app, [noun, *args])


def born(world):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text('model = "opus"\n')
    lead = Birth(role="lead", owner="ticket:7", title="Mène le ticket 7")
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=lead))
    world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:8"))


def test_list_prints_each_agent_its_role_its_owner_and_its_current_session(world, monkeypatch):
    born(world)
    r = agent(world, monkeypatch, "list")
    assert r.exit_code == 0
    lines = r.output.splitlines()
    assert lines[0].split() == [
        "assignment:2",
        "keeper",
        "keeper",
        "«",
        "agent",
        "sans",
        "nom",
        "»",
        "for",
        "ticket:8",
        "no",
        "session",
        "$0.00",
    ]
    assert lines[1].split() == ["assignment:1", "lead-7", "lead", "for", "ticket:7", "lead-7", "starting", "$0.00"]
    assert lines[-1] == "-- 2 of 2 assignment(s)"
    assert agent(world, monkeypatch, "list", "--owner", "ticket:7").output.splitlines()[-1] == "-- 1 of 1 assignment(s)"
    assert json.loads(agent(world, monkeypatch, "list", "--role", "keeper", "-a", "--json").output)["total"] == 1


def test_show_prints_an_agent_and_its_sessions(world, monkeypatch):
    born(world)
    out = agent(world, monkeypatch, "show", "--name", "lead-7").output.splitlines()
    assert out[0] == "assignment:1  lead-7  « Mène le ticket 7 »"
    assert out[1].startswith("role lead  for ticket:7  asked by director  born 2026-11-08T10:")
    assert out[2:] == ["model opus  effort -  in -  cost $0.00", "current session lead-7 starting", "session lead-7 starting  $0.00"]
    assert agent(world, monkeypatch, "show", "--name", "assignment:2").output.splitlines()[-1].startswith("no session yet")
    world.sessions.archive("lead-7")
    assert agent(world, monkeypatch, "show", "--name", "lead-7").output.splitlines()[0].endswith("archived")
    assert agent(world, monkeypatch, "list").output.splitlines()[-1] == "-- 1 of 1 assignment(s)"
    assert "archived" in agent(world, monkeypatch, "list", "-a").output


def test_show_says_an_assignment_changed_session_at_its_threshold_and_why_the_former_one_was_archived(world, monkeypatch):
    born(world)
    first = world.sessions.get("lead-7").runs[-1].id
    world.agent.usage(first, used=150_000, window=200_000)
    world.agent.finish(first)
    world.sessions.sweep()
    world.assignments.tell(AssignmentTell(name="lead-7", text="encore"))
    out = agent(world, monkeypatch, "show", "--name", "lead-7").output.splitlines()
    assert out[3] == "current session lead-7 starting  its 2nd session: it changed session 1 time(s) at its threshold"
    assert out[-1].endswith("archived: contexte rempli à 75 % de sa fenêtre (seuil 70 %) : une nouvelle session prend la suite")


def test_an_agent_is_named_or_it_is_an_exit_code(world, monkeypatch):
    assert agent(world, monkeypatch, "show").exit_code == 2
    assert agent(world, monkeypatch, "show", "--name", "personne").exit_code == 1


@pytest.mark.proves("393:C9", "393:C10")
def test_agent_list_prints_each_declared_agent_with_who_declares_it_and_a_file_that_does_not_read_with_why(world, monkeypatch):
    assert agent(world, monkeypatch, "list", noun="agent").output.strip() == "no agent declared"
    assignments = Assignments(world.ledger, world.sessions, ids=world.registry, agents=world.folder.parent / "agents")
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "scribe.toml").write_text('modele = "x"\n')
    write_agent(world.folder.parent / "agents", "lead", 'model = "opus"\ntitle = "Product Owner"\n', persona='name = "Ravel"\n')
    world.debussy = replace(world.debussy, assignments=assignments)
    lines = agent(world, monkeypatch, "list", noun="agent").output.splitlines()
    assert lines[0].split() == [
        "lead",
        "instance",
        "model",
        "opus",
        "effort",
        "-",
        "0",
        "assignment(s)",
        "$0.00",
        "as",
        "Ravel",
        "—",
        "Product",
        "Owner",
    ]
    assert lines[1].split()[:2] == ["scribe", "-"] and lines[2].startswith("  ! ") and "clé inconnue" in lines[2]
    first = json.loads(agent(world, monkeypatch, "list", "--json", noun="agent").output)["agents"][0]
    assert (first["id"], first["title"]) == ("lead", "Product Owner")


def test_agent_list_says_the_title_of_an_agent_without_a_persona_name(world, monkeypatch):  # 393:C9
    assignments = Assignments(world.ledger, world.sessions, ids=world.registry, agents=world.folder.parent / "agents")
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    write_agent(world.folder.parent / "agents", "lead", 'title = "Product Owner"\n')
    world.debussy = replace(world.debussy, assignments=assignments)
    assert agent(world, monkeypatch, "list", noun="agent").output.splitlines()[0].endswith("as Product Owner")


def test_agent_show_prints_its_identity_its_assignments_with_their_version_and_its_versions(world, monkeypatch):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    write_agent(
        agents,
        "lead",
        'instructions = "Tu mènes.\\nLa suite."\nmodel = "opus"\nskills = ["tdd"]\ndisallowed_tools = ["WebFetch"]\n',
        persona='name = "Ravel"\nface = "imagery/ravel.png"\npersonality = "Précis."\n',
    )
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    out = agent(world, monkeypatch, "show", "--name", "lead", noun="agent").output.splitlines()
    assert out[:6] == [
        "lead  as Ravel  declared by instance",
        "model opus  effort -  face imagery/ravel.png",
        "skills tdd  tools all  never WebFetch",
        "department -",
        "1 assignment(s)  $0.00",
        "MCP: (account)",
    ]
    assert out[6:8] == ["Précis.", "Tu mènes."] and out[8] == "La suite."
    assert out[-2].split() == ["assignment:1", "lead-7", "v1", "for", "ticket:7", "lead-7", "starting", "$0.00"]
    assert out[-1].split()[:6] == ["version", "1", "declared", "1", "assignment(s)", "$0.00"]
    assert json.loads(agent(world, monkeypatch, "show", "--name", "lead", "--json", noun="agent").output)["versions"][0]["number"] == 1


def test_agent_show_says_its_mcp_servers(world, monkeypatch):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)

    def line(toml, mcp=None):
        (agents / "lead.toml").write_text(toml)
        if mcp is not None:
            (world.folder.parent / "mcp.toml").write_text(mcp)
        out = agent(world, monkeypatch, "show", "--name", "lead", noun="agent").output.splitlines()
        return next(x for x in out if x.startswith("MCP"))

    assert line('model = "opus"\n') == "MCP: (account)"
    assert line("mcp = []\n") == "MCP: none"
    assert line('mcp = ["github", "notes"]\n') == "MCP: github, notes"
    assert line('mcp = ["github"]\n', "[github]\ncommand = 1\n").startswith("MCP: github  ! mcp.toml.github : ")


@pytest.mark.proves("428:C4")
def test_agent_show_says_its_hooks_and_why_a_launch_is_refused(world, monkeypatch):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "hooks").mkdir(exist_ok=True)
    script = root / "hooks" / "no-full-tests.py"
    script.write_text("#!/usr/bin/env -S python3 -I\n")
    script.chmod(0o755)
    (root / "hooks.toml").write_text(
        '[no-full-tests]\nevent = "PreToolUse"\nmatcher = "Bash"\ncommand = "instance:hooks/no-full-tests.py"\n'
    )

    def shown(toml):
        (root / "agents" / "lead.toml").write_text(toml)
        return agent(world, monkeypatch, "show", "--name", "lead", noun="agent").output.splitlines()

    assert not [x for x in shown('model = "opus"\n') if "hook" in x]
    assert "hook no-full-tests  PreToolUse  Bash  instance:hooks/no-full-tests.py" in shown('hooks = ["no-full-tests"]\n')
    out = shown('hooks = ["no-full-tests", "ghost"]\n')
    assert "hook ghost  (not defined)" in out
    assert "  ! le hook 'ghost' n'est pas défini dans hooks.toml" in out
    out = shown('harness = "vibe"\nhooks = ["no-full-tests"]\n')
    assert "  ! hooks not held by vibe" in out
    as_json = json.loads(agent(world, monkeypatch, "show", "--name", "lead", "--json", noun="agent").output)["agent"]
    assert (as_json["hooks"][0]["name"], as_json["hooks_problem"], as_json["hooks_unheld"]) == ("no-full-tests", "", True)


def test_edit_adds_and_removes_a_hook_and_says_when_it_takes_effect(world, monkeypatch):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    path = root / "agents" / "lead.toml"
    path.write_text('model = "opus"\n')
    (root / "hooks.toml").write_text(
        '[no-full-tests]\nevent = "PreToolUse"\nmatcher = "Bash"\ncommand = "instance:hooks/no-full-tests.py"\n'
    )
    added = agent(world, monkeypatch, "edit", "--id", "lead", "--add-hook", "no-full-tests", noun="agent")
    assert added.exit_code == 0
    assert added.stdout.splitlines() == ["lead: hooks no-full-tests", "takes effect at the next mission"]
    assert 'hooks = ["no-full-tests"]' in path.read_text()
    assert agent(world, monkeypatch, "edit", "--id", "lead", "--add-hook", "ghost", noun="agent").exit_code == 1
    removed = agent(world, monkeypatch, "edit", "--id", "lead", "--remove-hook", "no-full-tests", noun="agent")
    assert removed.stdout.splitlines() == ["lead: no hook", "takes effect at the next mission"]
    assert "hooks" not in path.read_text()
    assert agent(world, monkeypatch, "edit", "--id", "lead", "--remove-hook", "no-full-tests", noun="agent").exit_code == 1


def test_edit_says_on_stderr_when_the_harness_holds_no_hook(world, monkeypatch):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "agents" / "lead.toml").write_text('harness = "vibe"\n')
    (root / "hooks.toml").write_text(
        '[no-full-tests]\nevent = "PreToolUse"\nmatcher = "Bash"\ncommand = "instance:hooks/no-full-tests.py"\n'
    )
    r = agent(world, monkeypatch, "edit", "--id", "lead", "--add-hook", "no-full-tests", noun="agent")
    assert r.exit_code == 0
    assert "lead: hooks not held by vibe" in r.stderr


def test_agent_show_says_the_state_of_its_connectors(world, monkeypatch):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "agents" / "lead.toml").write_text('mcp = ["github", "notes"]\n')
    (root / "mcp.toml").write_text('[github]\ncommand = "npx"\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    run = world.agent.launches[-1][0].run
    world.agent.init(run, servers=(("github", "connected"), ("claude.ai Gmail", "connected")))
    world.agent.call(run, "mcp__github__get_me", "")
    world.agent.finish(run, result="ok")
    world.sessions.sweep()
    out = agent(world, monkeypatch, "show", "--name", "lead", noun="agent").output.splitlines()
    block = out[out.index("Connectors: 2 to fix") + 1 :][:3]
    assert [x.replace("! ", "").split()[:2] for x in block] == [
        ["notes", "undefined"],
        ["github", "connected"],
        ["claude_ai_Gmail", "undeclared"],
    ]
    assert "1 ok" in block[1] and "#1" in block[1]
    got = json.loads(agent(world, monkeypatch, "show", "--name", "lead", "--json", noun="agent").output)["connectors"]
    assert got["problems"] == 2 and got["harness"] == "claude"


def test_agent_show_says_the_posts_it_holds(world, monkeypatch):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    (agents / "satie.toml").write_text("")
    (agents / "poulenc.toml").write_text("")
    world.define(
        "dev",
        '[board]\nname = "Dév"\n[[types]]\nid = "work"\nlabel = "Travail"\nhandler = "satie"\n[[states]]\nid = "todo"\n',
    )
    out = agent(world, monkeypatch, "show", "--name", "satie", noun="agent").output.splitlines()
    assert out[6] == "post Handler des cartes « Travail »  on Dév (board:dev)"


def test_agent_show_says_an_agent_nobody_declares_and_its_exit_codes(world, monkeypatch):
    world.assignments.tell(AssignmentTell(name="scout-7", text="x", birth=Birth(role="scout", owner="ticket:7")))
    out = agent(world, monkeypatch, "show", "--name", "scout", noun="agent").output.splitlines()
    assert out[0] == "scout  declared by nobody: neither the core nor the instance (its file is gone, or it is declared elsewhere)"
    assert agent(world, monkeypatch, "show", noun="agent").exit_code == 2
    assert agent(world, monkeypatch, "show", "--name", "Pas un id", noun="agent").exit_code == 2
    assert agent(world, monkeypatch, "show", "--name", "personne", noun="agent").exit_code == 1


def test_agent_show_prints_its_department_and_list_its_department(world, monkeypatch):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    write_agent(agents, "ravel", 'department = "Tech"\n', persona='name = "Maurice Ravel"\n')
    (agents / "faure.toml").write_text("")
    ravel = agent(world, monkeypatch, "show", "--name", "ravel", noun="agent").output.splitlines()
    assert "department Tech" in ravel and not any("reports to" in x for x in ravel)
    faure = agent(world, monkeypatch, "show", "--name", "faure", noun="agent").output.splitlines()
    assert "department -" in faure
    listed = agent(world, monkeypatch, "list", noun="agent").output.splitlines()
    assert listed[0].startswith("faure") and listed[1].split()[-2:] == ["in", "Tech"]


def test_agent_delegate_asks_any_agent_declared_and_one_already_in_the_chain_is_refused(world, cli):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "ravel.toml").write_text("")
    (folder / "satie.toml").write_text("")
    told = world.assignments.tell(AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7")))
    inside = {"DEBUSSY_SESSION_ID": told.session}
    r = cli("agent", "delegate", "--to", "satie", "--name", "relecture", "--brief", "Relis la PR 12.", "Dis-moi", "tout.", env=inside)
    assert (r.exit_code, r.output) == (0, "started relecture run 1\n")
    d = world.assignments.get("relecture").assignment
    assert (d.role, d.owner_name, d.requester) == ("satie", "ravel-7", told.session)
    assert world.sessions.get("relecture").messages[0].body == "Relis la PR 12.\n\n---\n\nDis-moi tout."
    refused = cli("agent", "delegate", "--to", "ravel", "x", env={"DEBUSSY_SESSION_ID": world.sessions.get("relecture").session.id})
    assert refused.exit_code == 3 and "ravel est déjà dans la chaîne (ravel → satie)" in refused.output
    assert cli("agent", "delegate", "--to", "nobody", "x", env=inside).exit_code == 3
    assert cli("agent", "delegate", "--to", "satie", "x").exit_code == 3  # outside any session: the Director delegates to nobody
    assert [x.split()[:4] for x in cli("agent", "show", "--name", "ravel").output.splitlines() if x.startswith("delegated")] == [
        ["delegated", "to", "satie", d.key]
    ]
    assert [x.split()[:4] for x in cli("agent", "show", "--name", "satie").output.splitlines() if x.startswith("delegated")] == [
        ["delegated", "by", "ravel-7", d.key]
    ]


# ---- an agent learns from its assignments (ADR 0042, D8)


def test_agent_show_prints_the_twenty_latest_delegations_with_their_total_and_agent_assignments_pages_them(world, cli):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("ravel", "satie"):
        (folder / f"{id}.toml").write_text("")
    boss = world.assignments.tell(AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7")))
    inside = {"DEBUSSY_SESSION_ID": boss.session}
    for n in range(25):
        cli("agent", "delegate", "--to", "satie", "--name", f"d-{n:02}", "x", env=inside)
    out = cli("agent", "show", "--name", "ravel").output.splitlines()
    assert (
        len([x for x in out if x.startswith("delegated to")]) == 20 and "d-24" in out[[x.startswith("delegated") for x in out].index(True)]
    )
    assert "  ... 5 more delegated to: debussy agent assignments --name ravel --among given --offset 20" in out
    assert (
        "  ... 5 more delegated by: debussy agent assignments --name satie --among received --offset 20"
        in cli("agent", "show", "--name", "satie").output
    )
    page = cli("agent", "assignments", "--name", "ravel", "--among", "given", "--offset", "20").output.splitlines()
    assert [x.split()[4] for x in page[:-1]] == [f"d-0{n}" for n in range(4, -1, -1)] and page[-1] == "25 of 25"
    j = json.loads(cli("agent", "assignments", "--name", "ravel", "--among", "given", "--limit", "2", "--json").output)
    assert (j["total"], len(j["assignments"])) == (25, 2)
    assert json.loads(cli("agent", "show", "--name", "ravel", "--json").output)["counts"]["given"] == 25
    assert cli("agent", "assignments", "--name", "ravel", "--among", "all").exit_code == 2
    assert cli("agent", "assignments", "--name", "ghost").exit_code == 1
    assert cli("agent", "assignments").exit_code == 2


def learnt(world):
    """`lead` declared and played once, then a learning of it launched by the Director: the learning's session id."""
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text('instructions = "Tu mènes."\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    return world


SELF = """
[board]
name = "Auto-amélioration"
self = true

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"
"""


def test_learn_opens_a_card_of_the_own_board_on_the_assignments_the_director_chooses(world, cli):
    learnt(world)
    world.define("own", SELF)
    r = cli("agent", "learn", "--name", "lead", "--among", "last", "--last", "1")
    assert (r.exit_code, r.output) == (0, "learning card 1 « Apprendre : lead » on Auto-amélioration\n")
    assert "ses 1 dernières affectations" in world.cards.get("1").card.brief
    shown = cli("card", "show", "--id", "1").output
    assert "learns lead (lead)" in shown
    assert cli("agent", "learn", "--name", "lead", "--among", "all").exit_code == 3  # one is open
    assert cli("agent", "learn", "--name", "lead", "--among", "some").exit_code == 2
    assert cli("agent", "learn").exit_code == 2


def test_learn_is_refused_without_an_own_board_and_inside_a_session(world, cli):
    learnt(world)
    r = cli("agent", "learn", "--name", "lead")
    assert r.exit_code == 3 and "self = true" in r.output
    world.define("own", SELF)
    lead = world.sessions.get("lead-7").session.id
    r = cli("agent", "learn", "--name", "lead", env={"DEBUSSY_SESSION_ID": lead})
    assert r.exit_code == 3 and "seul le Directeur" in r.output
    assert world.cards.list().cards == []


def test_propose_accept_and_refuse_are_gone_as_commands(world, cli):
    for verb in ("propose", "accept", "refuse"):
        assert cli("agent", verb).exit_code == 2


# ---- the Director talks with an agent (ADR 0049)


def test_talk_opens_a_conversation_then_speaks_in_it_or_in_a_new_one(world, cli):
    learnt(world)
    (world.folder.parent / "agents" / "lead.toml").write_text('instructions = "Tu mènes."\n')
    r = cli("agent", "talk", "--id", "lead", "Crée", "un", "agent")
    assert (r.exit_code, r.output) == (0, "started talk-lead run 1\n")
    assert world.sessions.get("talk-lead").messages[0].body.endswith("Crée un agent")
    assert cli("agent", "talk", "--id", "lead", "--new", "bis").output.startswith("started talk-lead.2")
    assert cli("agent", "talk", "--id", "lead", "--conversation", "talk-lead", "--json", "re").exit_code == 0
    assert cli("agent", "talk", "--id", "lead", "--conversation", "zz", "x").exit_code == 1
    assert cli("agent", "talk", "x").exit_code == 2
    assert cli("agent", "talk", "--id", "lead").exit_code == 2


def test_talk_is_refused_inside_a_session(world, cli):
    learnt(world)
    lead = world.sessions.get("lead-7").session.id
    r = cli("agent", "talk", "--id", "lead", "x", env={"DEBUSSY_SESSION_ID": lead})
    assert r.exit_code == 3 and "seul le Directeur" in r.output


def test_agent_costs_prints_the_usual_range_raw_once_there_are_eight_sessions(world, monkeypatch):
    for n in range(1, 11):
        world.at = f"2026-11-{n:02d}T10:00:00Z"
        told = world.assignments.tell(AssignmentTell(name=f"lead-{n}", text="x", birth=Birth(role="lead", owner=f"ticket:{n}")))
        world.agent.finish(told.run, cost=float(n))
        world.sessions.sweep()
    world.at = "2026-11-12T10:00:00Z"
    out = agent(world, monkeypatch, "costs", "--id", "lead", noun="agent").output.splitlines()
    assert out[2] == "usual  $-5.62 to $16.62  over 10 sessions"  # the bound is raw: only the drawing cuts at 0


def test_agent_costs_prints_what_a_session_costs_in_a_window_and_its_exit_codes(world, monkeypatch):
    for n, (day, cost) in enumerate([("2026-11-09", 1.0), ("2026-11-10", 3.0)], 1):
        world.at = f"{day}T10:00:00Z"
        told = world.assignments.tell(AssignmentTell(name=f"lead-{n}", text="x", birth=Birth(role="lead", owner=f"ticket:{n}")))
        world.agent.finish(told.run, cost=cost)
        world.sessions.sweep()
    world.at = "2026-11-10T11:00:00Z"
    gave = world.assignments.tell(AssignmentTell(name="review", text="x", birth=Birth(role="reviewer", owner="assignment:1")))
    world.agent.finish(gave.run, cost=1.0)
    world.sessions.sweep()
    world.at = "2026-11-12T10:00:00Z"
    out = agent(world, monkeypatch, "costs", "--name", "lead", noun="agent").output.splitlines()
    assert out[2] == "usual  insufficient history (2/8)"
    assert out[3:5] == ["own $4.00  delegated $1.00", "  to reviewer  1 delegation(s)  $1.00  mean $1.00  20%"]
    assert out[5] == "runs to solve: 0 resolved, mean 0  median 0  (0 unresolved, 2 under way)"
    assert out[0] == "lead  2 session(s), 2026-10-14 to 2026-11-12"
    assert out[1] == "mean $2.00  median $2.00  p90 $2.80"
    assert out[-2:] == ["2026-11-09  1 session(s)  $1.00", "2026-11-10  1 session(s)  $3.00"]
    narrow = agent(world, monkeypatch, "costs", "--id", "lead", "--since", "2026-11-10", "--version", "1", "--json", noun="agent")
    assert json.loads(narrow.output)["sessions"]["count"] == 1
    assert agent(world, monkeypatch, "costs", "--id", "lead", "--all", noun="agent").output.startswith(
        "lead  2 session(s), the first session to"
    )
    assert agent(world, monkeypatch, "costs", "--id", "lead", "--since", "2026-11-12", "--until", "2026-11-01", noun="agent").exit_code == 2
    assert agent(world, monkeypatch, "costs", noun="agent").exit_code == 2
    assert agent(world, monkeypatch, "costs", "--id", "personne", noun="agent").exit_code == 1


def test_agent_documents_lists_what_an_agent_keeps_prints_one_and_says_who_keeps_what_in_the_list(world, monkeypatch):
    repository = world.folder.parent
    (repository / "agents").mkdir(exist_ok=True)
    (repository / "agents" / "architect.toml").write_text('owns = ["instance:notes/", { path = "repo:docs/", mode = "strict" }]\n')
    (repository / "notes").mkdir()
    (repository / "notes" / "a.md").write_text("Un arbitrage\n")
    r = agent(world, monkeypatch, "documents", "--name", "architect", noun="agent")
    assert r.exit_code == 0
    assert r.output.splitlines()[0].split() == ["instance:notes", "shared"]
    assert r.output.splitlines()[1].split()[:2] == ["repo:docs", "strict"] and "!" in r.output.splitlines()[1]
    assert "instance:notes/a.md" in r.output
    assert (
        agent(world, monkeypatch, "documents", "--name", "architect", "--path", "instance:notes/a.md", noun="agent").output
        == "Un arbitrage\n\n"
    )
    assert (
        json.loads(agent(world, monkeypatch, "documents", "--name", "architect", "--json", noun="agent").output)["documents"][0]["name"]
        == "a.md"
    )
    assert "keeps instance:notes, repo:docs (strict)" in agent(world, monkeypatch, "list", noun="agent").output
    assert (
        agent(world, monkeypatch, "documents", "--name", "ghost", noun="agent").output.strip() == "this agent keeps no document"
    )  # 420:C6
    assert agent(world, monkeypatch, "documents", noun="agent").exit_code != 0


# ---- the documents a team keeps: `agent documents` with no --name (card 420)


def team_of(world, monkeypatch):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    write_agent(folder, "ravel", 'owns = ["repo:docs/ravel.md"]\n', 'name = "Zeta"\n')
    write_agent(folder, "satie", 'owns = ["repo:docs/a.md", { path = "instance:roadmap", mode = "strict" }]\n', 'name = "Alpha"\n')
    write_agent(folder, "poulenc", "")
    world.members = lambda owner: {
        "ticket:7": ("ticket:7", ["ravel", "satie"]),
        "ticket:9": ("ticket:9", ["poulenc"]),
    }.get(owner)
    return world.assignments.tell(AssignmentTell(name="poulenc-7", text="go", birth=Birth(role="poulenc", owner="ticket:7", cwd="/w")))


def documents(world, monkeypatch, *args, env=None):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
    return run.invoke(debussy.app, ["agent", "documents", *args], env=env)


def test_documents_without_a_name_print_the_team_s_keepers_by_name_strict_marked_and_the_delegate_line_last(
    world, monkeypatch
):  # 420:C2 C3 C7
    team_of(world, monkeypatch)
    world.assignments._places = lambda owners: {"ticket:7": "Debussy"}  # the name a brick above gives its owner
    r = documents(world, monkeypatch, "--owner", "ticket:7")
    assert r.exit_code == 0
    assert r.output.splitlines() == [
        "Documents kept by the team of Debussy (ticket:7): do not write them.",
        "Alpha (satie)",
        "  repo:docs/a.md",
        "  instance:roadmap  strict",
        "Zeta (ravel)",
        "  repo:docs/ravel.md",
        'To change one: debussy agent delegate --to <id> "<what you ask and why>"',
    ]


def test_documents_without_an_owner_take_the_team_of_the_session_that_asks(world, monkeypatch):  # 420:C2
    mine = team_of(world, monkeypatch)
    r = documents(world, monkeypatch, env={"DEBUSSY_SESSION_ID": mine.session})
    assert r.exit_code == 0 and "Alpha (satie)" in r.output and "Zeta (ravel)" in r.output


def test_documents_of_a_team_that_keeps_nothing_say_so_and_exit_0(world, monkeypatch):  # 420:C4
    team_of(world, monkeypatch)
    r = documents(world, monkeypatch, "--owner", "ticket:9")
    assert r.exit_code == 0 and r.output.strip() == "no document kept by the team of ticket:9"


def test_documents_with_no_team_exit_2_naming_owner_and_an_unknown_owner_exits_1(world, monkeypatch):  # 420:C5
    team_of(world, monkeypatch)
    r = documents(world, monkeypatch)
    assert r.exit_code == 2 and "--owner" in r.output
    assert documents(world, monkeypatch, "--owner", "ticket:99").exit_code == 1


def test_documents_as_json_give_the_view_and_a_name_with_an_owner_exits_2(world, monkeypatch):
    team_of(world, monkeypatch)
    got = json.loads(documents(world, monkeypatch, "--owner", "ticket:7", "--json").output)
    assert got["owner"] == "ticket:7" and [k["agent"] for k in got["keepers"]] == ["satie", "ravel"]
    assert documents(world, monkeypatch, "--name", "ravel", "--owner", "ticket:7").exit_code == 2


# ---- the Director talks about an agent with the instance's steward: `agent talk --steward` (card 118)


def steward_of(world, monkeypatch, tmp_path):
    learnt(world)
    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
    monkeypatch.setattr(
        wiring, "debussy", lambda s=None: world.debussy_for(Settings(home=None, runtime=tmp_path / "st", instance=read(tmp_path)))
    )
    (tmp_path / "debussy.toml").write_text('[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\n')


def test_talk_with_steward_speaks_to_the_instance_s_steward_about_the_agent(world, cli, monkeypatch, tmp_path):
    steward_of(world, monkeypatch, tmp_path)
    talk = ["agent", "talk", "--steward", "--id"]
    r = run.invoke(debussy.app, [*talk, "lead", "Que", "penses-tu", "d'elle", "?"])
    assert (r.exit_code, r.output) == (0, "started agent-lead run 1\n")
    body = world.sessions.get("agent-lead").messages[0].body
    assert "(lead)" in body and "Tu mènes." in body and body.endswith("Que penses-tu d'elle ?")
    assert run.invoke(debussy.app, [*talk, "lead", "--new", "bis"]).output.startswith("started agent-lead.2")
    assert run.invoke(debussy.app, [*talk, "lead", "--conversation", "agent-lead", "--json", "re"]).exit_code == 0
    assert run.invoke(debussy.app, [*talk, "lead", "--conversation", "zz", "x"]).exit_code == 1
    assert run.invoke(debussy.app, [*talk, "ghost", "x"]).exit_code == 1
    assert run.invoke(debussy.app, ["agent", "talk", "--steward", "x"]).exit_code == 2
    assert run.invoke(debussy.app, [*talk, "lead"]).exit_code == 2


def test_talk_with_steward_is_refused_inside_a_session(world, cli, monkeypatch, tmp_path):
    steward_of(world, monkeypatch, tmp_path)
    monkeypatch.setenv("DEBUSSY_SESSION_ID", world.sessions.get("lead-7").session.id)
    r = run.invoke(debussy.app, ["agent", "talk", "--steward", "--id", "lead", "x"])
    assert r.exit_code == 3 and "seul le Directeur" in r.output


def test_tell_is_no_command_any_more(world, cli):
    learnt(world)
    r = cli("agent", "tell", "--id", "lead", "x")
    assert r.exit_code != 0 and "No such command" in r.output


def test_create_prints_the_emitted_id_and_the_agent_is_listed_by_its_name(world, monkeypatch):
    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)  # run from a session, it would declare one the world does not know
    r = agent(world, monkeypatch, "create", "--name", "Farrenc", noun="agent")
    assert r.exit_code == 0
    id = r.output.split()[1]
    assert len(id) == 6 and r.output.strip() == f"created {id} « Farrenc »"
    assert (
        json.loads(agent(world, monkeypatch, "create", "--name", "Farrenc", "--json", noun="agent").output)["id"] != id
    )  # a second one coexists
    listed = agent(world, monkeypatch, "list", noun="agent").output
    assert listed.count("as Farrenc") == 2 and id in listed
    assert agent(world, monkeypatch, "create", "--name", " ", noun="agent").exit_code == 2
    assert agent(world, monkeypatch, "create", "--id", "farrenc", "--name", "F", noun="agent").exit_code != 0  # no id is typed


def test_session_tell_by_name_launches_a_run_of_an_assignment_that_expects_the_tools_of_its_agent(world, monkeypatch):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text('allowed_tools = ["Bash(debussy *)", "Read"]\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    first = world.sessions.get("lead-7").runs[-1].id
    world.agent.finish(first, result="Fait.")
    world.sessions.sweep()

    agent(world, monkeypatch, "list")  # the CLI is wired to this world
    r = agent(world, monkeypatch, "tell", "--name", "lead-7", "encore", noun="session")  # the direct path, no owner given
    assert r.exit_code == 0, r.output
    assert world.sessions.get("lead-7").runs[-1].expects == ["Bash", "Read"]


def test_list_prints_the_title_of_the_card_an_agent_works_for(world, monkeypatch):
    world.cards.create(NewCard(title="Repenser l'onglet"))
    world.assignments.birth("lead-1", Birth(role="lead", owner="card:1"))
    line = agent(world, monkeypatch, "list").output.splitlines()[0]
    assert "for Repenser l'onglet" in line and "card:1" not in line


def test_edit_has_a_persona_play_an_agent_and_personas_lists_who_holds_what(world, monkeypatch):
    from debussy.agent import NewAgent
    from debussy.kernel.caller import DIRECTOR

    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
    a = world.assignments.create(NewAgent(name="Alpha"), DIRECTOR).id
    b = world.assignments.create(NewAgent(name="Beta"), DIRECTOR).id
    world.assignments.edit(b, AgentEdit(persona=""), DIRECTOR)
    r = agent(world, monkeypatch, "personas", "--json", noun="agent")
    assert r.exit_code == 0 and {p["word"]: p["agent"] for p in json.loads(r.output)} == {"alpha": a, "beta": ""}
    assert "played by Alpha" in agent(world, monkeypatch, "personas", noun="agent").output
    held = agent(world, monkeypatch, "edit", "--id", b, "--persona", "alpha", noun="agent")
    assert held.exit_code == 3  # HELD
    ok = agent(world, monkeypatch, "edit", "--id", b, "--persona", "beta", "--json", noun="agent")
    assert ok.exit_code == 0, ok.output[:200]
    assert json.loads(ok.output)["agent"]["persona"] == "beta"
    none = agent(world, monkeypatch, "edit", "--id", b, "--no-persona", noun="agent")
    assert none.exit_code == 0 and "no persona" in none.output
    assert agent(world, monkeypatch, "edit", "--id", b, "--persona", "ghost", noun="agent").exit_code == 1
    assert agent(world, monkeypatch, "edit", "--id", b, noun="agent").exit_code == 2


SECRET = "s3cr3t-307-VALUE"


def catalogue_instance(world):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "agents" / "lead.toml").write_text('mcp = ["github", "ghost"]\n')
    (root / "mcp.toml").write_text('[github]\ncommand = "npx"\nenv = ["GITHUB_TOKEN", "NOTES_KEY"]\n')
    (root / ".env.local").write_text(f"GITHUB_TOKEN={SECRET}\n")


def test_connectors_lists_the_servers_with_their_state_and_absent_variables_and_no_value(world, monkeypatch):
    catalogue_instance(world)
    out = agent(world, monkeypatch, "connectors", noun="agent")
    assert out.exit_code == 0
    assert SECRET not in out.output
    lines = out.output.splitlines()
    assert lines[0] == "Connectors: 2 to fix"
    assert lines[1].split()[:2] == ["!", "ghost"] and "undefined" in lines[1]
    assert "github" in lines[2] and "unknown" in lines[2] and "lead" in lines[2] and "missing: NOTES_KEY" in lines[2]
    j = agent(world, monkeypatch, "connectors", "--json", noun="agent")
    assert SECRET not in j.output
    assert json.loads(j.output)["to_fix"] == 2


def test_connectors_name_details_a_server_and_never_a_value(world, monkeypatch):
    catalogue_instance(world)
    out = agent(world, monkeypatch, "connectors", "--name", "github", noun="agent")
    assert out.exit_code == 0 and SECRET not in out.output
    assert "npx" in out.output and "GITHUB_TOKEN  present" in out.output and "NOTES_KEY  absent" in out.output
    assert "lead" in out.output
    assert SECRET not in agent(world, monkeypatch, "connectors", "--name", "github", "--json", noun="agent").output


def test_connectors_name_prints_the_url_and_header_templates_of_a_remote_server(world, monkeypatch):
    catalogue_instance(world)
    (world.folder.parent / "mcp.toml").write_text(
        '[notion]\nurl = "https://mcp.example.com/mcp"\nenv = ["NOTION_TOKEN"]\nheaders = { Authorization = "Bearer ${NOTION_TOKEN}" }\n'
    )
    (world.folder.parent / ".env.local").write_text(f"NOTION_TOKEN={SECRET}\n")
    out = agent(world, monkeypatch, "connectors", "--name", "notion", noun="agent")
    assert out.exit_code == 0 and SECRET not in out.output
    assert "remote http https://mcp.example.com/mcp" in out.output and "header Authorization  Bearer ${NOTION_TOKEN}" in out.output
    assert "remote" in agent(world, monkeypatch, "connectors", noun="agent").output


def test_connectors_name_says_each_tool_and_the_line_of_before_the_detail(world, monkeypatch):
    catalogue_instance(world)
    with world.ledger.lock:
        world.ledger.db.execute(
            "INSERT INTO sessions(id, name, role, started_at, owner_kind, requester_kind, status) VALUES ('s', 'old-s', 'lead', '2026-06-01T00:00:00Z', 'ticket', 'director', 'done')"
        )
        world.ledger.db.execute(
            "INSERT INTO runs(id, session_id, n, status, started_at, by_kind) VALUES ('old', 's', 1, 'done', ?, 'director')",
            (world.sessions._clock(),),
        )
        world.ledger.db.execute("INSERT INTO run_servers VALUES ('old', 'github', 'connected', 3, 1, NULL)")
        world.ledger.db.execute(
            "INSERT INTO runs(id, session_id, n, status, started_at, by_kind) VALUES ('older', 's', 2, 'done', ?, 'director')",
            (world.sessions._clock(),),
        )
        world.ledger.db.execute("INSERT INTO run_servers VALUES ('older', 'github', 'connected', 4, 1, NULL)")
        world.ledger.db.execute("INSERT INTO run_tools VALUES ('old', 'github', 'list_pull_requests', 3, 1)")
        world.ledger.db.execute("UPDATE runs SET tools = 1, ended_at = '2026-06-01T00:00:00Z' WHERE id = 'old'")
    out = agent(world, monkeypatch, "connectors", "--name", "github", noun="agent").output
    assert "tools since 2026-06-01" in out
    assert "before 2026-06-01, no detail: 4 ok 1 ko" in out
    assert any(ln.split()[:4] == ["tool", "list_pull_requests", "3", "ok"] for ln in out.splitlines())


def test_connectors_name_without_detail_says_the_runs_have_none(world, monkeypatch):
    catalogue_instance(world)
    with world.ledger.lock:
        world.ledger.db.execute(
            "INSERT INTO sessions(id, name, role, started_at, owner_kind, requester_kind, status) VALUES ('s', 'old-s', 'lead', '2026-06-01T00:00:00Z', 'ticket', 'director', 'done')"
        )
        world.ledger.db.execute(
            "INSERT INTO runs(id, session_id, n, status, started_at, by_kind) VALUES ('old', 's', 1, 'done', ?, 'director')",
            (world.sessions._clock(),),
        )
        world.ledger.db.execute("INSERT INTO run_servers VALUES ('old', 'github', 'connected', 4, 1, NULL)")
    out = agent(world, monkeypatch, "connectors", "--name", "github", noun="agent").output
    assert "no detail yet: 4 ok 1 ko" in out and "tools since" not in out


def test_connectors_name_exits_1_for_an_unknown_server_and_2_for_a_bad_name(world, monkeypatch):
    catalogue_instance(world)
    assert agent(world, monkeypatch, "connectors", "--name", "inconnu", noun="agent").exit_code == 1
    assert agent(world, monkeypatch, "connectors", "--name", "a b", noun="agent").exit_code == 2


def attach_instance(world, key=""):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "agents" / "lead.toml").write_text(f'instructions = "Tu mènes."\n{key}')
    (root / "mcp.toml").write_text('[github]\ncommand = "npx"\n\n[linear]\ncommand = "linear"\n')
    return root / "agents" / "lead.toml"


def test_edit_connect_prints_the_key_and_says_it_takes_effect_at_the_next_mission(world, monkeypatch):
    path = attach_instance(world, 'mcp = ["github"]\n')
    r = agent(world, monkeypatch, "edit", "--id", "lead", "--connect", "linear", noun="agent")
    assert r.exit_code == 0, r.output
    assert "lead: mcp github, linear" in r.output and "takes effect at the next mission" in r.output
    assert 'mcp = ["github", "linear"]' in path.read_text()


def test_edit_connect_on_an_agent_without_a_key_exits_3_with_the_plan_and_strict_writes(world, monkeypatch):
    path = attach_instance(world)
    raw = path.read_bytes()
    r = agent(world, monkeypatch, "edit", "--id", "lead", "--connect", "github", noun="agent")
    assert r.exit_code == 3
    assert "keeps" in r.output and "github" in r.output and "--strict" in r.output
    assert path.read_bytes() == raw
    assert agent(world, monkeypatch, "edit", "--id", "lead", "--connect", "github", "--strict", noun="agent").exit_code == 0
    assert 'mcp = ["github"]' in path.read_text()


@pytest.mark.proves("352:C9")
def test_edit_strict_alone_prints_the_plan_then_writes_an_empty_key_and_on_a_key_writes_nothing(world, monkeypatch):
    path = attach_instance(world)
    r = agent(world, monkeypatch, "edit", "--id", "lead", "--strict", noun="agent")
    assert r.exit_code == 0, r.output
    assert "keeps: none" in r.output and "Strict alone gives it none" in r.output
    assert "Attaching one" not in r.output and "confirm with" not in r.output and "mcp none" in r.output and "mcp = []" in path.read_text()
    raw = path.read_bytes()
    r = agent(world, monkeypatch, "edit", "--id", "lead", "--strict", noun="agent")
    assert r.exit_code == 0 and path.read_bytes() == raw and "keeps" not in r.output


@pytest.mark.proves("352:C9")
def test_edit_strict_from_a_session_is_3_and_writes_nothing(world, monkeypatch):
    path = attach_instance(world)
    raw = path.read_bytes()
    sid = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).session
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    r = run.invoke(debussy.app, ["agent", "edit", "--id", "lead", "--strict"], env={"DEBUSSY_SESSION_ID": sid})
    assert r.exit_code == 3 and path.read_bytes() == raw


def test_edit_account_removes_the_key(world, monkeypatch):
    path = attach_instance(world, 'mcp = ["github"]\n')
    r = agent(world, monkeypatch, "edit", "--id", "lead", "--account", noun="agent")
    assert r.exit_code == 0 and "mcp" not in path.read_text() and "account's connectors" in r.output
    assert agent(world, monkeypatch, "edit", "--id", "lead", "--account", "--connect", "github", noun="agent").exit_code == 2

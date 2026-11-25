"""`debussy assignment …` through typer, on the in-memory bricks: each verb calls `Assignments` and prints its view. The owners are made up
(`ticket:7`): Agent names no brick above it."""

import json
from dataclasses import replace

from typer.testing import CliRunner

from debussy.agent import Assignments, AssignmentTell, Birth
from debussy.card import NewCard
from debussy.kernel.instance import read
from debussy.kernel.settings import Settings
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


def test_agent_list_prints_each_declared_agent_with_who_declares_it_and_a_file_that_does_not_read_with_why(world, monkeypatch):
    assert agent(world, monkeypatch, "list", noun="agent").output.strip() == "no agent declared"
    assignments = Assignments(world.ledger, world.sessions, ids=world.registry, agents=world.folder.parent / "agents")
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "scribe.toml").write_text('modele = "x"\n')
    (world.folder.parent / "agents" / "lead.toml").write_text('model = "opus"\n[persona]\nname = "Ravel"\n')
    world.debussy = replace(world.debussy, assignments=assignments)
    lines = agent(world, monkeypatch, "list", noun="agent").output.splitlines()
    assert lines[0].split() == ["lead", "instance", "model", "opus", "effort", "-", "0", "assignment(s)", "$0.00", "as", "Ravel"]
    assert lines[1].split()[:2] == ["scribe", "-"] and lines[2].startswith("  ! ") and "clé inconnue" in lines[2]
    assert json.loads(agent(world, monkeypatch, "list", "--json", noun="agent").output)["agents"][0]["id"] == "lead"


def test_agent_show_prints_its_identity_its_assignments_with_their_version_and_its_versions(world, monkeypatch):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    (agents / "lead.toml").write_text(
        'instructions = "Tu mènes.\\nLa suite."\nmodel = "opus"\nskills = ["tdd"]\ndisallowed_tools = ["WebFetch"]\n'
        '[persona]\nname = "Ravel"\nface = "imagery/ravel.png"\npersonality = "Précis."\n'
    )
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    out = agent(world, monkeypatch, "show", "--name", "lead", noun="agent").output.splitlines()
    assert out[:5] == [
        "lead  as Ravel  declared by instance",
        "model opus  effort -  face imagery/ravel.png",
        "skills tdd  tools all  never WebFetch",
        "department -",
        "1 assignment(s)  $0.00",
    ]
    assert out[5:7] == ["Précis.", "Tu mènes."] and out[7] == "La suite."
    assert out[-2].split() == ["assignment:1", "lead-7", "v1", "for", "ticket:7", "lead-7", "starting", "$0.00"]
    assert out[-1].split()[:6] == ["version", "1", "declared", "1", "assignment(s)", "$0.00"]
    assert json.loads(agent(world, monkeypatch, "show", "--name", "lead", "--json", noun="agent").output)["versions"][0]["number"] == 1


def test_agent_show_says_the_posts_it_holds(world, monkeypatch):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    (agents / "satie.toml").write_text("")
    (agents / "poulenc.toml").write_text("")
    world.define(
        "dev",
        '[board]\nname = "Dév"\n[[types]]\nid = "work"\nlabel = "Travail"\nhandler = { satie = 3, poulenc = 1 }\n[[states]]\nid = "todo"\n',
    )
    out = agent(world, monkeypatch, "show", "--name", "satie", noun="agent").output.splitlines()
    assert out[5] == "post Handler des cartes « Travail »  on Dév (board:dev)  weight 3  75 %"


def test_agent_show_says_an_agent_nobody_declares_and_its_exit_codes(world, monkeypatch):
    world.assignments.tell(AssignmentTell(name="scout-7", text="x", birth=Birth(role="scout", owner="ticket:7")))
    out = agent(world, monkeypatch, "show", "--name", "scout", noun="agent").output.splitlines()
    assert out[0] == "scout  declared by nobody: neither the core nor the instance (its file is gone, or it is declared elsewhere)"
    assert agent(world, monkeypatch, "show", noun="agent").exit_code == 2
    assert agent(world, monkeypatch, "show", "--name", "Pas un id", noun="agent").exit_code == 2
    assert agent(world, monkeypatch, "show", "--name", "personne", noun="agent").exit_code == 1


def test_agent_compare_prints_the_agents_of_each_post_it_holds_by_agent_and_by_version_with_their_number(world, monkeypatch):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    (agents / "satie.toml").write_text('[persona]\nname = "Satie"\n')
    (agents / "poulenc.toml").write_text("")
    world.define(
        "dev",
        '[board]\nname = "Dév"\n[[types]]\nid = "work"\nlabel = "Travail"\nhandler = { satie = 3, poulenc = 1 }\n'
        '[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n',
    )
    world.chance = lambda ids, weights: "satie"
    first = world.cards.create(NewCard(title="Une carte", board="dev")).id
    world.cards.create(NewCard(title="Une autre", board="dev"))
    world.cards.set_state(str(first), "done")  # by the Director: an intervention
    out = agent(world, monkeypatch, "compare", "--name", "satie", noun="agent").output.splitlines()
    assert out[0] == "Handler des cartes « Travail »  on Dév (board:dev)"
    assert out[1].startswith("  satie as Satie  weight 3  75 %  2 assignment(s), 1 finished (success 1)  mean $0.00  ")
    assert out[1].endswith("  1 intervention(s)")
    assert out[2].startswith("    v1  2 assignment(s), 1 finished (success 1)")
    assert out[3] == "  poulenc  weight 1  25 %  0 assignment(s), 0 finished"
    as_json = json.loads(agent(world, monkeypatch, "compare", "--name", "satie", "--json", noun="agent").output)
    assert [a["agent"] for a in as_json["posts"][0]["agents"]] == ["satie", "poulenc"]
    assert (
        agent(world, monkeypatch, "compare", "--name", "ravel", noun="agent").output
        == "no post to compare: it holds none whose work is compared\n"
    )
    assert agent(world, monkeypatch, "compare", noun="agent").exit_code == 2


def test_agent_show_prints_its_department_and_list_its_department(world, monkeypatch):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    (agents / "ravel.toml").write_text('department = "Tech"\n[persona]\nname = "Maurice Ravel"\n')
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


def hr_of(world, id="lead"):
    """A learning born as the path `hr` once did (before card 168): what `propose`, `accept` and `refuse` still read, until the path goes."""
    return world.assignments.tell(AssignmentTell(name="hr-1", text="x", birth=Birth(role="hr", owner=f"agent:{id}")))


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


def test_propose_reads_the_file_on_stdin_or_from_a_path_inside_a_learning_and_show_prints_it(world, cli, tmp_path):
    learnt(world)
    hr_of(world)
    hr = {"DEBUSSY_SESSION_ID": world.sessions.get("hr-1").session.id}
    r = cli("agent", "propose", "--file", "-", "--why", "Il oubliait les tests.", env=hr, input='instructions = "Tu testes."\n')
    assert r.exit_code == 0, r.output
    assert r.output.splitlines()[0].startswith("proposal 1  by hr (assignment:2)")
    assert r.output.splitlines()[0].endswith("a new version: instructions  waiting for the Director")
    assert r.output.splitlines()[1] == "  Il oubliait les tests."
    path = tmp_path / "lead.toml"
    path.write_text('instructions = "Tu mènes."\n[persona]\nname = "Ravel"\n')
    r = cli("agent", "propose", "--file", str(path), "--why", "Un nom.", "--json", env=hr)
    assert json.loads(r.output)["version"] is False
    out = cli("agent", "show", "--name", "lead").output.splitlines()
    assert any(x.startswith("assignment:2 hr-1") and "learning" in x for x in out)
    assert [x.split("  ")[0] for x in out if x.startswith("proposal ")] == ["proposal 2", "proposal 1"]


def test_propose_is_refused_outside_a_learning_and_says_what_is_missing(world, cli, tmp_path):
    learnt(world)
    assert cli("agent", "propose", "--why", "x").exit_code == 2
    r = cli("agent", "propose", "--file", "-", "--why", "x", input='instructions = "Tu testes."\n')
    assert r.exit_code == 3 and "seule une affectation qui apprend" in r.output
    assert cli("agent", "propose", "--file", str(tmp_path / "none.toml"), "--why", "x").exit_code == 1


def test_accept_writes_the_agents_file_and_refuse_writes_nothing_the_directors_acts(world, cli):
    learnt(world)
    hr_of(world)
    hr = {"DEBUSSY_SESSION_ID": world.sessions.get("hr-1").session.id}
    for text in ('instructions = "Tu testes."\n', 'instructions = "Tu relis."\n'):
        assert cli("agent", "propose", "--file", "-", "--why", "x", env=hr, input=text).exit_code == 0
    r = cli("agent", "accept", "--name", "lead", "--proposal", "1", env=hr)
    assert r.exit_code == 3 and "seul le Directeur" in r.output
    r = cli("agent", "accept", "--name", "lead", "--proposal", "1")
    assert r.exit_code == 0 and r.output.splitlines()[0].endswith("a new version: instructions  accepted")
    assert (world.folder.parent / "agents" / "lead.toml").read_text() == 'instructions = "Tu testes."\n'
    r = cli("agent", "accept", "--name", "lead", "--proposal", "2")  # proposed over the file the first one replaced
    assert r.exit_code == 3 and "a changé depuis la proposition" in r.output
    assert cli("agent", "refuse", "--name", "lead", "--proposal", "2").output.splitlines()[0].endswith("refused")
    assert cli("agent", "refuse", "--name", "lead", "--proposal", "1").exit_code == 3  # decided
    assert cli("agent", "accept", "--name", "lead").exit_code == 2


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
    assert out[2:4] == ["own $4.00  delegated $1.00", "  to reviewer  1 delegation(s)  $1.00  mean $1.00  20%"]
    assert out[4] == "runs to solve: 0 resolved, mean 0  median 0  (0 unresolved, 2 under way)"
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
    assert agent(world, monkeypatch, "documents", "--name", "ghost", noun="agent").output.strip() == "this agent keeps no document"
    assert agent(world, monkeypatch, "documents", noun="agent").exit_code != 0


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


def test_cast_has_a_persona_play_an_agent_and_personas_lists_who_holds_what(world, monkeypatch):
    from debussy.agent import NewAgent
    from debussy.kernel.caller import DIRECTOR

    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
    a = world.assignments.create(NewAgent(name="Alpha"), DIRECTOR).id
    b = world.assignments.create(NewAgent(name="Beta"), DIRECTOR).id
    world.assignments.cast(b, "", DIRECTOR)
    r = agent(world, monkeypatch, "personas", "--json", noun="agent")
    assert r.exit_code == 0 and {p["word"]: p["agent"] for p in json.loads(r.output)} == {"alpha": a, "beta": ""}
    assert "played by Alpha" in agent(world, monkeypatch, "personas", noun="agent").output
    held = agent(world, monkeypatch, "cast", "--id", b, "--persona", "alpha", noun="agent")
    assert held.exit_code == 3  # HELD
    ok = agent(world, monkeypatch, "cast", "--id", b, "--persona", "beta", "--json", noun="agent")
    assert ok.exit_code == 0, ok.output[:200]
    assert json.loads(ok.output)["persona"] == "beta"
    none = agent(world, monkeypatch, "cast", "--id", b, "--none", noun="agent")
    assert none.exit_code == 0 and "no persona" in none.output
    assert agent(world, monkeypatch, "cast", "--id", b, "--persona", "ghost", noun="agent").exit_code == 1
    assert agent(world, monkeypatch, "cast", "--id", b, noun="agent").exit_code == 2

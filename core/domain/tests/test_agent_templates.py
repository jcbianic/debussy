"""The agent templates the package carries and the instance pulls (ADR 0032, D6 bis), through `Assignments.templates`: listed, pulled
only by the Director and never over a file, diffed against the instance's file, their commands cited, the posts they would fill."""

import json
import tomllib
from pathlib import Path

import pytest

from debussy import agent as agent_brick
from debussy.agent import AgentPost, AssignmentTell, Birth, parse_agent
from debussy.agent import templates as templates_module
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def agents_of(world):
    return world.folder.parent / "agents"


def test_the_package_carries_a_template_for_each_role_the_core_declares_and_each_reads_as_an_agent(world):
    listed = world.assignments.templates.list()
    assert len(listed) == 9 and {"hr", "instance", "instance-steward"} <= {t.id for t in listed}
    assert {t.state for t in listed} == {"to_pull"}
    for t in listed:
        id = world.assignments.templates.pull(t.id, DIRECTOR).agent
        agent = parse_agent(id, tomllib.loads((agents_of(world) / f"{id}.toml").read_text()), id)
        assert agent.instructions or agent.brief  # the copy reads as an agent: its `template` is only where it comes from
    assert {t.state for t in world.assignments.templates.list()} == {"pulled"}
    hr_id = next(t.agent for t in world.assignments.templates.list() if t.id == "hr")
    hr = parse_agent(hr_id, tomllib.loads((agents_of(world) / f"{hr_id}.toml").read_text()), hr_id)
    assert "Bash(debussy agent propose *)" in (hr.allowed_tools or ())


def test_a_pull_copies_the_template_under_an_emitted_id_and_is_refused_over_a_file_to_a_session_and_for_an_unknown_template(world):
    t = world.assignments.templates
    assert refusal(lambda: t.pull("hr", Caller("session", "s1"))) == (Kind.REFUSED, "DIRECTOR")
    assert not agents_of(world).exists()  # nothing written without the Director's act
    pulled = t.pull("hr", DIRECTOR)
    assert pulled.state == "pulled"
    written = (agents_of(world) / f"{pulled.agent}.toml").read_text()
    assert written == 'template = "hr"\n' + (Path(agent_brick.__file__).parent / "templates" / "hr.toml").read_text()
    assert refusal(lambda: t.pull("hr", DIRECTOR)) == (Kind.REFUSED, "EXISTS")
    assert [f.name for f in agents_of(world).glob("*.toml")] == [f"{pulled.agent}.toml"]
    assert refusal(lambda: t.pull("ravel", DIRECTOR)) == (Kind.NOT_FOUND, "NO_TEMPLATE")


def test_a_pull_without_an_instance_is_refused(world, tmp_path):
    bare = agent_brick.wire(world.ledger, Settings(home=None, runtime=tmp_path), world.sessions)
    assert refusal(lambda: bare.templates.pull("hr", DIRECTOR)) == (Kind.REFUSED, "NO_INSTANCE")
    assert bare.templates.cited() == [] and bare.unfilled() == []


def test_the_diff_shows_the_files_gap_with_the_template_line_by_line(world):
    t = world.assignments.templates
    assert refusal(lambda: t.diff("hr")) == (Kind.NOT_FOUND, "NO_FILE")
    id = t.pull("hr", DIRECTOR).agent
    assert t.diff("hr") == []
    path = agents_of(world) / f"{id}.toml"
    path.write_text(path.read_text().replace("Tu es l'agent RH de Debussy.", "Tu es RH."))
    lines = t.diff("hr")
    assert lines[:2] == [f"--- agents/{id}.toml", f"+++ agents/{id}.toml (template)"]
    assert any(x.startswith("-Tu es RH. Le Directeur") for x in lines)
    assert any(x.startswith("+Tu es l'agent RH de Debussy. Le Directeur") for x in lines)
    assert refusal(lambda: t.diff("ravel")) == (Kind.NOT_FOUND, "NO_TEMPLATE")


def test_the_commands_the_files_cite_are_read_with_their_words_and_options(world):
    agents_of(world).mkdir()
    (agents_of(world) / "lead.toml").write_text(
        'allowed_tools = ["Bash(debussy session show *)"]\n'
        'instructions = """Lance `debussy session trace --name 3 --file x` puis\ndebussy agent propose --why "…" --file -\nDebussy et debussy.toml ne comptent pas."""\n'
    )
    assert [(c.agent, c.words, c.options) for c in world.assignments.templates.cited()] == [
        ("lead", ["session", "show"], []),
        ("lead", ["session", "trace"], ["--name", "--file"]),
        ("lead", ["agent", "propose"], ["--why", "--file"]),
    ]


def test_an_agent_that_holds_a_post_with_no_file_is_unfilled_with_the_template_to_pull(world, tmp_path):
    def post(agent, post, scope="b:1"):
        return AgentPost(agent=agent, scope=scope, scope_name="B", post=post, function="f", weight=1, share=100)

    posts = [post("hr", "Poste"), post("hr", "Poste", "b:2"), post("ravel", "Poste")]
    a = agent_brick.Assignments(world.ledger, world.sessions, ids=world.registry, agents=agents_of(world), posts=lambda: posts)
    [u] = a.unfilled()  # ravel has no template: nothing to pull for it
    assert (u.agent, u.posts) == ("hr", ["Poste (B)", "Poste (B)"])
    a.templates.pull("hr", DIRECTOR)
    assert a.unfilled() == []


def test_what_no_agent_runs_is_added_at_its_birth_and_makes_no_version(world):
    (agents_of(world)).mkdir()
    (agents_of(world) / "lead.toml").write_text('instructions = "Tu mènes."\ndisallowed_tools = ["WebFetch"]\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="go", birth=Birth(role="lead", owner="ticket:7")), DIRECTOR)
    before = world.assignments.agent("lead")
    denied = ("Bash(debussy ticket close *)", "WebFetch")  # a made-up verb: the bricks above give theirs, a permission each
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, ids=world.registry, agents=agents_of(world), denied=denied)
    world.assignments.tell(AssignmentTell(name="lead-8", text="go", birth=Birth(role="lead", owner="ticket:8")), DIRECTOR)
    args = world.agent.launches[-1][0].args
    defined = json.loads(args[args.index("--agents") + 1])["lead"]
    assert defined["disallowedTools"] == ["WebFetch"]  # its own, and what none runs once: a whole tool, in the definition
    assert args.count("--disallowedTools=Bash(debussy ticket close *)") == 1  # a pattern, in an option (the definition would cost Bash)
    after = world.assignments.agent("lead")
    assert [v.fingerprint for v in after.versions] == [v.fingerprint for v in before.versions]  # the same agent, the same version


def test_an_agents_version_does_not_move_when_only_the_package_changes(world, monkeypatch, tmp_path):
    (agents_of(world)).mkdir()
    (agents_of(world) / "lead.toml").write_text('instructions = "Tu mènes."\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="go", birth=Birth(role="lead", owner="ticket:7")), DIRECTOR)
    before = world.assignments.agent("lead")
    package = tmp_path / "package"
    package.mkdir()
    (package / "lead.toml").write_text('instructions = "Autre chose, que le paquet dit maintenant."\n')
    monkeypatch.setattr(templates_module, "PACKAGE", package)
    world.assignments = agent_brick.Assignments(world.ledger, world.sessions, ids=world.registry, agents=agents_of(world))
    after = world.assignments.agent("lead")
    assert [v.fingerprint for v in after.versions] == [v.fingerprint for v in before.versions]
    assert [(v.number, v.declared) for v in after.versions] == [(1, True)]  # the file did not change: the version is still today's


# ---- a file says the template it comes from (ADR 0076, PR 3): the agent is found by it


def declare(world, id, text='instructions = "Tu es là."\n'):
    agents_of(world).mkdir(exist_ok=True)
    (agents_of(world) / f"{id}.toml").write_text(text)


def role_born(world, ref):
    world.assignments.tell(AssignmentTell(name="n", text="go", birth=Birth(role=ref, owner="ticket:7")), DIRECTOR)
    return world.assignments.list().assignments[0].role


def test_a_file_that_names_its_template_is_the_template_s_pulled_agent_whatever_its_id(world):
    declare(world, "ravel2", 'template = "archivist"\ninstructions = "Tu es Beethoven."\n')
    assert {t.id: t.state for t in world.assignments.templates.list()}["archivist"] == "pulled"
    assert refusal(lambda: world.assignments.templates.pull("archivist", DIRECTOR)) == (Kind.REFUSED, "EXISTS")
    assert not (agents_of(world) / "archivist.toml").exists()


def test_the_diff_of_a_template_reads_the_file_that_comes_from_it_without_its_template_line(world):
    t = world.assignments.templates
    path = agents_of(world) / f"{t.pull('hr', DIRECTOR).agent}.toml"
    path.rename(agents_of(world) / "freud.toml")
    assert t.diff("hr") == []  # the line `template = "hr"` is where the file comes from, not a gap
    freud = agents_of(world) / "freud.toml"
    freud.write_text(freud.read_text() + "\n# à moi\n")
    lines = t.diff("hr")
    assert lines[0] == "--- agents/freud.toml" and "+# à moi" not in lines and any(x.startswith("-# à moi") for x in lines)


def test_two_files_from_the_same_template_make_a_reference_to_it_ambiguous(world):
    declare(world, "ravel2", 'template = "archivist"\n')
    declare(world, "faure", 'template = "archivist"\n')
    with pytest.raises(DomainError) as e:
        role_born(world, "archivist")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_AGENT")
    assert "ravel2" in e.value.why and "faure" in e.value.why and "par son id" in e.value.why
    assert role_born(world, "faure") == "faure"  # an id is never ambiguous


def test_a_reference_is_the_agent_with_that_id_then_the_agent_from_that_template_then_the_generic_one(world):
    assert role_born(world, "archivist") == "archivist"  # no file: the generic agent served under the word
    world.assignments.retire(["ticket:7"], DIRECTOR, "x")
    declare(world, "ravel2", 'template = "archivist"\n')
    assert role_born(world, "archivist") == "ravel2"
    assert role_born(world, "ravel2") == "ravel2"


def test_a_file_with_the_id_of_the_word_wins_over_one_that_names_the_template(world):
    declare(world, "archivist")
    declare(world, "ravel2", 'template = "archivist"\n')
    assert role_born(world, "archivist") == "archivist"


def test_an_agent_from_a_template_is_not_unfilled_for_the_posts_that_name_the_template(world):
    def post(agent):
        return AgentPost(agent=agent, scope="b:1", scope_name="B", post="Poste", function="f", weight=1, share=100)

    a = agent_brick.Assignments(
        world.ledger, world.sessions, ids=world.registry, agents=agents_of(world), posts=lambda: [post("archivist")]
    )
    assert [u.agent for u in a.unfilled()] == ["archivist"]
    declare(world, "ravel2", 'template = "archivist"\n')
    assert a.unfilled() == []


def test_an_agent_from_a_template_holds_the_posts_that_name_its_word_on_its_page_and_in_the_organisation(world):
    def post(label):
        return AgentPost(agent="archivist", scope="b:1", scope_name="B", post=label, function="keeper", weight=1, share=100)

    a = agent_brick.Assignments(
        world.ledger, world.sessions, ids=world.registry, agents=agents_of(world), posts=lambda: [post("Poste"), post("Autre")]
    )
    [h] = a.agents().posts[0].agents
    assert (h.id, h.template) == ("archivist", "")  # no file: the generic agent served under the word holds it
    id = a.templates.pull("archivist", DIRECTOR).agent
    assert [(p.agent, p.post) for p in a.agent(id).posts] == [(id, "Poste"), (id, "Autre")]  # the post names it by its template's word
    listing = a.agents()
    assert [x.id for x in listing.agents] == [id]  # one agent, none other under the word
    [h] = listing.posts[0].agents
    assert (h.id, h.name, h.template) == (id, "archivist", "")  # named by its template's word, which it is not told twice
    assert a.kinds() == {id: "keeper"}

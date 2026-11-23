"""A declared role (ADR 0032), pure: its grammar, how one completes another, and what it hands a session (its kit)."""

import json

import pytest

from debussy.agent import Agent, Persona, parse_agent
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Kit

FULL = {
    "instructions": "Tu mènes.\n",
    "skills": ["tdd", "pr"],
    "allowed_tools": ["Bash(debussy *)", "Read"],
    "disallowed_tools": ["WebFetch"],
    "model": "opus",
    "effort": "high",
    "persona": {"name": "Ravel", "face": "imagery/ravel.png", "personality": "Précis, bref."},
}


def why(table, id="lead"):
    with pytest.raises(DomainError) as e:
        parse_agent(id, table, "agents/lead.toml")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "BAD_AGENT")
    return e.value.why


def test_a_role_declares_its_instructions_skills_tools_model_effort_and_persona():
    r = parse_agent("lead", FULL, "agents/lead.toml")
    assert r == Agent(
        "lead",
        instructions="Tu mènes.\n",
        skills=("tdd", "pr"),
        allowed_tools=("Bash(debussy *)", "Read"),
        disallowed_tools=("WebFetch",),
        model="opus",
        effort="high",
        persona=Persona("Ravel", "imagery/ravel.png", "Précis, bref."),
    )
    assert parse_agent("lead", {}, "x") == Agent("lead")  # nothing written: the role below says it all


def test_what_a_role_cannot_be_is_refused_saying_where():
    assert why({"modele": "opus"}).startswith("agents/lead.toml.modele : clé inconnue")
    assert "agents/lead.toml : l'id d'un agent" in why({}, id="Deux mots")
    assert why([]) == "agents/lead.toml : une table est attendue"
    assert why({"model": "deux\nlignes"}).startswith("agents/lead.toml.model")
    assert why({"instructions": "  "}).startswith("agents/lead.toml.instructions")
    assert why({"skills": "tdd"}).startswith("agents/lead.toml.skills : une liste")
    assert why({"allowed_tools": ["Read", ""]}).startswith("agents/lead.toml.allowed_tools")
    assert why({"effort": "enormous"}).startswith("agents/lead.toml.effort : parmi low")
    assert why({"persona": "Ravel"}).startswith("agents/lead.toml.persona : une table")
    assert why({"persona": {"age": 3}}).startswith("agents/lead.toml.persona.age : clé inconnue")
    assert why({"persona": {"name": "R" * 61}}).startswith("agents/lead.toml.persona.name")
    for face in ("/etc/ravel.png", "../ravel.png", 3):
        assert why({"persona": {"face": face}}).startswith("agents/lead.toml.persona.face : le chemin relatif")
    assert why({"persona": {"personality": ""}}).startswith("agents/lead.toml.persona.personality")


def test_an_agent_says_its_department_and_it_does_not_change_its_version():
    r = parse_agent("satie", {"department": " Tech "}, "agents/satie.toml")
    assert r.department == "Tech"
    assert r.kit() == Agent("satie").kit()  # where an agent sits says nothing to Claude Code


def test_a_reports_to_is_refused_saying_to_remove_it():
    error = why({"reports_to": "ravel"})
    assert ".reports_to" in error and "retirez la clé" in error and "ADR 0071" in error


def test_a_department_one_file_can_tell_wrong_is_refused():
    assert why({"department": "deux\nlignes"}).startswith("agents/lead.toml.department : un texte d'une ligne")
    assert why({"department": "D" * 61}).startswith("agents/lead.toml.department")


def test_an_agent_is_given_to_a_session_as_a_kit_in_no_harness_s_words():
    kit = parse_agent("lead", FULL, "x").kit()
    assert kit == Kit(
        agent="lead",
        instructions="Tu t'appelles Ravel.\nPrécis, bref.\n\nTu mènes.",
        tools=("Bash(debussy *)", "Read"),
        denied=("WebFetch",),
        skills=("tdd", "pr"),
        model="opus",
        effort="high",
    )
    assert Agent("lead").kit() == Kit(agent="lead")  # an agent that restricts nothing says nothing
    # What no agent runs, which the bricks above give, is denied with what the agent never has: whole tools and patterns together.
    assert Agent("lead").kit(("Bash(debussy ticket close *)",)).denied == ("Bash(debussy ticket close *)",)
    mixed = Agent("lead", disallowed_tools=("WebFetch", "Bash(rm *)")).kit(("Bash(debussy ticket close *)", "WebFetch"))
    assert mixed.denied == ("WebFetch", "Bash(rm *)", "Bash(debussy ticket close *)")
    assert Agent("lead", instructions="Tu mènes.").kit().instructions == "Tu mènes."


def test_a_kit_keeps_the_difference_between_no_tools_named_and_none_allowed():
    assert Agent("lead").kit().tools is None and Agent("lead", allowed_tools=()).kit().tools == ()
    assert Agent("lead").kit().skills is None and Agent("lead", skills=()).kit().skills == ()
    kit = parse_agent("lead", FULL, "x").kit()
    assert Kit.model_validate_json(kit.model_dump_json()) == kit  # what an assignment keeps


def test_a_read_only_kit_loses_the_tools_that_write_and_reads_bash_as_the_patterns():
    kit = Agent("lead", allowed_tools=("Read", "Write", "Bash", "Agent")).kit(("WebFetch",), ("Bash(read *)",))
    assert kit.tools == ("Read", "Bash(read *)")
    assert kit.denied == ("WebFetch", "Write", "Edit", "NotebookEdit", "Agent")


# ---- what it no longer says (ADR 0067): a post's kind is the key that declares it, a template is only a model


def test_a_file_that_still_says_function_is_refused_saying_what_replaced_it():
    assert why({"function": "chief"}).startswith("agents/lead.toml.function : le type d'un poste se lit à la clé qui le déclare")


def test_a_file_may_name_the_template_it_was_copied_from_and_it_makes_no_part_of_the_agent():
    plain = parse_agent("lead", {"instructions": "Tu mènes."}, "agents/lead.toml")
    named = parse_agent("lead", {"template": "archivist", "instructions": "Tu mènes."}, "agents/lead.toml")
    assert named == plain and named.kept() == plain.kept()  # not received, not in its version
    for bad in ("hr@2", "Deux mots", 3, ""):
        assert why({"template": bad}).startswith("agents/lead.toml.template : le mot d'un template")


def test_an_agent_declares_its_brief_as_text():
    assert parse_agent("lead", {"brief": "Tu es le chef.\n"}, "agents/lead.toml").brief == "Tu es le chef.\n"
    assert why({"brief": " "}).startswith("agents/lead.toml.brief")


@pytest.mark.parametrize(
    ("agent", "denied", "expected"),
    [
        (Agent("a", allowed_tools=("Bash(debussy *)", "Read")), (), ("Bash", "Read")),
        (Agent("a"), ("Bash(x *)",), ("Bash",)),  # a partial ban supposes the tool: nightly.5 lost it
        (Agent("a", disallowed_tools=("Bash(rm *)",)), (), ("Bash",)),
        (Agent("a", allowed_tools=("Read", "WebFetch"), disallowed_tools=("WebFetch",)), (), ("Read",)),
        (Agent("a", allowed_tools=("Bash", "Read"), disallowed_tools=("Bash",)), ("Bash(x *)",), ("Read",)),
        (Agent("a"), (), ()),
        (Agent("a", model="opus"), ("WebFetch",), ()),
        (Agent("a", allowed_tools=("Read", "Grep", "Glob")), (), ("Read",)),  # Claude Code gives them through Bash: never in `init.tools`
        (Agent("a", allowed_tools=("Agent", "Read")), (), ("Task", "Read")),  # Agent is `Task` in `init.tools`
        (Agent("a", allowed_tools=("Agent", "Task")), (), ("Task",)),
        (Agent("a", allowed_tools=("Agent",), disallowed_tools=("Agent",)), (), ()),
        (Agent("a", allowed_tools=("mcp__docs__search", "Read")), (), ("mcp__docs__search", "Read")),
        (Agent("a", allowed_tools=("Read", "Bash(a *)", "Bash(b *)")), (), ("Read", "Bash")),
    ],
)
def test_the_tools_an_agent_expects_at_launch_are_those_it_names_less_those_it_never_has(agent, denied, expected):
    assert agent.expects(denied) == expected


def test_an_agent_kept_reads_back_whole():
    owning = parse_agent("lead", {"owns": ["docs/a/", {"path": "instance:b", "mode": "strict"}]}, "x")
    for a in (Agent("lead"), parse_agent("lead", FULL, "agents/lead.toml"), Agent("x", brief="Bonjour", skills=()), owning):
        assert Agent.from_kept(a.kept()) == a


def test_an_agent_kept_by_an_earlier_version_reads_with_defaults_and_drops_the_keys_since_removed():
    old = json.dumps({"id": "lead", "model": "opus", "function": "chief", "template": "lead", "persona": {"name": "Ravel"}})
    assert Agent.from_kept(old) == Agent("lead", model="opus", persona=Persona(name="Ravel"))


def test_an_agent_keeps_paths_by_a_string_or_a_path_and_a_mode_the_repository_and_shared_unwritten():
    a = parse_agent("architect", {"owns": ["docs/a/", "instance:notes", {"path": "repo:./b//c/", "mode": "strict"}]}, "x")
    assert [(o.path, o.mode) for o in a.owns or ()] == [("repo:docs/a", "shared"), ("instance:notes", "shared"), ("repo:b/c", "strict")]


def test_what_a_kept_path_cannot_be_is_refused():
    for bad in (
        "docs",
        ["../x"],
        ["/etc"],
        ["wiki:x"],
        [""],
        ["repo:"],
        [3],
        [{"path": "x", "mode": "private"}],
        [{"path": "x", "also": 1}],
    ):
        assert why({"owns": bad}).startswith("agents/lead.toml.owns")


def test_a_role_declares_the_harness_it_runs_on_claude_or_vibe():
    assert parse_agent("lead", {"harness": "vibe"}, "x").harness == "vibe"
    assert parse_agent("lead", {"harness": "claude"}, "x").harness == "claude"
    assert parse_agent("lead", {}, "x").harness is None  # unwritten: Claude Code
    assert why({"harness": "gemini"}).startswith("agents/lead.toml.harness : parmi claude, vibe")
    assert why({"harness": 3}).startswith("agents/lead.toml.harness : parmi claude, vibe")


def test_the_harness_makes_no_version_of_an_agent():
    from debussy.agent.model import fingerprint

    base = parse_agent("lead", {"instructions": "Tu mènes."}, "x")
    other = parse_agent("lead", {"instructions": "Tu mènes.", "harness": "vibe"}, "x")
    assert fingerprint(base.kept()) == fingerprint(other.kept())


def test_an_agent_kept_before_the_harness_reads_back_with_none():
    kept = json.loads(parse_agent("lead", {"instructions": "x"}, "x").kept())
    del kept["harness"]
    assert Agent.from_kept(json.dumps(kept)).harness is None


def test_a_persona_may_carry_a_short_title_that_is_not_for_claude_code():
    r = parse_agent("lead", {"persona": {"name": "Ravel", "title": "  Designer UX/UI "}}, "agents/lead.toml")
    assert r.persona.title == "Designer UX/UI"
    assert r.kit() == parse_agent("lead", {"persona": {"name": "Ravel"}}, "x").kit()  # a title says nothing to the session
    assert parse_agent("lead", {"persona": {"name": "Ravel"}}, "x").persona.title is None
    for bad in ("", "  ", "deux\nlignes", "T" * 61, 3):
        assert why({"persona": {"title": bad}}).startswith("agents/lead.toml.persona.title : un titre d'une ligne")


def test_a_persona_may_carry_a_description_over_several_lines_that_is_not_for_claude_code():
    r = parse_agent("lead", {"persona": {"name": "Ravel", "description": "  Une ligne.\nUne autre. "}}, "x")
    assert r.persona.description == "Une ligne.\nUne autre."
    assert parse_agent("lead", {"persona": {"name": "Ravel"}}, "x").persona.description is None
    assert parse_agent("lead", {"persona": {"description": "d" * 280}}, "x").persona.description == "d" * 280
    assert Agent.from_kept(r.kept()).persona.description == "Une ligne.\nUne autre."
    for bad in ("", "  ", "d" * 281, 3):
        assert why({"persona": {"description": bad}}).startswith("agents/lead.toml.persona.description : un texte non vide")


def test_an_unknown_persona_key_is_refused_naming_the_known_ones():
    message = why({"persona": {"surnom": "x"}})
    assert message.startswith("agents/lead.toml.persona.surnom : clé inconnue")
    assert "description" in message


def test_title_and_description_make_neither_prompt_nor_kit_nor_version():
    from debussy.agent.model import changed, fingerprint

    base = parse_agent("lead", {"instructions": "Tu mènes.", "persona": {"name": "Ravel", "personality": "Calme."}}, "x")
    other = parse_agent(
        "lead",
        {
            "instructions": "Tu mènes.",
            "persona": {"name": "Ravel", "personality": "Calme.", "title": "Lead", "description": "Mène.\nVite."},
        },
        "x",
    )
    assert (base.prompt(), base.kit()) == (other.prompt(), other.kit())
    assert fingerprint(base.kept()) == fingerprint(other.kept())
    assert changed(base.kept(), other.kept()) == []

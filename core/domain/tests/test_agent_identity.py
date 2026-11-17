"""A declared role (ADR 0032), pure: its grammar, how one completes another, and its words for Claude Code."""

import json

import pytest

from debussy.agent import Agent, Persona, parse_agent
from debussy.kernel.errors import DomainError, Kind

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


def test_an_agent_says_its_department_and_who_it_reports_to_and_neither_changes_its_version():
    r = parse_agent("satie", {"department": " Tech ", "reports_to": "ravel"}, "agents/satie.toml")
    assert (r.department, r.reports_to) == ("Tech", "ravel")
    assert r.args() == Agent("satie").args()  # where an agent sits says nothing to Claude Code
    assert Agent("satie", department="Tech").over(Agent("satie", reports_to="ravel")) == r


def test_a_department_or_a_chief_one_file_can_tell_wrong_is_refused():
    assert why({"department": "deux\nlignes"}).startswith("agents/lead.toml.department : un texte d'une ligne")
    assert why({"department": "D" * 61}).startswith("agents/lead.toml.department")
    assert why({"reports_to": "Ravel"}).startswith("agents/lead.toml.reports_to : l'id d'un agent")
    assert why({"reports_to": "lead"}) == "agents/lead.toml.reports_to : un agent ne rend pas compte à lui-même"


def test_a_board_writes_neither_the_department_nor_the_line_of_an_agent():
    for key in ("department", "reports_to"):
        with pytest.raises(DomainError) as e:
            parse_agent("lead", {key: "x"}, "agents.lead", line=False)
        assert e.value.why == (
            f"agents.lead.{key} : le département et la ligne d'un agent s'écrivent dans son fichier, agents/lead.toml de l'instance :"
            " un agent n'a qu'une ligne (ADR 0042, D7)"
        )


def test_a_role_completes_another_field_by_field_each_field_written_replacing_the_one_below_whole():
    below = parse_agent("lead", FULL, "x")
    above = Agent("lead", skills=(), model="sonnet", persona=Persona(name="Satie"))
    r = below.over(above)
    assert (r.instructions, r.skills, r.allowed_tools, r.model, r.effort) == (
        "Tu mènes.\n",
        (),
        ("Bash(debussy *)", "Read"),
        "sonnet",
        "high",
    )
    assert r.persona == Persona("Satie", "imagery/ravel.png", "Précis, bref.")
    assert below.over(None) == below


def test_a_role_in_claude_codes_words_restricts_by_an_agent_definition_and_adds_to_the_system_prompt():
    args = parse_agent("lead", FULL, "x").args()
    assert args[0] == "--agents" and args[2:4] == ["--agent", "lead"] and args[4] == "--append-system-prompt"
    assert json.loads(args[1]) == {
        "lead": {
            "description": "L'agent lead de Debussy",
            "prompt": "",  # a prompt would replace Claude Code's whole system prompt
            "tools": ["Bash(debussy *)", "Read"],
            "disallowedTools": ["WebFetch"],
            "skills": ["tdd", "pr"],
            "model": "opus",
            "effort": "high",
        }
    }
    assert args[5] == "Tu t'appelles Ravel.\nPrécis, bref.\n\nTu mènes."
    assert Agent("lead").args() == []
    bare = Agent("lead").args(("Bash(debussy ticket close *)",))  # what no agent runs, which the bricks above give: a definition
    assert json.loads(bare[1])["lead"]["disallowedTools"] == ["Bash(debussy ticket close *)"] and bare[2:] == ["--agent", "lead"]
    assert Agent("lead", instructions="Tu mènes.").args() == ["--append-system-prompt", "Tu mènes."]


# ---- its function: the post it may hold (ADR 0042, D4)

FUNCTIONS = ("chief", "runner")  # made-up words: the bricks above give theirs


def test_an_agent_declares_one_function_among_those_it_is_given_and_a_declaration_above_replaces_it():
    assert parse_agent("lead", {"function": "chief"}, "x", FUNCTIONS).function == "chief"
    assert parse_agent("lead", {}, "x", FUNCTIONS).function is None  # none: it holds no post
    assert Agent("lead", function="chief").over(Agent("lead", function="runner")).function == "runner"
    assert Agent("lead", function="chief").over(Agent("lead")).function == "chief"
    assert "--agents" not in Agent("lead", function="chief").args()  # Debussy's word, not Claude Code's


def test_a_function_that_is_not_one_of_those_given_is_refused_saying_which_are():
    with pytest.raises(DomainError) as e:
        parse_agent("lead", {"function": "boss"}, "agents/lead.toml", FUNCTIONS)
    assert e.value.why == "agents/lead.toml.function : une fonction parmi chief, runner, pas 'boss'"
    with pytest.raises(DomainError) as e:
        parse_agent("lead", {"function": ["chief"]}, "agents/lead.toml", FUNCTIONS)
    assert e.value.why.startswith("agents/lead.toml.function : une fonction parmi")


def test_a_role_declares_its_brief_and_the_template_it_was_pulled_from():
    r = parse_agent("lead", {"brief": "Tu es le chef.\n", "template": "hr@2"}, "agents/lead.toml")
    assert (r.brief, r.template) == ("Tu es le chef.\n", "hr@2")
    assert Agent("lead", brief="a").over(Agent("lead", brief="b")).brief == "b"  # a field written replaces the one below whole


def test_a_template_is_an_id_and_a_version_and_a_brief_is_text():
    assert why({"template": "hr"}).startswith("agents/lead.toml.template : « <id>@<n> »")
    assert why({"template": "hr@x"}).startswith("agents/lead.toml.template")
    assert why({"template": "Hr@1"}).startswith("agents/lead.toml.template")
    assert why({"brief": " "}).startswith("agents/lead.toml.brief")


def test_an_agent_keeps_paths_by_a_string_or_a_path_and_a_mode_the_repository_and_shared_unwritten():
    a = parse_agent("architect", {"owns": ["docs/a/", "instance:notes", {"path": "repo:./b//c/", "mode": "strict"}]}, "x")
    assert [(o.path, o.mode) for o in a.owns or ()] == [("repo:docs/a", "shared"), ("instance:notes", "shared"), ("repo:b/c", "strict")]
    assert [o.path for o in Agent("x").over(a).over(parse_agent("x", {"owns": ["z"]}, "x")).owns or ()] == ["repo:z"]  # replaces whole


def test_what_a_kept_path_cannot_be_is_refused_and_a_board_may_not_write_it():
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
    with pytest.raises(DomainError):
        parse_agent("lead", {"owns": ["x"]}, "x", line=False)

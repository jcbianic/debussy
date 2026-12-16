"""`debussy help` (card 541): how a template is read (T0), the index, the topic card and the guards (T1)."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import tomllib
from pathlib import Path

import pytest
import typer.main
from typer import _click
from typer.core import TyperGroup

from debussy.session import Start, Tell
from debussy_cli import help as helps
from debussy_cli.app import TABLE, app


def misparsed(run: str, *, resilient: bool = False) -> str:
    """Why a template does not read as a command of this CLI; empty when it does. The path is walked as `instance_agents.commands()` walks
    it, then the rest is parsed by the command itself, strictly: an unknown option, a missing required one or an extra argument refuses."""
    words = shlex.split(run)
    assert words[:1] == ["debussy"], run
    command = typer.main.get_command(app)
    ctx = _click.Context(command, info_name="debussy", resilient_parsing=resilient)
    args = words[1:]
    try:
        while isinstance(command, TyperGroup) and args and not args[0].startswith("-"):
            name, args = args[0], args[1:]
            if (sub := command.get_command(ctx, name)) is None:
                return f"{name}: no such command"
            command = sub
            ctx = _click.Context(command, info_name=name, parent=ctx, resilient_parsing=resilient)
        command.make_context(ctx.info_name, args, parent=ctx.parent, resilient_parsing=resilient)
    except _click.ClickException as e:
        return e.format_message()
    return ""


@pytest.mark.proves("541:T0")
def test_the_strict_parse_reads_a_template_and_refuses_what_the_cli_does_not_have():
    assert misparsed("debussy card show --id 1") == ""
    assert "--idd" in misparsed("debussy card show --idd 1")  # an option the command lacks
    assert "nope" in misparsed("debussy card nope")  # a command the group lacks
    # `card state --to` has a default (a refusal comes later, from the domain), so click requires nothing: the template reads, and it is said here.
    assert misparsed("debussy card state --id 1") == ""


@pytest.mark.proves("541:T0")
def test_a_resilient_parse_swallows_the_unknown_option_which_is_why_the_guard_parses_strictly():
    # typer's parser (`_OptionParser.parse_args`) swallows every UsageError when `resilient_parsing` is set: the guard of the templates
    # must not use it, or a renamed option would go unseen.
    assert misparsed("debussy card show --idd 1", resilient=True) == ""
    assert misparsed("debussy card show --idd 1") != ""


# ---- T1: the index, the topic `card`, the guards

SIX = ["card", "artifacts", "questions", "delegate", "test", "board"]


# What the root holds that no topic teaches: a name leaves the list when a topic's `run` uses it.
REFERENCE_ONLY = {
    "start": "the instance's own: it starts the instance, an agent never does",
    "stop": "the instance's own: it stops the instance, an agent never does",
    "init": "the instance's own: it creates an instance, before any agent",
    "update": "the instance's own: the Director updates its versions",
    "session": "an agent reads its own run through `card show`; the commands of sessions are the Director's and the console's",
    "assignment": "the assignments are read by their owner through `agent delegate`, and by the Director in the console",
    "skills": "the skills are pulled for the instance by its steward, an agent loads one by its name",
    "library": "the library's sources are the steward's, an agent does not pull",
    "plan": "the plan takes ideas in before a card exists: the Director's and the planner's",
    "host": "the machine's measures are the console's, read by the Director",
    "journal": "a card's journal is read by `card show`; the other scopes are the Director's",
    "instance": "the instance's definition and versions are the Director's to read and change",
    "account": "the Claude Code account is the Director's to log in and out",
    "runner": "the runners of a Hub are joined by the Director's machines, not by an agent",
    "director": "the Directors' logins are managed by the Director alone",
    "timing": "the time of the instance is read by the agent that optimises, who reads its own guide",
    "whoami": "named by the index's YOU block",
    "help": "this very command",
}


def unreadable(topics) -> list[str]:
    """The templates that do not read as a command of this CLI (`misparsed`), by topic."""
    return [f"{t.name}: {g.run}: {why}" for t in topics for g in t.gestures if (why := misparsed(helps.fill(g.run, "1", "x")))]


def root_of_the_cli() -> list[str]:
    """What `debussy -h` lists, asked of the click group, so that a new command is seen by the guard."""
    group = typer.main.get_command(app)
    assert isinstance(group, TyperGroup)
    return group.list_commands(_click.Context(group, info_name="debussy"))


def uncovered(root, topics, reference_only) -> list[str]:
    """The names of the root that no template's `run` uses and that are not reference only."""
    used = {g.run.split()[1] for t in topics for g in t.gestures}
    return sorted(set(root) - used - set(reference_only))


def prose(topics) -> list[str]:
    return [x for t in topics for x in (t.title, t.summary, *(g.does for g in t.gestures))]


def handler_of_a_card(world, cli):
    world.add_board("auto", "draft", name="Auto")
    cli("card", "create", "--title", "Une carte", "--board", "auto")
    return {"DEBUSSY_SESSION_ID": world.sessions.tell(Tell(name="orch", text="x", start=Start(owner="card:1"))).session}


@pytest.mark.proves("541:C1")
def test_the_index_names_no_session_outside_one_and_the_card_and_board_inside_one(world, cli):
    out = cli("help")
    assert out.exit_code == 0 and "No session declared" in out.output
    assert "card" in out.output and "debussy help <topic>" in out.output
    mine = handler_of_a_card(world, cli)
    inside = cli("help", env=mine).output
    assert "No session declared" not in inside
    assert "card      1 « Une carte »" in inside and "board     auto « Auto »" in inside


def test_a_session_the_ledger_does_not_know_is_said_not_refused(cli):
    out = cli("help", env={"DEBUSSY_SESSION_ID": "ghost"})
    assert out.exit_code == 0 and "ghost" in out.output and "not in the ledger" in out.output


@pytest.mark.proves("541:C2")
@pytest.mark.parametrize("name", SIX)
def test_each_topic_gives_each_gesture_a_sentence_and_a_command_that_carries_the_card_in_a_session(world, cli, name):
    mine = handler_of_a_card(world, cli)
    inside = cli("help", name, env=mine).output
    assert "<n>" not in inside and "{card}" not in inside and "{board}" not in inside
    topic = helps.topics()[name]
    assert topic.gestures
    for g in topic.gestures:
        assert g.does in " ".join(inside.split())
        assert helps.fill(g.run, "1", "auto") in inside
    assert not any("--id <" in g.run for g in topic.gestures), "a gesture on a card or a board takes the marks"


def test_the_questions_artifacts_and_delegate_topics_hold_their_gestures():
    topics = helps.topics()
    runs = {n: [g.run for g in topics[n].gestures] for n in ("questions", "artifacts", "delegate")}
    assert "debussy card write --id {card} --kind question <text>" in runs["questions"]
    assert any("--commit" in r for r in runs["artifacts"]) and "captures" in topics["artifacts"].words
    assert "debussy agent list" in runs["delegate"]


def test_the_six_topics_are_these_and_every_see_names_one():
    topics = helps.topics()
    assert list(topics) == SIX
    assert all(s in topics for t in topics.values() for s in t.see)


def test_the_delegate_and_board_topics_hold_the_guardrails_of_their_text():
    topics = helps.topics()
    delegate = " ".join(topics["delegate"].summary.split() + [g.run + g.does for g in topics["delegate"].gestures])
    assert "git" not in delegate.split() and "--cwd" in delegate  # a worksite, never a git command (ADR 0063)
    board = [g.run for g in topics["board"].gestures]
    assert any("--workflow" in r for r in board) and any("--card-type" in r for r in board)


def test_the_topic_card_gives_each_gesture_a_sentence_and_a_command_on_the_card_of_the_session(world, cli):
    outside = cli("help", "card").output
    assert "debussy card show --id <n>" in outside
    mine = handler_of_a_card(world, cli)
    inside = cli("help", "card", env=mine).output
    assert "debussy card show --id 1" in inside and "<n>" not in inside
    assert "debussy card state --id 1 --to <state>" in inside
    for g in helps.topics()["card"].gestures:
        assert g.does in " ".join(inside.split())


@pytest.mark.proves("541:C5")
def test_what_is_no_topic_is_refused_with_the_closest_and_the_topics(cli):
    out = cli("help", "nope")
    assert out.exit_code == 2
    assert "NO_HELP" in out.output and "'nope'" in out.output and "Topics: " + " · ".join(SIX) in out.output
    close = cli("help", "cardd").output
    assert "Closest:" in close and "card" in close.split("Closest:")[1].split("Topics:")[0]
    assert cli("help", "card", "nope").exit_code == 2


@pytest.mark.proves("541:C6")
def test_the_index_and_the_topic_answer_in_json(world, cli):
    index = json.loads(cli("help", "--json").output)
    assert index["kind"] == "index" and index["you"] is None
    assert [t["name"] for t in index["topics"]] == SIX
    mine = handler_of_a_card(world, cli)
    you = json.loads(cli("help", "--json", env=mine).output)["you"]
    assert you["card"] == 1 and you["known"] is True
    topic = json.loads(cli("help", "card", "--json", env=mine).output)
    assert topic["kind"] == "topic" and topic["topic"] == "card"
    first = topic["gestures"][0]
    assert first["command"] == "debussy card show --id <n>" and first["example"] == "debussy card show --id 1"


def test_the_help_is_a_root_verb_that_loads_lazily():
    assert "help" in TABLE and not TABLE["help"].noun


@pytest.mark.proves("541:C1")
def test_a_page_holds_in_40_lines_of_80_columns(world, cli):
    mine = handler_of_a_card(world, cli)
    for args, env in [(("help",), None), (("help",), mine), *((("help", n), e) for n in SIX for e in (None, mine))]:
        lines = cli(*args, env=env).output.splitlines()
        assert len(lines) <= 40 and max(map(len, lines)) <= 80, args


def test_every_template_reads_as_a_command_of_the_cli():
    assert unreadable(helps.topics().values()) == []


def test_the_root_is_covered_by_the_topics_or_reference_only():
    root = root_of_the_cli()
    assert {"help", "whoami", *TABLE} <= set(root) and len(root) == len(set(root))
    assert uncovered(root, helps.topics().values(), REFERENCE_ONLY) == []
    assert set(REFERENCE_ONLY) <= set(root), "a name left the root: drop it from REFERENCE_ONLY"


def test_the_prose_of_a_topic_never_cites_debussy():
    assert [x for x in prose(helps.topics().values()) if re.search(r"\bdebussy\b", x, re.I)] == []


@pytest.mark.proves("541:C7")
@pytest.mark.proves("541:C8")
def test_the_help_guards_bite():
    renamed = helps.Topic("t", "t", "s", (), (), (helps.Gesture("g", "does", "debussy card show --idd {card}"),))
    assert unreadable([renamed]) != []
    assert uncovered([*root_of_the_cli(), "newcomer"], helps.topics().values(), REFERENCE_ONLY) == ["newcomer"]
    cites = helps.Topic("t", "t", "run debussy now", (), (), ())
    assert [x for x in prose([cites]) if re.search(r"\bdebussy\b", x, re.I)] != []


# ---- T3: a word of the glossary, word for word


def glossary_text() -> str:
    return helps.glossary_path().read_text(encoding="utf-8")


@pytest.mark.proves("541:C4")
def test_a_word_is_its_definition_word_for_word_and_what_it_is_not_to_be_confused_with(cli):
    out = cli("help", "assignment").output
    entry = next(e for e in helps.entries(glossary_text()) if e.word == "Assignment")
    assert " ".join(entry.definition.replace("**", "").split()) in " ".join(out.split())
    assert "Avoid: Agent, session, job" in out
    confused = out.split("NOT TO BE CONFUSED WITH")[1]
    assert all(w in confused for w in ("Agent", "Session", "Job"))
    assert cli("help", "ASSIGNMENT").output == out  # the case of what is asked is no matter


@pytest.mark.proves("541:C6")
def test_a_word_answers_in_json(cli):
    page = json.loads(cli("help", "assignment", "--json").output)
    assert page["kind"] == "word" and page["word"] == "Assignment" and page["avoid"] == ["Agent", "session", "job"]
    assert [c["word"] for c in page["confused_with"]] == ["Agent", "Session", "Job"]
    assert (
        page["topics"] == ["delegate"]
        and page["also"] == ["also: command debussy assignment -h"]
        and page["definition"].startswith("An agent given to an owner")
    )


def test_every_word_of_a_topic_is_in_the_glossary():
    known = {e.word.lower() for e in helps.entries(glossary_text())}
    assert [(t.name, w) for t in helps.topics().values() for w in t.words if w.lower() not in known] == []


def test_a_word_names_the_topics_that_cite_it(cli):
    assert "TOPICS  artifacts · questions" in cli("help", "artifact").output


def test_a_page_of_a_word_holds_in_40_lines_of_80_columns(cli):
    for e in helps.entries(glossary_text()):
        out = cli("help", *e.word.split()).output
        lines = out.splitlines()
        assert len(lines) <= 40 and max(map(len, lines)) <= 80, e.word


def test_a_topic_that_is_also_a_word_ends_on_an_also_line_that_gives_the_word(cli):
    page = cli("help", "card").output
    entry = next(e for e in helps.entries(glossary_text()) if e.word == "Card")
    assert "also: word Card" in page and page.index("also:") > page.index("Declare its branch")  # after the gestures, not before
    assert " ".join(entry.definition.split()[:6]) in " ".join(page.split())
    assert "also:" not in cli("help", "artifacts").output


def test_the_words_come_among_the_closest(cli):
    out = cli("help", "asignment")
    assert out.exit_code == 2 and "assignment" in out.output.split("Closest:")[1].split("Topics:")[0]


def test_without_a_glossary_a_word_exits_1_and_a_topic_still_answers(cli, monkeypatch, tmp_path):
    monkeypatch.setattr(helps, "SHIPPED", tmp_path / "none.md")
    monkeypatch.setattr(helps, "CHECKOUT", tmp_path / "none.md")
    gone = cli("help", "handler")
    assert gone.exit_code == 1 and "GLOSSARY" in gone.output
    assert cli("help", "card").exit_code == 0 and cli("help").exit_code == 0
    assert "Usage: debussy start" in cli("help", "start").output  # no word to read, so the command answers, as it does with a glossary


# ---- T4: a command, the page of `-h` without its frames when the output is redirected


@pytest.mark.proves("541:C3")
def test_a_command_redirected_has_no_frames_and_every_option_with_its_help(cli):
    out = cli("help", "card", "artifact").output
    assert not set("╭│╰─") & set(out)
    assert "Usage: debussy card artifact" in out
    for option in ("--id", "--type", "--file", "--url", "--interactive", "--show", "--version", "--json"):
        assert option in out
    assert "A card: its number." in " ".join(out.split())


@pytest.mark.proves("541:C3")
def test_a_command_on_a_terminal_says_what_dash_h_says(cli, monkeypatch):
    monkeypatch.setattr(helps, "is_terminal", lambda: True)
    env = {"COLUMNS": "80"}  # rich draws to the width of the terminal
    assert cli("help", "card", "artifact", env=env).output == cli("card", "artifact", "-h", env=env).output


@pytest.mark.proves("541:C6")
def test_a_command_answers_in_json(cli):
    page = json.loads(cli("help", "card", "artifact", "--json").output)
    assert page["kind"] == "command" and page["command"] == "debussy card artifact"
    assert {"names": ["--show"], "help": page["options"][[o["names"] for o in page["options"]].index(["--show"])]["help"]} in page[
        "options"
    ]
    assert "Deposit files" in page["help"] and not set("╭│╰") & set(page["help"])


def test_a_group_lists_its_commands_and_a_path_that_stops_short_is_refused(cli):
    group = cli("help", "board")  # the topic wins over the command of the same name
    assert group.exit_code == 0 and "READ A BOARD" not in group.output
    shown = cli("help", "board", "show")
    assert shown.exit_code == 0 and "Usage: debussy board show" in shown.output
    assert "Commands:" in cli("help", "instance", "agents").output
    assert cli("help", "board", "nope").exit_code == 2
    assert cli("help", "card", "show", "extra").exit_code == 2


def test_a_name_that_is_a_topic_a_word_and_a_command_ends_on_its_two_other_forms(cli):
    page = cli("help", "card").output
    assert page.index("also: word Card") < page.index("also: command debussy card -h")
    assert page.rstrip().endswith("also: command debussy card -h")
    word = cli("help", "session").output
    assert word.rstrip().endswith("also: command debussy session -h") and "also: word" not in word
    assert "also:" not in cli("help", "artifacts").output


def test_a_name_that_is_topic_and_command_is_closest_once(cli):
    near = cli("help", "nope").output.split("Closest:")[1].split("Topics:")[0].split()
    assert near and len(near) == len(set(near))


# ---- a topic's meaning follows the glossary: each topic holds the fingerprint of the definition it re-read, per word


def fingerprint(entry) -> str:
    return hashlib.sha256(" | ".join([entry.definition, *entry.avoid]).encode()).hexdigest()[:8]


def stale_readings(glossary, raw) -> list[str]:
    """One clear line for each word of each topic whose definition changed since the topic was re-read, or whose reading is missing."""
    by_word = {e.word.lower(): e for e in glossary}
    lines = []
    for t in raw["topic"]:
        read = t.get("read", {})
        for w in t["words"]:
            now = fingerprint(by_word[w.lower()])
            if read.get(w) != now:
                lines.append(
                    f"the definition of « {w} » changed (or was never re-read): re-read the topic « {t['name']} », "
                    f'then set read.{w} = "{now}" in help.toml'
                )
    return lines


def test_a_topic_holds_the_fingerprint_of_each_definition_it_re_read():
    raw = tomllib.loads((Path(helps.__file__).with_name("help.toml")).read_text(encoding="utf-8"))
    assert stale_readings(helps.entries(glossary_text()), raw) == []
    assert all(set(t.get("read", {})) == set(t["words"]) for t in raw["topic"])


def test_the_fingerprint_guard_bites_when_a_definition_moves_and_says_which_topic_to_re_read():
    read = {"Card": "00000000"}
    raw = {"topic": [{"name": "card", "words": ["Card"], "read": read}]}
    glossary = helps.entries(glossary_text())
    [message] = stale_readings(glossary, raw)
    assert "« Card »" in message and "« card »" in message and "re-read the topic" in message
    read["Card"] = fingerprint(next(e for e in glossary if e.word == "Card"))
    assert stale_readings(glossary, raw) == []

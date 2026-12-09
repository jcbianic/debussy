"""The command line `claude` is given, pinned (card 101, T2: a characterization, committed before the Kit moves Claude Code's words
out of the Agent brick and into its adapter).

What is measured is what the process receives: an agent's file goes through `Assignments` and `Sessions` into the real `ClaudeLocal`, which
starts a stand-in `claude` that writes its own argv down. The matrix: no agent; tools allowed; tools denied whole and by pattern; read-only;
skills isolated and not; the instance's hooks present and absent; the repository's `CLAUDE.md`; persona and instructions; model and effort;
a launch and a send. Nothing here names a seam inside the bricks: only their interfaces and the argv, so the refactor changes none of it."""

import json
import re
import stat
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from conftest import write_agent
from debussy.agent import Assignments, AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.settings import Settings
from debussy.kernel.work import Work
from debussy.session import Hook, Kit, Sessions, Start, Tell
from debussy.session.claude import ClaudeLocal, joined
from debussy.session.places import PlaceKey

DENIED = ("Bash(debussy ticket close *)", "WebFetch")  # what the instance's bricks above deny every agent
READS = ("Bash(read *)",)  # what Bash reads as in a read-only launch
BASE = ["-p", "--output-format", "stream-json", "--verbose"]
HOOKS = {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "/abs/guard.sh"}]}]}


class Wired:
    """The bricks on a real `ClaudeLocal` whose `claude` is a stand-in that records its argv, one line per run."""

    def __init__(self, world, tmp_path: Path, skills: bool = False, hooks: bool = False):
        self.tmp = tmp_path
        self.world = world
        stub = tmp_path / "bin" / "claude"
        stub.parent.mkdir()
        self.argv = stub.parent / "argv.jsonl"
        stub.write_text(
            f"#!{sys.executable}\nimport json, sys\n"
            f"open({str(self.argv)!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
            "print(json.dumps({'type': 'result', 'result': 'ok', 'num_turns': 1, 'total_cost_usd': 0.0}))\n"
        )
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
        claude_dir = tmp_path / "claude-dir"
        claude_dir.mkdir()
        if hooks:
            (claude_dir / "settings.json").write_text(json.dumps({"hooks": HOOKS, "model": "opus"}))
        self.logs = tmp_path / "logs"
        runner = ClaudeLocal(
            self.logs,
            work=Work.of(Settings(home=None, runtime=tmp_path / "data")),
            claude=str(stub),
            claude_dir=claude_dir,
            plugins=tmp_path / "rt" / "skills" / "plugins",
            roots={"instance": world.folder.parent},
        )
        agents = world.folder.parent / "agents"
        agents.mkdir(exist_ok=True)
        ids = iter(f"sid-{n:04d}" for n in range(1, 99))
        self.sessions = Sessions(
            world.ledger,
            runner,
            media=tmp_path / "media",
            terms=lambda owner, role: self.assignments.terms(owner, role),
            new_id=lambda: next(ids),
        )
        self.assignments = Assignments(
            world.ledger, self.sessions, agents=agents, ids=world.registry, denied=DENIED, reads=READS, isolated=skills
        )
        self.library = self.assignments._upstream.skills if skills else None

    def agent(self, text: str, id: str = "lead", persona: str | None = None) -> None:
        write_agent(self.world.folder.parent / "agents", id, text, persona)

    def settle(self, runs: int) -> None:
        """Wait until `runs` runs wrote their argv, then let the pass settle them: a run ends for the pass once its supervisor, which
        writes the exit code and then exits, is gone, so the pass is asked again until no run is going."""
        for _ in range(400):
            if len(self.seen()) >= runs and len(list(self.logs.glob("*.rc"))) >= runs:
                self.sessions.sweep()
                if self.sessions.capacity().running == 0:
                    return
            time.sleep(0.05)
        raise AssertionError("a run did not end in time")

    def seen(self) -> list[list[str]]:
        return [json.loads(x) for x in self.argv.read_text().splitlines()] if self.argv.is_file() else []

    def born(self, **birth) -> list[str]:
        """The argv of the first run of an agent born with `birth` (its role is `lead`)."""
        self.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1", **birth)), DIRECTOR)
        self.settle(1)
        return self.normal(self.seen()[-1])

    def normal(self, argv: list[str]) -> list[str]:
        """The argv without what is this test's own: its temporary folder, and the hash that names a plugin or a context file."""
        return [re.sub(r"[0-9a-f]{16}", "<hash>", a.replace(str(self.tmp), "<tmp>")) for a in argv]


@pytest.fixture
def wired(world, tmp_path):
    return Wired(world, tmp_path)


def flags(argv: list[str], name: str) -> str:
    return argv[argv.index(name) + 1]


def agents_of(argv: list[str]) -> dict[str, Any]:
    agents: dict[str, Any] = json.loads(flags(argv, "--agents"))
    return agents


# ---- no agent


def test_a_session_with_no_agent_is_given_the_bare_command(wired):
    wired.sessions.tell(Tell(name="solo", text="hi", start=Start(cwd=str(wired.tmp))), DIRECTOR)
    wired.settle(1)
    assert wired.normal(wired.seen()[0]) == [
        *BASE,
        "--model",
        "sonnet",
        "--permission-mode",
        "bypassPermissions",
        "--session-id",
        "sid-0001",
    ]


# ---- what an agent's file says


def test_an_agent_that_names_no_restriction_is_given_nothing_but_its_instructions(wired):
    wired.agent('instructions = "Tu mènes."\n')
    argv = wired.born()
    assert argv[4:8] == ["--model", "sonnet", "--permission-mode", "bypassPermissions"]
    assert argv[8:-2] == [
        "--disallowedTools=Bash(debussy ticket close *)",
        "--agents",
        json.dumps({"lead": {"description": "L'agent lead de Debussy", "prompt": "", "disallowedTools": ["WebFetch"]}}, ensure_ascii=False),
        "--agent",
        "lead",
        "--append-system-prompt",
        "Tu mènes.",
    ]
    assert argv[-2:] == ["--session-id", "sid-0001"]


def test_the_tools_an_agent_allows_are_its_definition_s_tools(wired):
    wired.agent('allowed_tools = ["Read", "Bash(debussy *)", "Grep"]\n')
    argv = wired.born()
    assert agents_of(argv)["lead"]["tools"] == ["Read", "Bash(debussy *)", "Grep"]
    assert "--append-system-prompt" not in argv


def test_tools_denied_whole_stay_in_the_definition_and_those_denied_by_pattern_go_to_their_own_option(wired):
    wired.agent('disallowed_tools = ["Edit", "Bash(rm *)"]\n')
    argv = wired.born()
    assert [a for a in argv if a.startswith("--disallowedTools=")] == [
        "--disallowedTools=Bash(rm *)",
        "--disallowedTools=Bash(debussy ticket close *)",
    ]
    assert agents_of(argv)["lead"]["disallowedTools"] == ["Edit", "WebFetch"]


def test_a_read_only_birth_loses_the_tools_that_write_and_reads_bash_as_the_patterns(wired):
    wired.agent('allowed_tools = ["Read", "Write", "Bash", "Agent"]\n')
    argv = wired.born(read_only=True)
    assert [a for a in argv if a.startswith("--disallowedTools=")] == ["--disallowedTools=Bash(debussy ticket close *)"]
    defined = agents_of(argv)["lead"]
    assert defined["tools"] == ["Read", "Bash(read *)"]
    assert defined["disallowedTools"] == ["WebFetch", "Write", "Edit", "NotebookEdit", "Agent"]


def test_an_agent_declares_its_model_and_effort_and_they_are_in_its_definition_and_in_the_command(wired):
    wired.agent('model = "opus"\neffort = "high"\n')
    argv = wired.born()
    assert flags(argv, "--model") == "opus" and flags(argv, "--effort") == "high"
    defined = agents_of(argv)["lead"]
    assert (defined["model"], defined["effort"]) == ("opus", "high")


def test_the_persona_and_the_instructions_are_appended_to_the_system_prompt(wired):
    wired.agent('instructions = "Tu mènes."\n', persona='name = "Ravel"\npersonality = "Précis, bref."\n')
    argv = wired.born()
    assert flags(argv, "--append-system-prompt") == "Tu t'appelles Ravel.\nPrécis, bref.\n\nTu mènes."
    assert agents_of(argv)["lead"]["prompt"] == ""  # a definition's prompt would replace Claude Code's whole system prompt


def test_the_skills_of_an_agent_are_its_definition_s_when_the_instance_has_no_library(wired):
    wired.agent('skills = ["tdd", "review"]\n')
    argv = wired.born()
    assert agents_of(argv)["lead"]["skills"] == ["tdd", "review"]
    assert "--setting-sources" not in argv and "--plugin-dir" not in argv


# ---- an isolated session (ADR 0066): its own skills, the repository's settings out, its CLAUDE.md given back


def isolated(world, tmp_path, hooks=False, context=False) -> Wired:
    wired = Wired(world, tmp_path, skills=True, hooks=hooks)
    assert wired.library is not None
    wired.library.write("review", "Ours", DIRECTOR)
    work = tmp_path / "work"
    (work / ".claude" / "skills" / "mine").mkdir(parents=True)
    (work / ".claude" / "skills" / "mine" / "SKILL.md").write_text("---\nname: mine\n---\nthe repository's own")
    if context:
        (work / "CLAUDE.md").write_text("@AGENTS.md\n")
        (work / "AGENTS.md").write_text("Rule: tests first.\n")
    wired.agent('skills = ["review", "gone"]\ninstructions = "Tu mènes."\n')
    return wired


def born_in_work(wired: Wired) -> list[str]:
    return wired.born(cwd=str(wired.tmp / "work"))


def test_an_isolated_session_is_given_no_setting_source_and_a_plugin_of_the_skills_installed(world, tmp_path):
    wired = isolated(world, tmp_path)
    argv = born_in_work(wired)
    assert argv[8:] == [
        "--disallowedTools=Bash(debussy ticket close *)",
        "--agents",
        json.dumps({"lead": {"description": "L'agent lead de Debussy", "prompt": "", "disallowedTools": ["WebFetch"]}}, ensure_ascii=False),
        "--agent",
        "lead",
        "--append-system-prompt",
        "Tu mènes.",
        "--setting-sources",
        "",
        "--plugin-dir",
        "<tmp>/rt/skills/plugins/<hash>",
        "--session-id",
        "sid-0001",
    ]
    plugin = Path(
        flags(argv, "--plugin-dir")
        .replace("<tmp>", str(tmp_path))
        .replace("<hash>", (tmp_path / "rt" / "skills" / "plugins").iterdir().__next__().name)
    )
    assert [p.name for p in (plugin / "skills").iterdir()] == ["review"]  # the repository's skill is not there, nor the one gone


def test_the_instance_s_hooks_are_given_as_settings_and_nothing_else_of_its_file(world, tmp_path):
    argv = born_in_work(isolated(world, tmp_path, hooks=True))
    assert json.loads(flags(argv, "--settings")) == {"hooks": HOOKS}
    assert argv.index("--setting-sources") < argv.index("--settings") < argv.index("--plugin-dir")


def test_without_hooks_in_the_instance_there_is_no_settings_option(world, tmp_path):
    argv = born_in_work(isolated(world, tmp_path))
    assert "--settings" not in argv and flags(argv, "--setting-sources") == ""


def test_the_repository_s_claude_md_is_given_back_as_a_file_of_the_system_prompt(world, tmp_path):
    wired = isolated(world, tmp_path, context=True)
    argv = born_in_work(wired)
    assert argv.index("--plugin-dir") < argv.index("--append-system-prompt-file") < argv.index("--session-id")
    assert flags(argv, "--append-system-prompt-file") == "<tmp>/logs/context/<hash>.md"
    file = next((wired.logs / "context").glob("*.md"))  # the adapter's own folder, Agent writes nothing of it
    assert "Rule: tests first." in file.read_text() and not (tmp_path / "rt" / "skills" / "context").exists()


def hooked(world, tmp_path, agent_hooks='hooks = ["no-full-tests"]\n') -> Wired:
    """An isolated agent, in an instance whose Claude folder has a hook of its own, that names a hook `hooks.toml` defines."""
    wired = isolated(world, tmp_path, hooks=True)
    root = world.folder.parent
    (root / "hooks").mkdir()
    script = root / "hooks" / "no-full-tests.py"
    script.write_text("#!/usr/bin/env -S python3 -I\n")
    script.chmod(0o755)
    (root / "hooks.toml").write_text(
        '[no-full-tests]\nevent = "PreToolUse"\nmatcher = "Bash"\ncommand = "instance:hooks/no-full-tests.py"\n'
    )
    wired.agent('skills = ["review"]\ninstructions = "Tu mènes."\n' + agent_hooks)
    return wired


@pytest.mark.proves("428:C5")
@pytest.mark.proves("428:C6")
def test_the_hooks_of_the_instance_come_first_then_those_of_the_agent_in_one_settings_option(world, tmp_path):
    argv = born_in_work(hooked(world, tmp_path))
    assert argv.count("--settings") == 1
    script = "<tmp>/hooks/no-full-tests.py"  # absolute, under the test's folder `normal` hides (shlex.quote leaves it as it is)
    assert json.loads(flags(argv, "--settings")) == {
        "hooks": {"PreToolUse": [*HOOKS["PreToolUse"], {"matcher": "Bash", "hooks": [{"type": "command", "command": script}]}]}
    }


@pytest.mark.proves("428:C5")
def test_the_hooks_of_the_agent_alone_are_given_when_the_instance_has_none(world, tmp_path):
    wired = hooked(world, tmp_path)
    (tmp_path / "claude-dir" / "settings.json").unlink(missing_ok=True)
    argv = born_in_work(wired)
    (entry,) = json.loads(flags(argv, "--settings"))["hooks"]["PreToolUse"]
    assert entry["matcher"] == "Bash" and entry["hooks"][0]["command"].endswith("no-full-tests.py")


@pytest.mark.proves("428:C7")
def test_a_resume_is_given_the_same_hooks(world, tmp_path):
    wired = hooked(world, tmp_path)
    first = born_in_work(wired)
    wired.assignments.tell(AssignmentTell(name="lead-1", text="encore", birth=Birth(role="lead", owner="ticket:1")), DIRECTOR)
    wired.settle(2)
    second = wired.normal(wired.seen()[1])
    assert second[-2:] == ["--resume", "sid-0001"] and flags(second, "--settings") == flags(first, "--settings")


@pytest.mark.proves("428:C5")
def test_a_script_whose_path_needs_quotes_is_given_quoted_and_under_its_event():
    hook = Hook(event="PostToolUse", matcher="*", command="instance:hooks/mon garde.py")
    found = joined({"PreToolUse": HOOKS["PreToolUse"]}, (hook,), lambda key: "/my instance/" + key.partition(":")[2])
    assert found == {
        **HOOKS,
        "PostToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "'/my instance/hooks/mon garde.py'"}]}],
    }
    assert joined({}, (), str) == {}


# ---- a launch and a send


def test_the_first_run_launches_a_session_and_the_next_resumes_it_with_the_same_words(wired):
    wired.agent('instructions = "Tu mènes."\nmodel = "opus"\nallowed_tools = ["Read"]\n')
    first = wired.born()
    wired.assignments.tell(AssignmentTell(name="lead-1", text="encore", birth=Birth(role="lead", owner="ticket:1")), DIRECTOR)
    wired.settle(2)
    second = wired.normal(wired.seen()[1])
    assert first[-2:] == ["--session-id", "sid-0001"] and second[-2:] == ["--resume", "sid-0001"]
    assert first[:-2] == second[:-2]


# ---- rows of before the kit: the words their starter gave, or the agent they keep, translated now


def legacy(w: Wired, args: list[str], kept: bool) -> None:
    """The assignment and its session as a Debussy before the kit wrote them: the words in `args`, no kit, and the agent kept or not."""
    with w.world.ledger.lock:
        w.world.ledger.db.execute("UPDATE assignments SET args = ?, kit = ''", (json.dumps(args),))
        w.world.ledger.db.execute("UPDATE sessions SET args = ?, kit = ''", (json.dumps(args),))
        if not kept:
            w.world.ledger.db.execute("UPDATE assignments SET agent = ''")
        w.world.ledger.db.commit()


def test_an_assignment_born_before_the_kit_is_resumed_with_the_argv_of_its_agent_translated_now(wired):
    wired.agent('instructions = "Tu mènes."\nallowed_tools = ["Read"]\n')
    first = wired.born()
    legacy(wired, ["--agents", "{}", "--agent", "former"], kept=True)  # what a former translation wrote: not what the agent says now
    wired.assignments.tell(AssignmentTell(name="lead-1", text="encore", birth=Birth(role="lead", owner="ticket:1")), DIRECTOR)
    wired.settle(2)
    assert wired.normal(wired.seen()[1])[:-2] == first[:-2] and wired.normal(wired.seen()[1])[-2:] == ["--resume", "sid-0001"]


def test_an_assignment_born_before_the_kit_and_before_its_agent_was_kept_is_resumed_with_the_arguments_it_stored(wired):
    wired.agent('instructions = "Tu mènes."\n')
    wired.born()
    legacy(wired, ["--agents", '{"lead": {"model": "opus"}}', "--agent", "lead"], kept=False)
    wired.assignments.tell(AssignmentTell(name="lead-1", text="encore", birth=Birth(role="lead", owner="ticket:1")), DIRECTOR)
    wired.settle(2)
    assert wired.normal(wired.seen()[1])[8:] == ["--agents", '{"lead": {"model": "opus"}}', "--agent", "lead", "--resume", "sid-0001"]


def test_a_session_of_before_the_kit_with_no_owner_s_word_is_launched_with_the_arguments_its_starter_gave(wired):
    wired.sessions.tell(Tell(name="old", text="hi", start=Start(cwd=str(wired.tmp), args=["--append-system-prompt", "Ancien."])), DIRECTOR)
    wired.settle(1)
    assert wired.normal(wired.seen()[0])[8:] == ["--append-system-prompt", "Ancien.", "--session-id", "sid-0001"]


# ---- the translation itself, with no process


@pytest.mark.parametrize("content", [None, "{}", '{"model": "x"}', "not json", '{"hooks": {}}', "[1]"])
def test_an_isolated_kit_in_an_instance_without_hooks_in_its_settings_gets_no_settings_option(wired, content):
    claude = wired.tmp / "claude-dir"
    if content is not None:
        (claude / "settings.json").write_text(content)
    runner = ClaudeLocal(wired.logs, work=None, claude_dir=claude)  # type: ignore[arg-type]
    assert runner.translate(Kit(agent="lead", isolated=True)) == ["--setting-sources", ""]


def test_a_kit_that_is_not_isolated_is_given_none_of_the_isolation(wired):
    (wired.tmp / "claude-dir" / "settings.json").write_text(json.dumps({"hooks": HOOKS}))
    runner = ClaudeLocal(wired.logs, work=None, claude_dir=wired.tmp / "claude-dir")  # type: ignore[arg-type]
    assert runner.translate(Kit(agent="lead", context="x", folders={"a": PlaceKey("local:a")})) == []


# ---- whole plugins (card 427): a `--plugin-dir` each, the pinned folder itself


def plugin_dirs(args: list[str]) -> list[str]:
    return [args[i + 1] for i, a in enumerate(args) if a == "--plugin-dir"]


@pytest.fixture
def folders(tmp_path):
    """Two plugins' folders and a skill's, as a runner finds them (a root of the runner, `here`)."""
    for n in ("impeccable", "second"):
        (tmp_path / "pinned" / n / ".claude-plugin").mkdir(parents=True)
        (tmp_path / "pinned" / n / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": n}))
    (tmp_path / "skills" / "tdd").mkdir(parents=True)
    (tmp_path / "skills" / "tdd" / "SKILL.md").write_text("---\nname: tdd\n---\n")
    return tmp_path


def plugged(folders: Path) -> Kit:
    return Kit(
        agent="lead",
        isolated=True,
        folders={"tdd": PlaceKey("here:skills/tdd")},
        plugins={n: PlaceKey(f"here:pinned/{n}") for n in ("impeccable", "second")},
    )


@pytest.mark.proves("427:C5")
def test_an_isolated_kit_with_two_plugins_passes_a_plugin_dir_each_after_the_debussy_plugin(wired, folders):
    runner = ClaudeLocal(wired.logs, work=None, claude_dir=wired.tmp / "claude-dir", roots={"here": folders})  # type: ignore[arg-type]
    dirs = plugin_dirs(runner.translate(plugged(folders)))
    assert [Path(d).name for d in dirs[1:]] == ["impeccable", "second"]
    assert (Path(dirs[0]) / "skills" / "tdd").is_dir() and Path(dirs[0]).parent == wired.logs.parent / "skills" / "plugins"


def test_a_kit_with_a_plugin_and_no_skill_passes_the_plugin_alone(wired, folders):
    runner = ClaudeLocal(wired.logs, work=None, claude_dir=wired.tmp / "claude-dir", roots={"here": folders})  # type: ignore[arg-type]
    kit = plugged(folders).model_copy(update={"folders": {}})
    assert [Path(d).name for d in plugin_dirs(runner.translate(kit))] == ["impeccable", "second"]


def test_a_plugin_is_passed_at_its_pinned_folder_never_copied(wired, folders):
    runner = ClaudeLocal(wired.logs, work=None, claude_dir=wired.tmp / "claude-dir", roots={"here": folders})  # type: ignore[arg-type]
    assert plugin_dirs(runner.translate(plugged(folders)))[1] == str(folders / "pinned" / "impeccable")


def test_a_kit_with_a_plugin_asks_the_stream_for_its_hook_events(wired, folders):
    runner = ClaudeLocal(wired.logs, work=None, claude_dir=wired.tmp / "claude-dir", roots={"here": folders})  # type: ignore[arg-type]
    assert "--include-hook-events" in runner.translate(plugged(folders))
    assert "--include-hook-events" not in runner.translate(plugged(folders).model_copy(update={"plugins": {}}))

"""claude: Claude Code as a harness, the adapter of `AgentRunner` for `claude -p` (ADR 0090, D2).

`claude -p --output-format stream-json --verbose`, started detached and supervised by `local.py`, which holds what a run on this
machine is whatever its harness (its process, its files, whether it is alive, its exit code, its stop).

  launch(l)          a new Claude session (`--session-id <launch.session>`), in its own process group
  send(session, l)   a new run of an existing session (`--resume <session>`)
  observe(ref, n)    where the run stands: alive, exit code, what it cost and said so far, its last `n` steps, and once it has
                     ended, the transcript of its session (the one `ref` carries, when the ledger knows it already)
  kill(ref)          SIGTERM the run's process group

Everything Claude Code is lives here and nowhere above: the words of its command line, which the Kit (`Launch.kit`, in no harness's
words) is translated into (`--agents`/`--agent`, `--disallowedTools=`, `--append-system-prompt`, `--setting-sources ""`, `--settings`,
`--plugin-dir`, `--append-system-prompt-file`); the hooks of the instance's Claude folder (`settings.json`, nothing else of it); the
plugin of the skills installed on an isolated agent, assembled (`local.skill_set`) in `plugins` (the runtime's `skills/plugins/`, given at the wiring), and the plugins installed whole, each
passed at its pinned folder. A
launch of a row of before the Kit carries the `args` its starter gave, passed as they are.

The run's files are <logs>/<run>.prompt, .jsonl for the stream, .err for stderr, .rc for the exit code: a run whose process is gone and
whose `.rc` is missing is a lost one. A launched process runs in the work's environment (`kernel.work`, ADR 0075: no context of the
instance, its launcher first on the PATH), with its run token (DEBUSSY_TOKEN), which is all it knows of Debussy. The stream is read by `stream.parse_stream` (the
same parse the fake's runs go through), again only when it has changed (its size or its time), so a run that ended is parsed once, and
Claude Code's transcript is looked for only once the run has ended, and not again once the ledger keeps it (`Ref.transcript`).
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import shlex
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from debussy.kernel import dotenv
from debussy.kernel.work import Work
from debussy.session.local import StreamReader, Supervised, holding, skill_set
from debussy.session.places import PlaceKey, keyed
from debussy.session.runner import Events, Launch, LaunchError, Ref, Traits, at
from debussy.session.stream import Step, Summary, parse_stream
from debussy.session.trace import RunTrace
from debussy.session.views import Hook, Kit, McpServer

PLUGIN = "debussy"  # the plugin's name: a skill is `debussy:<name>` for Claude Code


TRAITS = Traits("claude", "Claude Code")  # it takes the id Debussy gives a session, and holds all a Kit declares


class ClaudeLocal:
    """`claude -p` runs on this machine. `logs`: where the run's files go; `claude`: the executable; `claude_dir`: Claude Code's own
    folder, the instance's (its login, its transcripts, the settings whose hooks its runs have): the runs get it as CLAUDE_CONFIG_DIR,
    made if missing; `work`: the environment a run gets, its launcher among it; `plugins`: where the plugin of an isolated agent's
    skills is assembled (default: `skills/plugins/` beside `logs`, the runtime's); `mcp`: where the config files of the MCP servers a kit gives are
    written (default: `mcp/` beside `logs`), `env_local`: the instance's `.env.local`, where the values of their variables are read at each
    launch and nowhere else (ADR 0097)."""

    def __init__(
        self,
        logs: Path | str,
        *,
        work: Work,
        claude: str = "claude",
        claude_dir: Path | str,
        permission_mode: str = "bypassPermissions",
        plugins: Path | str | None = None,
        mcp: Path | str | None = None,
        env_local: Path | str | None = None,
        roots: Mapping[str, Path] | None = None,
    ):
        self._logs = Path(logs)
        self._plugins = Path(plugins) if plugins is not None else self._logs.parent / "skills" / "plugins"
        self._mcp = Path(mcp) if mcp is not None else self._logs.parent / "mcp"
        self._env_local = Path(env_local) if env_local is not None else None
        self._roots = {k: os.path.abspath(v) for k, v in (roots or {}).items()}
        self._runs = Supervised(self._logs, work, self._roots)
        self._claude = claude
        self._claude_dir = Path(claude_dir)
        self._permission_mode = permission_mode

    def launch(self, launch: Launch) -> Ref:
        return self._run(launch, ["--session-id", launch.session])

    def send(self, session: str, launch: Launch) -> Ref:
        return self._run(launch, ["--resume", session])

    def ready(self, harness: str, runner: str = "") -> str:
        """Always ready: `debussy start` checks Claude Code in its preflight."""
        return ""

    def traits(self) -> Sequence[Traits]:
        return (TRAITS,)

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        alive = self._runs.alive(ref)
        summary, all_steps, trace = read_stream(self._runs.file(ref.run, "jsonl"))
        return Events(
            alive=alive,
            exit_code=self._runs.exit_code(ref.run),
            slept_s=self._runs.slept(ref.run),
            summary=summary,
            steps=all_steps[-steps:] if steps else (),
            transcript=None if alive else ref.transcript or self._transcript(ref.session),
            trace=trace,
        )

    def kill(self, ref: Ref) -> None:
        self._runs.stop(ref)

    def verbatim(self, ref: Ref) -> RunTrace | None:
        return read_whole(self._runs.file(ref.run, "jsonl"))

    def skills(self, ref: Ref) -> Sequence[str]:
        return read_skills(self._runs.file(ref.run, "jsonl"))

    def stream(self, run: str) -> Path:
        """The file a run's stream is written to: what a runner pushes to its Hub."""
        return self._runs.file(run, "jsonl")

    def _run(self, launch: Launch, which: list[str]) -> Ref:
        try:
            words = self._words(launch)
        except OSError as e:
            raise LaunchError(str(e)) from e
        args = [
            "-p",
            "--output-format",
            "stream-json",
            "--verbose",
            "--model",
            launch.model,
            "--permission-mode",
            self._permission_mode,
            *(["--effort", launch.effort] if launch.effort else []),
            *words,
            *which,
        ]
        self._claude_dir.mkdir(parents=True, exist_ok=True)
        pid = self._runs.start(launch, exe=self._claude, args=args, env=lambda work: {**work, "CLAUDE_CONFIG_DIR": str(self._claude_dir)})
        return Ref(launch.run, pid, launch.session, harness=TRAITS.harness)

    def _words(self, launch: Launch) -> list[str]:
        """What the launch adds to the command line: its kit in Claude Code's words, or, for a row of before the kit, the arguments its
        starter gave, as they are."""
        return self.translate(launch.kit) if launch.kit is not None else [*launch.args]

    def translate(self, kit: Kit) -> list[str]:
        """The kit in Claude Code's words: an agent definition (`--agents`, `--agent`) for what restricts it, with an empty prompt, and
        its instructions in `--append-system-prompt` (a definition's prompt would replace Claude Code's whole system prompt). Its tools
        are the definition's `tools`, which hold under `bypassPermissions`, where `--allowed-tools` holds nothing.

        A tool never had by its name (`WebFetch`) stays in the definition's `disallowedTools`. One never had for some of its uses
        (`Bash(rm *)`) goes to `--disallowedTools=` instead: in a definition, Claude Code takes such a pattern for the whole tool and
        removes Bash from the agent (measured: 25 tools, no Bash), where the option keeps it and denies the pattern.

        An isolated kit adds no setting source (the repository's skills and settings are not read), one `--settings` holding the hooks
        (the instance's, as its Claude folder's `settings.json` writes them, then the kit's: `joined`; nothing else of that file), a plugin
        of its skills, then each plugin installed whole at its pinned folder (never copied, and passed again at every run, a `--resume`
        included: measured) with the hook events of the stream, and the file of the repository's context. Each run, a resume as well, is
        given them again: a resumed session keeps none (ADR 0118; measured on Claude Code 2.1.339: both sources in one `--settings` all
        run, a refusal of either wins, an `allow` of the agent's lifts none of the instance's, and `--resume` with no `--settings` has no hook).

        A kit that says its MCP servers (`kit.mcp`, even none) passes a config file of them and `--strict-mcp-config`: the account's
        connectors are left out (measured). A restricted agent gains `mcp__<server>` for each server given of which it names no
        tool already: a restriction written tool by tool is never widened.

        At `--resume` the instructions are not applied (measured on Claude Code 2.1.332, a session born under `--append-system-prompt
        "Tu t'appelles Alma."`, resumed under "Bruno", with the option and with `-file`: it answers "Alma." both times): a resumed session
        keeps the system prompt of its birth, persona included. A `--resume` of an id never launched fails (exit 1, "No conversation found
        with session ID: …")."""
        never = tuple(t for t in kit.denied if "(" not in t) or None
        scoped = [f"--disallowedTools={t}" for t in kit.denied if "(" in t]
        tools = kit.tools
        if tools is not None and kit.mcp:
            named = {t.split("__")[1] for t in tools if t.startswith("mcp__") and t.count("__") > 1}
            tools = (*tools, *(f"mcp__{n}" for n in kit.mcp if n not in named))
        defined: dict[str, Any] = {
            key: list(value) if isinstance(value, tuple) else value
            for key, value in (
                ("tools", tools),
                ("disallowedTools", never),
                ("skills", kit.skills),
                ("model", kit.model),
                ("effort", kit.effort),
            )
            if value is not None and value != ""
        }
        args = list(scoped)
        if defined:
            agent = {"description": f"L'agent {kit.agent} de Debussy", "prompt": "", **defined}
            args += ["--agents", json.dumps({kit.agent: agent}, ensure_ascii=False), "--agent", kit.agent]
        if kit.mcp is not None:
            args += ["--mcp-config", str(self._servers(kit.mcp)), "--strict-mcp-config"]
        if kit.prompt():
            args += ["--append-system-prompt", kit.prompt()]
        if kit.isolated:
            args += ["--setting-sources", ""]
            if hooks := joined(self._hooks(), kit.hooks, lambda key: at(key, self._roots)):
                args += ["--settings", json.dumps({"hooks": hooks})]
            if kit.folders:
                args += ["--plugin-dir", str(self._plugin({n: at(f, self._roots) for n, f in kit.folders.items()}))]
            for folder in kit.plugins.values():
                args += ["--plugin-dir", at(folder, self._roots)]
            if kit.plugins:
                args += ["--include-hook-events"]  # a hook after an edit shows in the stream only then (measured)
            if kit.context:
                args += ["--append-system-prompt-file", str(self._context(kit.context))]
        return args

    def _servers(self, servers: dict[str, McpServer]) -> Path:
        """The config file of these servers, named by its content and written once (0600 in a 0700 folder: it holds the values of their
        variables, read now from `.env.local`; a variable it lacks is left out of its server). Never purged: it holds what `.env.local`
        does, already on disk."""
        found: dict[str, Any] = {}
        for name, server in servers.items():
            values = dotenv.values(self._env_local, server.env) if self._env_local is not None else {}
            found[name] = server.config(values)
        text = json.dumps({"mcpServers": found}, ensure_ascii=False, sort_keys=True)
        target = self._mcp / f"{hashlib.sha256(text.encode()).hexdigest()[:16]}.json"
        if not target.is_file():
            self._mcp.mkdir(parents=True, exist_ok=True, mode=0o700)
            self._mcp.chmod(0o700)
            tmp = target.with_suffix(f".{os.getpid()}.tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(text)
            tmp.replace(target)
        return target

    def _hooks(self) -> dict[str, object]:
        """The `hooks` of the instance's Claude settings, and nothing else of that file; empty when it is absent, unreadable or has none."""
        try:
            data = json.loads((self._claude_dir / "settings.json").read_text())
        except OSError, ValueError:
            return {}
        hooks = data.get("hooks") if isinstance(data, dict) else None
        return hooks if isinstance(hooks, dict) else {}

    def _plugin(self, folders: dict[str, str]) -> Path:
        """A plugin holding these skills alone: Claude Code wants them under `skills/`, beside its manifest."""
        manifest = json.dumps({"name": PLUGIN, "version": "1.0.0", "description": "The skills installed on an agent"})
        return skill_set(folders, self._plugins, under="skills", files={".claude-plugin/plugin.json": manifest})

    def _context(self, text: str) -> Path:
        """The file of the repository's context, in the adapter's own folder, named by what it says (written once)."""
        target = self._logs / "context" / f"{hashlib.sha256(text.encode()).hexdigest()[:16]}.md"
        if not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(text)
            tmp.replace(target)
        return target

    def _transcript(self, session: str) -> PlaceKey | None:
        hits = list((self._claude_dir / "projects").glob(f"*/{session}.jsonl"))
        return keyed(str(max(hits, key=lambda p: p.stat().st_mtime)), self._roots) if hits else None


def joined(instance: Mapping[str, Any], hooks: Sequence[Hook], locate: Callable[[str], str]) -> dict[str, Any]:
    """The `hooks` of a `--settings` for Claude Code: those of the instance first, as its settings write them, then one entry per hook of the
    kit under its event, its script's absolute path quoted. The order is for the reader: Claude Code runs them in parallel, and a refusal
    wins (ADR 0118)."""
    found: dict[str, Any] = {event: list(entries) for event, entries in instance.items() if isinstance(entries, list)}
    for hook in hooks:
        command = shlex.quote(locate(hook.command))
        found.setdefault(hook.event, []).append({"matcher": hook.matcher, "hooks": [{"type": "command", "command": command}]})
    return found


def read_stream(path: Path) -> tuple[Summary, tuple[Step, ...], RunTrace]:
    """What a run's stream-json says: its summary (the `result` event), its steps (what it said, which tools it called) and its trace
    (the tools with their outputs, the edits, the skills, how it was set up, how full its context was). Parsed again only when the
    file changed."""
    try:
        st = path.stat()
    except OSError:
        return Summary(), (), RunTrace()
    return _parsed(str(path), st.st_mtime_ns, st.st_size)


@functools.lru_cache(maxsize=256)
def _parsed(path: str, mtime_ns: int, size: int) -> tuple[Summary, tuple[Step, ...], RunTrace]:
    """The parse of one version of a stream (`mtime_ns` and `size` say which): what `read_stream` keeps."""
    try:
        lines = Path(path).read_text(errors="replace").splitlines()
    except OSError:
        return Summary(), (), RunTrace()
    summary, steps, trace = parse_stream(lines)
    return summary, tuple(steps), trace


def read_whole(path: Path) -> RunTrace | None:
    """What a run's stream says, every text in full: read again at each call, never kept (a stream weighs up to megabytes). None when
    the file is not there."""
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return None
    return parse_stream(lines, whole=True)[2]


def read_skills(path: Path) -> tuple[str, ...]:
    """The skills a run called, a name a call, from the lines of its stream that name the tool."""
    return tuple(c.skill for c in parse_stream(holding(path, '"Skill"'))[2].calls if c.skill)


READER = StreamReader(read_stream, read_whole, read_skills)

"""vibe: Mistral Vibe as a harness, the adapter of `AgentRunner` for `vibe -p` (ADR 0090, D2).

`vibe -p --prompt-file <run>.prompt --output streaming --output-dir <run>.out`, started detached and supervised by `local.py`
(a run's process, its files, whether it is alive, its exit code, its stop: what Claude Code's adapter does the same).

  launch(l)          a new Vibe session: it gives its own id, read from the first event of its stream (`Events.native`)
  send(native, l)    a new run of an existing session (`--resume <native>`; Vibe refuses `--model` and `--thinking` there)
  observe(ref, n)    where the run stands: alive, exit code, its cost and what it said (`vibe_stream.parse_vibe` on the stream and on the
                     `export.json` Vibe writes at every exit), its last `n` steps, and once it has ended, the folder of its session's journal
  kill(ref)          SIGTERM the run's process group (Vibe stops the same way as at its time limit: it writes its export and exits)

The Kit (`Launch.kit`, in no harness's words) is translated by `translate`, per the table of `docs/research/vibe-harnais.md` and the ADR:
the tools by `--enabled-tools` and `--disabled-tools` in Vibe's names; the instructions, the repository's context file and the skills in
a profile `<vibe_dir>/agents/debussy-<agent>-<digest>.toml` chosen by `--agent` (its `instructions` are added to Vibe's own: `--system-prompt-file`
would replace them); the model and the effort (`--model`, `--thinking`) at birth only. What is not held: a denial by pattern (`Bash(rm *)`:
a profile only narrows a tool's permission, it keeps no deny list), and the `CLAUDE.md` of a repository for an agent that is not isolated. The kit's `mcp` is ignored (ADR 0097, D8): Vibe's servers are
its own, and its state is `non lu`.

A launch needs the key in `<vibe_dir>/.env`: with none, Vibe would look in the macOS keychain, where a key of the developer's could be. A
run's environment is the work's (`kernel.work`), without `MISTRAL_API_KEY` of the shell and every `VIBE_*` variable, plus `VIBE_HOME`
(`<vibe_dir>`: never `~/.vibe`), its run token (DEBUSSY_TOKEN). Skills: Vibe also reads `~/.agents/skills`, which `VIBE_HOME` does not
move; a clean HOME would take the agent's git identity and `gh` login with it, so the profile's `enabled_skills` filters instead (a list
that is empty enables all: an agent with no skill is given a name no skill has).

At `--resume` whether the profile of the birth stays or the new `--agent` applies is not measured (no key in `<vibe_dir>/.env`): it
is held as Claude Code's, the birth's instructions remaining.

The run's files are <logs>/<run>.prompt, .jsonl for the stream, .err for stderr, .rc for the exit code, .out/ for Vibe's export and journal."""

from __future__ import annotations

import functools
import hashlib
import json
import os
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from debussy.kernel import dotenv
from debussy.kernel.work import Work
from debussy.session.local import Supervised, holding, skill_set
from debussy.session.places import PlaceKey, keyed
from debussy.session.runner import Events, Launch, LaunchError, Ref, Traits, at
from debussy.session.stream import Step, Summary
from debussy.session.trace import RunTrace
from debussy.session.vibe_stream import parse_vibe
from debussy.session.views import Kit

KEY = "MISTRAL_API_KEY"
INSTRUCTIONS_MAX = 65_536
NO_SKILL = "debussy:none"  # a skill name no skill has: `enabled_skills` with an empty list enables all of them
# Claude Code's tools in Vibe's names (ADR 0090, D4); a tool with no twin is left out (never given, and never denied).
TOOLS = {
    "Bash": "bash",
    "Read": "read_file",
    "Write": "write_file",
    "Edit": "edit",
    "MultiEdit": "edit",
    "Glob": "grep",
    "Grep": "grep",
    "WebFetch": "web_fetch",
    "WebSearch": "web_search",
    "Task": "task",
    "Agent": "task",
    "Skill": "skill",
    "TodoWrite": "todo",
}


TRAITS = Traits(
    "vibe",
    "Mistral Vibe",
    own_id=True,
    models=False,  # its models are its own aliases: the instance's default, a Claude alias, is never given to it
    unheld=(
        "pattern",
        "connector",
        "hook",
        "relief",
        "plugin",
    ),  # no deny list, `mcp`, `hooks` and `plugins` of the kit ignored, no context fill read (D7, ADR 0118)
)


class VibeLocal:
    """`vibe -p` runs on this machine. `logs`: where the run's files go; `vibe`: the executable; `vibe_dir`: Vibe's own folder, the
    instance's (its key in `.env`, its profiles, its session logs): the runs get it as VIBE_HOME; `work`: the environment a run gets."""

    def __init__(self, logs: Path | str, *, work: Work, vibe: str = "vibe", vibe_dir: Path | str, roots: Mapping[str, Path] | None = None):
        self._logs = Path(logs)
        self._roots = {k: os.path.abspath(v) for k, v in (roots or {}).items()}
        self._runs = Supervised(self._logs, work, self._roots)
        self._vibe = vibe
        self._home = Path(vibe_dir)

    def launch(self, launch: Launch) -> Ref:
        return self._run(launch, resume=False, native="")

    def send(self, session: str, launch: Launch) -> Ref:
        return self._run(launch, resume=True, native=session)

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        alive = self._runs.alive(ref)
        summary, all_steps, trace, native = read_run(self._runs.file(ref.run, "jsonl"), self._runs.file(ref.run, "out") / "export.json")
        native = native or ref.native
        return Events(
            alive=alive,
            exit_code=self._runs.exit_code(ref.run),
            summary=summary,
            steps=all_steps[-steps:] if steps else (),
            transcript=None if alive else ref.transcript or self._transcript(native),
            trace=trace,
            native=native,
        )

    def kill(self, ref: Ref) -> None:
        self._runs.stop(ref)

    def verbatim(self, ref: Ref) -> RunTrace | None:
        stream = self._runs.file(ref.run, "jsonl")
        return read_whole_run(stream, self._runs.file(ref.run, "out") / "export.json")

    def skills(self, ref: Ref) -> Sequence[str]:
        lines = holding(self._runs.file(ref.run, "jsonl"), '"skill"')  # its tool, as Vibe names it
        return tuple(c.skill for c in parse_vibe(lines, None).trace.calls if c.skill)

    def _run(self, launch: Launch, *, resume: bool, native: str) -> Ref:
        if why := self.ready(TRAITS.harness):
            raise LaunchError(why)
        exe = shutil.which(self._vibe)
        assert exe is not None
        try:
            args = self.translate(launch, resume=resume, native=native)
            self._home.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise LaunchError(str(e)) from e
        pid = self._runs.start(launch, exe=exe, args=args, env=self._env)
        return Ref(launch.run, pid, launch.session, harness=TRAITS.harness, native=native)

    def _env(self, work: dict[str, str]) -> dict[str, str]:
        """The work's environment as Vibe gets it: neither the shell's key nor any `VIBE_*` of it, and the instance's folder as its home."""
        return {**{k: v for k, v in work.items() if k != KEY and not k.startswith("VIBE_")}, "VIBE_HOME": str(self._home)}

    def ready(self, harness: str, runner: str = "") -> str:
        """Why Vibe cannot launch, or "": no executable, or no key in `<vibe_dir>/.env` (with none, Vibe would look in the macOS keychain).
        The words are the Director's and never name the key; a launch refused says them too."""
        if shutil.which(self._vibe) is None:
            return "vibe introuvable sur cette machine (DEBUSSY_VIBE)."
        if not self._has_key():
            return "Mistral Vibe n'est pas connecté : sa clé manque."
        return ""

    def traits(self) -> Sequence[Traits]:
        return (TRAITS,)

    def _has_key(self) -> bool:
        return bool(dotenv.read(self._home / ".env", KEY))

    def translate(self, launch: Launch, *, resume: bool = False, native: str = "") -> list[str]:
        """The whole of what follows `vibe` on the command line: the run's flags, and the launch's kit in Vibe's words. Writes the files
        the kit needs under `<vibe_dir>` (its profile, its skills), kept by what they hold."""
        args = [
            "-p",
            "--prompt-file",
            str(self._runs.file(launch.run, "prompt")),
            "--output",
            "streaming",
            "--output-dir",
            str(self._runs.file(launch.run, "out")),
            "--auto-approve",
        ]
        kit = launch.kit
        if resume:
            args += ["--resume", native]
        effort = launch.effort or (kit.effort if kit else "")
        if not resume:  # Vibe refuses both on a resume: they hold from the birth of the session
            args += ["--model", kit.model] if kit and kit.model else []
            args += ["--thinking", effort] if effort else []
        if kit is None or not kit.isolated:  # an isolated agent does not read the repository's `.vibe` (skills, hooks, servers, config)
            args.append("--trust")
        if kit is None:
            return args
        if kit.tools is not None:
            args += _each("--enabled-tools", _vibe_tools(kit.tools) or ["none"])
        args += _each("--disabled-tools", _vibe_tools(t for t in kit.denied if "(" not in t))
        if name := self._profile(kit):
            args += ["--agent", name]
        return args

    def _profile(self, kit: Kit) -> str:
        """The profile of the kit's instructions and skills, written once for what it holds; its name, or "" when the kit has neither."""
        instructions = kit.prompt()
        if kit.isolated and kit.context:  # Vibe reads no CLAUDE.md: the repository's context goes in as instructions
            instructions = f"{instructions}\n\n{kit.context}" if instructions else kit.context
        if len(instructions) > INSTRUCTIONS_MAX:
            raise LaunchError(f"instructions trop longues pour Vibe : {len(instructions)} > {INSTRUCTIONS_MAX}")
        names = list(kit.folders) if kit.isolated else list(kit.skills) if kit.skills is not None else None
        if not instructions and names is None and not kit.isolated:
            return ""
        profile: dict[str, Any] = {"display_name": kit.agent, "description": f"L'agent {kit.agent} de Debussy"}
        if instructions:
            profile["instructions"] = instructions
        if kit.isolated and kit.folders:
            profile["skill_paths"] = [str(skill_set({n: at(f, self._roots) for n, f in kit.folders.items()}, self._home / "skill-sets"))]
        if names is not None or kit.isolated:
            profile["enabled_skills"] = names or [NO_SKILL]
        text = _toml(profile)
        slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in kit.agent) or "agent"
        name = f"debussy-{slug}-{hashlib.sha256(text.encode()).hexdigest()[:8]}"
        target = self._home / "agents" / f"{name}.toml"
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(".tmp")
            tmp.write_text(text)
            tmp.replace(target)
        return name

    def _transcript(self, native: str) -> PlaceKey | None:
        """The folder of the session's journal in Vibe's own logs, once the run has ended."""
        folder = self._home / "logs" / "session" / "unified" / native
        return keyed(str(folder), self._roots) if native and folder.is_dir() else None


def _vibe_tools(names: Any) -> list[str]:
    """Claude Code's tool names in Vibe's, each once, in order; a name with no twin is left out."""
    found: list[str] = []
    for n in names:
        if (t := TOOLS.get(n)) is not None and t not in found:
            found.append(t)
    return found


def _each(flag: str, values: list[str]) -> list[str]:
    return [x for v in values for x in (flag, v)]


def _toml(profile: dict[str, Any]) -> str:
    """A flat profile as TOML: strings and lists of strings (a basic string is JSON's, but for DEL, which TOML wants escaped)."""

    def string(s: str) -> str:
        return json.dumps(s, ensure_ascii=False).replace("\x7f", "\\u007f")

    return "".join(
        f"{k} = [{', '.join(string(x) for x in v)}]\n" if isinstance(v, list) else f"{k} = {string(v)}\n" for k, v in profile.items()
    )


def read_run(stream: Path, export: Path) -> tuple[Summary, tuple[Step, ...], RunTrace, str]:
    """What a run's stream and export say: its summary, its steps, its trace and the native id of its session. Parsed again only when
    one of the two files changed."""
    return _parsed(str(stream), _stamp(stream), str(export), _stamp(export))


def _stamp(path: Path) -> tuple[int, int]:
    try:
        st = path.stat()
    except OSError:
        return (0, 0)
    return (st.st_mtime_ns, st.st_size)


@functools.lru_cache(maxsize=256)
def _parsed(stream: str, _s: tuple[int, int], export: str, _e: tuple[int, int]) -> tuple[Summary, tuple[Step, ...], RunTrace, str]:
    """The parse of one version of the two files (`_s` and `_e` say which): what `read_run` keeps."""
    try:
        lines = Path(stream).read_text(errors="replace").splitlines()
    except OSError:
        lines = []
    try:
        given = json.loads(Path(export).read_text())
    except OSError, ValueError:
        given = None
    read = parse_vibe(lines, given if isinstance(given, dict) else None)
    return read.summary, read.steps, read.trace, read.native


def read_whole_run(stream: Path, export: Path) -> RunTrace | None:
    """What a run's stream and export say, every text in full: read again at each call, never kept. None when the stream is not there."""
    try:
        lines = stream.read_text(errors="replace").splitlines()
    except OSError:
        return None
    try:
        given = json.loads(export.read_text())
    except OSError, ValueError:
        given = None
    return parse_vibe(lines, given if isinstance(given, dict) else None, whole=True).trace

"""vibe: Mistral Vibe as a harness, the adapter of `AgentRunner` for `vibe -p` (ADR 0090, D2).

`vibe -p --prompt-file <run>.prompt --output streaming --output-dir <run>.out`, started detached by the small supervisor (`_supervise.py`).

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
(`<vibe_dir>`: never `~/.vibe`), DEBUSSY_SESSION_ID and DEBUSSY_RUN_ID. Skills: Vibe also reads `~/.agents/skills`, which `VIBE_HOME` does not
move; a clean HOME would take the agent's git identity and `gh` login with it, so the profile's `enabled_skills` filters instead (a list
that is empty enables all: an agent with no skill is given a name no skill has).

At `--resume` whether the profile of the birth stays or the new `--agent` applies is not measured (no key in `<vibe_dir>/.env`): it
is held as Claude Code's, the birth's instructions remaining.

The run's files are <logs>/<run>.prompt, .jsonl for the stream, .err for stderr, .rc for the exit code, .out/ for Vibe's export and journal."""

from __future__ import annotations

import contextlib
import functools
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from debussy.kernel import dotenv
from debussy.kernel.work import Work
from debussy.session._supervise import SUPERVISOR
from debussy.session._supervise import alive as process_alive
from debussy.session.places import PlaceKey, keyed
from debussy.session.runner import Events, Launch, LaunchError, Ref, at
from debussy.session.stream import Step, Summary
from debussy.session.trace import RunTrace
from debussy.session.vibe_stream import parse_vibe
from debussy.session.views import Kit

KEY = "MISTRAL_API_KEY"
INSTRUCTIONS_MAX = 65_536  # what a Vibe profile's `instructions` may hold
NO_SKILL = "debussy:none"  # a skill name no skill has: `enabled_skills` with an empty list enables all of them
SKIPPED = {"node_modules"}  # and every hidden folder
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


class VibeLocal:
    """`vibe -p` runs on this machine. `logs`: where the run's files go; `vibe`: the executable; `vibe_dir`: Vibe's own folder, the
    instance's (its key in `.env`, its profiles, its session logs): the runs get it as VIBE_HOME; `work`: the environment a run gets."""

    def __init__(self, logs: Path | str, *, work: Work, vibe: str = "vibe", vibe_dir: Path | str, roots: Mapping[str, Path] | None = None):
        self._roots = {k: os.path.abspath(v) for k, v in (roots or {}).items()}
        self._logs = Path(logs)
        self._work = work
        self._vibe = vibe
        self._home = Path(vibe_dir)
        self._procs: dict[str, subprocess.Popen[bytes]] = {}

    def launch(self, launch: Launch) -> Ref:
        return self._run(launch, resume=False, native="")

    def send(self, session: str, launch: Launch) -> Ref:
        return self._run(launch, resume=True, native=session)

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        proc = self._procs.get(ref.run)
        alive = proc.poll() is None if proc is not None else process_alive(ref.pid)
        summary, all_steps, trace, native = read_run(self._logs / f"{ref.run}.jsonl", self._logs / f"{ref.run}.out" / "export.json")
        native = native or ref.native
        return Events(
            alive=alive,
            exit_code=self._exit_code(ref.run),
            summary=summary,
            steps=all_steps[-steps:] if steps else (),
            transcript=None if alive else ref.transcript or self._transcript(native),
            trace=trace,
            native=native,
        )

    def kill(self, ref: Ref) -> None:
        if ref.pid:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(ref.pid, signal.SIGTERM)

    # --------------------------------------------------------------- internal

    def _run(self, launch: Launch, *, resume: bool, native: str) -> Ref:
        if why := self.ready("vibe"):
            raise LaunchError(why)
        exe = shutil.which(self._vibe)
        assert exe is not None
        self._logs.mkdir(parents=True, exist_ok=True)
        (self._logs / f"{launch.run}.rc").unlink(missing_ok=True)
        try:
            args = self.translate(launch, resume=resume, native=native)
            self._home.mkdir(parents=True, exist_ok=True)
            (self._logs / f"{launch.run}.prompt").write_text(launch.text(lambda k: at(k, self._roots)))
        except OSError as e:
            raise LaunchError(str(e)) from e
        cfg: dict[str, Any] = {
            "exe": exe,
            "cwd": at(launch.cwd, self._roots),
            "prompt": str(self._logs / f"{launch.run}.prompt"),
            "out": str(self._logs / f"{launch.run}.jsonl"),
            "err": str(self._logs / f"{launch.run}.err"),
            "rc": str(self._logs / f"{launch.run}.rc"),
            "args": args,
        }
        try:
            env = {
                **{k: v for k, v in self._work.env(os.environ).items() if k != KEY and not k.startswith("VIBE_")},
                "VIBE_HOME": str(self._home),
                "DEBUSSY_SESSION_ID": launch.session,
                "DEBUSSY_RUN_ID": launch.run,
                "DEBUSSY_TOKEN": launch.token,
            }
            proc = subprocess.Popen(
                [sys.executable, str(SUPERVISOR), json.dumps(cfg)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
                start_new_session=True,
                close_fds=True,
            )
        except OSError as e:
            raise LaunchError(str(e)) from e
        self._procs[launch.run] = proc
        return Ref(launch.run, proc.pid, launch.session, harness="vibe", native=native)

    def ready(self, harness: str) -> str:
        """Why Vibe cannot launch, or "": no executable, or no key in `<vibe_dir>/.env` (with none, Vibe would look in the macOS keychain).
        The words are the Director's and never name the key; a launch refused says them too."""
        if shutil.which(self._vibe) is None:
            return "vibe introuvable sur cette machine (DEBUSSY_VIBE)."
        if not self._has_key():
            return "Mistral Vibe n'est pas connecté : sa clé manque."
        return ""

    def _has_key(self) -> bool:
        return bool(dotenv.read(self._home / ".env", KEY))

    def translate(self, launch: Launch, *, resume: bool = False, native: str = "") -> list[str]:
        """The whole of what follows `vibe` on the command line: the run's flags, and the launch's kit in Vibe's words. Writes the files
        the kit needs under `<vibe_dir>` (its profile, its skills), kept by what they hold."""
        logs = self._logs
        args = [
            "-p",
            "--prompt-file",
            str(logs / f"{launch.run}.prompt"),
            "--output",
            "streaming",
            "--output-dir",
            str(logs / f"{launch.run}.out"),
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
            profile["skill_paths"] = [str(self._skills({n: Path(at(f, self._roots)) for n, f in kit.folders.items()}))]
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

    def _skills(self, folders: dict[str, Path]) -> Path:
        """A folder holding these skills alone, a subfolder each, kept by what it holds (a session started later finds the same one)."""
        digest = hashlib.sha256()
        for name, folder in sorted(folders.items()):
            for p in sorted(folder.rglob("*")):
                if p.is_file() and not _hidden(p.relative_to(folder)):
                    digest.update(f"{name}/{p.relative_to(folder).as_posix()}".encode() + p.read_bytes())
        target = self._home / "skill-sets" / digest.hexdigest()[:16]
        if not target.is_dir():
            building = target.with_suffix(".building")
            shutil.rmtree(building, ignore_errors=True)
            for name, folder in folders.items():
                shutil.copytree(folder, building / name, ignore=shutil.ignore_patterns(*SKIPPED, ".*"))
            building.mkdir(parents=True, exist_ok=True)
            building.rename(target)
        return target

    def _exit_code(self, run: str) -> int | None:
        try:
            return int((self._logs / f"{run}.rc").read_text().strip())
        except OSError, ValueError:
            return None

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


def _hidden(rel: Path) -> bool:
    return bool(SKIPPED & set(rel.parts)) or any(x.startswith(".") for x in rel.parts)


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

"""bin/debussy: the agents' command line, built with typer (ADR 0011). One `typer.Typer()` per noun, mounted on the root app;
the grammar is `debussy <noun> <verb> [--option value]`, the identifiers are options (`--id`), never positionals.

  agent spawn --role R [--model M] [--effort E] [--cwd D] [--budget USD] [--tools L] [--resume ID] [--thread T] [--item I]…
              [--release R] [--dept D] [--cloud] [--force] [--force-unknown] (--prompt-file F | PROMPT…)
  agent ps [-a] [--workers] · agent tell --id ID MESSAGE… · agent logs --id ID · agent stop --id ID · agent wait --id ID [--timeout S]

The work is `guildery.service.sessions.Sessions`, the same as `bin/guildery`'s; this module only parses and prints. The exit codes
are the control plane's: 0 done, 1 not found / did not start, 2 invalid, 3 refused (the caller waits), 4 busy; typer's usage errors
are 2. The one guard is a supervisor's: `agent spawn` and `stop` are 3 for a tm-*, boardmaster or dispatch-* caller (`_guard`); the
permissions of ADR 0011 D5-D7 are a later step.

`main(argv, home=…)` is the entry `bin/lib/pyrun` calls; `sessions` is the service, for a test.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Callable, Iterable, Mapping, Optional, Sequence, TextIO

import pydantic
import typer

from guildery.service.agent_ops import Tell
from guildery.service.sessions import EFFORTS, SessionError, Sessions
from guildery.service.switches import supervisor_refusal

from .guildery import _HEADER, _refresh_quota

app = typer.Typer(name="debussy", help="The Guildery's agents' command line.", no_args_is_help=True, add_completion=False,
                  context_settings={"help_option_names": ["-h", "--help"]})
agent = typer.Typer(help="Agent sessions: start one and talk to it.", no_args_is_help=True)
app.add_typer(agent, name="agent")


@dataclass
class Ctx:
    """What a command needs, built once per call: the tree, the environment, the streams, and the `Sessions` (made on first use)."""
    home: Path
    environ: dict
    out: TextIO
    err: TextIO
    sessions: Optional[Sessions] = None
    ancestors: Optional[Callable[[], Iterable[str]]] = None   # the caller's ancestor session ids; a test's, else /proc

    def svc(self) -> Sessions:
        if self.sessions is None:
            self.sessions = Sessions.for_tree(self.home, self.environ, warn=lambda text: print(text, file=self.err))
        return self.sessions


def _ctx(ctx: typer.Context) -> Ctx:
    return ctx.obj


# The `agent` verbs no supervisor's session calls (exit 3, as `bin/guildery`'s: switches.NOT_A_SUPERVISOR_S): a later verb that
# must be as closed to a supervisor is listed here, nowhere else.
NOT_A_SUPERVISOR_S = ("spawn", "stop")


@agent.callback()
def _guard(ctx: typer.Context) -> None:
    """Before any `agent` verb runs: refuse a supervisor's session (tm-*, boardmaster, dispatch-*) the verbs it must go around
    `bin/guildery supervise` for."""
    c, verb = _ctx(ctx), ctx.invoked_subcommand
    if verb in NOT_A_SUPERVISOR_S:
        why = supervisor_refusal(verb, [], c.home, c.environ, command=f"debussy agent {verb}", guarded=NOT_A_SUPERVISOR_S,
                                 ancestors=c.ancestors)
        if why:
            raise SessionError(why, 3)


Id = Annotated[str, typer.Option("--id", help="The session's id (or a prefix of it).")]


# ------------------------------------------------------------------ agent

@agent.command()
def spawn(
    ctx: typer.Context,
    prompt: Annotated[Optional[list[str]], typer.Argument(help="The prompt (words joined); or --prompt-file.")] = None,
    role: Annotated[str, typer.Option("--role", help="The role to start.")] = "",
    prompt_file: Annotated[Optional[Path], typer.Option("--prompt-file", help="Read the prompt from this file.")] = None,
    model: Annotated[str, typer.Option(help="AIR model role: scout|default|slow (default: the role's policy).")] = "",
    effort: Annotated[str, typer.Option(help=f"Claude Code's --effort: {'|'.join(EFFORTS)}.")] = "",
    cwd: Annotated[str, typer.Option(help="Working directory (default: the Guildery's home).")] = "",
    budget: Annotated[Optional[float], typer.Option(help="Per-session cap in USD (Claude Code's --max-budget-usd).")] = None,
    alert_usd: Annotated[Optional[float], typer.Option("--alert-usd", help="Past this, alert the governor once; never stops it.")] = None,
    tools: Annotated[Optional[str], typer.Option(help='The tools it may use, comma-separated ("read,write"; "": none).')] = None,
    resume: Annotated[str, typer.Option(help="Continue this session in place instead of starting one.")] = "",
    thread: Annotated[str, typer.Option(help="The bridge thread it works for.")] = "",
    item: Annotated[Optional[list[str]], typer.Option("--item", help="A work item it carries (repeatable).")] = None,
    release: Annotated[str, typer.Option(help="The release it works for.")] = "",
    dept: Annotated[str, typer.Option(help="The department it works for.")] = "",
    cloud: Annotated[bool, typer.Option("--cloud", help="A builder in Claude Code's cloud.")] = False,
    force: Annotated[bool, typer.Option("--force", help="Spawn even ahead of weekly pace; never lifts a PAUSE or NO_BUILD.")] = False,
    force_unknown: Annotated[bool, typer.Option("--force-unknown", help="Spawn even when the quota is unknown.")] = False,
) -> None:
    """Start a session of ROLE on a prompt and print its id."""
    c = _ctx(ctx)
    if not role or role.startswith("-"):
        raise typer.BadParameter("required, and must not start with '-'", param_hint="--role")
    if effort and effort not in EFFORTS:
        raise typer.BadParameter(f"{effort}: one of {'|'.join(EFFORTS)}", param_hint="--effort")
    if prompt_file is not None:
        try:
            text = prompt_file.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise SessionError(f"{prompt_file}: {e.strerror}", 1) from None
    else:
        text = " ".join(prompt or [])
    items = tuple(item or ())
    svc = c.svc()
    if resume:
        resume = svc.output(resume, steps=0, settle=False).session.id
    _refresh_quota(c.home, c.environ)
    s = svc.open(role, text, cwd=cwd, model=model, effort=effort, budget_usd=budget, alert_usd=alert_usd, tools=tools, thread=thread,
                 items=items, release=release.removeprefix("release/"), dept=dept, resume=resume, force=force,
                 force_unknown=force_unknown, cloud=cloud, replay=_replay(locals()))
    c.out.write(s.id + "\n")


def _replay(o: Mapping) -> tuple[str, ...]:
    """The words a queued start is replayed with. `bin/spawn-drain` still replays through `bin/guildery spawn`, so they are that
    command's words until the drain speaks debussy (ADR 0011 plan, step 3)."""
    w: list[str] = []
    for flag, key in (("--model", "model"), ("--effort", "effort"), ("--budget", "budget"), ("--tools", "tools"),
                      ("--alert-usd", "alert_usd"), ("--thread", "thread"), ("--dept", "dept")):
        if o[key] not in ("", None):
            w += [flag, str(o[key])]
    if o["cwd"]:
        w += ["--cwd", o["cwd"] if o["cwd"].startswith("/") else f"{os.getcwd()}/{o['cwd']}"]
    if o["resume"]:
        w += ["--resume", o["resume"]]
    if o["release"]:
        w += ["--release", o["release"]]
    for i in o["items"]:
        w += ["--item", i]
    w += [f for f, k in (("--cloud", "cloud"), ("--force-unknown", "force_unknown")) if o[k]]
    return tuple(w)


@agent.command()
def ps(
    ctx: typer.Context,
    every: Annotated[bool, typer.Option("-a", "--all", help="Every session, not only the running ones.")] = False,
    workers: Annotated[bool, typer.Option("--workers", help="Chantiers only.")] = False,
) -> None:
    """List the sessions."""
    c = _ctx(ctx)
    c.out.write(_HEADER % ("ID", "ROLE", "STATUS", "MODEL", "COST", "STARTED", "SCOPE", "TITLE") + "\n")
    for line in c.svc().ps(every=every, workers=workers):
        c.out.write(line + "\n")


@agent.command()
def tell(
    ctx: typer.Context,
    message: Annotated[list[str], typer.Argument(help="What to say (words joined).")],
    id: Id,
) -> None:
    """Say something to a session: delivered to the run that goes, or resumes the session."""
    c = _ctx(ctx)
    req = Tell(id=id, message=" ".join(message))
    t = c.svc().tell(req.id, req.message)
    c.out.write(f"{t.outcome} {t.run if t.outcome == 'resumed' else t.session}\n")


@agent.command()
def logs(ctx: typer.Context, id: Id) -> None:
    """A session's record (JSON) and the tail of its stderr."""
    c = _ctx(ctx)
    svc = c.svc()
    o = svc.output(id, steps=0, settle=False)
    c.out.write(json.dumps(o.session.raw, indent=2, ensure_ascii=False) + "\n")
    tail = svc.control.stderr_tail(o.session.id)
    if tail:
        c.out.write("--- stderr\n" + tail + "\n")


@agent.command()
def stop(ctx: typer.Context, id: Id) -> None:
    """Stop a session."""
    c = _ctx(ctx)
    c.out.write(f"stopped {c.svc().stop(id).id}\n")


@agent.command()
def wait(
    ctx: typer.Context, id: Id,
    timeout: Annotated[Optional[float], typer.Option(help="Seconds to wait at most (default: until it ends).")] = None,
) -> None:
    """Wait until a session ends, then print its status and result."""
    c = _ctx(ctx)
    s = c.svc().wait(id, timeout_s=timeout)
    c.out.write(f"{s.status} {s.id}\n")
    if s.result:
        c.out.write(s.result.rstrip("\n") + "\n")


# ------------------------------------------------------------------ entry

def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, sessions: Sessions | None = None,
         ancestors: Callable[[], Iterable[str]] | None = None) -> int:
    """Run `debussy` on `argv` and return its exit code (the control plane's, see the module doc)."""
    out, err = out or sys.stdout, err or sys.stderr
    obj = Ctx(Path(home), dict(os.environ if environ is None else environ), out, err, sessions, ancestors)
    argv = list(argv) or ["--help"]   # a bare `debussy` is the help (click's no_args_is_help exits 2)
    try:
        # typer prints its help and usage errors on click's streams: point them at ours for the call.
        with _streams(out, err):
            app(argv, prog_name="debussy", standalone_mode=False, obj=obj)
        return 0
    except SessionError as e:
        err.write(f"{e.reason}\n")
        return e.code
    except pydantic.ValidationError as e:   # a typed operation's rules (service/agent_ops.py), one place for every verb
        err.write("".join(f"{'.'.join(map(str, x['loc'])) or 'request'}: {x['msg'].removeprefix('Value error, ')}\n" for x in e.errors()))
        return 2
    except typer.Exit as e:
        return e.exit_code
    except typer.Abort:
        return 1
    except Exception as e:   # a usage error: typer's own or click's (vendored by typer since 0.28), both carry these two
        if hasattr(e, "format_message") and isinstance(getattr(e, "exit_code", None), int):
            err.write(f"{e.format_message()}\n")
            return e.exit_code
        raise


class _streams:
    """Click echoes to `sys.stdout` / `sys.stderr` when it prints help and errors: they are ours while the call runs."""
    def __init__(self, out: TextIO, err: TextIO):
        self.out, self.err = out, err

    def __enter__(self):
        self.saved = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = self.out, self.err

    def __exit__(self, *exc):
        sys.stdout, sys.stderr = self.saved

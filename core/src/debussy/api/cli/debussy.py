"""debussy: the CLI. Noun-verb grammar; the identifiers are options, never positionals; today one noun, `session`.

    debussy session tell --name N [--cwd D] [--model M] [--effort E] [--thread T] [--create] [--fresh] (--prompt-file F | TEXT…)
        say TEXT to a session: it starts (a new name, with a start option or --create), resumes (idle), is queued behind a
        running run, or is held by a soft gate. Prints `<outcome> <name> <run n>`; held is exit 0, the pass delivers it.
    debussy session show [--name N] [--steps N] [--wait S] [--runs] [--json]
        a session: its owner, thread, runs, messages, latest steps; without --name, the declared one (like whoami)
    debussy session list [-a] [--status S] [--thread T] [--limit N] [--json]
        the open sessions, newest first (-a: closed ones too), then the capacity
    debussy session stop --name N [--reason R]
        kill the live run: the session stays and `tell` resumes it; a reason also closes it, and frees its name
    debussy session sweep                                      the engine's pass
    debussy start [--dev] [--build] [--no-console] [--init-only] [--gateway-port P] [--console-port P]
        one command for everything: create the ledger and apply its migrations, install and build the console when needed, start
        the gateway and the console, wait until both answer, run until Ctrl-C, then stop them. --init-only stops after the ledger.
    debussy whoami                                             the declared session (DEBUSSY_SESSION_ID); 3 when none

`--name` also answers to `--id`: a name, a uuid, or a unique prefix of four characters or more.
Exit codes: 0 done (a held message too), 1 not found or not allowed to start, 2 invalid (a bad option, a rejected request),
3 refused by a hard gate. `--json` prints the view as JSON. The caller is derived, never claimed: inside a session
(DEBUSSY_SESSION_ID) it is that session, else the director."""
from __future__ import annotations

import functools
import os
from dataclasses import replace
from pathlib import Path
from typing import Annotated, Callable, Optional

import pydantic
import typer
from pydantic import BaseModel

from debussy.domain.session import SESSION_STATUSES, Caller
from debussy.repository.settings import Settings
from debussy.service import build, stack
from debussy.service.session_ops import Start, Stop, Tell
from debussy.service.sessions import SessionError, Sessions

app = typer.Typer(name="debussy", help="debussy: sessions.", no_args_is_help=True, add_completion=False,
                  context_settings={"help_option_names": ["-h", "--help"]})
session = typer.Typer(help="Sessions: tell one (it starts, resumes or queues as needed), read it, list them, stop one.", no_args_is_help=True)
app.add_typer(session, name="session")

_factory: Callable[[], Sessions] = build.sessions   # tests replace it
_settings: Callable[[], Settings] = Settings.from_env
_stack: Callable[[Settings], stack.Stack] = lambda s: stack.Stack(s.logs, say=typer.echo)

Name = Annotated[str, typer.Option("--name", "--id", help="A session: its name, its uuid, or a unique prefix of 4+ characters.")]
Json = Annotated[bool, typer.Option("--json", help="As JSON.")]


def declared(env: Optional[dict] = None) -> str:
    env = os.environ if env is None else env
    return env.get("DEBUSSY_SESSION_ID", "")


def caller_of(sessions: Sessions, env: Optional[dict] = None) -> Caller:
    if sid := declared(env):
        try:
            return Caller("session", session=sessions.get(sid).session.name)
        except SessionError:
            pass
    return Caller("director")


def guarded(fn):
    """One exit-code mapping for every verb: a SessionError carries its own, a rejected request is 2."""
    @functools.wraps(fn)
    def wrapper(*a, **k):
        try:
            return fn(*a, **k)
        except SessionError as e:
            typer.echo(f"{e.code}: {e.why}", err=True)
            raise typer.Exit(e.exit)
        except pydantic.ValidationError as e:
            typer.echo("".join(f"{'.'.join(map(str, x['loc'])) or 'request'}: {x['msg']}\n" for x in e.errors()), err=True, nl=False)
            raise typer.Exit(2)
    return wrapper


def _print(out: BaseModel, as_json: bool, text: Callable[[BaseModel], str]) -> None:
    typer.echo(out.model_dump_json(indent=2) if as_json else text(out))


@session.command()
@guarded
def tell(
    text: Annotated[Optional[list[str]], typer.Argument(help="What to say (words joined); or --prompt-file.")] = None,
    name: Name = "",
    prompt_file: Annotated[Optional[Path], typer.Option("--prompt-file", help="Read what to say from this file.")] = None,
    cwd: Annotated[str, typer.Option(help="START: the working directory (a new name only).")] = "",
    model: Annotated[str, typer.Option(help="START: the model (a new name only).")] = "",
    effort: Annotated[str, typer.Option(help="START: the effort (low, medium, high, xhigh, max; a new name only).")] = "",
    thread: Annotated[str, typer.Option(help="START: the thread (fil) the session belongs to (a new name only).")] = "",
    create: Annotated[bool, typer.Option("--create", help="START: create the session if the name is new, with the defaults.")] = False,
    fresh: Annotated[bool, typer.Option("--fresh", help="A new Claude session under the name of a closed one.")] = False,
    as_json: Json = False,
):
    """Say something to a session: it starts, resumes, is queued (a run goes) or is held (a gate)."""
    if prompt_file is not None:
        try:
            body = prompt_file.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise SessionError("FILE", f"{prompt_file}: {e.strerror}", 1) from None
    else:
        body = " ".join(text or [])
    start = Start(cwd=cwd, model=model, effort=effort, thread=thread) if (create or cwd or model or effort or thread or fresh) else None
    sessions = _factory()
    told = sessions.tell(Tell(name=name, text=body, start=start, fresh=fresh), caller_of(sessions))
    _print(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@session.command()
@guarded
def show(
    name: Name = "",
    steps: Annotated[int, typer.Option(min=0, help="Also the last N steps of the latest run.")] = 0,
    wait: Annotated[Optional[float], typer.Option(min=0, help="First wait S seconds at most for the live run to end.")] = None,
    runs: Annotated[bool, typer.Option("--runs", help="Also every run, oldest first.")] = False,
    as_json: Json = False,
):
    """A session: its owner, its thread, its runs, its messages, its latest steps."""
    target = name or declared()
    if not target:
        raise SessionError("NO_SESSION", "no session: give --name, or declare one (DEBUSSY_SESSION_ID)", 3)

    def text(d):
        s = d.session
        lines = [f"{s.name}  {s.status}  {s.id}", f"owner {s.owner}  thread {s.thread or '-'}",
                 f"cwd {s.cwd or '-'}  model {s.model}  cost ${s.cost_usd:.4f}  pending {s.pending}"]
        if s.closed:
            lines.append(f"closed {s.closed_reason}")
        last = d.runs[-1] if d.runs else None
        lines.append(f"run {last.n} {last.status}" if last else "run -")
        if runs:
            lines += [f"run {r.n} {r.id} {r.status} {r.started_at} {r.ended_at or '-'} ${r.cost_usd or 0:g}" for r in d.runs[:-1] + ([last] if last else [])]
        lines += [f"[{m.sender}] {m.body[:100]} ({m.state})" for m in d.messages]
        lines += [f"step {x.kind} {x.text[:100]}" for x in d.steps]
        if last and last.result:
            lines += ["--- result", last.result.rstrip()]
        return "\n".join(lines)
    _print(_factory().get(target, steps=steps, wait_s=wait), as_json, text)


@session.command("list")
@guarded
def list_(
    every: Annotated[bool, typer.Option("-a", "--all", help="Closed sessions too.")] = False,
    status: Annotated[str, typer.Option(help="Only this status: " + "|".join(SESSION_STATUSES) + ".")] = "",
    thread: Annotated[str, typer.Option(help="Only this thread.")] = "",
    limit: Annotated[int, typer.Option(min=0, help="At most N sessions (0: all).")] = 0,
    as_json: Json = False,
):
    """The open sessions, newest first, with the capacity."""
    def text(l):
        c = l.capacity
        rows = [f"{s.id[:8]}  {s.name:<24} {s.status:<9} {s.owner:<10} {s.thread or '-':<14} runs {s.runs:<3} pending {s.pending:<2} ${s.cost_usd:.4f}" for s in l.sessions]
        return "\n".join(rows + [f"-- {c.running}/{c.cap} en cours, {c.waiting} message(s) en attente" + (", PAUSE" if c.paused else "")])
    listing = _factory().list(status=status, thread=thread, closed=None if every else False)
    if limit:
        listing = listing.model_copy(update={"sessions": listing.sessions[:limit]})
    _print(listing, as_json, text)


@session.command()
@guarded
def stop(
    name: Name = "",
    reason: Annotated[str, typer.Option("--reason", help="Why; it also closes the session and frees its name.")] = "",
    as_json: Json = False,
):
    """Kill the live run of a session; it stays resumable unless a reason closes it."""
    if not name:
        raise SessionError("NAME", "give --name", 2)
    sessions = _factory()
    _print(sessions.stop(name, caller_of(sessions), Stop(reason=reason).reason), as_json,
           lambda x: f"stopped {x.name}" + (f" (run {x.killed})" if x.killed else "") + (" closed" if x.closed else ""))


@session.command()
@guarded
def sweep(as_json: Json = False):
    """The engine's pass: settle the runs whose process ended, deliver what waits."""
    _print(_factory().sweep(), as_json, lambda x: f"settled {x.settled}, delivered {x.delivered}")


@app.command()
@guarded
def whoami():
    """The session this process declared (DEBUSSY_SESSION_ID), as the ledger holds it. 3 when none."""
    sid = declared()
    if not sid:
        raise SessionError("NO_SESSION", "no declared session (DEBUSSY_SESSION_ID is not set)", 3)
    try:
        d = _factory().get(sid)
    except SessionError:
        raise SessionError("NO_SESSION", f"{sid}: not in the ledger", 3) from None
    s = d.session
    typer.echo(f"session {s.id}\nname {s.name}\nstatus {s.status}\nowner {s.owner}\nthread {s.thread or '-'}")


@app.command()
@guarded
def start(
    dev: Annotated[bool, typer.Option("--dev", help="Run the console in dev mode (hot reload) instead of its build.")] = False,
    rebuild: Annotated[bool, typer.Option("--build", help="Build the console even if a build for this gateway address exists.")] = False,
    no_console: Annotated[bool, typer.Option("--no-console", help="The gateway only.")] = False,
    init_only: Annotated[bool, typer.Option("--init-only", help="Create the ledger, apply its migrations, and stop.")] = False,
    gateway_port: Annotated[Optional[int], typer.Option(help="The gateway's port (default: DEBUSSY_GATEWAY_PORT, 3151).")] = None,
    console_port: Annotated[Optional[int], typer.Option(help="The console's port (default: DEBUSSY_CONSOLE_PORT, 3150).")] = None,
):
    """Start everything: ledger and migrations, then the gateway and the console, until Ctrl-C."""
    s = _settings()
    s = replace(s, **{k: v for k, v in (("gateway_port", gateway_port), ("console_port", console_port)) if v is not None})
    ledger = build.init_ledger(s)
    typer.echo(f"ledger {ledger.path} v{ledger.version} ({ledger.what})")
    if init_only:
        return
    st = _stack(s)
    try:
        if not no_console:
            st.prepare(stack.prepare_steps(s, dev=dev, build=rebuild))
        st.up(stack.commands(s, dev=dev, console=not no_console))
    except stack.StartError as e:
        typer.echo(f"START: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"debussy is up: gateway {s.gateway_url}" + ("" if no_console else f", console {s.console_url}") + "  (Ctrl-C to stop)")
    try:
        died = st.wait()
    finally:
        st.down()
    if died:
        typer.echo(f"START: {died} stopped; everything is stopped (logs in {s.logs})", err=True)
        raise typer.Exit(1)
    typer.echo("stopped")


def main() -> None:
    app()


if __name__ == "__main__":
    main()

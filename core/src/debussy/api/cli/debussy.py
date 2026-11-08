"""debussy: the CLI. Noun-verb grammar; today one noun, `session`.

    debussy session tell NAME TEXT [--cwd DIR] [--model M] [--fresh]   start (with --cwd/--model), resume, queue or hold
    debussy session show NAME [--steps N]                              one session
    debussy session list [--status S] [--all]                          the open sessions (--all: closed ones too)
    debussy session stop NAME [--reason R]                             kill the live run, close the session
    debussy session sweep                                              the engine's pass

Exit codes: 0 done (a held message too), 1 not found or not allowed to start, 2 bad options, 3 refused by a hard gate.
`--thread T` on `tell` (a new name) and on `list`. `--json` prints the view as JSON. The caller is derived: inside a session (DEBUSSY_SESSION_ID) it is that session, else the director."""
from __future__ import annotations

import os
from typing import Callable, Optional

import typer
from pydantic import BaseModel

from debussy.domain.session import Caller
from debussy.service import build
from debussy.service.session_ops import Start, Tell
from debussy.service.sessions import SessionError, Sessions

app = typer.Typer(no_args_is_help=True, help="debussy: its sessions.")
session = typer.Typer(no_args_is_help=True, help="Sessions: tell, show, list, stop.")
app.add_typer(session, name="session")

_factory: Callable[[], Sessions] = build.sessions   # tests replace it


def caller_of(sessions: Sessions, env: Optional[dict] = None) -> Caller:
    env = os.environ if env is None else env
    sid = env.get("DEBUSSY_SESSION_ID", "")
    if sid:
        try:
            return Caller("session", session=sessions.get(sid).session.name)
        except SessionError:
            pass
    return Caller("director")


def _run(call: Callable[[Sessions], BaseModel], as_json: bool, text: Callable[[BaseModel], str]) -> None:
    sessions = _factory()
    try:
        out = call(sessions)
    except SessionError as e:
        typer.echo(f"{e.code}: {e.why}", err=True)
        raise typer.Exit(e.exit)
    typer.echo(out.model_dump_json(indent=2) if as_json else text(out))


@session.command()
def tell(name: str, text: str, cwd: str = typer.Option("", help="start options: only for a new name"),
         model: str = typer.Option("", help="start options: only for a new name"),
         thread: str = typer.Option("", help="start options: the thread (fil) the session belongs to"),
         create: bool = typer.Option(False, "--create", help="start the session if it does not exist"),
         fresh: bool = typer.Option(False, help="a new Claude session under the name of a closed one"),
         as_json: bool = typer.Option(False, "--json")):
    """Say TEXT to the session NAME: it starts, resumes, queues or is held, as its state asks."""
    start = Start(cwd=cwd, model=model, thread=thread) if (create or cwd or model or thread or fresh) else None
    _run(lambda s: s.tell(Tell(name=name, text=text, start=start, fresh=fresh), caller_of(s)), as_json,
         lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@session.command()
def show(name: str, steps: int = typer.Option(10, help="the latest steps of the last run"), as_json: bool = typer.Option(False, "--json")):
    """One session: its runs, its messages, its latest steps."""
    def text(d):
        s = d.session
        lines = [f"{s.name}  {s.status}  {s.id}", f"owner {s.owner}  thread {s.thread or '-'}", f"cwd {s.cwd or '-'}  model {s.model}  cost ${s.cost_usd:.4f}  pending {s.pending}"]
        lines += [f"run {r.n} {r.status}" + (f"  {r.result[:100]}" if r.result else "") for r in d.runs]
        lines += [f"[{m.sender}] {m.body[:100]} ({m.state})" for m in d.messages]
        return "\n".join(lines)
    _run(lambda s: s.get(name, steps=steps), as_json, text)


@session.command("list")
def list_(status: str = typer.Option("", help="held|starting|running|done|failed|stopped|lost"),
          thread: str = typer.Option("", help="only this thread"),
          all_: bool = typer.Option(False, "--all", help="closed sessions too"), as_json: bool = typer.Option(False, "--json")):
    """The open sessions, newest first, with the capacity."""
    def text(l):
        c = l.capacity
        rows = [f"{s.id[:8]}  {s.name:<24} {s.status:<9} {s.owner:<10} {s.thread or '-':<14} runs {s.runs:<3} pending {s.pending:<2} ${s.cost_usd:.4f}" for s in l.sessions]
        return "\n".join(rows + [f"-- {c.running}/{c.cap} en cours, {c.waiting} message(s) en attente" + (", PAUSE" if c.paused else "")])
    _run(lambda s: s.list(status=status, thread=thread, closed=None if all_ else False), as_json, text)


@session.command()
def stop(name: str, reason: str = "", as_json: bool = typer.Option(False, "--json")):
    """Kill the live run of NAME and close the session."""
    _run(lambda s: s.stop(name, caller_of(s), reason), as_json, lambda x: f"stopped {x.name}" + (f" (run {x.killed})" if x.killed else ""))


@session.command()
def sweep(as_json: bool = typer.Option(False, "--json")):
    """The engine's pass: settle the runs whose process ended, deliver what waits."""
    _run(lambda s: s.sweep(), as_json, lambda x: f"settled {x.settled}, delivered {x.delivered}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()

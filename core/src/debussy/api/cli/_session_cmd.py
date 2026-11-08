"""`debussy session …` and `debussy whoami`: the four verbs of the session module (ADR 0013), parsed and printed here; the doc of
the grammar is the root's (debussy.py). The acts and the reads are `Sessions`'s (`tell`, `get`, `list`, `stop`); the requests are the
typed ones of `service/agent_ops.py` (a ValidationError is exit 2, mapped by `_root.run`).

A supervisor's session (tm-*, boardmaster, dispatch-*) is refused (exit 3) for `stop` and for a `tell` that starts or reopens a
session (start options, `--fresh`); a plain `tell` stays open, `Sessions.tell` guards its sender."""
from __future__ import annotations

import json
import os
import subprocess
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Mapping, Optional

import typer

from guildery.domain import limits
from debussy.domain.session_ledger import KINDS, SESSION_STATUSES
from debussy.service.agent_ops import EFFORTS, ListQuery, Start, Stop, Tell
from debussy.service.sessions import SessionError

from ._root import CliError, Ctx, ctx_of as _ctx

session = typer.Typer(help="Claude Code sessions: tell one (it starts, resumes or queues as needed), read it, list them, stop one.",
                      no_args_is_help=True)

ACTIVE = ("held", "starting", "running")   # `list` without -a or --status
Name = Annotated[str, typer.Option("--name", "--id", help="A session: its name, its uuid, a unique prefix of 4+ characters, or a run id.")]
Json = Annotated[bool, typer.Option("--json", help="As JSON.")]


def _refresh_quota(code_root: Path, env: Mapping[str, str]) -> None:
    """`bin/usage` reads the quota, and fetches it when its cache is stale, before a session starts."""
    try:
        subprocess.run([str(code_root / "bin/usage"), "--json"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60, env=dict(env))
    except (OSError, subprocess.SubprocessError):
        pass


# ------------------------------------------------------------------ the supervisor guard

def _supervisor(c: Ctx) -> str:
    """The role of the supervisor whose session calls (this process's declared run or session, then every ancestor process's, the
    environment being the caller's to forge), else ""."""
    svc = c.svc()
    if limits.is_supervisor(svc.caller.role):
        return svc.caller.role
    if c.ancestors is not None:
        walk = c.ancestors()
    else:
        from guildery.service.switches import ancestor_session_ids
        walk = ancestor_session_ids(os.getppid())
    for sid in dict.fromkeys(walk):
        try:
            role = svc.get(sid).entry.role
        except SessionError:
            continue
        if limits.is_supervisor(role):
            return role
    return ""


def _refuse_supervisor(c: Ctx, command: str) -> None:
    if who := _supervisor(c):
        raise CliError(f"refusing to {command}: {who} is a supervisor, its acts go through `debussy supervise` (its caps and guards)", 3)


# ------------------------------------------------------------------ tell

def _text(words: Optional[list[str]], file: Optional[Path]) -> str:
    if file is None:
        return " ".join(words or [])
    try:
        return file.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        raise SessionError(f"{file}: {e.strerror}", 1) from None


@session.command()
def tell(
    ctx: typer.Context,
    text: Annotated[Optional[list[str]], typer.Argument(help="What to say (words joined); or --prompt-file.")] = None,
    name: Name = "",
    prompt_file: Annotated[Optional[Path], typer.Option("--prompt-file", help="Read what to say from this file.")] = None,
    fresh: Annotated[bool, typer.Option("--fresh", help="Open a new Claude session under the same name (an idle one is closed as superseded).")] = False,
    no_await: Annotated[bool, typer.Option("--no-await", help="Nobody waits for the answer (default: the sender does).")] = False,
    role: Annotated[Optional[str], typer.Option("--role", help="START: the role of the session (creates it when NAME does not exist).")] = None,
    cwd: Annotated[Optional[str], typer.Option("--cwd", help="START: working directory (default: the Guildery's home).")] = None,
    model: Annotated[Optional[str], typer.Option("--model", help="START: AIR model role scout|default|slow (default: the role's policy).")] = None,
    effort: Annotated[Optional[str], typer.Option("--effort", help=f"START: Claude Code's --effort: {'|'.join(EFFORTS)}.")] = None,
    budget: Annotated[Optional[str], typer.Option("--budget", help="START: per-run cap in USD.")] = None,
    alert_usd: Annotated[Optional[str], typer.Option("--alert-usd", help="START: past this, alert the governor once; never stops it.")] = None,
    tools: Annotated[Optional[str], typer.Option("--tools", help='START: the tools it may use, comma-separated ("read,write"; "": none).')] = None,
    thread: Annotated[Optional[str], typer.Option("--thread", help="START: the bridge thread it works for.")] = None,
    item: Annotated[Optional[list[str]], typer.Option("--item", help="START: a work item it carries (repeatable).")] = None,
    release: Annotated[Optional[str], typer.Option("--release", help="START: the release it works for.")] = None,
    dept: Annotated[Optional[str], typer.Option("--dept", help="START: the department it works for.")] = None,
    context: Annotated[Optional[str], typer.Option("--context", help="START: the production board whose roles block it is read on.")] = None,
    board: Annotated[Optional[str], typer.Option("--board", help="START: the product board of a card.")] = None,
    cloud: Annotated[bool, typer.Option("--cloud", help="START: a run in Claude Code's cloud.")] = False,
    force: Annotated[bool, typer.Option("--force", help="Lift the soft gates (never a PAUSE, NO_BUILD, NO_IMPROVE or the pool).")] = False,
    force_unknown: Annotated[bool, typer.Option("--force-unknown", help="Go on even when the quota is unknown.")] = False,
) -> None:
    """Say something to a session: it starts (START options, NAME new), resumes (idle), is queued (a run goes) or is held (a gate).
    Prints `<outcome> <session> <run>`; held is exit 0, the engine delivers it."""
    c = _ctx(ctx)
    given = {k: v for k, v in (("role", role), ("cwd", cwd), ("model", model), ("effort", effort), ("budget", budget),
                               ("alert_usd", alert_usd), ("tools", tools), ("thread", thread), ("release", release), ("dept", dept),
                               ("context", context), ("board", board)) if v is not None}
    given |= {k: True for k, v in (("cloud", cloud),) if v}   # --force and --force-unknown are gates' flags, for a resume as much as a start
    if item:
        given["items"] = tuple(item)
    if given or fresh:
        _refuse_supervisor(c, "debussy session tell")
    req = Tell(name=name, text=_text(text, prompt_file), fresh=fresh, awaited=not no_await)
    start = Start(**given) if given else None
    _refresh_quota(c.home, c.environ)
    told = c.svc().tell(req.name, req.text, start=start, fresh=req.fresh, awaited=req.awaited, force=force, force_unknown=force_unknown)
    c.out.write(f"{told.outcome} {told.session} {told.run}".rstrip() + "\n")


# ------------------------------------------------------------------ show

def _declared(c: Ctx) -> str:
    return c.environ.get("GUILDERY_RUN_ID") or c.environ.get("GUILDERY_SESSION_ID") or ""


def _line(*cells) -> str:
    return " ".join(str(x) for x in cells).rstrip()


@session.command()
def show(
    ctx: typer.Context,
    name: Annotated[str, typer.Option("--name", "--id", help="A session: name, uuid, unique 4+ prefix or run id (default: the declared one).")] = "",
    steps: Annotated[int, typer.Option("--steps", min=0, help="Also the last N steps of the latest run's transcript.")] = 0,
    wait: Annotated[Optional[float], typer.Option("--wait", min=0, help="First wait S seconds at most for the latest run to end.")] = None,
    runs: Annotated[bool, typer.Option("--runs", help="Also every run, oldest first.")] = False,
    as_json: Json = False,
) -> None:
    """A session as the ledger holds it: its entry, its latest run, the messages waiting and its result."""
    c = _ctx(ctx)
    target = name or _declared(c)
    if not target:
        raise SessionError("no session: give --name, or declare one (GUILDERY_SESSION_ID)", 3)
    v = c.svc().get(target, steps=steps, wait_s=wait)
    if as_json:
        c.out.write(json.dumps(asdict(v), indent=2, ensure_ascii=False, default=str) + "\n")
        return
    e, w = v.entry, c.out.write
    w(_line("session", e.id) + "\n")
    for key, val in (("name", e.name), ("role", e.role), ("kind", e.kind), ("status", e.status), ("cwd", e.cwd), ("model", e.model),
                     ("started", e.started_at), ("ended", e.ended_at or ""), ("cost", f"{e.cost_usd:g}"),
                     ("closed", f"{e.closed_at} {e.closed_reason}" if e.closed else "")):
        if val != "":
            w(_line(key, val) + "\n")
    w(_line("run", f"{v.run.id} {v.run.n} {v.run.status}" if v.run else "-") + "\n")
    w(f"pending {len(v.pending)}\n")
    if runs:
        for r in v.runs:
            w(_line("run", r.n, r.id, r.status, r.started_at[:19], (r.ended_at or "-")[:19], f"{r.cost_usd or 0:g}") + "\n")
    for s in v.steps:
        w(f"step {s}\n")
    for s in v.subagents:
        w(f"subagent {s}\n")
    if v.result:
        w("--- result\n" + v.result.rstrip("\n") + "\n")


# ------------------------------------------------------------------ list

_ROW = "%-8s %-22s %-18s %-12s %-8s %-8s %-19s %s"


@session.command(name="list")
def list_(
    ctx: typer.Context,
    every: Annotated[bool, typer.Option("-a", "--all", help="Every session, not only the active ones (held, starting, running).")] = False,
    status: Annotated[str, typer.Option(help=f"Only this status: {'|'.join(SESSION_STATUSES)}.")] = "",
    role: Annotated[str, typer.Option(help="Only this role.")] = "",
    kind: Annotated[str, typer.Option(help=f"Only this kind: {'|'.join(KINDS)}.")] = "",
    requester: Annotated[str, typer.Option(help="Only what this session asked for (its id).")] = "",
    context: Annotated[str, typer.Option(help="Only this context (a card).")] = "",
    cwd: Annotated[str, typer.Option(help="Only this working directory.")] = "",
    limit: Annotated[int, typer.Option(min=0, help="At most N sessions (0: all).")] = 0,
    as_json: Json = False,
) -> None:
    """The sessions, newest first (the active ones, or all with -a), then the capacity."""
    c = _ctx(ctx)
    for key, value, allowed in (("status", status, SESSION_STATUSES), ("kind", kind, KINDS)):
        if value and value not in allowed:
            raise SessionError(f"--{key}: one of {'|'.join(allowed)}, not {value}", 2)
    q = ListQuery(role=role, kind=kind, requester=requester, context=context, cwd=cwd, limit=limit).model_dump(exclude_defaults=True)
    svc = c.svc()
    if status or every:
        listing = svc.list(status=status, **q)
        found = listing.sessions
    else:
        parts = [svc.list(status=s, **q) for s in ACTIVE]
        listing = parts[0]
        found = tuple(sorted((v for p in parts for v in p.sessions), key=lambda v: (v.entry.started_at, v.entry.id), reverse=True))
        found = found[:limit] if limit else found
    cap = listing.capacity
    if as_json:
        c.out.write(json.dumps({"sessions": [asdict(v) for v in found], "capacity": asdict(cap)}, indent=2, ensure_ascii=False,
                               default=str) + "\n")
        return
    c.out.write(_ROW % ("ID", "NAME", "ROLE", "KIND", "STATUS", "COST", "STARTED", "TITLE") + "\n")
    for v in found:
        e = v.entry
        c.out.write((_ROW % (e.id[:8], e.name[:22] or "-", e.role[:18], e.kind, e.status, f"{e.cost_usd:g}", e.started_at[:19],
                             e.title[:50])).rstrip() + "\n")
    c.out.write(_line("capacity", f"workers {cap.workers}/{cap.cap}", f"waiting {cap.waiting}",
                      f"saturation {cap.saturation or '-'}") + "\n")


# ------------------------------------------------------------------ stop

@session.command()
def stop(
    ctx: typer.Context,
    name: Name = "",
    reason: Annotated[str, typer.Option("--reason", help="Why; it also closes the session.")] = "",
    drain: Annotated[bool, typer.Option("--drain", help="Close it without killing the run: the messages it accepted are read first.")] = False,
) -> None:
    """Stop a session's latest run (it stays resumable unless --reason or --drain closes it)."""
    c = _ctx(ctx)
    req = Stop(name=name, reason=reason, drain=drain)
    _refuse_supervisor(c, "debussy session stop")
    v = c.svc().stop(req.name, reason=req.reason, drain=req.drain)
    c.out.write(f"stopped {v.entry.id} {v.run.id if v.run else ''}".rstrip() + "\n")


# ------------------------------------------------------------------ whoami (a root command)

def whoami(ctx: typer.Context) -> None:
    """The session this process declared (GUILDERY_RUN_ID, else GUILDERY_SESSION_ID), as the ledger holds it. 3 when none."""
    c = _ctx(ctx)
    declared = _declared(c)
    if not declared:
        raise SessionError("no declared session (GUILDERY_SESSION_ID is not set)", 3)
    try:
        v = c.svc().get(declared)
    except SessionError:
        raise SessionError(f"{declared}: not in the ledger", 3) from None
    e, by = v.entry, v.entry.requester
    c.out.write(f"session {e.id}\nname {e.name or '-'}\nrole {e.role}\nkind {e.kind}\nstatus {e.status}\n"
                f"run {v.run.id if v.run else '-'}\nrequester {by.kind} {by.session or by.entry or '-'} {by.role or '-'}\n")

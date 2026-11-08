"""bin/debussy: the agents' command line, built with typer (ADR 0011). One `typer.Typer()` per noun, mounted on the root app;
the grammar is `debussy <noun> <verb> [--option value]`, the identifiers are options (`--id`), never positionals.

A **session** is a Claude Code session; a **run** is one execution of it (ADR 0012). `debussy session …`:

  start --role R [--model M] [--effort E] [--cwd D] [--budget USD] [--tools L] [--thread T] [--item I]… [--release R] [--dept D]
        [--cloud] [--force] [--force-unknown] (--prompt-file F | PROMPT…)      a new session, its first run; prints its id
  resume --id ID [--item I]… [--model M] [--effort E] [--budget USD] [--force] (--prompt-file F | PROMPT…)   the next run of a session
  list [-a] [--status S] [--role R] [--kind K] [--requester ID] [--context C] [--json]    the ledger: the active sessions, or all
  show --id ID · runs --id ID [--json]       a session and its runs, from the ledger
  tell --id ID MESSAGE… · logs --id ID · stop --id ID · wait --id ID [--timeout S]       on the session's latest run
  reconcile                                  settle the runs whose process died (`lost <id>`)
  whoami                                     the session this process declared (GUILDERY_SESSION_ID), from the ledger

An id is a session's (or a prefix, or any of its runs'); the verbs that act take the session's latest run. The reads are the
ledger's (`guildery.service.session_ledger`); the acts are `guildery.service.sessions.Sessions`'s, which writes the ledger. This
module only parses and prints. The exit codes are the control plane's: 0 done, 1 not found / did not start, 2 invalid, 3 refused
(the caller waits), 4 busy; typer's usage errors are 2. The one guard is a supervisor's: `start`, `resume`, `stop` and `reconcile`
are 3 for a tm-*, boardmaster or dispatch-* caller (`_guard`); the permissions of ADR 0011 D5-D7 are a later step.

`main(argv, home=…)` is the entry `bin/lib/pyrun` calls; `sessions` and `ledger` are the services, for a test.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Annotated, Callable, Iterable, Mapping, Optional, Sequence, TextIO

import pydantic
import typer

from guildery.domain.session_ledger import KINDS, RUN_STATUSES, SessionEntry
from guildery.service.agent_ops import Spawn, Tell
from guildery.service.session_ledger import SessionLedger
from guildery.service.sessions import EFFORTS, SessionError, Sessions
from guildery.service.switches import supervisor_refusal

from ._agent_common import _HEADER, _refresh_quota

app = typer.Typer(name="debussy", help="The Guildery's agents' command line.", no_args_is_help=True, add_completion=False,
                  context_settings={"help_option_names": ["-h", "--help"]})
session = typer.Typer(help="Claude Code sessions: start one, resume it, read it, stop it, talk to it.", no_args_is_help=True)
app.add_typer(session, name="session")


@dataclass
class Ctx:
    """What a command needs, built once per call: the tree, the environment, the streams, and the `Sessions` (made on first use)."""
    home: Path
    environ: dict
    out: TextIO
    err: TextIO
    sessions: Optional[Sessions] = None
    ancestors: Optional[Callable[[], Iterable[str]]] = None   # the caller's ancestor session ids; a test's, else /proc
    reader: Optional[SessionLedger] = None
    argv: tuple = ()   # the words of the call, as given: the guard looks for a help flag in them

    def svc(self) -> Sessions:
        if self.sessions is None:
            self.sessions = Sessions.for_tree(self.home, self.environ, warn=lambda text: print(text, file=self.err))
        return self.sessions

    def ledger(self) -> SessionLedger:
        """The session ledger, to read (an absent file is an empty ledger)."""
        if self.reader is None:
            self.reader = SessionLedger.for_tree(self.home, self.environ, readonly=True)
        return self.reader


def _ctx(ctx: typer.Context) -> Ctx:
    return ctx.obj


# The `session` verbs no supervisor's session calls (exit 3, as `bin/guildery`'s: switches.NOT_A_SUPERVISOR_S): a later verb that
# must be as closed to a supervisor is listed here, nowhere else.
NOT_A_SUPERVISOR_S = ("start", "resume", "stop", "reconcile")


@session.callback()
def _guard(ctx: typer.Context) -> None:
    """Before any `session` verb runs: refuse a supervisor's session (tm-*, boardmaster, dispatch-*) the verbs it must go around
    `bin/guildery supervise` for."""
    c, verb = _ctx(ctx), ctx.invoked_subcommand
    if verb in NOT_A_SUPERVISOR_S and not any(a in ("-h", "--help") for a in c.argv):   # the help of a verb is no act
        why = supervisor_refusal(verb, [], c.home, c.environ, command=f"debussy session {verb}", guarded=NOT_A_SUPERVISOR_S,
                                 ancestors=c.ancestors)
        if why:
            raise SessionError(why, 3)


Id = Annotated[str, typer.Option("--id", help="A session's id (or a prefix of it, or one of its runs' ids).")]
Json = Annotated[bool, typer.Option("--json", help="As JSON.")]


# ------------------------------------------------------------------ resolving an id

def _entry(c: Ctx, id: str) -> Optional[SessionEntry]:
    """The ledger's session named by `id`: its id, a prefix of it (unique), or the id of one of its runs. None: the ledger does
    not know it (a run from before the ledger). SessionError 2 when a prefix names several."""
    ledger = c.ledger()
    if entry := ledger.get(id):
        return entry
    if run := ledger.runs(id=id):
        return ledger.get(run[0].session)
    found = [e for e in ledger.list() if e.id.startswith(id)] if len(id) >= 4 else []
    if len(found) > 1:
        raise SessionError(f"{id}: names {len(found)} sessions ({', '.join(e.id[:8] for e in found[:5])}…): give more of it", 2)
    return found[0] if found else None


def _target(c: Ctx, id: str) -> str:
    """What an act is given: the latest run of the session `id` names, else `id` as it is (Sessions finds a run of that id or
    refuses it: 1)."""
    entry = _entry(c, id)
    return c.ledger().runs(entry.id)[-1].id if entry else id


def _need(c: Ctx, id: str) -> SessionEntry:
    if (entry := _entry(c, id)) is None:
        raise SessionError(f"no such session: {id}", 1)
    return entry


# ------------------------------------------------------------------ start, resume

@session.command()
def start(
    ctx: typer.Context,
    prompt: Annotated[Optional[list[str]], typer.Argument(help="The prompt (words joined); or --prompt-file.")] = None,
    role: Annotated[str, typer.Option("--role", help="The role to start.")] = "",
    prompt_file: Annotated[Optional[Path], typer.Option("--prompt-file", help="Read the prompt from this file.")] = None,
    model: Annotated[str, typer.Option(help="AIR model role: scout|default|slow (default: the role's policy).")] = "",
    effort: Annotated[str, typer.Option(help=f"Claude Code's --effort: {'|'.join(EFFORTS)}.")] = "",
    cwd: Annotated[str, typer.Option(help="Working directory (default: the Guildery's home).")] = "",
    budget: Annotated[Optional[float], typer.Option(help="Per-session cap in USD (Claude Code's --max-budget-usd).")] = None,
    alert_usd: Annotated[Optional[str], typer.Option("--alert-usd", help="Past this, alert the governor once; never stops it.")] = None,
    tools: Annotated[Optional[str], typer.Option(help='The tools it may use, comma-separated ("read,write"; "": none).')] = None,
    thread: Annotated[str, typer.Option(help="The bridge thread it works for.")] = "",
    item: Annotated[Optional[list[str]], typer.Option("--item", help="A work item it carries (repeatable).")] = None,
    release: Annotated[str, typer.Option(help="The release it works for.")] = "",
    dept: Annotated[str, typer.Option(help="The department it works for.")] = "",
    cloud: Annotated[bool, typer.Option("--cloud", help="A builder in Claude Code's cloud.")] = False,
    force: Annotated[bool, typer.Option("--force", help="Start even ahead of weekly pace; never lifts a PAUSE or NO_BUILD.")] = False,
    force_unknown: Annotated[bool, typer.Option("--force-unknown", help="Start even when the quota is unknown.")] = False,
    queued: Annotated[str, typer.Option("--queued", hidden=True, help="The queue entry this start replays (spawn-drain).")] = "",
) -> None:
    """Start a session of ROLE on a prompt (its first run) and print its id."""
    req = Spawn(role=role, model=model, effort=effort, cwd=cwd, budget=budget, alert_usd=alert_usd, tools=tools, thread=thread,
                items=tuple(item or ()), release=release, dept=dept, cloud=cloud, force=force, force_unknown=force_unknown,
                queued=queued)   # the rules (agent_ops.Spawn) before anything is read or started
    _open(_ctx(ctx), req, _prompt(prompt, prompt_file))


@session.command()
def resume(
    ctx: typer.Context,
    id: Id,
    prompt: Annotated[Optional[list[str]], typer.Argument(help="The prompt (words joined); or --prompt-file.")] = None,
    prompt_file: Annotated[Optional[Path], typer.Option("--prompt-file", help="Read the prompt from this file.")] = None,
    model: Annotated[str, typer.Option(help="Another AIR model role (default: the session's own).")] = "",
    effort: Annotated[str, typer.Option(help=f"Claude Code's --effort: {'|'.join(EFFORTS)}.")] = "",
    budget: Annotated[Optional[float], typer.Option(help="Per-run cap in USD.")] = None,
    item: Annotated[Optional[list[str]], typer.Option("--item", help="A work item to add (repeatable).")] = None,
    force: Annotated[bool, typer.Option("--force", help="Resume even ahead of weekly pace; never lifts a PAUSE or NO_BUILD.")] = False,
    force_unknown: Annotated[bool, typer.Option("--force-unknown", help="Resume even when the quota is unknown.")] = False,
) -> None:
    """The next run of a session, on a prompt; prints the new run's id. Refused (4) while a run of it goes: use `tell`."""
    c = _ctx(ctx)
    text = _prompt(prompt, prompt_file)
    target = _target(c, id)
    role = c.svc().output(target, steps=0, settle=False).session.role   # the session's own role; Sessions finds it by the run
    req = Spawn(role=role, model=model, effort=effort, budget=budget, items=tuple(item or ()), force=force, force_unknown=force_unknown,
                resume=target)
    _open(c, req, text)


def _prompt(words: Optional[list[str]], file: Optional[Path]) -> str:
    if file is None:
        return " ".join(words or [])
    try:
        return file.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        raise SessionError(f"{file}: {e.strerror}", 1) from None


def _open(c: Ctx, req: Spawn, text: str) -> None:
    svc = c.svc()
    if req.resume:
        req = req.model_copy(update={"resume": svc.output(req.resume, steps=0, settle=False).session.id})
    _refresh_quota(c.home, c.environ)
    s = svc.open(req.role, text, cwd=req.cwd, model=req.model, effort=req.effort, budget_usd=req.budget, alert_usd=req.alert_usd,
                 tools=req.tools, thread=req.thread, items=req.items, release=req.release, dept=req.dept, resume=req.resume,
                 force=req.force, force_unknown=req.force_unknown, cloud=req.cloud, queued=req.queued,
                 replay=req.replay(os.getcwd()))
    c.out.write(s.id + "\n")


# ------------------------------------------------------------------ reading the ledger

_LIST = "%-8s %-18s %-12s %-8s %-8s %-19s %-8s %s"


@session.command(name="list")
def list_(
    ctx: typer.Context,
    every: Annotated[bool, typer.Option("-a", "--all", help="Every session, not only the active ones (starting, running).")] = False,
    status: Annotated[str, typer.Option(help="Only this status: starting|running|done|failed|stopped|lost.")] = "",
    role: Annotated[str, typer.Option(help="Only this role.")] = "",
    kind: Annotated[str, typer.Option(help="Only this kind: orchestrator|supervisor|worker|builder|other.")] = "",
    requester: Annotated[str, typer.Option(help="Only what this session asked for (its id).")] = "",
    context: Annotated[str, typer.Option(help="Only this context (a card).")] = "",
    as_json: Json = False,
) -> None:
    """The sessions of the ledger, newest first: the active ones, or all with -a."""
    c = _ctx(ctx)
    for name, value, allowed in (("status", status, RUN_STATUSES), ("kind", kind, KINDS)):
        if value and value not in allowed:
            raise SessionError(f"--{name}: one of {'|'.join(allowed)}, not {value}", 2)
    ledger = c.ledger()
    eq = {k: v for k, v in (("role", role), ("kind", kind), ("requester_session", requester), ("context", context)) if v}
    if status or every:
        found = ledger.list(**eq, **({"status": status} if status else {}))
    else:   # active: the two statuses of a session that has a run going
        found = sorted([*ledger.list(status="starting", **eq), *ledger.list(status="running", **eq)],
                       key=lambda e: (e.started_at, e.id), reverse=True)
    if as_json:
        c.out.write(json.dumps([asdict(e) for e in found], indent=2, ensure_ascii=False) + "\n")
        return
    c.out.write(_LIST % ("ID", "ROLE", "KIND", "STATUS", "COST", "STARTED", "BY", "TITLE") + "\n")
    for e in found:
        by = e.requester.session[:8] or e.requester.entry or "-"
        c.out.write(_LIST % (e.id[:8], e.role[:18], e.kind, e.status, f"{e.cost_usd:g}", e.started_at[:19], by, e.title[:50]) + "\n")


@session.command()
def show(ctx: typer.Context, id: Id) -> None:
    """A session and its runs, as JSON, from the ledger."""
    c = _ctx(ctx)
    entry = _need(c, id)
    c.out.write(json.dumps({"session": asdict(entry), "runs": [asdict(r) for r in c.ledger().runs(entry.id)]}, indent=2,
                           ensure_ascii=False) + "\n")


@session.command()
def runs(ctx: typer.Context, id: Id, as_json: Json = False) -> None:
    """The runs of a session, oldest first."""
    c = _ctx(ctx)
    found = c.ledger().runs(_need(c, id).id)
    if as_json:
        c.out.write(json.dumps([asdict(r) for r in found], indent=2, ensure_ascii=False) + "\n")
        return
    row = "%-3s %-8s %-8s %-19s %-19s %-8s %s"
    c.out.write(row % ("N", "RUN", "STATUS", "STARTED", "ENDED", "COST", "BY") + "\n")
    for r in found:
        by = r.requested_by.session[:8] or r.requested_by.entry or "-"
        c.out.write(row % (r.n, r.id[:8], r.status, r.started_at[:19], (r.ended_at or "-")[:19], f"{r.cost_usd or 0:g}", by) + "\n")


@session.command()
def whoami(ctx: typer.Context) -> None:
    """The session this process declared (GUILDERY_SESSION_ID), as the ledger holds it. 3 when none."""
    c = _ctx(ctx)
    declared = c.environ.get("GUILDERY_SESSION_ID") or ""
    if not declared:
        raise SessionError("no declared session (GUILDERY_SESSION_ID is not set)", 3)
    ledger = c.ledger()
    run = (ledger.runs(id=declared) or [None])[0]
    entry = ledger.get(run.session if run else declared)
    if entry is None:
        raise SessionError(f"{declared}: not in the ledger", 3)
    by = entry.requester
    c.out.write(f"session {entry.id}\nrole {entry.role}\nkind {entry.kind}\nstatus {entry.status}\n"
                f"run {run.id if run else '-'}\nrequester {by.kind} {by.session or by.entry or '-'} {by.role or '-'}\n")


# ------------------------------------------------------------------ acting on a session's latest run

@session.command()
def tell(
    ctx: typer.Context,
    message: Annotated[list[str], typer.Argument(help="What to say (words joined).")],
    id: Id,
) -> None:
    """Say something to a session: delivered to the run that goes, or resumes the session."""
    c = _ctx(ctx)
    req = Tell(id=id, message=" ".join(message))
    t = c.svc().tell(_target(c, req.id), req.message)
    c.out.write(f"{t.outcome} {t.run if t.outcome == 'resumed' else t.session}\n")


@session.command()
def logs(ctx: typer.Context, id: Id) -> None:
    """The record of a session's latest run (JSON) and the tail of its stderr."""
    c = _ctx(ctx)
    svc = c.svc()
    o = svc.output(_target(c, id), steps=0, settle=False)
    c.out.write(json.dumps(o.session.raw, indent=2, ensure_ascii=False) + "\n")
    tail = svc.control.stderr_tail(o.session.id)
    if tail:
        c.out.write("--- stderr\n" + tail + "\n")


@session.command()
def stop(ctx: typer.Context, id: Id) -> None:
    """Stop a session's latest run."""
    c = _ctx(ctx)
    svc, target = c.svc(), _target(c, id)
    if (now := svc.output(target, steps=0, settle=False).session).status != "running":   # the run files say, whatever the ledger does
        raise SessionError(f"{id}: no run going (the latest, {now.id[:8]}, is {now.status})", 1)
    c.out.write(f"stopped {svc.stop(target).id}\n")


@session.command()
def wait(
    ctx: typer.Context, id: Id,
    timeout: Annotated[Optional[float], typer.Option(help="Seconds to wait at most (default: until it ends).")] = None,
) -> None:
    """Wait until a session's latest run ends, then print its status and result."""
    c = _ctx(ctx)
    s = c.svc().wait(_target(c, id), timeout_s=timeout)
    c.out.write(f"{s.status} {s.id}\n")
    if s.result:
        c.out.write(s.result.rstrip("\n") + "\n")


@session.command()
def reconcile(ctx: typer.Context) -> None:
    """Settle the runs whose process died: `lost <id>` for each one found lost."""
    c = _ctx(ctx)
    for rid in c.svc().reconcile():
        c.out.write(f"lost {rid}\n")


# ------------------------------------------------------------------ entry

def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, sessions: Sessions | None = None, ledger: SessionLedger | None = None,
         ancestors: Callable[[], Iterable[str]] | None = None) -> int:
    """Run `debussy` on `argv` and return its exit code (the control plane's, see the module doc)."""
    out, err = out or sys.stdout, err or sys.stderr
    argv = list(argv) or ["--help"]   # a bare `debussy` is the help (click's no_args_is_help exits 2)
    obj = Ctx(Path(home), dict(os.environ if environ is None else environ), out, err, sessions, ancestors, ledger, tuple(argv))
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

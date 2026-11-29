"""run: the Queue brick in the CLI, `debussy run`. Each verb calls `Queue` and prints its view.

debussy run [--detach] [--timeout S] -- <command…>   queue the command and wait for it here: its output as it comes, then its exact
                                                     return code (127: no such command); --detach prints the job's id instead. The job
                                                     runs in this command's environment, less the instance's context (ADR 0075). Under a job
                                                     (DEBUSSY_JOB_ID) there is no line to wait in, the job holds the place: the command runs
                                                     in line, with --timeout, no --detach
debussy run list [--json]                            the jobs, in the order they were asked
debussy run show --id N [--json]                     a job: its state, its place in line and why it waits, its instants, its return code
debussy run output --id N [--offset B]               what the job wrote, from byte B on
debussy run wait --id N [--timeout S]                wait for a job to end: its return code (124: still running after S seconds)
debussy run ceilings [--cap N] [--timeout D] [--hold-at warn|bad] [--mem SIZE] [--reset NAME…] [--json]
                                                     the cap on the jobs at once, the timeout a job gets when it asks for none, the
                                                     machine's level that holds the line; with an option, the Director sets them
debussy run cancel --id N                            a waiting job never starts; a running one has its process group stopped (SIGTERM, then SIGKILL);
                                                     a session cancels its own jobs, the Director any

A job is the caller's: a session (DEBUSSY_SESSION_ID) or the Director. The line is declared, never proven: nothing stops a command from
running outside it (ADR 0018)."""

from __future__ import annotations

import json
import os
import subprocess
from typing import Annotated

import typer
import typer.core
from typer._click.core import Context

from debussy.kernel.errors import invalid
from debussy.kernel.text import duration as words
from debussy.kernel.work import Work
from debussy.queue import JobView, Queue, QueueCeilings, SetQueueCeilings, duration, inside_a_job, size
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

ARGV = "debussy.run.argv"


class RunGroup(typer.core.TyperGroup):
    """A group whose `--` hands what follows to the command to run, so that `debussy run -- list` runs `list` and does not list."""

    def parse_args(self, ctx: Context, args: list[str]) -> list[str]:
        if "--" in args:
            at = args.index("--")
            ctx.meta[ARGV] = args[at + 1 :]
            args = args[:at]
        return super().parse_args(ctx, args)


app = typer.Typer(
    cls=RunGroup,
    invoke_without_command=True,
    help="The line of long commands: queue one with `debussy run -- <command>`, see what waits and what ran. Heavy commands (the full suite, e2e, builds) go through the line, not bare; past two minutes of a tool call, `--detach`, then `debussy run wait --id N` and `debussy run output --id N`. A guard against forgetting, not a boundary: nothing stops a command from running outside it.",
)

IdOption = Annotated[int, typer.Option("--id", help="The job's id.")]


def job_line(j: JobView) -> str:
    return f"{j.id}  {j.state:<8} {j.owner_name}  {j.requested_at}  {j.command}"


def jobs_text(jobs: list[JobView]) -> str:
    return "\n".join(job_line(j) for j in jobs) or "no job"


def _size(mib: int) -> str:
    """A size in MiB as a person reads it: `700 MiB` under a GiB, else `1.4 GiB` (`4 GiB` when whole)."""
    if mib < 1024:
        return f"{mib} MiB"
    return f"{mib // 1024} GiB" if mib % 1024 == 0 else f"{mib / 1024:.1f} GiB"


def job_text(j: JobView) -> str:
    lines = [
        f"job {j.id}  {j.state}{'  (lost)' if j.lost else ''}",
        f"command   {j.command}",
        f"cwd       {j.cwd}",
        f"owner     {j.owner_name}",
    ]
    lines.append(f"asked     {j.requested_at}")
    if j.place is not None:
        lines.append(f"place     {j.place} in line: {j.held_by}")
    if j.started_at:
        lines.append(f"started   {j.started_at}")
    if j.ended_at:
        lines.append(f"ended     {j.ended_at}")
    if j.returncode is not None:
        lines.append(f"return    {j.returncode}")
    if j.started_at:
        lines.append(
            f"memory    peak {'—' if j.peak_mib is None else _size(j.peak_mib)}, {'no limit' if not j.mem_limit_mib else 'limit ' + _size(j.mem_limit_mib)}"
        )
    if j.stopped_by:
        lines.append(f"stopped   by the queue: {j.stopped_by}")
    return "\n".join(lines)


def _code(j: JobView) -> int:
    """The exit code a finished job gives: the command's own; 124 when it expired, 130 when it was cancelled, 1 for a lost job."""
    return j.returncode if j.returncode is not None else {"expired": 124, "cancelled": 130}.get(j.state, 1)


def follow(queue: Queue, job: JobView) -> int:
    """Wait for `job` here, its output as it comes, and give the code a command run here would: its own, 124 when it expired, 130 when it was
    cancelled, 1 when it was lost. What `debussy run` and the heavy steps of `debussy test` do with a job."""
    offset, said_paused = 0, False
    while job.state not in ("done", "cancelled", "expired"):
        if job.state == "queued" and not said_paused and queue.ceilings().paused_at:
            said_paused = True
            typer.echo(
                f"job {job.id}: the queue is paused by the Director; this waits until it resumes."
                f" To go on meanwhile: --detach, then debussy run wait --id {job.id}",
                err=True,
            )
        job = queue.wait(job.id, 1)
        said = queue.output(job.id, offset)
        typer.echo(said.text, nl=False)
        offset = said.offset
    said = queue.output(job.id, offset)  # what it wrote between the last read and its end
    typer.echo(said.text, nl=False)
    if job.stopped_by == "memory":
        typer.echo(
            f"job {job.id}: killed by the queue, memory {_size(job.peak_mib or 0)} over its {_size(job.mem_limit_mib)} limit;"
            " make the test lighter (the limit is the Director's)",
            err=True,
        )
    elif job.lost:
        typer.echo(f"job {job.id}: lost, its process is gone and left no return code", err=True)
    elif job.state in ("expired", "cancelled"):
        typer.echo(f"job {job.id}: {'past its timeout' if job.state == 'expired' else 'cancelled'}", err=True)
    return _code(job)


def _in_line(argv: list[str], detach: bool, timeout: int | None) -> int:
    """Run `argv` here, under a job: it holds the place the command would wait for, so a line of one would deadlock. Output goes straight
    through; the exit code is the command's own (127: none such, 124: past `timeout`). It runs as the work does (ADR 0075)."""
    if detach:
        raise invalid("INLINE", "dans un job, une commande s'exécute en ligne : il n'y a rien à détacher, pas de --detach")
    env = Work.of(wiring.debussy().settings).env(os.environ)
    try:
        return subprocess.run(argv, timeout=timeout, env=env).returncode
    except FileNotFoundError:
        typer.echo(f"{argv[0]}: command not found", err=True)
        return 127
    except subprocess.TimeoutExpired:
        typer.echo(f"{argv[0]}: past its timeout", err=True)
        return 124


@app.callback()
@guarded
def run(
    ctx: typer.Context,
    detach: Annotated[bool, typer.Option(help="Print the job's id and leave, instead of waiting for it.")] = False,
    timeout: Annotated[int | None, typer.Option(help="The most seconds the job may run (default: 30 min).")] = None,
) -> None:
    """Queue `-- <command…>` and wait for it: its output as it comes, then its exact return code."""
    if ctx.invoked_subcommand is not None:
        return
    argv: list[str] = ctx.meta.get(ARGV) or []
    if not argv:
        typer.echo(ctx.get_help())
        raise typer.Exit(2)
    if inside_a_job(os.environ):
        raise typer.Exit(_in_line(argv, detach, timeout))
    queue = wiring.debussy().queue
    job = queue.submit(argv, os.getcwd(), caller_of(wiring.debussy()), timeout, os.environ, detached=detach)
    if detach:
        typer.echo(job.id)
        return
    raise typer.Exit(follow(queue, job))


@app.command("list")
@guarded
def list_jobs(as_json: Json = False) -> None:
    """The jobs, in the order they were asked: id, state, owner, when, command."""
    jobs = wiring.debussy().queue.list()
    typer.echo(json.dumps([j.model_dump() for j in jobs], indent=2) if as_json else jobs_text(jobs))


@app.command()
@guarded
def show(id: IdOption, as_json: Json = False) -> None:
    """A job: its state, its place in line and why it waits, when it was asked, started and ended, its return code."""
    output(wiring.debussy().queue.get(id), as_json, job_text)


@app.command("output")
@guarded
def job_output(id: IdOption, offset: Annotated[int, typer.Option(help="Read from this byte on.")] = 0) -> None:
    """What the job wrote, its output and its errors together, from byte `--offset` on."""
    typer.echo(wiring.debussy().queue.output(id, offset).text, nl=False)


def ceilings_text(c: QueueCeilings) -> str:
    return (
        f"cap {c.cap} ({c.cap_source}), from {c.cap_min} to {c.cap_max}; timeout {words(c.timeout_s)} ({c.timeout_source});"
        f" hold at {c.hold_at} ({c.hold_at_source});"
        f" memory {'no limit' if c.mem_mib == 0 else _size(c.mem_mib) + ' a job'} ({c.mem_source})"
        + (f"; paused since {c.paused_at}" if c.paused_at else "")
    )


@app.command()
@guarded
def ceilings(
    cap: Annotated[int | None, typer.Option("--cap", help="Set the most jobs running at once (1 to 8).")] = None,
    timeout: Annotated[
        str | None, typer.Option("--timeout", help="Set the timeout of a job that asks for none: 90, 90s, 45m, 2h (1 min to 24 h).")
    ] = None,
    hold_at: Annotated[
        str | None, typer.Option("--hold-at", help="Set the machine's level from which the line holds: warn or bad.")
    ] = None,
    mem: Annotated[
        str | None,
        typer.Option("--mem", help="Set the memory a job's whole tree may weigh: 8G, 512M, or MiB (64 MiB to 1 TiB); 0 is no limit."),
    ] = None,
    reset: Annotated[
        list[str] | None,
        typer.Option("--reset", help="Hand a ceiling back to the environment's, else the code's: cap, timeout, hold_at, mem."),
    ] = None,
    as_json: Json = False,
) -> None:
    """The ceilings of the line (the cap, the default timeout, the holding level, the memory limit); with an option, the Director sets them."""
    debussy = wiring.debussy()
    queue = debussy.queue
    if cap is None and timeout is None and hold_at is None and mem is None and not reset:
        shown = queue.ceilings()
    else:
        req = SetQueueCeilings(
            cap=cap,
            timeout_s=None if timeout is None else duration(timeout),
            hold_at=hold_at,
            mem_mib=None if mem is None else size(mem),
            reset=reset or [],
        )
        shown = queue.set_ceilings(req, caller_of(debussy))
    output(shown, as_json, ceilings_text)


@app.command()
@guarded
def cancel(id: IdOption) -> None:
    """Cancel a job: a waiting one never starts, a running one has its whole process group stopped (SIGTERM, then SIGKILL after 5 s).
    Its owner's or the Director's: another session is refused."""
    d = wiring.debussy()
    typer.echo(job_text(d.queue.cancel(id, caller_of(d))))


@app.command()
@guarded
def wait(id: IdOption, timeout: Annotated[float | None, typer.Option(help="Give up after this many seconds.")] = None) -> None:
    """Wait for a job to end: print it, and exit with its return code (124 when it still runs after `--timeout`, or expired)."""
    job = wiring.debussy().queue.wait(id, timeout)
    typer.echo(job_text(job))
    if job.state not in ("done", "cancelled", "expired"):
        raise typer.Exit(124)
    raise typer.Exit(_code(job))

"""run: the Queue brick in the CLI, `debussy run`. Each verb calls `Queue` and prints its view.

debussy run list [--json]     the jobs, in the order they were asked"""

from __future__ import annotations

import json

import typer

from debussy.queue import JobView
from debussy_cli import wiring
from debussy_cli.common import Json, guarded

app = typer.Typer(help="The line of long commands: what waits to run, and what ran.", no_args_is_help=True)


def jobs_text(jobs: list[JobView]) -> str:
    return "\n".join(f"{j.id}  {j.state:<8} {j.owner_name}  {j.requested_at}  {j.command}" for j in jobs) or "no job"


@app.command("list")
@guarded
def list_jobs(as_json: Json = False) -> None:
    """The jobs, in the order they were asked: id, state, owner, when, command."""
    jobs = wiring.debussy().queue.list()
    if as_json:
        typer.echo(json.dumps([j.model_dump() for j in jobs], indent=2))
    else:
        typer.echo(jobs_text(jobs))

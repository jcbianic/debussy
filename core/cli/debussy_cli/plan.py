"""plan: the Plan brick in the CLI, `debussy plan`. Each verb calls `Plan` and prints its view.

debussy plan idea --title … [--brief …] [--json]          an idea typed in, raw: it makes no card
debussy plan triage --id N --to raw|unclear|ready [--board … --type … --brief …]   sorted; ready needs a board, a type and a brief
debussy plan drop --id N --reason …                       dropped, with why
debussy plan merge --id N --into M                        merged into another intake
debussy plan show [--json]                                the intakes still to triage"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.plan import Change, Cut, NewIdea, PlanView, intake_key
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(
    help="The plan: take an idea in before any card, sort it (ready, unclear), drop it with a reason, merge it into another.",
    no_args_is_help=True,
)

Id = Annotated[int, typer.Option("--id", help="The intake's number.")]


def _decide(id: int, change: Change, said: str) -> None:
    debussy = wiring.debussy()
    debussy.plans.set(intake_key(id), change, caller_of(debussy))
    typer.echo(f"{id} {said}")


def show_text(p: PlanView) -> str:
    return "\n".join([f"to triage ({len(p.triage)})", *(f"  {i.key.split(':')[1]}  {i.triage}  {i.title}" for i in p.triage)])


@app.command()
@guarded
def idea(
    title: Annotated[str, typer.Option(help="What the idea is, in a line.")],
    brief: Annotated[str, typer.Option(help="What it is for, in a few words.")] = "",
    as_json: Json = False,
) -> None:
    """Take an idea into the plan, raw: no card is born."""
    debussy = wiring.debussy()
    made = debussy.plans.create(NewIdea(title=title, brief=brief), caller_of(debussy))
    output(made, as_json, lambda i: f"idea {i.key.split(':')[1]} « {i.title} »")


@app.command()
@guarded
def triage(
    id: Id,
    to: Annotated[str, typer.Option("--to", help="raw, unclear (to be made precise) or ready.")],
    board: Annotated[str | None, typer.Option(help="The board it will be armed on.")] = None,
    type: Annotated[str | None, typer.Option(help="The type of card it will be.")] = None,
    brief: Annotated[str | None, typer.Option(help="What it asks.")] = None,
) -> None:
    """Sort an intake: ready (a board, a type and a brief), unclear, or raw again."""
    _decide(id, Change.triaged(to, board=board, type=type, brief=brief), f"is {to}")


@app.command()
@guarded
def drop(id: Id, reason: Annotated[str, typer.Option(help="Why it is dropped.")]) -> None:
    """Drop an intake, with a reason: it leaves the plan."""
    _decide(id, Change.dropped(reason), "dropped")


@app.command()
@guarded
def merge(id: Id, into: Annotated[int, typer.Option("--into", help="The intake it joins.")]) -> None:
    """Merge an intake into another, which is neither itself, dropped, nor merged."""
    _decide(id, Change.merged(intake_key(into)), f"merged into {into}")


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """The plan's intakes still to triage."""
    output(wiring.debussy().plans.read(Cut()), as_json, show_text)

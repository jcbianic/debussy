"""plan: the Plan brick in the CLI, `debussy plan`. Each verb calls `Plan` and prints its view.

debussy plan idea --title … [--brief …] [--json]          an idea typed in, raw: it makes no card
debussy plan triage --id N --to raw|unclear|ready [--board … --type … --brief …]   sorted; ready needs a board, a type and a brief
debussy plan drop --id N --reason …                       dropped, with why
debussy plan merge --id N --into M                        merged into another intake
debussy plan show [--board ID[,ID…]] [--json]               the intakes still to triage (of those boards, then those without a board, when limited)
debussy plan issues [--fresh] [--json]                    the issues of the boards' groups still to take in (GitHub is asked anew with --fresh)
debussy plan take --board … [--group …] --number N        an issue taken into the plan, raw
debussy plan arm --id N [--json]                          a ready intake armed: its card is born, once (an idea by a new card, an issue by arming it); the Director's alone (exit 3 for a session)
debussy plan talk --agent … [--conversation … | --new] [--json] "…"   a message to a recruit of the plan (`recruits` of `plans/plan.toml`), read-only; the Director's act, exit 3 for a session or an agent outside the team
debussy plan feature add --title … [--destination …] [--json]   a feature: a title and what is true once its intakes are finished
debussy plan attach --id N --feature M                    an intake attached to a feature, whose horizon it takes
debussy plan block --id N [--by M …]                      an intake made to wait for others (the set is replaced; none: it waits for nothing)
debussy plan release add --name … [--date AAAA-MM-JJ] [--json]   a release: features gathered for a delivery, ordered, with an indicative date
debussy plan release attach --feature N --release M       a feature filed in a release, whose horizon it takes (`--release 0`: taken out)
debussy plan release deliver --id N                       a release delivered: the Director's alone (exit 3 for a session); it freezes the release
debussy plan place --id N --horizon … [--after M]         an intake put in a horizon, after another ("" the first place)"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.kernel.errors import invalid
from debussy.plan import Cut, NewFeature, NewIdea, NewRelease, PlanChange, PlanIssues, PlanView, TakeIssue, intake_key
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(
    help="The plan: take an idea in before any card, sort it (ready, unclear), drop it with a reason, merge it into another.",
    no_args_is_help=True,
)

feature_app = typer.Typer(help="The plan's features: intakes gathered under a destination.", no_args_is_help=True)
app.add_typer(feature_app, name="feature")

release_app = typer.Typer(help="The plan's releases: features gathered for a delivery, delivered by the Director.", no_args_is_help=True)
app.add_typer(release_app, name="release")

Id = Annotated[int, typer.Option("--id", help="The intake's number.")]


def _decide(id: int, change: PlanChange, said: str) -> None:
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
    _decide(id, PlanChange.triaged(to, board=board, type=type, brief=brief), f"is {to}")


@app.command()
@guarded
def drop(id: Id, reason: Annotated[str, typer.Option(help="Why it is dropped.")]) -> None:
    """Drop an intake, with a reason: it leaves the plan."""
    _decide(id, PlanChange.dropped(reason), "dropped")


@app.command()
@guarded
def merge(id: Id, into: Annotated[int, typer.Option("--into", help="The intake it joins.")]) -> None:
    """Merge an intake into another, which is neither itself, dropped, nor merged."""
    _decide(id, PlanChange.merged(intake_key(into)), f"merged into {into}")


@app.command()
@guarded
def address(id: Id, director: Annotated[str, typer.Option("--director", help="The Director's login; empty: nobody.")] = "") -> None:
    """Address an intake to a Director: its card is born in their name. Without --director, to nobody. An inactive login is invalid (exit 2)."""
    _decide(id, PlanChange.addressed(director), f"addressed to {director.strip() or 'nobody'}")


@app.command()
@guarded
def show(
    board: Annotated[
        str, typer.Option(help="Limit the plan to these boards (a comma-separated list); the ideas without a board stay.")
    ] = "",
    as_json: Json = False,
) -> None:
    """The plan's intakes still to triage."""
    boards = tuple(dict.fromkeys(b for b in (x.strip() for x in board.split(",")) if b))
    output(wiring.debussy().plans.read(Cut(boards=boards), caller_of(wiring.debussy())), as_json, show_text)


def issues_text(p: PlanIssues) -> str:
    lines = [f"issues ({len(p.issues)})", *(f"  {i.source}  {i.board}/{i.group}  {i.title}" for i in p.issues)]
    return "\n".join([*lines, f"failure: {p.failure}"] if p.failure else lines)


@app.command()
@guarded
def issues(
    fresh: Annotated[bool, typer.Option(help="Ask GitHub anew: the issues are read from it, never polled.")] = False, as_json: Json = False
) -> None:
    """The issues of the boards' groups still to take into the plan."""
    output(wiring.debussy().plans.issues(fresh), as_json, issues_text)


@app.command()
@guarded
def take(
    board: Annotated[str, typer.Option(help="The board whose group offers the issue.")],
    number: Annotated[int, typer.Option(help="The issue's number.")],
    group: Annotated[str, typer.Option(help="Its issue group (the first when empty).")] = "",
    as_json: Json = False,
) -> None:
    """Take an issue into the plan, raw: it is an intake like an idea, and its group offers it no more."""
    debussy = wiring.debussy()
    made = debussy.plans.take(TakeIssue(board=board, group=group, number=number), caller_of(debussy))
    output(made, as_json, lambda i: f"issue {i.key.split(':')[1]} « {i.title} »")


@app.command()
@guarded
def arm(id: Id, as_json: Json = False) -> None:
    """Arm a ready intake: its card is born on its board, by the common creation. An intake not ready or already armed is refused (exit 3)."""
    debussy = wiring.debussy()
    card = debussy.plans.arm(intake_key(id), caller_of(debussy))
    output(card, as_json, lambda c: f"{id} armed: card {c.id} « {c.title} » on {c.board}")


@app.command()
@guarded
def talk(
    text: Annotated[list[str] | None, typer.Argument(help="What to say (words joined).")] = None,
    agent: Annotated[str, typer.Option(help="A recruit of the plan's team (`recruits` of `plans/plan.toml`).")] = "",
    conversation: Annotated[str, typer.Option("--conversation", help="The conversation to speak in, by its name (archived or not).")] = "",
    new: Annotated[bool, typer.Option("--new", help="Begin another conversation with the recruit.")] = False,
    as_json: Json = False,
) -> None:
    """Say something to a recruit of the plan, in one of its conversations about it (by default the newest not archived; the first message
    opens it): it reads the plan and sorts it, held to read only, and arming is refused it. The Director's act: refused inside a session
    (exit 3), and for an agent that is not of the team (`NOT_RECRUIT`)."""
    if not agent:
        raise invalid("AGENT", "give --agent")
    debussy = wiring.debussy()
    told = debussy.plans.talk(agent, " ".join(text or []), caller_of(debussy), conversation=conversation, new=new)
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@app.command()
@guarded
def block(
    id: Id,
    by: Annotated[list[int] | None, typer.Option("--by", help="An intake it waits for; repeat it. None: it waits for nothing.")] = None,
) -> None:
    """Make an intake wait for others: they replace the ones it had. A cycle, or an intake already armed, is refused (exit 3)."""
    blockers = by or []
    _decide(id, PlanChange.blocked_by(*(intake_key(n) for n in blockers)), f"blocked by {', '.join(map(str, blockers)) or 'nothing'}")


@app.command()
@guarded
def place(
    id: Id,
    horizon: Annotated[str, typer.Option(help="The horizon it goes to (empty: none).")],
    after: Annotated[int | None, typer.Option(help="The intake it follows there (none: the first place).")] = None,
) -> None:
    """Put an intake in a horizon, after another: its place there, and nothing else, changes."""
    _decide(id, PlanChange.placed(horizon, after=intake_key(after) if after else ""), f"placed in {horizon}")


@feature_app.command("add")
@guarded
def feature_add(
    title: Annotated[str, typer.Option(help="What the feature is, in a line.")],
    destination: Annotated[str, typer.Option(help="What is true once its intakes are finished, in a line or two.")] = "",
    as_json: Json = False,
) -> None:
    """Make a feature: it gathers intakes, and sits in no horizon until placed."""
    debussy = wiring.debussy()
    made = debussy.plans.create(NewFeature(title=title, destination=destination), caller_of(debussy))
    output(made, as_json, lambda f: f"feature {f.key.split(':')[1]} « {f.title} »")


@app.command()
@guarded
def attach(id: Id, feature: Annotated[int, typer.Option("--feature", help="The feature's number.")]) -> None:
    """Attach an intake to a feature: its own horizon goes, it takes the feature's."""
    _decide(id, PlanChange.attached(f"feature:{feature}"), f"attached to feature {feature}")


@release_app.command("add")
@guarded
def release_add(
    name: Annotated[str, typer.Option(help="What the release is called.")],
    date: Annotated[str, typer.Option(help="Its indicative date, AAAA-MM-JJ.")] = "",
    as_json: Json = False,
) -> None:
    """Make a release: it gathers features, last in the order."""
    debussy = wiring.debussy()
    made = debussy.plans.create(NewRelease(name=name, date=date), caller_of(debussy))
    output(made, as_json, lambda r: f"release {r.key.split(':')[1]} « {r.name} »")


@release_app.command("attach")
@guarded
def release_attach(
    feature: Annotated[int, typer.Option("--feature", help="The feature's number.")],
    release: Annotated[int, typer.Option("--release", help="The release's number; 0 takes the feature out of its release.")],
) -> None:
    """File a feature in a release: its own horizon goes, it takes the release's. A delivered release is frozen (exit 3)."""
    debussy = wiring.debussy()
    debussy.plans.set(f"feature:{feature}", PlanChange.filed(f"release:{release}" if release else ""), caller_of(debussy))
    typer.echo(f"feature {feature} filed in release {release}" if release else f"feature {feature} taken out of its release")


@release_app.command("deliver")
@guarded
def release_deliver(id: Annotated[int, typer.Option("--id", help="The release's number.")]) -> None:
    """Mark a release delivered: the Director's alone (exit 3 for a session), once. It freezes the release and leaves the plan's read."""
    debussy = wiring.debussy()
    debussy.plans.set(f"release:{id}", PlanChange.delivered(), caller_of(debussy))
    typer.echo(f"release {id} delivered")

"""agent: the noun of the Agent brick. Each verb parses its options, calls `Assignments`, prints the view.

    debussy assignment list [--owner O] [--role R] [-a] [--limit N] [--offset N] [--json]
        the assignments not archived, newest first (-a: the archived ones too): a role held for an owner, played by sessions
    debussy assignment show --name N [--json]
        an assignment: its role, its owner, who asked for it, its current session and all its sessions, what they cost
    debussy agent list [--json]
        every agent declared, by the core and by the instance's `agents/`: who declares it, its assignments and their cost

An assignment is its name or its key (`--name assignment:3`). It is spoken to through the brick of its owner, which makes it born when it has
to."""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.agent import AgentListing, AssignmentDetail, AssignmentListing, AssignmentView
from debussy.kernel.errors import invalid
from debussy_cli import wiring
from debussy_cli.common import Json, guarded, output

agents = typer.Typer(help="Agents: who the instance declares, one file each in its `agents/`. List them.", no_args_is_help=True)
app = typer.Typer(help="Assignments: a role held for an owner, played by sessions. List them, read one.", no_args_is_help=True)

Name = Annotated[str, typer.Option("--name", "--id", help="An assignment: its name, or its key (assignment:3).")]


def line(a: AssignmentView) -> str:
    session = f"{a.current.name} {a.current.status}" if a.current else "no session"
    return f"{a.key:<9} {a.name:<20} {a.role:<18} for {a.owner_name:<16} {session}  ${a.cost_usd:.2f}" + (
        "  archived" if a.archived else ""
    )


@app.command("list")
@guarded
def list_(
    owner: Annotated[
        str, typer.Option(help="Only the assignments of this owner: director, assignment:3, or <kind>:<ref> of a brick above.")
    ] = "",
    role: Annotated[str, typer.Option(help="Only this role.")] = "",
    every: Annotated[bool, typer.Option("-a", "--all", help="Archived assignments too.")] = False,
    limit: Annotated[int, typer.Option(min=0, help="At most N assignments (0: all).")] = 0,
    offset: Annotated[int, typer.Option(min=0, help="Skip the first N assignments.")] = 0,
    as_json: Json = False,
) -> None:
    """The assignments not archived, newest first: each with its role, its owner, its current session and what its sessions cost."""

    def text(listing: AssignmentListing) -> str:
        return "\n".join([*(line(a) for a in listing.assignments), f"-- {len(listing.assignments)} of {listing.total} assignment(s)"])

    listing = wiring.debussy().assignments.list(owner=owner, role=role, archived=None if every else False, limit=limit, offset=offset)
    output(listing, as_json, text)


@app.command()
@guarded
def show(name: Name = "", as_json: Json = False) -> None:
    """An assignment: its role, its owner, who asked for it, its current session and all its sessions, what they cost."""
    if not name.strip():
        raise invalid("NAME", "donnez une affectation : --name <nom> ou --name assignment:<id>")

    def text(d: AssignmentDetail) -> str:
        a = d.assignment
        lines = [
            f"{a.key}  {a.name}" + (f"  « {a.title} »" if a.title else "") + ("  archived" if a.archived else ""),
            f"role {a.role}  for {a.owner_name}  asked by {a.requester_name}  born {a.born_at}",
            f"model {a.model or '-'}  effort {a.effort or '-'}  in {a.cwd or '-'}  cost ${a.cost_usd:.2f}",
            f"current session {a.current.name} {a.current.status}" if a.current else "no session yet: its first message starts one",
        ]
        lines += [f"session {s.name} {s.status}  ${s.cost_usd:.2f}" + ("  archived" if s.archived else "") for s in d.sessions]
        return "\n".join(lines)

    output(wiring.debussy().assignments.get(name), as_json, text)


@agents.command("list")
@guarded
def list_agents(as_json: Json = False) -> None:
    """Every agent declared, by the core and by the instance's `agents/`: who declares it, its model and effort, how many assignments
    have it and what they cost. A file that does not read, or one in the former `roles/`, is listed with why."""

    def text(listing: AgentListing) -> str:
        lines = []
        for r in listing.agents:
            lines.append(
                f"{r.id:<20} {'+'.join(r.declared_by) or '-':<14} model {r.model or '-':<8} effort {r.effort or '-':<7}"
                f" {r.assignments} assignment(s)  ${r.cost_usd:.2f}" + (f"  as {r.name}" if r.name else "")
            )
            if r.error:
                lines.append(f"  ! {r.error}")
        return "\n".join(lines) if lines else "no agent declared"

    output(wiring.debussy().assignments.agents(), as_json, text)

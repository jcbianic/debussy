"""agent: the noun of the Agent brick. Each verb parses its options, calls `Agents`, prints the view.

    debussy agent list [--owner O] [--role R] [-a] [--limit N] [--offset N] [--json]
        the agents not archived, newest first (-a: the archived ones too): a role held for an owner, played by sessions
    debussy agent show --name N [--json]
        an agent: its role, its owner, who asked for it, its current session and all its sessions, what they cost
    debussy agent roles [--json]
        every role declared, by the core and by the instance's `roles/`: what each is, who declares it, its agents and their cost

An agent is its name or its key (`--name agent:3`). It is spoken to through the brick of its owner, which makes it born when it has
to."""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.agent import AgentDetail, AgentListing, AgentView, RoleListing
from debussy.kernel.errors import invalid
from debussy_cli import wiring
from debussy_cli.common import Json, guarded, output

app = typer.Typer(help="Agents: a role held for an owner, played by sessions. List them, read one.", no_args_is_help=True)

Name = Annotated[str, typer.Option("--name", "--id", help="An agent: its name, or its key (agent:3).")]


def line(a: AgentView) -> str:
    session = f"{a.current.name} {a.current.status}" if a.current else "no session"
    return f"{a.key:<9} {a.name:<20} {a.role:<18} for {a.owner_name:<16} {session}  ${a.cost_usd:.2f}" + (
        "  archived" if a.archived else ""
    )


@app.command("list")
@guarded
def list_(
    owner: Annotated[str, typer.Option(help="Only the agents of this owner: director, agent:3, or <kind>:<ref> of a brick above.")] = "",
    role: Annotated[str, typer.Option(help="Only this role.")] = "",
    every: Annotated[bool, typer.Option("-a", "--all", help="Archived agents too.")] = False,
    limit: Annotated[int, typer.Option(min=0, help="At most N agents (0: all).")] = 0,
    offset: Annotated[int, typer.Option(min=0, help="Skip the first N agents.")] = 0,
    as_json: Json = False,
) -> None:
    """The agents not archived, newest first: each with its role, its owner, its current session and what its sessions cost."""

    def text(listing: AgentListing) -> str:
        return "\n".join([*(line(a) for a in listing.agents), f"-- {len(listing.agents)} of {listing.total} agent(s)"])

    listing = wiring.debussy().agents.list(owner=owner, role=role, archived=None if every else False, limit=limit, offset=offset)
    output(listing, as_json, text)


@app.command()
@guarded
def show(name: Name = "", as_json: Json = False) -> None:
    """An agent: its role, its owner, who asked for it, its current session and all its sessions, what they cost."""
    if not name.strip():
        raise invalid("NAME", "donnez un agent : --name <nom> ou --name agent:<id>")

    def text(d: AgentDetail) -> str:
        a = d.agent
        lines = [
            f"{a.key}  {a.name}" + (f"  « {a.title} »" if a.title else "") + ("  archived" if a.archived else ""),
            f"role {a.role}  for {a.owner_name}  asked by {a.requester_name}  born {a.born_at}",
            f"model {a.model or '-'}  effort {a.effort or '-'}  in {a.cwd or '-'}  cost ${a.cost_usd:.2f}",
            f"current session {a.current.name} {a.current.status}" if a.current else "no session yet: its first message starts one",
        ]
        lines += [f"session {s.name} {s.status}  ${s.cost_usd:.2f}" + ("  archived" if s.archived else "") for s in d.sessions]
        return "\n".join(lines)

    output(wiring.debussy().agents.get(name), as_json, text)


@app.command()
@guarded
def roles(as_json: Json = False) -> None:
    """Every role declared, by the core and by the instance's `roles/`: who declares it, its model and effort, its persona, how many
    agents have it and what they cost. A role file that does not read is listed with why."""

    def text(listing: RoleListing) -> str:
        lines = []
        for r in listing.roles:
            lines.append(
                f"{r.id:<20} {'+'.join(r.declared_by) or '-':<14} model {r.model or '-':<8} effort {r.effort or '-':<7}"
                f" {r.agents} agent(s)  ${r.cost_usd:.2f}" + (f"  as {r.name}" if r.name else "")
            )
            if r.error:
                lines.append(f"  ! {r.error}")
        return "\n".join(lines) if lines else "no role declared"

    output(wiring.debussy().agents.roles(), as_json, text)

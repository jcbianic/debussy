"""skill: the skills of an agent and the libraries they come from (ADR 0066). Each verb parses its options, calls `Assignments.skills`, prints.

    debussy agent skill list [--id AGENT] [--json]       the skills the instance's libraries hold, those installed on the agent marked
    debussy agent skill show --skill NAME [--json]       a skill to read before installing it: its SKILL.md and its files
    debussy agent skill usage --id AGENT [--json]        what it did with them over all its sessions: calls, last use, never used
    debussy agent skill add --id AGENT --skill NAME…     skills installed on an agent, written in its file (not committed); a name
                                                         the catalogue does not hold is refused (1), nothing is written
    debussy agent skill remove --id AGENT --skill NAME…  skills uninstalled
    debussy skills source add --source REF               plug a library in: `owner/repo`, the address of a Git repository or a folder
                                                         (/…, ./…, ~/…); a source with no skill is refused (2)
    debussy skills source list|remove|update [--source REF]    the libraries, one unplugged, the Git ones brought up to date

Installing and plugging are the Director's (3 from a session). A session born afterwards has the new skills."""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.agent import SkillUsage
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

agent_skill = typer.Typer(help="The skills of an agent: those the instance's libraries hold, installed on it or not.", no_args_is_help=True)
skills = typer.Typer(help="The libraries of skills the instance plugs in.", no_args_is_help=True)
source = typer.Typer(help="Plug in, list, update and unplug a library: a Git repository (owner/repo) or a folder.", no_args_is_help=True)
skills.add_typer(source, name="source")

Id = Annotated[str, typer.Option("--id", help="An agent's id.")]
Names = Annotated[list[str], typer.Option("--skill", help="A skill's name; repeat it for several.")]
Source = Annotated[str, typer.Option("--source", help="A library: owner/repo, the address of a Git repository, or a folder.")]


@agent_skill.command("list")
@guarded
def list_(id: Annotated[str, typer.Option("--id", help="Mark the skills installed on this agent.")] = "", as_json: Json = False) -> None:
    """The skills the instance's libraries hold; with --id, those installed on that agent."""
    found = wiring.debussy().assignments.skills.catalogue(id)
    if as_json:
        typer.echo("[" + ",".join(s.model_dump_json() for s in found) + "]")
    else:
        typer.echo(
            "\n".join(f"{'*' if s.installed else ' '} {s.name:<24} {s.description}  [{s.source}]" for s in found)
            or "no skill: plug a library in"
        )


@agent_skill.command()
@guarded
def show(skill: Annotated[str, typer.Option("--skill", help="A skill's name.")], as_json: Json = False) -> None:
    """A skill of the catalogue: where it comes from, its SKILL.md and the other files of its folder."""
    output(
        wiring.debussy().assignments.skills.show(skill),
        as_json,
        lambda s: f"{s.name}  [{s.source}]\n{s.description}\n\n{s.text}" + ("\nfiles: " + ", ".join(s.files) if s.files else ""),
    )


@agent_skill.command()
@guarded
def usage(id: Id, as_json: Json = False) -> None:
    """What an agent did with its skills over all its sessions: calls, last use, or never used (reads their streams)."""
    found = wiring.debussy().assignments.skill_usage(id)
    if as_json:
        typer.echo("[" + ",".join(u.model_dump_json() for u in found) + "]")
    else:
        typer.echo("\n".join(usage_line(u) for u in found) or f"{id}: no skill installed, none called")


def usage_line(u: SkillUsage) -> str:
    use = "never used" if u.never_used else f"{u.calls} call(s), last {u.last_used or '-'}"
    return f"{u.name:<24} {use}" + ("" if u.installed else "  (not installed)") + ("" if u.in_catalogue else "  (in no library)")


@agent_skill.command()
@guarded
def add(id: Id, skill: Names) -> None:
    """Install skills on an agent: its file's `skills`, written (not committed). Refused when the catalogue does not hold a name."""
    d = wiring.debussy()
    typer.echo(f"{id}: " + ", ".join(d.assignments.skills.install(id, skill, caller_of(d))))


@agent_skill.command()
@guarded
def remove(id: Id, skill: Names) -> None:
    """Uninstall skills from an agent."""
    d = wiring.debussy()
    typer.echo(f"{id}: " + (", ".join(d.assignments.skills.uninstall(id, skill, caller_of(d))) or "no skill"))


@source.command("add")
@guarded
def source_add(source: Source, as_json: Json = False) -> None:
    """Plug a library in: its SKILL.md files are indexed; a source with no skill is refused."""
    d = wiring.debussy()
    output(
        d.assignments.skills.add(source, caller_of(d)),
        as_json,
        lambda s: f"plugged {s.source}: {s.skills} skill(s) (skills.toml, not committed)",
    )


@source.command("list")
@guarded
def source_list(as_json: Json = False) -> None:
    """The libraries plugged in, with how many skills each holds."""
    found = wiring.debussy().assignments.skills.sources()
    if as_json:
        typer.echo("[" + ",".join(s.model_dump_json() for s in found) + "]")
    else:
        typer.echo("\n".join(f"{s.source:<40} {s.kind:<7} {s.skills} skill(s)" for s in found) or "no library plugged in")


@source.command("remove")
@guarded
def source_remove(source: Source) -> None:
    """Unplug a library (a Git one loses its copy)."""
    d = wiring.debussy()
    d.assignments.skills.remove(source, caller_of(d))
    typer.echo(f"unplugged {source}")


@source.command("update")
@guarded
def source_update(source: Annotated[str, typer.Option("--source", help="One library (default: every Git one).")] = "") -> None:
    """Bring the Git libraries up to date."""
    d = wiring.debussy()
    typer.echo(
        "\n".join(f"{s.source}: {s.skills} skill(s)" for s in d.assignments.skills.update(source, caller_of(d))) or "no library plugged in"
    )

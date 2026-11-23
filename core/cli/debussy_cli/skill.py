"""skill: the skills of an agent, the instance's catalogue and the libraries they come from (ADR 0066, ADR 0077). Each verb parses its
options, calls `Assignments.skills`, prints.

    debussy agent skill list [--id AGENT] [--json]       every skill: the instance's (skills/), pulled, or offered by a library, with its
                                                         version and its update; those installed on the agent marked
    debussy agent skill show --skill NAME [--json]       a skill to read: its SKILL.md, its files, what its update changes
    debussy agent skill usage --id AGENT [--json]        what it did with them over all its sessions: calls, last use, never used
    debussy agent skill add --id AGENT --skill NAME…     skills installed on an agent, written in its file; one a library offers is
                                                         pulled first; a name no library holds is refused (1), nothing is written
    debussy agent skill remove --id AGENT --skill NAME…  skills uninstalled
    debussy skills pull --skill NAME…                    skills of the libraries pulled: pinned at their version in library.toml
    debussy skills upgrade [--skill NAME…]               skills pulled moved to their update (each that has one, by default)
    debussy skills own --skill NAME                      a skill pulled made the instance's own: copied into skills/, to edit
    debussy skills write --skill NAME [--description T]  a skill of the instance written from nothing, in skills/
    debussy skills drop --skill NAME…                    skills out of the catalogue; refused (3) while an agent installs one
    debussy skills source add --source REF               plug a library in: `owner/repo` or the address of a Git repository, or
                                                         one folder of it (`owner/repo/<folder>`, or GitHub's `…/tree/<branch>/
                                                         <folder>` on its default branch); a folder of this machine, or a library
                                                         with no skill, is refused (2)
    debussy instance avatars list|pull                   see instance_avatars.py: the avatars those libraries offer in avatars/
    debussy skills source list|remove|update [--source REF]    the libraries, one unplugged, their copies read again

All but reading are the Director's (3 from a session). A session born afterwards has the new skills."""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.agent import LibrarySkill, SkillSource, SkillUsage
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

agent_skill = typer.Typer(help="The skills of an agent: those the instance's libraries hold, installed on it or not.", no_args_is_help=True)
skills = typer.Typer(help="The instance's skills: pulled from its libraries, or its own in skills/.", no_args_is_help=True)
source = typer.Typer(
    help="Plug in, list, check and unplug a library: a Git repository (owner/repo), or one folder of it (owner/repo/folder).",
    no_args_is_help=True,
)
skills.add_typer(source, name="source")

Id = Annotated[str, typer.Option("--id", help="An agent's id.")]
Names = Annotated[list[str], typer.Option("--skill", help="A skill's name; repeat it for several.")]
Source = Annotated[
    str, typer.Option("--source", help="A library: owner/repo, the address of a Git repository, or a folder of it (owner/repo/folder).")
]


@agent_skill.command("list")
@guarded
def list_(id: Annotated[str, typer.Option("--id", help="Mark the skills installed on this agent.")] = "", as_json: Json = False) -> None:
    """Every skill: the instance's, pulled (with its version, and its update), or offered by a library; with --id, those installed on
    that agent marked."""
    found = wiring.debussy().assignments.skills.catalogue(id)
    if as_json:
        typer.echo("[" + ",".join(s.model_dump_json() for s in found) + "]")
    else:
        typer.echo("\n".join(catalogue_line(s) for s in found) or "no skill: plug a library in")


def catalogue_line(s: LibrarySkill) -> str:
    state = {"own": "own", "pulled": f"@{s.version}", "library": "offered"}[s.state]
    update = f"  update {s.update}" if s.update else ""
    return f"{'*' if s.installed else ' '} {s.name:<24} {state:<9} {s.description}  [{s.source}]{update}"


@agent_skill.command()
@guarded
def show(skill: Annotated[str, typer.Option("--skill", help="A skill's name.")], as_json: Json = False) -> None:
    """A skill of the catalogue: where it comes from, its SKILL.md, the other files of its folder and what its update changes."""
    output(
        wiring.debussy().assignments.skills.show(skill),
        as_json,
        lambda s: (
            catalogue_line(s.skill).strip()
            + f"\n\n{s.text}"
            + ("\nfiles: " + ", ".join(s.files) if s.files else "")
            + ("\n\nupdate:\n" + "\n".join(s.diff) if s.diff else "")
        ),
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
    """Install skills on an agent: its file's `skills`, written; one a library offers is pulled first. Refused when no library holds a name."""
    d = wiring.debussy()
    typer.echo(f"{id}: " + ", ".join(d.assignments.skills.install(id, skill, caller_of(d))))


@agent_skill.command()
@guarded
def remove(id: Id, skill: Names) -> None:
    """Uninstall skills from an agent."""
    d = wiring.debussy()
    typer.echo(f"{id}: " + (", ".join(d.assignments.skills.uninstall(id, skill, caller_of(d))) or "no skill"))


@skills.command()
@guarded
def pull(skill: Names) -> None:
    """Pull skills from the libraries that offer them: pinned at the version their copy holds (library.toml), downloaded."""
    d = wiring.debussy()
    typer.echo("pulled: " + (", ".join(d.assignments.skills.pull(skill, caller_of(d))) or "nothing new"))


@skills.command()
@guarded
def upgrade(skill: Annotated[list[str], typer.Option("--skill", help="A skill pulled (default: each that has an update).")] = []) -> None:  # noqa: B006
    """Move skills pulled to their update: the version their library's copy holds (`skills source update` reads it again first)."""
    d = wiring.debussy()
    typer.echo("upgraded: " + (", ".join(d.assignments.skills.upgrade(skill, caller_of(d))) or "nothing"))


@skills.command()
@guarded
def own(skill: Annotated[str, typer.Option("--skill", help="A skill pulled.")]) -> None:
    """Make a skill pulled the instance's own: copied into skills/, to edit; it follows its library no more."""
    d = wiring.debussy()
    d.assignments.skills.own(skill, caller_of(d))
    typer.echo(f"skills/{skill}: the instance's own")


@skills.command()
@guarded
def write(
    skill: Annotated[str, typer.Option("--skill", help="Its name: lowercase, digits, -, _, .")],
    description: Annotated[str, typer.Option("--description", help="When to use it, in a sentence.")] = "",
) -> None:
    """Write a skill of the instance from nothing: skills/<name>/SKILL.md, to fill."""
    d = wiring.debussy()
    d.assignments.skills.write(skill, description, caller_of(d))
    typer.echo(f"skills/{skill}/SKILL.md written")


@skills.command()
@guarded
def drop(skill: Names) -> None:
    """Take skills out of the catalogue: a pulled one unpinned, one of the instance deleted. Refused while an agent installs one."""
    d = wiring.debussy()
    typer.echo("dropped: " + ", ".join(d.assignments.skills.drop(skill, caller_of(d))))


def _avatars(s: SkillSource) -> str:
    return f", {s.offers['avatar']} avatar(s)" if s.offers.get("avatar") else ""


@source.command("add")
@guarded
def source_add(source: Source, as_json: Json = False) -> None:
    """Plug a library in: its SKILL.md files and its avatars/ are indexed; a source with neither is refused."""
    d = wiring.debussy()
    output(
        d.assignments.skills.add(source, caller_of(d)),
        as_json,
        lambda s: f"plugged {s.source}: {s.available} skill(s) offered{_avatars(s)}; pull the ones the instance wants",
    )


@source.command("list")
@guarded
def source_list(as_json: Json = False) -> None:
    """The libraries plugged in: the skills each offers, those pulled from it, those installed on an agent."""
    found = wiring.debussy().assignments.skills.sources()
    if as_json:
        typer.echo("[" + ",".join(s.model_dump_json() for s in found) + "]")
    else:
        typer.echo(
            "\n".join(
                f"{s.source:<40} {s.commit or '-':<8} available {'-' if s.available is None else s.available}"
                f"  pulled {s.pulled}  adopted {s.adopted}{_avatars(s)}" + (f"  {s.problem}" if s.problem else "")
                for s in found
            )
            or "no library plugged in"
        )


@source.command("remove")
@guarded
def source_remove(source: Source) -> None:
    """Unplug a library: its pins and its copy go; refused while an agent installs one of its skills."""
    d = wiring.debussy()
    d.assignments.skills.remove(source, caller_of(d))
    typer.echo(f"unplugged {source}")


@source.command("update")
@guarded
def source_update(source: Annotated[str, typer.Option("--source", help="One library (default: each).")] = "") -> None:
    """Read the libraries' copies again: what the updates of the skills pulled are read against."""
    d = wiring.debussy()
    typer.echo(
        "\n".join(
            f"{s.source}: {'-' if s.available is None else s.available} skill(s)" for s in d.assignments.skills.update(source, caller_of(d))
        )
        or "no library plugged in"
    )

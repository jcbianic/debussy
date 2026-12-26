"""skill: the skills of an agent, the instance's catalogue and the libraries they come from (ADR 0066, ADR 0077). Each verb parses its
options, calls `Upstream.skills`, prints.

    debussy agent skill list [--id AGENT] [--json]       every skill: the instance's (skills/), pulled, or offered by a library, with its
                                                         version and its update; those installed on the agent marked
    debussy agent skill show --skill NAME [--json]       a skill to read: its SKILL.md, its files, what its update changes
    debussy agent skill usage --id AGENT [--json]        what it did with them over all its sessions: calls, last use, never used
    debussy agent edit --id AGENT --add-skill NAME…      skills installed on an agent, or uninstalled (--remove-skill): agent.py
    debussy skills pull --skill NAME…                    skills of the libraries pulled: pinned at their version in library.toml
    debussy skills upgrade [--skill NAME…]               skills pulled moved to their update (each that has one, by default)
    debussy skills plugin --source S --folder F          a folder of a source pinned whole as a plugin, at the commit its copy holds
    debussy skills unlock --skill NAME                   a skill made callable by the model: its disable-model-invocation line removed (made own first)
    debussy skills own --skill NAME                      a skill pulled made the instance's own: copied into skills/, to edit
    debussy skills write --skill NAME [--description T]  a skill of the instance written from nothing, in skills/
    debussy skills drop --skill NAME…                    skills out of the catalogue; refused (3) while an agent installs one
    debussy instance avatars list|pull                   see instance_avatars.py: the avatars those libraries offer in avatars/

All but reading are the Director's (3 from a session). A session born afterwards has the new skills."""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.agent import SkillUsage
from debussy.library import LibrarySkill
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

agent_skill = typer.Typer(help="The skills of an agent: those the instance's libraries hold, installed on it or not.", no_args_is_help=True)
skills = typer.Typer(help="The instance's skills: pulled from its libraries, or its own in skills/.", no_args_is_help=True)

Id = Annotated[str, typer.Option("--id", help="An agent's id.")]
Names = Annotated[list[str], typer.Option("--skill", help="A skill's name; repeat it for several.")]


@agent_skill.command("list")
@guarded
def list_(id: Annotated[str, typer.Option("--id", help="Mark the skills installed on this agent.")] = "", as_json: Json = False) -> None:
    """Every skill: the instance's, pulled (with its version, and its update), or offered by a library; with --id, those installed on
    that agent marked."""
    found = wiring.debussy().library.skills.catalogue(id)
    if as_json:
        typer.echo("[" + ",".join(s.model_dump_json() for s in found) + "]")
    else:
        typer.echo("\n".join(catalogue_line(s) for s in found) or "no skill: plug a library in")


def brings(s: LibrarySkill) -> str:
    one = {k: "other" if k == "others" else k.removesuffix("s") for k in s.brings}
    return ", ".join(f"{n} {one[k] if n == 1 else k}" if k in one else f"{n} {k}" for k, n in s.brings.items())


def catalogue_line(s: LibrarySkill) -> str:
    state = {"own": "own", "pulled": f"@{s.version}", "library": "offered"}[s.state]
    update = f"  update {s.update}" if s.update else ""
    kind = f"  plugin: {brings(s)}" if s.form == "plugin" else ""
    return f"{'*' if s.installed else ' '} {s.name:<24} {state:<9} {s.description}  [{s.source}]{kind}{update}"


@agent_skill.command()
@guarded
def show(skill: Annotated[str, typer.Option("--skill", help="A skill's name.")], as_json: Json = False) -> None:
    """A skill of the catalogue: where it comes from, its SKILL.md, the other files of its folder and what its update changes."""
    output(
        wiring.debussy().library.skills.show(skill),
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
    found = wiring.debussy().assignments.trace.skill_usage(id)
    if as_json:
        typer.echo("[" + ",".join(u.model_dump_json() for u in found) + "]")
    else:
        typer.echo("\n".join(usage_line(u) for u in found) or f"{id}: no skill installed, none called")


REASONS = {
    "no_tool": "no Skill tool: the agent's allowed_tools leave it out or a denied tool bans it; add Skill to its allowed_tools",
    "human_only": "human only: its SKILL.md sets disable-model-invocation; make it callable with `debussy skills unlock --skill {name}`",
}


def usage_line(u: SkillUsage) -> str:
    use = "never used" if u.never_used else f"{u.calls} call(s), last {u.last_used or '-'}"
    why = f"  not callable: {REASONS[u.uncallable].format(name=u.name)}" if u.uncallable else ""
    return f"{u.name:<24} {use}" + ("" if u.installed else "  (not installed)") + ("" if u.in_catalogue else "  (in no library)") + why


@skills.command()
@guarded
def pull(skill: Names) -> None:
    """Pull skills from the libraries that offer them: pinned at the version their copy holds (library.toml), downloaded."""
    d = wiring.debussy()
    typer.echo("pulled: " + (", ".join(d.library.skills.pull(skill, caller_of(d))) or "nothing new"))


@skills.command()
@guarded
def plugin(
    source: Annotated[str, typer.Option("--source", help="A plugged source, `owner/repo`.")],
    folder: Annotated[str, typer.Option("--folder", help="The folder of the plugin in it (`.` for the root).")],
) -> None:
    """Pin a folder of a source whole as a plugin (it holds .claude-plugin/plugin.json), at the commit its copy holds; says what it brings."""
    d = wiring.debussy()
    shown = d.library.skills.pin_plugin(source, folder, caller_of(d))
    typer.echo(catalogue_line(shown).strip())


@skills.command()
@guarded
def upgrade(skill: Annotated[list[str], typer.Option("--skill", help="A skill pulled (default: each that has an update).")] = []) -> None:  # noqa: B006
    """Move skills pulled to their update: the version their library's copy holds (`library source update` reads it again first)."""
    d = wiring.debussy()
    typer.echo("upgraded: " + (", ".join(d.library.skills.upgrade(skill, caller_of(d))) or "nothing"))


@skills.command()
@guarded
def own(skill: Annotated[str, typer.Option("--skill", help="A skill pulled.")]) -> None:
    """Make a skill pulled the instance's own: copied into skills/, to edit; it follows its library no more."""
    d = wiring.debussy()
    d.library.skills.own(skill, caller_of(d))
    typer.echo(f"skills/{skill}: the instance's own")


@skills.command()
@guarded
def unlock(skill: Annotated[str, typer.Option("--skill", help="A skill pulled, or the instance's own.")]) -> None:
    """Make a skill callable by the model: made the instance's own if it is pulled, its disable-model-invocation line removed."""
    d = wiring.debussy()
    d.library.skills.unlock(skill, caller_of(d))
    typer.echo(f"skills/{skill}: callable by the model")


@skills.command()
@guarded
def write(
    skill: Annotated[str, typer.Option("--skill", help="Its name: lowercase, digits, -, _, .")],
    description: Annotated[str, typer.Option("--description", help="When to use it, in a sentence.")] = "",
) -> None:
    """Write a skill of the instance from nothing: skills/<name>/SKILL.md, to fill."""
    d = wiring.debussy()
    d.library.skills.write(skill, description, caller_of(d))
    typer.echo(f"skills/{skill}/SKILL.md written")


@skills.command()
@guarded
def drop(skill: Names) -> None:
    """Take skills out of the catalogue: a pulled one unpinned, one of the instance deleted. Refused while an agent installs one."""
    d = wiring.debussy()
    typer.echo("dropped: " + ", ".join(d.library.skills.drop(skill, caller_of(d))))

"""library: what the instance pulls from repositories, whatever the kind (ADR 0093, D9). Each verb parses its options, calls
`Assignments.skills`, prints.

    debussy library source add --source REF     plug a source in: `owner/repo` or the address of a Git repository, or one folder of it
                                                (`owner/repo/<folder>`, or GitHub's `…/tree/<branch>/<folder>` on its default branch); a
                                                folder of this machine, or a source offering nothing, is refused (2)
    debussy library source list|remove|update [--source REF]    the sources, one unplugged, their copies read again

`debussy skills source …` is the same commands, hidden, with a notice on stderr: an alias for one version. Adding is the Director's
(3 from a session)."""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.agent import SkillSource
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="What the instance pulls from repositories: its sources.", no_args_is_help=True)
source = typer.Typer(
    help="Plug in, list, check and unplug a source: a Git repository (owner/repo), or one folder of it (owner/repo/folder).",
    no_args_is_help=True,
)
app.add_typer(source, name="source")

Source = Annotated[
    str, typer.Option("--source", help="A source: owner/repo, the address of a Git repository, or a folder of it (owner/repo/folder).")
]


def _avatars(s: SkillSource) -> str:
    return f", {s.offers['avatar']} avatar(s)" if s.offers.get("avatar") else ""


@source.command("add")
@guarded
def source_add(source: Source, as_json: Json = False) -> None:
    """Plug a source in: its SKILL.md files and its avatars/, personas/, agents/, boards/, palettes/ and styles/ are indexed; a source with none of them is refused."""
    d = wiring.debussy()
    output(
        d.assignments.skills.add(source, caller_of(d)),
        as_json,
        lambda s: f"plugged {s.source}: {s.available} skill(s) offered{_avatars(s)}; pull the ones the instance wants",
    )


@source.command("list")
@guarded
def source_list(as_json: Json = False) -> None:
    """The sources plugged in: the skills each offers, those pulled from it, those installed on an agent."""
    found = wiring.debussy().assignments.skills.sources()
    if as_json:
        typer.echo("[" + ",".join(s.model_dump_json() for s in found) + "]")
    else:
        typer.echo(
            "\n".join(
                f"{s.source:<40} {s.commit or '-':<8} available {'-' if s.available is None else s.available}"
                f"  pulled {s.pulled}  adopted {s.adopted}{_avatars(s)}  read {s.read_at or '-'}" + (f"  {s.problem}" if s.problem else "")
                for s in found
            )
            or "no library plugged in"
        )


@source.command("remove")
@guarded
def source_remove(source: Source) -> None:
    """Unplug a source: its pins and its copy go; refused while an agent installs one of its skills."""
    d = wiring.debussy()
    d.assignments.skills.remove(source, caller_of(d))
    typer.echo(f"unplugged {source}")


@source.command("update")
@guarded
def source_update(source: Annotated[str, typer.Option("--source", help="One source (default: each).")] = "") -> None:
    """Read the sources' copies again: what the updates of the pulled items are read against."""
    d = wiring.debussy()
    typer.echo(
        "\n".join(
            f"{s.source}: {'-' if s.available is None else s.available} skill(s)" for s in d.assignments.skills.update(source, caller_of(d))
        )
        or "no library plugged in"
    )


def _notice() -> None:
    typer.echo("`debussy skills source` is deprecated: use `debussy library source`", err=True)


def deprecated_source() -> typer.Typer:
    """`skills source`: the commands of `library source`, announcing on stderr that they moved."""
    alias = typer.Typer(callback=_notice, no_args_is_help=True)
    for command in source.registered_commands:
        alias.registered_commands.append(command)
    return alias

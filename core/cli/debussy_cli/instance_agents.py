"""instance_agents: the agent templates Debussy carries, which the instance pulls (ADR 0032, D6 bis; `debussy instance agents`).

debussy instance agents list [--json]   each template and whether the instance has pulled it: to_pull (no agent) or pulled (and the agent's id)
debussy instance agents pull --template T  copy the template T into a new agent of the instance, `agents/<id>.toml`, under
                                        `template = "T"` (not committed); the system emits the id and prints it. The Director's alone (3
                                        from a session), refused when an agent already comes from T (3, naming it), 1 for an unknown
                                        template. `init` does it for the default library's
                                        `instance-steward`, on the Director's yes (ADR 0117 D2); nothing else writes it
                                        With `--source S` (a library plugged by `debussy library source add`) it is S's `agents/T.toml`, as it
                                        is, with no `template` line: its line `[[agent]]` of library.toml says where it comes from. The screen
                                        comes first (the tools allowed and refused, the paths kept, model, effort, skills, commands cited, the
                                        face and whether the instance has it, then the file whole); it asks to confirm on a terminal, `--yes`
                                        elsewhere (2 without). Refused before any write (2) for a file that is no TOML or that the grammar
                                        refuses (`[[test]]`, a routine), that carries a `template` line or cites a command this CLI lacks; 3 for
                                        a template already pulled from S. The face is never pulled with the agent: the screen says the command
debussy instance agents diff --template T  the file of the agent that comes from T against the template, line by line (1 when none does)
debussy instance agents check           re-read the `debussy …` commands the instance's agent files cite, and say which no longer exist
                                        or no longer take an option (2 when one is wrong): commands age with the CLI"""

from __future__ import annotations

import sys
from typing import Annotated, Any

import typer
from typer.core import TyperGroup
from typer.main import get_command

from debussy.agent import AgentPreview, FromTemplate, TemplateView
from debussy.kernel.errors import invalid
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="The agent templates Debussy carries, which the instance pulls into its agents/.", no_args_is_help=True)

Template = Annotated[str, typer.Option("--template", help="The template's word (archivist, board-steward…).")]
Source = Annotated[str, typer.Option("--source", help="A library plugged in: pull its `agents/<template>.toml`, after the screen.")]
Yes = Annotated[bool, typer.Option("--yes", help="Confirm the screen without asking (no terminal to ask on).")]


@app.command("list")
@guarded
def list_(as_json: Json = False) -> None:
    """Each template, and whether the instance has pulled it."""
    shown = wiring.debussy().assignments.templates()
    if as_json:
        typer.echo("[" + ",".join(t.model_dump_json() for t in shown) + "]")
    else:
        typer.echo(
            "\n".join(f"{t.id:<20} {t.state}" + (f" {t.agent}" if t.agent else "") + (f" [{t.source}]" if t.source else "") for t in shown)
        )


@app.command()
@guarded
def pull(template: Template, source: Source = "", yes: Yes = False, as_json: Json = False) -> None:
    """Copy a template into the instance's agents/. Refused when the file exists. From a source: the screen first, then the pull."""
    d = wiring.debussy()
    d.assignments.cited(commands())  # what the CLI has is written before the screen reads it
    shown, pins = "", {}
    if source:
        preview = d.assignments.create(FromTemplate(word=template, source=source), caller_of(d), apply=False).preview
        assert preview is not None
        _screen(preview, yes)
        shown = preview.version  # what is written is what was shown: a source that moved since refuses
        pins = {n.name: n.version for n in preview.skills_needed if n.state == "to_pin"}  # pinned at the version shown, plugging no source
    made = d.assignments.create(FromTemplate(word=template, source=source, version=shown, pins=pins), caller_of(d))
    output(
        TemplateView(id=template, state="pulled", agent=made.id, source=source),
        as_json,
        lambda t: f"pulled {t.id} as {t.agent} (agents/{t.agent}.toml, not committed)",
    )


@app.command()
@guarded
def diff(template: Template) -> None:
    """The instance's file against the template, line by line."""
    lines = wiring.debussy().assignments.template_diff(template)
    typer.echo("\n".join(lines) if lines else f"the agent from {template} is the template")


@app.command()
@guarded
def check() -> None:
    """Re-read the commands the instance's agent files cite against this CLI."""
    cited = wiring.debussy().assignments.cited(commands())
    wrong = [c for c in cited if c.wrong]
    for c in wrong:
        typer.echo(f"agents/{c.agent}.toml: {c.command}: {c.wrong}")
    if wrong:
        raise invalid("BAD_COMMAND", f"{len(wrong)} commande(s) citée(s) ne se lisent plus")
    typer.echo(f"ok: {len(cited)} command(s) cited, all exist")


def commands() -> dict[str, list[str]]:
    """The commands this CLI has, each one's path (`card show`, and a group's, `card`) and the options it takes: what the domain checks the
    commands cited against (`debussy start` writes it too)."""
    from debussy_cli.app import app as root  # imported here: the root imports this noun

    found: dict[str, list[str]] = {}

    def walk(command: Any, path: list[str], ctx: typer.Context) -> None:
        if path:
            found[" ".join(path)] = sorted({o for p in command.params for o in (*p.opts, *p.secondary_opts)})
        if isinstance(command, TyperGroup):  # by list_commands and get_command: a group may hold nothing in `.commands` and serve them all
            for name in command.list_commands(ctx):
                if (sub := command.get_command(ctx, name)) is not None:
                    walk(sub, [*path, name], typer.Context(sub, info_name=name, parent=ctx))

    top = get_command(root)
    walk(top, [], typer.Context(top))  # built once: typer reads every command's signature to build it, 0.2 s
    return found


def _screen(p: AgentPreview, yes: bool) -> None:
    """What a pull from a source would write, shown before it does: refused (2, BAD_COMMAND) when it cites a command this CLI lacks, then
    confirmed on a terminal or by `--yes`."""
    if wrong := [c for c in p.commands if c.wrong]:
        for c in wrong:
            typer.echo(f"{p.word}: {c.command}: {c.wrong}")
        raise invalid("BAD_COMMAND", f"{len(wrong)} commande(s) citée(s) par {p.word} n'existent pas dans cette CLI : rien n'est tiré")

    def say(n: Any) -> str:
        plug = " or ".join(n.sources) + f" (debussy library source add {n.sources[0]})" if n.sources else ""
        tail: dict[str, str] = {
            "here": "",
            "to_pin": f" (to pin @{n.version})",
            "to_plug": f" (to plug: {plug})",
            "unknown": " (unknown: no plugged source offers it)",
        }
        return f"{n.name}{tail[n.state]}"

    skills = ", ".join(say(n) for n in p.skills_needed)
    face = (
        f"{p.face}: "
        + (
            "not in the instance" + (f"; pull it with `debussy instance avatars pull --avatar {p.face_offer}`" if p.face_offer else "")
            if p.face_missing
            else "in the instance"
        )
        if p.face
        else "none"
    )
    typer.echo(
        "\n".join(
            [
                f"{p.word} from {p.source} at {p.version}",
                f"model: {p.model or '-'}  effort: {p.effort or '-'}",
                f"allowed tools: {', '.join(p.allowed_tools) or 'all'}",
                f"refused tools: {', '.join(p.disallowed_tools) or 'none'}",
                f"owns: {', '.join(p.owns) or 'nothing'}",
                f"skills: {skills or 'none'}",
                f"commands: {', '.join(dict.fromkeys(c.command for c in p.commands)) or 'none'}",
                f"face: {face}",
                "---",
                p.text,
            ]
        )
    )
    if yes:
        return
    if not sys.stdin.isatty():
        raise invalid("CONFIRM", "pas de terminal où confirmer : relisez l'écran, puis relancez avec --yes")
    typer.confirm(f"Pull {p.word} from {p.source}?", abort=True)

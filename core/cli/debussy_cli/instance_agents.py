"""instance_agents: the agent templates Debussy carries, which the instance pulls (ADR 0032, D6 bis; `debussy instance agents`).

debussy instance agents list [--json]   each template and whether the instance has pulled it: to_pull (no agent) or pulled (and the agent's id)
debussy instance agents pull --template T  copy the template T into a new agent of the instance, `agents/<id>.toml`, under
                                        `template = "T"` (not committed); the system emits the id and prints it. The Director's alone (3
                                        from a session), refused when an agent already comes from T (3, naming it), 1 for an unknown
                                        template. Nothing else writes it: not `init`, not `start`
                                        With `--source S` (a library plugged by `debussy skills source add`) it is S's `agents/T.toml`, as it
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

from debussy.agent import AgentPreview, Citation
from debussy.kernel.errors import invalid
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="The agent templates Debussy carries, which the instance pulls into its agents/.", no_args_is_help=True)

Template = Annotated[str, typer.Option("--template", help="The template's word (hr, board-steward…).")]
Source = Annotated[str, typer.Option("--source", help="A library plugged in: pull its `agents/<template>.toml`, after the screen.")]
Yes = Annotated[bool, typer.Option("--yes", help="Confirm the screen without asking (no terminal to ask on).")]


@app.command("list")
@guarded
def list_(as_json: Json = False) -> None:
    """Each template, and whether the instance has pulled it."""
    shown = wiring.debussy().assignments.templates.list()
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
    shown = ""
    if source:
        preview = d.assignments.templates.preview(template, source)
        _screen(preview, yes)
        shown = preview.version  # what is written is what was shown: a source that moved since refuses
    output(
        d.assignments.templates.pull(template, caller_of(d), source=source, version=shown),
        as_json,
        lambda t: f"pulled {t.id} as {t.agent} (agents/{t.agent}.toml, not committed)",
    )


@app.command()
@guarded
def diff(template: Template) -> None:
    """The instance's file against the template, line by line."""
    lines = wiring.debussy().assignments.templates.diff(template)
    typer.echo("\n".join(lines) if lines else f"the agent from {template} is the template")


@app.command()
@guarded
def check() -> None:
    """Re-read the commands the instance's agent files cite against this CLI."""
    cited = wiring.debussy().assignments.templates.cited()
    wrong = _wrongs(cited)
    for c, why in wrong:
        typer.echo(f"agents/{c.agent}.toml: {c.command}: {why}")
    if wrong:
        raise invalid("BAD_COMMAND", f"{len(wrong)} commande(s) citée(s) ne se lisent plus")
    typer.echo(f"ok: {len(cited)} command(s) cited, all exist")


def _wrongs(cited: list[Citation]) -> list[tuple[Citation, str]]:
    """The commands among `cited` that this CLI lacks, each with why."""
    from debussy_cli.app import app as root  # imported here: the root imports this noun

    tree = get_command(root)  # built once: typer reads every command's signature to build it, 0.2 s
    return [(c, why) for c in cited if (why := _wrong(tree, c))]


def _screen(p: AgentPreview, yes: bool) -> None:
    """What a pull from a source would write, shown before it does: refused (2, BAD_COMMAND) when it cites a command this CLI lacks, then
    confirmed on a terminal or by `--yes`."""
    if wrong := _wrongs(p.commands):
        for c, why in wrong:
            typer.echo(f"{p.word}: {c.command}: {why}")
        raise invalid("BAD_COMMAND", f"{len(wrong)} commande(s) citée(s) par {p.word} n'existent pas dans cette CLI : rien n'est tiré")
    missing = f" (not in the catalogue: {', '.join(p.missing_skills)})" if p.missing_skills else ""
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
                f"skills: {', '.join(p.skills) or 'none'}{missing}",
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


def _wrong(root: object, c: Citation) -> str:
    """Why a cited command is wrong: a word that is no command, or an option its command does not take; empty when it is right."""
    command: Any = root
    walked: list[str] = []
    for word in c.words:
        if not isinstance(command, TyperGroup):
            break
        found = command.commands.get(word)
        if found is None:
            return f"no command `debussy {' '.join([*walked, word])}`"
        command, walked = found, [*walked, word]
    taken = {o for p in command.params for o in (*p.opts, *p.secondary_opts)} | {"--help"}
    unknown = [o for o in c.options if o not in taken]
    return f"`debussy {' '.join(walked)}` takes no {', '.join(unknown)}" if unknown else ""

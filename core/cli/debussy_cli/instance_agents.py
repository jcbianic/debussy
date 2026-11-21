"""instance_agents: the agent templates Debussy carries, which the instance pulls (ADR 0032, D6 bis; `debussy instance agents`).

debussy instance agents list [--json]   each template and whether the instance has pulled it: to_pull (no agent) or pulled (and the agent's id)
debussy instance agents pull --template T  copy the template T into a new agent of the instance, `agents/<id>.toml`, under
                                        `template = "T"` (not committed); the system emits the id and prints it. The Director's alone (3
                                        from a session), refused when an agent already comes from T (3, naming it), 1 for an unknown
                                        template. Nothing else writes it: not `init`, not `start`
debussy instance agents diff --template T  the file of the agent that comes from T against the template, line by line (1 when none does)
debussy instance agents check           re-read the `debussy …` commands the instance's agent files cite, and say which no longer exist
                                        or no longer take an option (2 when one is wrong): commands age with the CLI"""

from __future__ import annotations

from typing import Annotated, Any

import typer
from typer.core import TyperGroup
from typer.main import get_command

from debussy.agent import Citation
from debussy.kernel.errors import invalid
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="The agent templates Debussy carries, which the instance pulls into its agents/.", no_args_is_help=True)

Template = Annotated[str, typer.Option("--template", help="The template's word (hr, board-steward…).")]


@app.command("list")
@guarded
def list_(as_json: Json = False) -> None:
    """Each template, and whether the instance has pulled it."""
    shown = wiring.debussy().assignments.templates.list()
    if as_json:
        typer.echo("[" + ",".join(t.model_dump_json() for t in shown) + "]")
    else:
        typer.echo("\n".join(f"{t.id:<20} {t.state}" + (f" {t.agent}" if t.agent else "") for t in shown))


@app.command()
@guarded
def pull(template: Template, as_json: Json = False) -> None:
    """Copy a template into the instance's agents/. Refused when the file exists."""
    d = wiring.debussy()
    output(
        d.assignments.templates.pull(template, caller_of(d)),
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
    from debussy_cli.app import app as root  # imported here: the root imports this noun

    tree = get_command(root)  # built once: typer reads every command's signature to build it, 0.2 s
    wrong = [(c, why) for c in cited if (why := _wrong(tree, c))]
    for c, why in wrong:
        typer.echo(f"agents/{c.agent}.toml: {c.command}: {why}")
    if wrong:
        raise invalid("BAD_COMMAND", f"{len(wrong)} commande(s) citée(s) ne se lisent plus")
    typer.echo(f"ok: {len(cited)} command(s) cited, all exist")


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

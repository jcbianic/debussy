"""instance: the instance Debussy runs for (ADR 0015; `debussy.instance`). Not a brick.

debussy instance show [--json]   which Debussy runs (its version; from a checkout, its commit), the instance (its id, name,
                                 version, `dev` when it runs here as a dev instance, Product, folder, icon, language, the console's
                                 shortcuts it chooses, read now, or why they do not read), where its state is, and the Claude Code folder it runs
                                 its sessions under (its own account, ADR 0020)
debussy instance dev [--checkout C] [--off]
    run the instance on this machine as a dev instance, from Debussy's checkout C (default: the one this Debussy runs from; 1 when
    it is installed, 2 when C is no checkout of Debussy), or with --off in production: a mode kept in this machine's ledger, not in
    debussy.toml, so that the same instance, pinned to a tag for everyone, runs in dev here and in production elsewhere. In dev,
    every `debussy` command for it runs Debussy from C (`relay.py`), and its updates are C's commits. The Director's alone (3 from
    a session), applied at once
debussy instance init [--name N] [--product OWNER/NAME] [--folder D] [--language fr|en] [--dev]
    a new instance in D (default: here): its debussy.toml (`language`, the console's for a browser that chose none: fr by default, 2 for another), a pyproject.toml that pins this Debussy (unless one is there): its
    published version, or with --dev (asked on a terminal when Debussy runs from a checkout) the checkout itself, a dev instance
    that `git pull` there updates, and whose updates are the commits of the checkout's branch (marked so in its ledger, on this
    machine, as `instance dev` does). It writes files only: making D a git repository is yours. What is missing is asked on a
    terminal; without one it is invalid (2). Never in
    Debussy's checkout (2). `debussy start` offers it where it finds no instance.
debussy instance rename NAME
    the instance's new name, the label the console shows, written in `debussy.toml` (comments kept); its `id`, which names its state, stays.
    The console reads it again at `debussy instance restart`
debussy instance agents list|pull|diff|check
    the agent templates Debussy carries and the instance pulls into its agents/ (instance_agents.py)
    the avatars a plugged library offers, pulled into its avatars/ (instance_avatars.py)
debussy instance personas list|pull|upgrade|keep
    the personas a plugged library offers, pulled with their avatar, replaced or kept when their source moved; `cast.toml` is never touched
    (instance_personas.py)
debussy instance personas migrate [--json]
    the agents written before the distribution moved to `personas/` and `cast.toml`, without loss and run again with no change (instance_personas.py)
debussy instance reload [--json]
    what needs no restart, done now and said: the boards' folder synced (registered, adopted, as `debussy board sync` and the engine's
    pass every few seconds do), the agents' files read again (each valid, invalid with why, new or changed against the version
    Debussy has: the next assignment takes the file as it is), the boards that do not read (their file invalid: the board stays on
    its active definition, an invalid definition never replaces it), the `[instance]` fields `name`, `version`, `icon` and `language` of
    `debussy.toml` applied at once (said, running and defined), and, last, what it says that only `debussy
    instance restart` applies (`id`, `product`, `channel`, `[ports]`, `steward`: the fields, running and defined; the definition
    itself unreadable is said). Breaks nothing, asks nothing of a running Debussy; 0 even when something is invalid, which it reports
debussy instance restart
    ask the `debussy start` that runs to restart (the gateway and the console), for it to read the definition again: 1 when nothing
    runs, 2 while the definition does not read, 3 from a session other than the instance's. What the instance's
    session runs once it has changed `debussy.toml`; the console's page Instance asks it too."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from debussy.instance import About, Created, Reloaded, Shortcuts, chosen_shortcuts
from debussy.instance import create as define
from debussy.kernel.settings import Settings
from debussy_cli import instance_agents, instance_avatars, instance_personas, preflight, stack, wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="The instance Debussy runs for: its definition (debussy.toml) and the versions.", no_args_is_help=True)
app.add_typer(instance_agents.app, name="agents")
app.add_typer(instance_avatars.app, name="avatars")
app.add_typer(instance_personas.app, name="personas")


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """Which Debussy runs, for which instance, in which mode, and where its state is."""
    s = wiring.settings()
    a = wiring.debussy(s).instance.about()
    i = a.instance
    lines = [f"debussy {a.debussy}" + (f" (commit {a.commit})" if a.commit else "")]
    if i is None:
        lines.append("instance - (none: no debussy.toml from here up, and DEBUSSY_INSTANCE is not set)")
    else:
        lines += [
            f"instance {i.id} ({i.name}) {i.version}" + (" dev" if a.dev else ""),
            f"product {i.product or '-'}",
            f"folder {i.folder}",
            f"icon {i.icon or '-'}",
            f"language {i.language}",
            _shortcuts(chosen_shortcuts(i)),
            *[f"to migrate: {f.text}" for f in i.former],
        ]
    lines += [f"extension {e.name} {e.state}" + (f" ({e.why})" if e.why else "") for e in a.extensions]
    lines.append(f"state {s.runtime}")
    lines.append(f"claude {a.claude_dir or '-'}")
    lines.append(f"vibe {a.vibe_dir or '-'}")
    output(a, as_json, lambda _: "\n".join(lines))


def _shortcuts(s: Shortcuts) -> str:
    """The console's shortcuts the instance chooses, read now (they apply without a restart), or why its tables do not read."""
    if s.problem:
        return f"shortcuts unreadable ({s.problem}): the console keeps its own"
    return "shortcuts " + (", ".join(f"{c}={'|'.join(k) or 'none'}" for c, k in s.chosen.items()) or "- (the console's own)")


@app.command()
@guarded
def dev(
    checkout: Annotated[
        Path | None, typer.Option(help="Debussy's checkout to run it from (default: the one this Debussy runs from).")
    ] = None,
    off: Annotated[bool, typer.Option("--off", help="Back to production: the pinned Debussy, its published versions.")] = False,
) -> None:
    """Run this instance on this machine as a dev instance, from a checkout of Debussy, or in production with --off."""
    d = wiring.debussy(wiring.settings())
    d.runtime.set_dev(not off, caller_of(d), checkout=checkout)
    typer.echo(mode(d.instance.about()))


def mode(a: About) -> str:
    """The instance's mode on this machine, in a line."""
    i = a.instance.id if a.instance else "-"
    if a.dev is None:
        return f"instance {i}: production on this machine; it runs the pinned Debussy, updated by its published versions"
    return f"instance {i}: dev on this machine; every debussy command for it runs Debussy from {a.dev}, updated by its commits"


@app.command()
@guarded
def init(
    name: Annotated[str, typer.Option(help="Its name, as the console shows it (default on a terminal: the folder's name).")] = "",
    product: Annotated[str, typer.Option(help="The Product: the repository it moves forward, owner/name.")] = "",
    folder: Annotated[Path, typer.Option(help="Where (default: here).")] = Path("."),
    language: Annotated[str, typer.Option(help="The console's language for a browser that chose none: fr or en.")] = "fr",
    dev: Annotated[
        bool, typer.Option("--dev", help="A dev instance: run Debussy from this checkout (no tag; `debussy update apply` pulls it).")
    ] = False,
) -> None:
    """Create an instance: its debussy.toml and a pyproject.toml that pins this Debussy."""
    made = create(folder.resolve(), name, product, dev=dev or None, language=language)
    said(made)
    # to the end: Claude Code reachable, the Director's login set (asked for on a terminal); else the instance is made, and says what is left
    preflight.ensure(Settings.from_env({**wiring.settings().env, "DEBUSSY_INSTANCE": str(made.instance.folder)}))


def create(folder: Path, name: str = "", product: str = "", *, dev: bool | None = None, language: str = "fr") -> Created:
    """A new instance in `folder`, what is missing asked on a terminal (its name, its Product, the checkout to run from); the rules are the instance module's.
    `dev`: pin the checkout Debussy runs from rather than its published version (None: asked on a terminal, from a checkout only)."""
    s = wiring.settings()
    if wiring.interactive():
        name = name or typer.prompt("Name of the instance", default=folder.name)
        product = product or typer.prompt("Product, the repository it moves forward (owner/name)")
        if dev is None and s.home is not None:
            dev = typer.confirm(
                f"Run Debussy from this checkout ({s.home})? A dev instance: `debussy update apply` pulls it, no tag", default=False
            )
    made = define(folder, name, product, s, dev=bool(dev), language=language)
    if dev:  # a dev instance on this machine: said to its ledger, where `debussy start` will find it
        wiring.debussy(Settings.from_env({**s.env, "DEBUSSY_INSTANCE": str(made.instance.folder)})).runtime.set_dev(True)
    return made


def said(made: Created) -> None:
    i = made.instance
    typer.echo(f"instance {i.id} ({i.name}) created in {i.folder}: {', '.join(made.files)}; product {i.product}")


@app.command()
@guarded
def rename(name: Annotated[str, typer.Argument(help="Its new name, as the console shows it.")]) -> None:
    """Give the instance a new name (its `id`, which names its state, stays); `debussy instance restart` for the console to show it."""
    i = wiring.debussy().instance.set_name(name)
    typer.echo(f"instance {i.id} is now named « {i.name} »: `debussy instance restart` for the console to show it")


@app.command()
@guarded
def reload(as_json: Json = False) -> None:
    """Take up what needs no restart (the boards, the agents' files), and say what still does."""
    output(wiring.debussy().instance.reload(), as_json, reloaded)


def reloaded(r: Reloaded) -> str:
    """What a reload did and found, one line each, ending on what still waits for a restart."""
    s = r.synced
    lines = [f"boards: registered {', '.join(s.registered) or '-'}; adopted {', '.join(s.adopted) or '-'}"]
    lines += [f"  {b.id}: {b.state} ({b.why})" for b in r.boards]
    lines += [f"agent {a.id}: {a.state}" + (f" ({a.why})" if a.why else "") for a in r.agents] or ["agents: none declared"]
    shown = "; ".join
    if r.applied:
        lines.append("applied from debussy.toml: " + shown(f"{c.field} {c.running or '-'} -> {c.defined or '-'}" for c in r.applied))
    if r.problem:
        lines.append(f"restart: debussy.toml does not read ({r.problem}); fix it first, the running definition stays")
    elif r.restart:
        lines.append(
            "restart needed for debussy.toml: " + "; ".join(f"{c.field} {c.running or '-'} -> {c.defined or '-'}" for c in r.restart)
        )
    else:
        lines.append("restart: not needed, debussy.toml is the running definition")
    return "\n".join(lines)


@app.command()
@guarded
def restart() -> None:
    """Restart the Debussy that runs for this instance (its gateway and its console), for it to read the definition again."""
    if stack.running(stack.Site.of(wiring.settings())) is None:
        typer.echo("RESTART: debussy is not running here; `debussy start` starts it", err=True)
        raise typer.Exit(1)
    d = wiring.debussy()
    asked = d.instance.restart(caller_of(d))
    typer.echo(f"restart asked at {asked.asked_at}: the gateway and the console come back in a few seconds")
